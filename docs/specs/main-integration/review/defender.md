# Defender review — main integration

评审日期为 2026-12-10。独立核验对象为 `docs/specs/main-integration/design.md` 及 `ad07591`、`14c6011`、`98526e9` 的实际代码。下方源码行号均按相应提交计算。

## Independent assessment

采用共享检索和统一发布路径、在模型调用处恢复本地限流的方案可行。保留以下适用条件能让两套优化同时生效。

- **Evidence** — `14c6011:core/retrieval/evidence.py:322-408` 在装入预算前筛选可见版本，子片段也要重新决定可见性。`14c6011:core/fast_mode.py:183-219,370-385` 允许一次必要的支持证据重排，随后复判并尝试比较直答。“一次准备”指生成与引用共用最终结果，允许保留这次无模型的重排。`ad07591:core/procedure_generation.py:92-147` 仅在重排概率有依据时剔除跨语言噪声，过程条款应来自同一份最终证据。
- **Publication** — `ad07591:core/segmented_generation.py:32-41,150-162` 仅让未改写、非比较的过程问题进入默认分段路径，其过程分支本来就先取得完整结果。可以先发进度，复用 `14c6011:agent/guardrails/manager.py:170-205` 的最终核验，再发正文。直接调用流式解析器的已核验前缀和中断行为仍由 `ad07591:tests/unit/test_segmented_generation.py:51-117` 保护。持久化须同时保留 `14c6011:api/routers/chat.py:623-645` 的可见来源和 `ad07591:tests/e2e/test_segmented_api.py:113-151` 的完成状态。
- **Admission and cost** — `14c6011:core/request_budget.py:207-273` 记录操作次数并约束异步等待，`ad07591:models/scheduled_chat_model.py:13-48` 提供单次传输的排队和释放。两层职责可并存。若保留 `14c6011:core/intent/classifier.py:199-206` 和 `agent/skills/generate/skill.py:410-415` 的通用异常处理，须先识别排队失败，避免降为普通分类或触发重试。排队时间、实际调用和逻辑操作分别统计。
- **Configuration** — `14c6011:core/rag_architecture.py:43-78,92-107` 和 `core/retrieval/comparison_plan.py:95-102` 分别核验原装配置和默认提示词。直接把主线三条本地提示词追加到共享分支 YAML 会使默认选路与比较直答同时失效。可将三条模板归入内置通用默认值，由 `14c6011:core/prompts/domain_profile.py:282-300` 合并，保留自定义配置退出优化的语义。自动模式尊重显式单项，强制 personal 模式按已验收组合固定，详见 `14c6011:tests/unit/test_fixed_rag_architecture.py:28-75`。只有符合 `ad07591:models/local_rag_policy.py:8-33` 的运行时才自动启用本地限额。显式序列化方言来自 `98526e9:models/llm_models.py:108-133`，与是否调度分开判定。

## Limits

本次为设计和源码核验。延迟与效果仍需由同机对照、交叉用例和测试矩阵验证。分别报告首个可见正文与完成耗时，首个状态事件不能代表首个可用答案。不同模型、不同缓存条件和小样本的 P95 不足以证明全局无回退。

## Decisions

复核 `review/critic.md` 的五项意见，并对照 `design.md` 的 v2 修订。以下裁决表示接受设计约束，实施与验证结果由 tracking 记录。

| ID | Severity | Decision | Evidence and disposition | Design change |
| --- | --- | --- | --- | --- |
| F-01 | High | accepted | 片段编号与去重后的来源长度不同，生成按片段保留位置。 | v2 第 2 项 |
| F-02 | High | accepted | 兼容客户端、同步直连和通用重试必须服从相同的准入与期限。 | v2 第 1、3 项 |
| F-03 | High | accepted | 单次终检后发正文，保留状态进度与中断结果。 | v2 第 3 项 |
| F-04 | High | accepted | 只解码已应用的重排量，按生产者区分概率与原始分数。 | v2 第 2 项 |
| F-05 | Medium | accepted | 以同机同输入的成功路径做比较，单列终态和计时范围。 | Costs and validation 及 v2 第 5 项 |

## Findings

### F-01

1. `14c6011:core/retrieval/evidence.py:350-358,391-403` 按片段编号、按来源名去重。两种列表用途确实不同。
2. A、A、B 三段装入后，若交给 `ad07591:core/local_rag_generation.py:35-40,94-97` 的只有 A、B，则第 2 段指向 B，第 3 段越界。
3. 从最终保留片段线性构造位置表，开销小于错误引用的影响。
4. 属于 REQ-002、REQ-004。Fast 和 Thinking 均应以经过过滤、装包和复判的片段为准。
5. 只改展示去重无法修复 schema 的上界。接受 v2 第 2 项，覆盖重复来源、裁剪和支持证据丢失。

### F-02

1. `14c6011:agent/skills/generate/skill.py:831-844,890-903` 直调 SDK 并在一般错误时回退，`ad07591:models/local_model_queue.py:147-160` 的同步等待原本只受队列超时约束。
2. 已排队的请求若在获槽前到期，`14c6011:core/request_budget.py:212-218` 的操作后检查来不及阻止新推理。队列拒绝也会落入生成重试分支。
3. 复用调度基类和原预算即可，增加一次期限读取，避免整轮无用推理。
4. 属于 REQ-003、REQ-004，涵盖兼容客户端及同步、异步、流式入口。
5. 接受 v2 第 1、3 项。用剩余时限约束排队，在获槽后复查，满队列只申请一次，超时或取消后无迟到请求。仅靠外层异常转换无法保证这一点。

### F-03

1. `ad07591:core/segmented_generation.py:123-135,150-172` 保证局部前缀，`14c6011:agent/harness/orchestrator.py:487-529` 在最后一次检查后仍可替换全文。
2. 默认过程题虽然先生成完整结构，但若把局部检查输出直接发到 SSE，最终护栏再脱敏或失败时，已发内容仍无法撤回。普通比较题不应人为打开逐段生成。
3. 复用统一终检和状态进度即可，无需逐段付出 judge 成本。首个正文时延要单独观察。
4. 属于 REQ-002、REQ-004。切换会话轮次时应清除上轮的成功或失败状态。
5. 接受 v2 第 3 项。Fast 沿用 `14c6011:core/fast_mode.py:69-86` 的未知评分和零次判别，核对脱敏、中断时 SSE、最终答复与历史内容。

### F-04

1. `ad07591:core/retrieval/reranker.py:212-220` 仅对已知 Sigmoid 标注概率，`14c6011:core/retrieval/reranker.py:337-345` 则保留实测原始 logit。
2. 对正负强信号直接套用 `ad07591:core/procedure_generation.py:102-122` 的概率标记要求，会让原始 logit 无法通过筛选。通用分可能由 `14c6011:core/retrieval/evidence.py:141-145` 的 grade 产生，不能借用。
3. `14c6011:core/retrieval/scoring.py:17-36` 已提供有限值、概率和稳定 sigmoid 处理，可直接复用。
4. 属于 REQ-002、REQ-003，只需适配过程证据筛选，保留原排序。
5. 接受 v2 第 2 项。显式概率不可重复转换，已知 logit 只转换一次，缺测或来源未知时不剔除。用同一组强弱信号及阈值边界验证。

### F-05

`14c6011:core/request_budget.py:164-180` 明确计量服务端就绪，`ad07591:models/local_model_queue.py:45-57` 分列排队与服务耗时。混入快速拒答可降低总体延迟。接受 v2 第 5 项，在现有对照记录中区分模式、终态、调用数量和样本量。仅有 HTTP 完成时间时明确首个可见正文未测，不据此推断流式体验。无需新增线上采样。

## Out-of-scope findings

无。全部意见均属于本次合并的交叉行为或对应的实验口径。
