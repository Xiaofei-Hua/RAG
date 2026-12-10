# Defender review — main integration

> 以下保留评审时的判断。最终修复提交、验证与状态见[追踪矩阵](tracking.md)和[实测记录](../validation.md)。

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

## V3 single-passage experiment

复核对象为 `design.md:29-35` 和原本地集成提交 `7286785`（同文件树发布提交 `c3d8e3b`）。现有短事实样本中，v2 的 Fast 中位数约为个人分支的 2.8 倍。该观测来自设计记录，尚未独立复测。`core/local_rag_generation.py:20-24,59-61` 强制生成结论和至少一段依据，重复同一事实确实可能增加解码成本。支持以一轮短结构做隔离试验。是否启用应以同一批样本中的时延和正确性共同决定。

### Selection and fallback

- `core/fast_mode.py:209-231,384-399,446-457` 会丢弃装包时的截断与降级标志，最后一段也可能是子块替换的结果。应在仍持有原始和保留文档时判定适用性，可借鉴同文件 115–120 行已有的完整性判定。`core/retrieval/evidence.py:371-408` 已提供必要状态，无需重新检索。原始两段裁掉一段、父块回退、失效版本或混合纠错均应走原路径。
- `core/retrieval/corrective.py:58-80` 的 accept 只证明达到通用最低相关性和覆盖条件。`core/retrieval/coverage.py:11,19-27` 将最低值设为 0.35。短路径需另有实测高相关性，缺测、降级或无装包复判结果时保留原路径。避免把 RRF 或无来源的裸分当作概率。
- Thinking 可在 `agent/skills/generate/skill.py:382-409,781-796` 读取历史、改写和工具状态，保留已有直答优先级。Fast 的 `api/routers/chat.py:750-774` 一直只传当前问题，按本次输入是否携带历史判定即可，无需为优化新增会话查询。若问句依赖省略主体或上文，保留通用生成。

### Quality and measurement

- 短结构优先让模型在完整原句和缺项间选择。程序只从最终证据取原句及其来源，避免重写时丢掉单位、否定或生效条件。若允许自由短答，应单独验证新增数字、属性错配和条件丢失。`core/fast_mode.py:67-98` 的终检保留未知评分且不运行在线判别，引用合法本身不能证明语义正确。
- 继续使用 `core/retrieval/evidence.py:287-313` 的资料定界和现有终检。`core/fast_mode.py:534-539` 在生成前发进度，在核验后发正文。用包含注入指令、受保护字段和不完整 JSON 的样本检查正文、SSE、历史均无未核验草稿，调用仍为一次且失败不重试。
- 固定同一问题与检索结果、真实模型、预热、并发和缓存条件，交替测主线、个人分支、v2 和候选。保留未命中短路径的对照题。分别报告路由命中数、终态、正文及引用正确性、模型请求数、可得的输出 token 数、首个正文和完成时延。留出未参与规则调整的事实题，包含相同主体但错误属性、信息缺失、显式零值、否定和限定条件。拒答和失败单列，避免更快的错误答案推低成功延迟。样本少时仅报告实测范围，无法支持提速或质量结论时保留已验证路径。

### V3 decisions

| ID | Severity | Decision | Evidence and disposition | Design change |
| --- | --- | --- | --- | --- |
| F-06 | High | accepted | 资格应由持有原始及最终证据、复判和重试状态的调用方决定。 | v3 review decisions 的原文完整性与独立重排条件 |
| F-07 | High | accepted | 取消自由生成，模型仅决定引用或缺项，完整原句来自本次证据。 | v3 review decisions 的输出范围及失败终态 |
| F-08 | Medium | accepted | 完整耗时和首个非空正文分别计时，同一集成版补启停对照。 | v3 single-passage cost experiment 及 v3 review decisions |

#### F-06

1. `core/local_rag_generation.py:112-120` 输入不含原始条数及检索重试信息，`core/fast_mode.py:261-270` 允许没有工作流计划时返回。
2. 多段仅装入一段或禁用工作流时，下游只看单段会误入。检索重试另存于 `core/retrieval/workflow.py:640-646`，不能只读生成的改写计数。
3. 在已有准备阶段保留启用条件即可，不增加模型、检索或历史查询。
4. 属于 REQ-002、REQ-003。Thinking 共享链也需调用方明确给出资格。
5. 接受 v3 修订。只用独立实测重排概率达到 0.9 的完整单段。通用相关性可能取自 grade，不能单独作为这个条件。原始多条、未复判、缺测或重试保留原链。

#### F-07

1. `core/local_rag_generation.py:35-40` 只约束段落正文和来源编号，`core/fast_mode.py:76-88` 明示未执行语义判别。
2. 同一主体的试用期与保修期可能有相同的数值单位，引用合法仍可能张冠李戴。带条件的原句若只抽取数值，也会丢掉适用范围。
3. 模型只做二选一，比生成自由文本后另加一轮核验成本低，也能减少解码。
4. 属于 REQ-002、REQ-004。沿用原终检和一次调用预算。
5. 接受 v3 修订。匹配字段与主体，原句整段取自许可片段。缺项使用固定说明，非正常结束或无效输出走不可用终态。错属性、不同实体、指令、否定和个人信息均需交叉验证。

#### F-08

`core/fast_mode.py:428-431,446-451,496-503` 的检索与生成计时之间有装包工作，阶段之和无法覆盖完整 HTTP 请求。接受对齐计时与同一集成版启停对照，优先只改变本次实验因素。记录模型实际请求数、正确答复与缺项分布，分开解释固定检索与完整检索的观察范围。没有新增范围外问题。

## V4 MMR batch reuse

评审对象为 `design.md` v4。支持在现有 MMR 免算判断之后试验整批向量复用。静态核验结论如下，未运行模型。

- **Isolation** — `models/embedding_models.py:126-128` 也可能返回 API 客户端，且 `models/bge_m3_embeddings.py:277-286` 的查询会调用普通文档编码。仅用本地 BGE-M3 实例上的 MMR 专用入口，保持通用编码不变。每个原文独立摘要，按顺序含重复项组键，纳入索引版本与实际编码参数。只保存独立只读向量，32 × 16 × 1024 × 4 字节为 2 MiB 净载荷，进程总开销还包括键和对象。
- **Output and cost** — `core/retrieval/hybrid_retriever.py:794-804,1121-1134` 已确定候选和短路条件。仅替换 `core/retrieval/mmr.py:42` 的候选编码，保留 43–80 行对本次查询、分数和文档对象的计算。验证命中后改变查询及分数能改变结果，重复父段与并列分数保持无缓存时的次序。单段去重数不能证明整批命中。固定外层缓存状态，分别报告冷批、热批、批次命中和实际编码次数，再按逐题排序、召回与延迟决定默认值。
- **Degradation** — `core/retrieval/cache.py:67-82` 按单次读写加锁，允许并发首次未命中重复计算。复用 `models/bge_m3_embeddings.py:261-275` 的模型锁，避免把推理放在 LRU 锁内。读失败正常编码一次，写失败直接沿用当前计算，模型异常走 `core/retrieval/mmr.py:46-55` 的相关性顺序。无效矩阵不缓存，不能将缺测向量填零。

### V4 decisions

| ID | Severity | Decision | Evidence and disposition | Design change |
| --- | --- | --- | --- | --- |
| F-09 | High | accepted | `models/bge_m3_embeddings.py:277-286` 证实查询共用编码方法，缓存写失败时重跑会触发第二次前向。 | v4 第 2 段，明确 MMR 专用入口和一次前向 |
| F-10 | Medium | accepted | `core/retrieval/hybrid_retriever.py:797-803` 可跳过 MMR。仅以实际进入 MMR 的合格有序整批为命中率分母，另列未执行次数。 | v4 第 3 段，分列重复与无重复负载 |

F-09 的触发证据和隔离边界见上。误改通用方法会波及查询及摄入，读写异常分开处理成本低，属于 REQ-005。单靠名称判断本地提供方无法隔离 API。接受专用入口和原预算锁方案，用 16 与 17 段、索引变更、读写失败及模型失败验证前向次数和原序。F-10 采用同一集成版本启停对照，单列原有整结果缓存及 MMR 免算，避免误归因。无范围外问题。
