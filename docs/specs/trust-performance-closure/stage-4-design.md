# Stage 4 Detailed Design

## Scope

落实 REQ-006：异步请求的记忆与生命周期回调不阻塞事件循环，同一批记忆文本不在每个请求中重复编码。保持现有 hook 顺序、共享状态浅合并、mandatory output check → after hooks → publication，以及同会话串行约束。生产记忆主要为纠错记录，不能把合成负载的收益冒称为现有生产收益。

## Async Hook Ownership

- `LifecycleManager` 新增 `afire_before_skill` / `afire_after_skill`，原同步接口保留。异步 graph 的节点和条件边都调用对应异步入口；逐个按原 priority 顺序执行，绝不并发运行同一次技能的 hook。
- 同步 callback 在 `asyncio.to_thread` 中运行，复制当前 ContextVar（含请求预算和 trace）；既有 callback 的 shared_state/result 修改与返回 increments 语义保持。支持 coroutine callback 时在当前事件循环 await，不把 coroutine 当普通返回值。
- 每个已启动 callback 由调用者持有 task，shield 等待。请求取消或期限到达后，先停止启动后续 callback，再等待当前 callback 实际退出，然后传播取消/预算终态。同会话 graph 锁在 drain 完成前保持占有；不得释放锁后让旧 worker 继续改 context、result 或 store。
- `core/async_work.py` 提供共享 owned-call helper；反复取消也持续 shield/drain，保留首次取消/期限拒绝，不让 worker 普通异常覆盖它。取消会在预算上标记停止调度（独立于 owner 的 close），worker 内后续工作检查可见此标志。
- 这是一项明确取舍：线程不能强杀，因此取消响应可能晚于 deadline；其他会话和事件循环继续运行。不同于 Stage 3 的只读检索等待，带状态修改的 hook 必须 drain，不能把安全释放资源与提前返回混为一谈。
- deadline 在开始每个 hook 前检查。同步接口同样不得在耗尽后启动新 hook。普通 hook 失败保持 best-effort；`GuardrailBlockError` 与 typed budget refusal 必须传播；取消不得吞掉。已开始的 after hook 可能完成对已检查回答的写入，但取消后不得启动后续写入或发布草稿。
- orchestrator 的 before-hook generic Exception 分支之前显式传播 BudgetExceeded，不能伪装为安全策略拦截。RetrieveSkill.aexecute 的两处 `_with_corrections` 修改 context/result，因此同样用 owned-call；这是 Stage 3 F14 的最后两个等待遗漏，不使用取消后仍能改请求状态的裸 to_thread。
- async mandatory output check 也通过同一 owned worker 执行，检查本身允许在期限已过时运行固定安全替换；其后依旧执行最后发布边界检查。任何持久化 hook 看到的都已经通过 mandatory check。

## Bounded Memory Vector Cache

- 为每个 MemoryStore 增加内存 LRU（默认最多 1024 条文档向量），不增加磁盘缓存、路径或数据库迁移。键为 embedding 实例身份、明确的模型/维度标识与全文 SHA256；缓存不保存原文、不写日志。
- 新 embedding 实例或支持的模型/维度标识变化时整体失效。仅编码当前候选中缺失的不同文本；每次查询独立编码一次 query，文档文本与 query 编码不能互换。
- cache 持强引用并以 `is` 识别实例，避免 id 回收碰撞；支持 BGE.model_path、HF.model_name、DashScope._model/_dimension，未知 adapter 至少按实例隔离并校验实际维度。字段不含凭据，不能以完整对象 repr 或任意配置 dict 构建身份。
- `get_memory_store` 与 reset 共用模块级初始化锁；`get_embeddings` 与 reset 同样 single-flight。BGE 本地 factory 复用已有 BGE getter 的初始化锁/实例，避免另一入口同时冷启动重复构造；锁顺序保持 outer embedding → BGE，BGE 的互清 reset 从 outer 入口统一处理，不能持 BGE lock 再反向等待 outer。
- 单独 cache lock 合并并发缺失编码；不持有 SQLite connection lock 等待模型。SQL 候选读取 → 释放 SQL lock → cache/embedding → 释放 cache lock → SQL revalidate 的顺序固定，不引入反向持锁。
- batch 必须与缺失文本一一对应；向量必须是有限的一维、非零且维度一致。部分批次/NaN/错误维度全部拒绝缓存，返回 semantic unavailable，沿用 LIKE fallback；不得把坏向量算作 0 相似度。query 与文档维度不一致也失效并退化。
- 更新后内容 hash 自然产生新键；删除/变更与编码并发时，在最终返回和 access_count 更新前重新读取候选 id，只返回当前仍存在、文本相同、符合 memory_types/min_relevance 的行。按当前行的 metadata 构造结果，跳过失效行后补满到 limit。候选最初的 SQL 同样应用 min_relevance，和 LIKE 路径保持一致。
- close 清理内存缓存；关闭后的 store 不返回此前缓存内容。缓存上限是条目数，1024 维 float32 的向量主体约 4 MiB，另有 Python 对象开销；不宣称全进程内存上限。

## Verification

- Event 驱动的并发测试：阻塞 memory before hook 时其他请求仍有进展；同会话第二次调用仍等待；取消时当前 worker 未完成前原调用和锁不结束；释放后后续 hook/模型/发布均不执行。
- 两个并发冷请求阻塞 constructor，用 Event 证明仅构造一个 MemoryStore/embedding，reset 与构造串行且重建成功；反复取消与 worker 失败仍完整 drain。
- 真实 graph E2E：before 增量跨节点可见、hook 顺序不变、GuardrailBlockError fail closed；after hook 始终看到已检查正文；异步条件边同样使用非阻塞生命周期。
- 缓存计数：冷态 N 条仅一次批编码；热态不再编码文档；新增/修改只编码缺失文本；相同内容只编码一次；更换模型/维度重新编码；容量有界；并发请求不重复编码同一批。
- 删除/更新/close 与模型阻塞交错，返回不含已删除/旧文本；低于 min_relevance 的条目与 LIKE 路径一致；错误维度/部分批次/NaN/零向量退化，下一次正常调用可恢复。
- 无前端变更，无额外 Playwright；跑定向 unit 与进程内 E2E，再执行适用矩阵。成本实测在 Stage 6 独立完成。

## Rollback and Review

可独立回滚内存 LRU 或 async hook 接口。回滚 async 接口意味着重新引入事件循环阻塞，不能称等价替代；其他阶段的完整发布和证据判定保持。按 4a（hook ownership）/4b（bounded vectors）分审阅单元，独立 critic/defender 设计门禁通过后写红测试与实现。
