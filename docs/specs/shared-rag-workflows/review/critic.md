# Critic review

评审基线为 `85001cc`，对象为 2026-12-02 的 `design.md`。生成、会话、检索终止和输出护栏受影响，采用完整评审与 FMEA。传输适配复用现有输出检查，涉及的 STRIDE 项另列于下。

## Summary

初审列出三项 High、一项 Medium，Critical 和 Low 为零。High 均有可保留既有实现语义的设计替代方案，交由 defender 与设计所有者裁决。praise (non-blocking) 原方案保留原生同步、异步 I/O 和非开发题独立评测，允许直接核对精简的成本和质量。

## Findings

### F-01 — Publication and history

- **id** F-01
- **severity** High，属于模板 §2(a) 的流取消、已发正文再熔断和快照分歧路径，命中输出护栏与会话降级矩阵。
- **location** `api/routers/chat.py:719`、`api/routers/chat.py:1127`、`api/routers/chat.py:1412`，输出发布与 §2.1 的 generation_evidence。
- **symptom** 先发「前」，随后收到不匹配的终态快照或抛出 CircuitBreakerError。如果把 JSON 的异常处理直接用于 SSE，就会再发一份降级正文并写入历史。只保留最终结果同样会丢失已经公开的逐片段顺序。
- **impact** 客户端正文与会话历史分叉，未完成的回答参与后续上下文。
- **root_cause** 构造元数据的共用函数没有表达「已发布正文」与「已收到有效终态」两个条件。
- **recommendation** issue (blocking, must-fix) 在 chat 入口共用路由选择、合法终态、保存和采样。流入口持有 incremental filter、已发前缀和完成事件，错误先于收尾，序列化保留每个入口的字段、来源计数、trace、耗时边界。
- **verification** `test_audit_stage1_sse.py::test_stream_reconciles_snapshot_before_persisting`、`test_answer_publication_api.py::test_interrupted_draft_never_becomes_a_public_success`；另覆盖已发正文后熔断、未发正文熔断、include_sources=false 的历史及单次 capture。
- **status** open

### F-02 — Checkpoint and owner lifetime

- **id** F-02
- **severity** High，模板 §2(a) 的并发和检查点恢复边界，命中被阻断检查点收尾矩阵。
- **location** `agent/harness/orchestrator.py:916`、`agent/harness/orchestrator.py:989`，agent §2 钩子与 §6 单例并发。
- **symptom** 同一 thread 的 stream 运行到 tool call 后，另一个 invoke 请求开始。若共用执行器在创建迭代器后就释放锁，后者看见悬空工具调用或在修复的同时写检查点。
- **impact** 丢失用户轮次、工具配对失效、未检查回复或错误 trace 进入下一问。
- **root_cause** 同步图使用共享 SQLite 锁，异步图使用独立 thread 锁，二者都必须跨迭代器消费和收尾。
- **recommendation** issue (blocking, must-fix) 由同步与异步执行各自拥有原生锁和 saver，锁内完成校验、执行和修复；保留极薄的接口适配，仅合并状态变换。上下文关闭沿调用者栈传播，包括异步取消。
- **verification** `tests/unit/test_answer_publication_checkpoint.py` 四种入口加同 thread 并发、`test_trace_isolation.py` 和 `test_async_lifecycle_ownership.py`；不同 thread 执行保持并发。
- **status** open

### F-03 — Mixed tools and evidence gaps

- **id** F-03
- **severity** High，模板 §2(a) 的终态和 §7.2 缺失信号边界，命中 corrective evaluator、evidence selector 和生成降级。
- **location** `agent/skills/tools/skill.py:50`、`core/retrieval/workflow.py:71`、`agent/AGENTS.md` §2.1 tool_evidence / generation_coverage。
- **symptom** 同时请求查原件和计算，计算成功而原件被过滤或最终 token 裁剪后失去一个必要方面。用「有任何工具返回」驱动已完成或确定答案，会把缺口写成已核实；工具被拒绝时也不能声称已执行。
- **impact** 个人用户收到不可据原件核验的断言，成功计算和失败查证也可能无法区分。
- **root_cause** 合并不同工作流时，任务级完成标记不足以表达逐工具回执与最终保留的检索证据。
- **recommendation** issue (blocking, must-fix) 保留基于 matched tool call 和成功结果的 tool_evidence，由 generate 对最终 generation_evidence 与 scope 判定所需方面；版本冲突、缺失证据用同语种说明并保持未知分数。
- **verification** `test_audit_tool_api.py`、`test_answer_publication_api.py` 及未见变体核对弱检索、成功/失败工具、裁剪证据、未知分数，覆盖 Thinking 与 Fast 能力差异。
- **status** open

### F-04 — Native judge calls and accounting

- **id** F-04
- **severity** Medium，模板 §2(c) 的可维护性建议。冷路径离线评分可整合；在线判分和熔断语义若有变动，应另以 High 处置。
- **location** `agent/eval/judge.py:483`、`agent/eval/judge.py:609`、`agent/eval/judge.py:813`、`agent/eval/judge.py:988`。
- **symptom** 单项与批量判分共用同一个无 schema 的缓存命名空间，或同时执行 faithfulness 与 hallucination 两遍判分，会污染格式或消耗重复预算。
- **impact** 重复调用增加延迟；部分缺失的离线汇总可能看似全覆盖。
- **root_cause** 各指标共用 claim/context，但缓存边界、部分覆盖和在线严格 JSON 合同各自独立。
- **recommendation** suggestion (non-blocking) 重用现有 per-answer 证据/判分汇总，并保留在线 schema、cache namespace、temp=0、预算拒绝与连续失败区分。若无可测的收益，只精简可证明等价的冷路径。
- **verification** `test_judge_budget_policy.py`、`test_batched_grounding.py`、`test_eval_closure.py` 以及 `test_audit_evaluation_api.py`。
- **status** open

## FMEA

| Component | Failure | Effect | Current control | S | O | D | RPN | Test |
|---|---|---|---|---:|---:|---:|---:|---|
| Chat | 前缀冲突 / 已发布后熔断 | 错误写入个人历史 | 终端检查和单次 save | 3 | 3 | 2 | 18 | F-01 |
| Harness | 在流结束前释放同会话锁 | 悬空工具调用 | 锁内恢复、按会话隔离 | 3 | 3 | 3 | 27 | F-02 |
| Evidence | 普通工具掩盖缺少原件 | 错认已核实 | 逐工具及最终材料判断 | 3 | 3 | 3 | 27 | F-03 |

## Invariants and STRIDE

SkillContext 按请求隔离；技能的共享状态使用原生产者和 reducer，before 钩子增量由技能覆盖，校验在 after 钩子前完成。缺失 grounding 或 retrieval 分数保留 None。judge 的模型和 schema 缓存键、失败阈值和预算留在原运行边界。单例和会话恢复由 F-02 回归，预算、SSE 与终态由 F-01/F-03 回归。图中使用一个泛化「成功」信号会同时影响生成和后续历史，归入 F-01 与 F-03。

| Category | Applicable boundary |
|---|---|
| Spoofing | HTTP 认证、MCP 调用者身份不随路由重构改变。 |
| Tampering | 保留调用方可用的 shared_state 键上界、逐工具匹配及可见性。 |
| Repudiation | 保留 trace、message_id 与单次 inference capture。 |
| Information disclosure | 只发布检查后的正文、允许的 diagnostics 和可见来源，错误沿用固定公开文案。 |
| Denial of service | 保留预算锁与请求级取消，模型不因适配器启动两次。 |
| Elevation of privilege | 保留原管理路由、filter 上界与生产部署配置。 |

## Merge opportunities

HTTP 两条入口分别重复 identity、Fast、RAG、转普通聊天和降级的生命周期。共同的终态和提交步骤可以取消五套分支收尾，同时保留原生 stream 解析。Harness 的节点、条件边可以重用一次执行和钩子顺序；检查点恢复与 Fast 返回值从每个入口拆回各自状态变换。Judge 已有缓存与模型调用共用方法，优先合并重复的评分聚合，避免消灭真正不同的在线 schema。七目录指标以实际生产源码和固定基线计算，试验、文档、注释的改动另列。


## Named-record grade shortcut

复审接受将精确单文件请求作为已有 grade 条件边中的可选判定。原始请求须明确且唯一地指定文件，并处于个人配置首次纯检索；证据的 source、document_id、file_hash、ingestion_generation 与唯一活动发布逐项一致，非空 manifest 的完整原始 chunk 均可见。若历史、改写、工具、人工纠错、缺块、截断、歧义、降级或冲突介入，继续原评分路径。短路只免去相关性评分和重写，仍需按实际生成预算再次打包，核对依据、作答或说明文件未提供答案，并通过发布检查。正负例同时观察消耗、引用及资料内无答案时的语义。

## Formal response review

在候选业务 SHA `75c0ad0`、并发 4 的首轮真实运行上，逐题比对两种模式的公开答复、引证原件和原有人工条款。对照为 `85001cc` 的签收快照。计入全部 60 个计划槽，语义复核为 59/60，与基线相同。

| Mode | Transport | Qualified | Identical answer | Identical ordered citations | All attempts P50 / P95 | Qualified rank 29 |
|---|---:|---:|---:|---:|---:|---:|
| Fast | 30/30 | 30/30 | 28/30 | 30/30 | 5.107 / 8.685 s | 8.685 s |
| Thinking | 30/30 | 29/30 | 28/30 | 30/30 | 13.554 / 19.488 s | 30.097 s |

本轮 128 个返回片段均可在对应原文件找到。Fast 的满载效率缺一侧题、P2/P20 电池题与 Thinking 的满载效率题、25°C 等阻题各有措辞变化，实体、范围和结论均保留。Fast 随答复附带的未核验提示采用中文。两种模式在英语正文后均有中文领域模板。

Thinking 对 Wren G7 的未明示防护等级仍给出通用中文拒答，题目要求英文、说明已核对安装记录内缺少此属性并指向该记录。没有展示来源，未编造等级。请求完成了 7 次检索、两次 grade、两次 rewrite，最后是 weak；无预算拒绝。该题被自动规则判为合格。另一道岚桥缺失属性题确有一次 grade 被拒绝，最后的有引证中文正文仍符合人工条款。Thinking 汇总 124 项声明，判定 119 项，5 项未知。Fast 的声明总数和未知数均不可观测，已判定项为 0。

逐题问答、引用片段、题目条款、人工结论、基线差异及全部槽的耗时见验证包中的 `formal-quality.json`。对照基线，Fast 全槽 P95 由 8.671 变为 8.685 秒，Thinking 从 20.525 变为 19.488 秒。Thinking 合格样本按30个计划槽固定第29秩的耗时从31.840变为30.097秒。两种模式各有30/30题的逻辑调用计数与基线一致，这一组单次延迟差异尚不能归因于调用数。

## Review of tool receipts and earlier sources

- **F-05, High, REQ-002/003.** 初版在 `GradeSkill._graded` 的 `state_updates` 保存 `retrieval_checked_source`；grade 是条件边，`AgentHarness._skill_runnable` 会记录 conditional-edge-guard 并丢弃更新。单独调用 grade 能读到此值，但走真实的 accept、否定评分、rewrite、weak 的图时，末次弱检索得不到已查原件。替代方案为由已有可持久更新的节点写一次 reducer，保留每请求清除及仅用于拒答的用途。覆盖完整图的回归应同时核对拒答保留引证、切换请求时清除，以及重新发布/删除原件后失效。
- **F-06, Medium, REQ-003.** 初版 `source_before_rewrite` 选取 `mentions_source` 命中的第一行。实测问题 `查《海岑物料盘二号.txt》的状态？` 对 `海岑物料盘.txt` 也返回 True。证据排序可让末次拒答引用另一份文件。明确文件名应精确匹配，多个可能来源应放弃跨重写借用。保留的正文、filter、可见性及版本在发布前重新检验。
- 工具所有者选择将算式展示为独立的执行记录。模型仅在打包原件上回答文档部分，应用用当前回合、唯一调用 ID、成功工具消息与打包工具证据中相同的正文给出调用算式和返回值，同时保留两份实际引用。该记录只描述这次工具执行，不能据此为计算结果推断文档中的对象、单位或含义。错误文本、重复 ID、跨轮或打包后缺任一来源均回既有路径。发布前仍经过 grounding 与 mandatory validation。
- F-05 的永久回归 `641db8a` 通过真实编译图、SQLite 检查点与 grade/rewrite/generate 复现。相同测试在 `06ab6af` 的已发布原件引用为 `[]`，在 rewrite 节点写入后获得 `Alder crate Q9.txt`，同一 thread 的下一次显式请求清空旧来源。该新测试与原条件边 state_updates 禁写测试合跑 4/4。
