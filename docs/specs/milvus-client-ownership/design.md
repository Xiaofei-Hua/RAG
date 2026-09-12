# Design

## Root Cause

当前锁定 pymilvus 的 `create_connection` 以 URI/auth/db 构造默认别名，相同参数会复用连接；`MilvusClient.close()` 无引用计数，直接 remove_connection。RAG 的 MilvusManager 设计是非单例且显式 close，健康检查临时 manager 与长期 retriever 因此共享同一底层别名。此问题已在本机真实数据流复现，不能仅删除 health 的 close 而泄漏连接。

## Change

在 `MilvusManager._connect` 创建客户端时显式传入 `alias="rag-" + uuid4().hex`，每个实际连接独立；继续使用当前 close 清理自己持有的 client。使用 pymilvus 已支持的公开 kwargs，保留 lazy load、URI、timeout 和重试逻辑。不会按 query 建立连接；持有 manager 的 retriever 继续复用自己的 client。

## V2 Concurrent Ownership

接受独立 critic/defender 复现的 High F-01：同 manager 的 dense/sparse 冷启动会并发进入 `_connect`，随机别名使被覆盖的客户端泄漏。增加实例级 RLock，对 `client` 的首次建立/获取与 `close` 的释放及状态清空串行化；锁内再次检查 `_client`。不在实际向量查询过程中持锁，不扩大为全局锁。关闭后下一次获取创建新别名。实例的长期持有者仍应在停止调用后 close；本修复不承诺在任意已返回客户端的活动查询中强制关闭也不中断该查询。

增加确定性并发回归：使用 Event/Barrier 控制同 manager 两线程首访，断言仅构造一个 client、close 后所有自有 alias 清理；再获取产生新别名，其他 manager 仍可查询。E2E 必须让检索替换件和真实 health 临时 manager 共同使用假 SDK registry，确保修复前失败。

现有 `_reset_connection` 同样持有这一实例 RLock，覆盖旧 client 关闭、清空状态和重连；它属于同一生命周期，不能在另一个线程建立新连接后再清空该连接。新增 reset 与首次建立竞争的确定性回归；锁采用可重入类型以支持 reset/ensure/client 嵌套。

## V3 Temporary Owners

接受 defender 实际 `/dense` 路径复现的短命 manager 未显式 close：全局独立 alias 必须同时有兜底释放。在 `_connect` 为本实例注册 `weakref.finalize`，回调只持有该 SDK client（不持有 manager），仅关闭其自有 alias，不执行 `release_collection`。显式 close/reset 调用同一个 finalizer 后清除登记；下一次连接重新登记。现有显式 collection release 行为不扩大，临时对象的兜底清理不卸载共享 collection。通过真实 `/dense` 路由连续新 query 与 gc 后 registry 归零的永久测试，验证不泄漏。此方案集中在连接生命周期，不散改未复现业务字段。

## Invariants and Security

不修改 shared_state，不修改失败评分、请求输入和检索融合。随机别名不含 secret；没有对外接口变化。独立别名多占少量连接资源，是非单例显式生命周期设计应有的成本。底层 Milvus Lite 数据文件仍相同，close 不删除数据。

## Validation and Rollback

单元模拟当前 pymilvus 按别名复用/close 语义，验证一个 manager close 后另一个可继续查询。进程内 E2E 通过 client 执行 retrieval → health → 不同 query retrieval，确保正控仍存在。真实服务器重复同一顺序并确认 dense/sparse/reranker 返回证据。前后红绿证据归档。回滚本次连接创建改动即可，无数据迁移。

编码前由独立 critic/defender 并行评审，报告在 review/；这是已复现缺陷的最小边界，不扩大为检索重构。
