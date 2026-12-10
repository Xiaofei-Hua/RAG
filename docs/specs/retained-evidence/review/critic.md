# Critic review

2026-12-02，独立审阅初稿的六项需求与设计，按完整热路径评审和降级分析执行。补充判别复用既有模型信任边界，复核了原文发送范围与提示定界。四项 High 要求在编码前明确实现边界，其中两项已用当前工作树的组件复现。原始系统发现沿用 F-01 至 F-06，本次设计发现续编。

| Severity | Count | Decision |
|---|---:|---|
| Critical | 0 | |
| High | 4 | 修订以下四个边界及回归条件后可进入编码 |
| Medium / Low | 0 | |

## Findings

### F-07 · 确定 Fast 哪一段正文获过支持分

| Field | Review |
|---|---|
| id / label | F-07 · issue (blocking, must-fix) · REQ-001 |
| severity | High。critic §2(a) 的已有热路径边界。简单装包回归覆盖不到线上的预裁剪和父段得分来源。 |
| location | `core/retrieval/evidence.py:139`、`documents/parent_store.py:246`、`core/fast_mode.py:183`。涉及生成与 evidence selector 降级。 |
| symptom | 用 4,100 个 ASCII 字符加唯一事实“closing time 18:00”构建评分 0.95 的片段。实际 wire 转换只留 4,000 字符，事实消失，转回 Document 后独立分仍为 0.95。这段在 Fast 预算内仍能完整装包。展开父段同样可带入子段分数，即使该子段没有出现在父段可见正文。 |
| impact | Fast 将被裁掉的事实视为当前支撑，或者在高分父段放不下时错过可用子段。 |
| root_cause | 序列化截断先于 token 装包。父段的独立分实际属于 `child_evidence`。仅检查装包器的 `truncated`、保留篇数或最终 metadata 中的分都不能识别这两种输入。 |
| recommendation | 在首次 wire 转换前核对被评分的原文及其来源。对显式引文用最终正文做包含检查，对展开父段以可用的原子段正文为见证；没有见证的预截断分保持未知。装包压力下检查可放入的真实子段，成功和终止分支共同使用此 kept-set。 |
| verification | 覆盖事实在 4,000 字符之后、父段未包含得分子段、得分子段完整可装入。用最后给模型的上下文、调用数和引用做断言。合成组件复验得到长度 4,000、事实缺失、旧独立分 0.95。 |
| status | closed · `0144bb4` · [修复验证](tracking.md) |

### F-08 · 将补充判别的一次配额落实到模型传输

| Field | Review |
|---|---|
| id / label | F-08 · issue (blocking, must-fix) · REQ-002 |
| severity | High。critic §2(a) 的并发和 provider 失败路径，涉及评分降级。 |
| location | `core/request_budget.py:108`、`core/model_steps.py:10`、`models/llm_models.py:142`。涉及请求级模型总额及单例隔离。 |
| symptom | 通用 SDK 客户端继承 `cfg.max_retries`，同一应用配额可对应多次 HTTP 尝试。直接用带新设置的 `get_llm(config)` 又会替换通用生成单例，后续并发请求能拿到判别器的超时、温度或输出上限。 |
| impact | API-only 部署可能额外消耗模型调用或改变后续正常回答。 |
| root_cause | 原子配额只统计外层工作。现有工厂把传入定制配置的客户端保存在进程全局。 |
| recommendation | 在既有请求作用域原子预留 `support_grade` 一次，由独立客户端或已有隔离工厂执行一次传输。关闭 SDK 及业务重试，将剩余时限传给传输。默认关闭以及已知分、无可发布候选均提前退出。 |
| verification | 一个请求内并发调用两个共享 workflow，配额与实际 transport 调用分别断言一次。对可重试的失败响应和耗尽预算检查返回未知及生成许可，并检查之后的常规生成配置。 |
| status | closed · `e92e311` · [修复验证](tracking.md) |

### F-09 · 在分面每轮截取前取到跨轮版本冲突

| Field | Review |
|---|---|
| id / label | F-09 · issue (blocking, must-fix) · REQ-003 |
| severity | High。critic §2(a) 的跨轮选择边界，涉及 corrective evaluator 的 conflict 终态。 |
| location | `core/retrieval/workflow.py:336`、`core/retrieval/selector.py:78`、`core/retrieval/authority.py:21`。 |
| symptom | 首轮 A1 支持 Alpha。补检 Beta 返回 B、补位 F、同区同权威的 A2 修订；A2 对 Beta 的分很低。真实 selector 在 final_k=2 时返回 B、F。把截取后的两批合并得到无冲突，原始可发布窗口中 A1 与 A2 有冲突。 |
| impact | 当两方面各自有支持时，联合选证可在当前有效修订矛盾的情况下发布答案。 |
| root_cause | `_select_facet_batches` 已执行一次 final_k 限制。之后才合并两轮时，普通冲突检查无法重新取得被截掉的修订。 |
| recommendation | 将分面命中和本轮查询身份对应后，保留已召回的有界候选供跨轮冲突检查。先按原过滤范围和最新发布状态处理，在联合窗口检查冲突，再用原 final_k 选证、复核完整覆盖。保持原每路召回上限。 |
| verification | 首轮可复用 A1，补检第二轮 B/F/A2。真实 `structured_version_conflict` 在原始窗口为 True，在每轮先截取后为 False。正式用例断言最终 conflict、零生成。加入发布撤回后同输入可正常判断的对照。 |
| status | closed · `f5e62b9` · [修复验证](tracking.md) |

### F-10 · 只在其顺序确会被最终排序覆盖的调用跳过 MMR

| Field | Review |
|---|---|
| id / label | F-10 · issue (blocking, must-fix) · REQ-006 |
| severity | High。critic §2(a) 的共享检索分支边界，涉及 MMR 热路径。 |
| location | `core/retrieval/workflow.py:254`、`core/retrieval/workflow.py:324`、`core/retrieval/workflow.py:488`、`core/retrieval/hybrid_retriever.py:794`。 |
| symptom | 分面子计划会清除 facets，多查询各变体会清除 query_transform。后者先按每变体名次 RRF 融合并截取，RAPTOR/visual 也可在最终权威排序前融合再截取。即使每批都有三个不同父段和无并列分，改变某批顺序仍能改变最终入选者。 |
| impact | 优化可能在公开的列表检索、纠正或多通道路径改变结果或来源覆盖。 |
| root_cause | 到达 HybridRetriever 后，子计划的普通形态不能证明下游只会做一次最终排序。 |
| recommendation | 从外层实际单次、无变体或附加融合的普通 workflow 分派显式传递资格。默认保留现有选择，检查候选数、父 ID 与实际下游排序键后才跳过。保证缓存读写在不同输出顺序契约间隔离。 |
| verification | 符合条件时对照编码次数、最终次序及来源。低层调用、并列、重复父段、分面子查、多查询重试保留原 MMR。多查询构造共享候选，使其在合并截取边缘交换位置。 |
| status | closed · `e7873e1` · [修复验证](tracking.md) |

## Invariants and degradation

| Invariant | Review |
|---|---|
| Skill / state | 请求配额随既有 request scope；所有路径共用生成器。状态键、既有生产者、浅合并和 before hook 均沿用原契约。F-08 需验证并发隔离。 |
| Evidence | REQ-004 将空正文、可核对事实、只有结构信号分别记分，给出错引文、反转值和改写对照。REQ-005 用同库写读比较异区兼容、同区冲突、旧记录缺字段。两项设计可直接验证。 |
| Judge | 不改变既有 judge 的模型、温度及缓存键；新支持分缺失仍应是 None，模型不可用保持 weak/degraded。 |
| Publication / prompts | 新判别只发送经现有发布过滤的受限正文，沿用已转义的不可信片段定界，日志仅计数。原 CORS、Admin、SSRF、上传、Milvus 过滤、PII 及权限均不扩大。 |
| FMEA | F-07 的裁剪失依据、F-08 的重试计数偏小、F-09 的冲突被截掉、F-10 的融合前改序，对应上述四项回归。按通用问答的范围，S/O/D 分别为 3/3/3、2/3/3、3/2/4、3/2/3，RPN 为 27、18、24、18；严重性按热路径边界上调。 |

**praise (non-blocking)**　要求补充判别给出逐字引文、保留两个不同地区的有效版本、将结构正确与可验证内容分开，均能用原生产入口构造正反对照。

## Design disposition

复核修订后的 `design.md` 的 Independent review revisions。F-07 的 4,000 字符与子段见证、F-08 的零传输重试与客户端隔离、F-09 的截取前联合版本判断、F-10 的显式调用资格与缓存身份均已纳入设计。四项设计意见接受修订，设计通过，可进入编码；实现证据由 tracking 记录。

## MMR ablation

同一 WSL2 进程以 `uv run --frozen --no-sync python` 驱动真实 `RetrievalWorkflow.retrieve`，在临时 Milvus Lite 和发布注册库写入 6 段合成文本。两种普通查询经相同的来源范围过滤，各得到 3 个父段不同的结果，重排后的分数无并列。RTX 5070 Ti 运行本地 BGE-M3 稠密和原生稀疏检索，以及 bge-reranker-v2-m3。结果缓存和重排分缓存均关闭。每臂先预热 3 次，随后交替先后次序，串行各计时 24 次。P95 取排序后第 23 个值。表中的跳过组使用原有 MMR 关闭开关，在设计限定的输入上测量无需编码的收益。

| Corpus / query | MMR | Encoded per request | MMR stage P95 | Retrieval P95 | Final source order |
|---|---|---:|---:|---:|---|
| 重叠。寄件截止时间 | 开启 | 3 | 19.953 ms | 52.680 ms | A、C、B |
| 同题、同库 | 跳过 | 0 | 0.024 ms | 35.116 ms | A、C、B |
| 互补。取件前准备 | 开启 | 3 | 21.601 ms | 65.173 ms | A、B、C |
| 同题、同库 | 跳过 | 0 | 0.024 ms | 38.116 ms | A、B、C |

重叠组的 A/B 都写明工作日 18:00 截止，C 区分财务窗口的截止时间。互补组的 A/B/C 分别给出封箱、贴签、登记待取的位置和跟踪号。96 次测量全部首轮 accept，每个变体保留相同的三个来源、相同正文与最终次序。两种场景的最高独立分分别是 0.99159 和 0.95978。计时从共享检索入口到返回，含查询编码、查库、交叉编码、选证和发布过滤。本组范围止于检索返回。

## Implemented shortcut

在含实际短路的工作树上重复同一组实验，保持 MMR 配置始终开启。参考组单独让 `_mmr_order_is_finalized` 返回 False，生产组执行真实分支。模型、临时库、问题、交错顺序、每臂 3 次预热及 24 次采样均与上表相同。阶段计时含资格判断及实际发生的 MMR 执行。

| Corpus | Arm | Encoded per request | Stage P95 | Retrieval P95 | Retrieval median | Final order |
|---|---|---:|---:|---:|---:|---|
| 重叠 | 参考 | 3 | 18.407 ms | 50.671 ms | 45.855 ms | A、C、B |
| 重叠 | 生产 | 0 | 0.007 ms | 31.899 ms | 29.306 ms | A、C、B |
| 互补 | 参考 | 3 | 18.623 ms | 49.556 ms | 46.589 ms | A、B、C |
| 互补 | 生产 | 0 | 0.007 ms | 31.334 ms | 29.911 ms | A、B、C |

本轮再次逐次核对 96 次真实检索的状态、来源、全文、独立分和最终次序。两组加总，参考分支编码 144 段，生产分支为 0。另以真实结果缓存和受控排序器验证入口隔离。固定 query、预算和 retry identity，交换直接检索与 workflow 的预热顺序并各调用两次。直接检索均返回 A、C、B，workflow 均返回 A、B、C，每个预热顺序下 MMR 各执行一次。
