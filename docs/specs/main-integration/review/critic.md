# Critic report for main integration

> 以下保留评审时的判断。最终修复提交、验证与状态见[追踪矩阵](tracking.md)和[实测记录](../validation.md)。

## Scope and decision

评审对象为 `docs/specs/main-integration/design.md` v1，日期为 2026-12-10。按完整评审、FMEA、STRIDE 检查。行号以各自冻结提交为准。以下为两套实现接合时可触发的冲突和验证缺口，未在尚未构建的合并树上声称实测。

| Critical | High | Medium | Low |
| --- | --- | --- | --- |
| 0 | 4 | 1 | 0 |

建议在编码前补齐四项 High 的具体决策及回归用例，交由独立 defender 裁决。未发现设计明确要求放宽权限或取消必经护栏。

**praise (non-blocking)**  用最终保留证据同时驱动生成、拒答与引用，并把可靠直答放在模型调用之前，可保留共享分支的质量收益。双基线和隔离克隆也便于定位主线本地策略与共享工作流之间的成本变化。

## Findings

### F-01 — Evidence indices and deduplicated sources

**issue (blocking, must-fix)**

- **id** F-01
- **severity** High。模板 §2 High(a)，同源多片段会触发引用错位，属于生成和接地热路径。
- **location** `design.md:9–11`，`14c6011:core/retrieval/evidence.py:350–354,391–404`，`ad07591:core/local_rag_generation.py:35–40,94–97`。涉及 `agent/AGENTS.md` §2.1 与 `core/AGENTS.md` §3。
- **symptom** 依序保留 A、A、B 三个片段，提示词编号为 1、2、3。直接将去重后的 `prepared["sources"]` 交给本地结构化生成，编号 2 解码成 B，编号 3 被 schema 排除。
- **impact** 正确答案可能附上错误出处或丢失末条证据。裁剪、父块回退和流程筛选均能改变编号。
- **root_cause** 展示用来源去重，结构化生成按片段位置索引。设计尚未区分二者。
- **recommendation** 在 `14c6011:agent/skills/generate/skill.py:324–328` 和 `14c6011:core/fast_mode.py:370–385` 的本地生成接入点，按最终保留片段逐项生成等长来源表。发生筛选时同步使用最终集合做覆盖复判、上下文编号、接地和来源发布。展示层可继续去重。
- **verification** 在 `tests/unit/test_bounded_local_rag.py` 与 `tests/e2e/test_bounded_local_rag_api.py` 加入 A、A、B 的 2、3 号引用及预算剔除首条的变体，断言两种模式下模型编号、正文与来源一致，剔除项不可再引用。失去唯一支持证据时拒答，生成调用数为零。
- **status** open

### F-02 — Admission control and request deadlines

**issue (blocking, must-fix)**

- **id** F-02
- **severity** High。模板 §2 High(a)，过载和同步等待到期时影响生成、路由与并发公平性。
- **location** `design.md:9`，`14c6011:models/llm_models.py:104–118`、`core/model_steps.py:10–21`、`agent/skills/generate/skill.py:395–415,819–844,890–903`，`ad07591:models/scheduled_chat_model.py:13–48`、`models/local_model_queue.py:147–191`。涉及 `core/AGENTS.md` §3 和 `agent/AGENTS.md` §2。
- **symptom** 令合格本地模型启用 Ollama 令牌兼容路径，工厂若保留原生 ChatOpenAI 父类，SDK 调度不生效。同步 Thinking 的裸 `client.create` 同样绕过模型子类。若队列抛出 `ModelBusyError`，共享重试器会按一般异常退避、重试或切换路径。同步排队时请求还可能在授予槽位前到期。
- **impact** 拥塞时重复申请、过期推理或抢占其他请求，增加尾延迟并使前端无法正确区分繁忙与一般失败。
- **root_cause** 工厂、裸 SDK、通用重试器和队列各自负责不同层次，预算只在同步操作前后检查。
- **recommendation** 在上述工厂保留兼容序列化与主线 SDK 调度，合格本地调用在裸 SDK 分支之前选择受限链。将繁忙作为终态传至结果转换处，避免重试与兜底再发。在 `models/scheduled_chat_model.py:24–47` 获槽后、实际调用前复查请求期限，等待不超过剩余预算。按一次模型操作计费，流取消归还槽位。
- **verification** 用 `tests/unit/test_local_model_queue.py` 与 `tests/e2e/test_local_model_admission.py` 的受控事件和伪时钟，交叉覆盖兼容开关、同步、异步和流。满队列只申请一次且无 SDK 调用，排队过期无迟到推理，断流后下一请求可进入；非本地配置保留原行为。
- **status** open

### F-03 — Final validation and segmented delivery

**issue (blocking, must-fix)**

- **id** F-03
- **severity** High。模板 §2 High(a,d)，跨分段、失败收尾与持久化需要直接回归。v1 已要求仅发布核验结果，风险集中在实现顺序。
- **location** `design.md:9–11`，`ad07591:core/segmented_generation.py:123–135,144–181`，`14c6011:core/fast_mode.py:62–93,490–522`、`agent/guardrails/manager.py:66–135`、`agent/skills/generate/skill.py:397–409`。涉及根 §8、`core/AGENTS.md` §3 输出护栏和 `agent/AGENTS.md` §3 发布时序。
- **symptom** 主线段落经过局部检查即生成 token。若直接透传，后续冲突提示、接地判定、输出替换或中断都可能使最终回答与已经发出的正文不同。Fast 若按段传入上下文执行完整检查，还可能重复触发 judge。
- **impact** 用户可能看到无法撤回的前缀，回放不一致，或因额外模型回合增加首个可信正文的等待时间。
- **root_cause** 局部检查没有生成共享分支最终输出回执，不能证明后续发布结果保持原前缀。
- **recommendation** 以 `14c6011:core/fast_mode.py:510–522` 和 Thinking 必经护栏为发布点。核验完成前只发送进度，最终按段展示已核验正文。中断仅保留可核验完整段及固定提示，未留存段时给安全终态。Fast 复用未评估回执，Thinking 复用本次接地结果，不按段追加 judge。
- **verification** 联跑 `tests/e2e/test_segmented_api.py`、`tests/e2e/test_answer_publication_api.py`、`tests/e2e_ui/segmented.spec.ts`，增加分段后护栏异常、脱敏、截断和紧接同会话成功请求。断言 token 拼接、done、历史正文相同，无草稿或上轮状态；Fast 的 judged 为 0，raw_score 为 None，degraded 为 true。
- **status** open

### F-04 — Procedure selection and score calibration

**issue (blocking, must-fix)**

- **id** F-04
- **severity** High。模板 §2 High(a,d)，重排信号直接改变流程证据选择，缺测与有效弱信号必须区分。
- **location** `design.md:9`，`ad07591:core/procedure_generation.py:92–122`、`core/retrieval/reranker.py:212–220`，`14c6011:core/retrieval/reranker.py:337–345`、`core/retrieval/evidence.py:126–145`。涉及 `core/AGENTS.md` §2–3 重排和缺分契约。
- **symptom** 中文主证据与外语噪声分别具有强正、强负 logit。共享分支输出有限 raw logit，主线仅在标记 probability 时读取分数。原样接合会将两者均视为未知，流程选择失效。若把原始值直接当概率，部分输入会被错误过滤。
- **impact** 流程问题失去已有降噪收益，或误裁证据并改变回答条件。
- **root_cause** 两个分支的重排输出空间不同，通用 evidence.score 还可能来源于 grade，不能直接替代重排量。
- **recommendation** 保留共享分支 raw logit 及 RRF 排序契约，在 `core/procedure_generation.py:102–109` 明确读取已实测重排信号。已知 logit 经 `raw_logit_probability` 转换一次，显式概率按 `probability` 读取。缺测、未应用、来源不明和非有限值保持 None，不据此剔除资料。
- **verification** 在 `tests/unit/test_procedure_generation.py` 的弱外语证据测试中加入真实重排输出、旧概率、缺分、无效分和阈值两侧。核对已测信号等价、未知证据保留、未重复 sigmoid。用现有流程 golden 对照条款覆盖和模型调用数。
- **status** open

### F-05 — Latency attribution and sample scope

**suggestion (blocking)**

- **id** F-05
- **severity** Medium。模板 §2 Medium(a)，仅涉及冷路径实验口径，未要求运行时新增采样或阈值。
- **location** `design.md:13–15`，`14c6011:core/request_budget.py:164–180`、`ad07591:models/local_model_queue.py:38–57`。涉及根 §0.1 收益验证。
- **symptom** 相同完整耗时下，分段首个可展示正文可能推迟。快速拒答或繁忙结果也可能拉低总体延迟。
- **impact** 混合结果会遮蔽成功路径退化，服务端就绪时间容易被误读为浏览器首字时间。
- **root_cause** v1 尚未区分请求终态、服务端正文就绪、外部可见正文与队列耗时。
- **recommendation** 在 `design.md:15` 及实验记录按模式和终态列样本量、成功率、完整延迟、首次有效正文、调度调用数和排队时间。可用客户端计时分别标记首个正文与进度。缺少真实模型时明确限定为框架对照。
- **verification** 在等输入、缓存、模型与并发下交替运行两版本，分别列直答、常规生成、流程和过载场景。重复差异后定位排队、服务或框架成本，少量样本仅作描述，禁止从单次或模拟结果推断真实 P95 无回退。
- **status** open

## FMEA

下表为集成前风险估计，发生度不代表实测频率。每行对应上文的设计决策和回归用例。

| Component | Failure | Effect | Cause | Existing control | S | O | D | RPN | Action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Evidence | 位置错位 | 错引 | 来源去重 | 最终证据复判 | 3 | 3 | 4 | 36 | F-01 |
| Model admission | 重试或过期调用 | 尾延迟升高 | 多层异常处理 | 预算与公平队列 | 3 | 3 | 3 | 27 | F-02 |
| Publication | 过早发出前缀 | 无法回撤 | 检查阶段不同 | 统一发布约束 | 4 | 2 | 4 | 32 | F-03 |
| Reranking | 丢失实测信号 | 流程降噪失效 | 分值空间不同 | 缺测不参与 | 3 | 3 | 4 | 36 | F-04 |

共因分析显示，若用裁剪前证据重建上下文，模型编号、接地和引用展示会同时失真。F-01 与 F-03 共用一次裁剪后再中断的交叉用例即可验证这一风险。

## STRIDE

| Category | Review |
| --- | --- |
| Spoofing | 保留生产来源校验和管理员认证，领域配置不接受请求伪造的运行时身份。 |
| Tampering | 过滤范围不放宽，工具参数和引用编号不能扩大保留证据集。见 F-01。 |
| Repudiation | 复用现有请求成本、完成状态与核验回执，核对会话回放。见 F-03。 |
| Information disclosure | 仅发布脱敏正文，异常和未核验内容不进 SSE 与历史，实验记录排除凭据。见 F-03。 |
| Denial of service | 保留单槽公平队列和请求期限，拒绝后不再次申请。见 F-02。 |
| Elevation of privilege | 不改变 Admin、外部工具、上传路径和 Milvus 过滤边界。评测与部署脚本不自动执行生产变更。 |

不可信文档保留定界和来源转义，流程分类仅消费本次许可的原文。设计不增加训练、工具权限或外部调用目标。未发现需要新安全门禁的依据。

## Invariants and test scope

| Invariant | Review |
| --- | --- |
| Stateless skills | 请求状态留在 SkillContext 和请求预算。并发隔离按 F-02 验证。 |
| Sync and async | 合格模型的同步、异步和流必须覆盖相同调用策略。见 F-02。 |
| Shared state and ownership | retrieve 保留原始证据，generate 提供本次保留证据，护栏写核验回执，harness 提供成本。完成状态按整键清空，见 F-01 和 F-03。 |
| Before hooks | 保持增量合并和技能写优先，不用消息承载跨节点数据。 |
| Degradation | 保留检索失败退化至可用通道、过滤失败为空、重排失败保持 RRF、接地未知、输出失败安全正文及会话降级。见 F-02 至 F-04。 |
| Evaluation | 保留现有本地 judge、确定性温度、按提示与模型隔离的缓存和 v3 未评估语义。Fast 缺测断言见 F-03。 |
| Retrieval and persistence | 沿用已有写入后读取、缓存失效、重启和临时 Milvus 回归。验证空结果、超长裁剪和父块回退，见 F-01。 |

本轮为静态设计评审。实测结果、修复提交和永久回归应由 tracking 依据实际运行记录闭环。

## Incremental review of v3

评审对象为 `design.md:29–35` 及 v2 集成树。静态复核确认两项 High 与一项 Medium，未新增 Critical。未自行复测设计中引用的时延。

**praise (non-blocking)**  以相同证据和真实模型对照两条基线，可以区分检索差异与结构化解码成本。沿用一次调用和既有发布检查，有助于把实验成本限制在当前预算内。

### F-06 — Eligibility after evidence packing

**issue (blocking, must-fix)**

- **id** F-06
- **severity** High。模板 §2 High(a,d)，裁剪、重试、缺测与旧检索回退会影响生成路由。
- **location** `design.md:33`，`core/fast_mode.py:188–231,261–293,384–399,443–457`，`core/local_rag_generation.py:112–139`，`agent/skills/generate/skill.py:405–409`。涉及 `core/AGENTS.md` §3 与 `agent/AGENTS.md` §2.1。
- **symptom** 初始返回多条但仅一条装入预算，或者禁用共享工作流只返回一条。进入共享本地生成链后，二者均可表现为一条完整文本且 rewrite_count 为 0。仅凭此处输入不能确认原始条数、工作流复判或重试，Thinking 也共用此链。
- **impact** 短答案可能错用残缺依据，并改变非目标请求的质量和时延。
- **root_cause** 进入生成链前原始检索信息已经丢失，数量和检索相关性均不能单独代表支持。
- **recommendation** 在 `core/fast_mode.py:384–399` 保留可判断原始与最终片段的上下文，已有可靠直答优先。仅对策略适用、原始及最终单条完整原文、复判通过且实测相关性达到明确阈值的请求启用。沿用 `core/retrieval/coverage.py:19–27` 的有效分值口径。缺分、未复判、重试、工具或纠错、父子替代、历史依赖等走原链。共享生成链默认不启用，若覆盖 Thinking，另用其请求状态确认资格。Fast 默认未注入历史，勿为判定额外调用摘要模型。
- **verification** 在 `tests/unit/test_bounded_local_rag.py` 和 `tests/e2e/test_bounded_local_rag_api.py` 覆盖两条裁成一条、工作流关闭、重试后接受、缺分与有效零分、同名多片、显式关闭和历史追问。检查实际 schema 和调用数，失效时原路径仍能回答，缺分保持 None。
- **status** open

### F-07 — Support for a single quoted claim

**issue (blocking, must-fix)**

- **id** F-07
- **severity** High。模板 §2 High(a,d)，现有输出检查可脱敏和核对出处，未覆盖自由回答与原文的语义关系。设计已包含失败安全策略及不可信输入回退。
- **location** `design.md:33–35`，`core/fast_mode.py:67–98,404–425,458–477`，`agent/guardrails/output_guardrails.py:79–87,143–151,274–294`，`core/local_rag_generation.py:27–40`。涉及根 §8 提示注入、PII 与 `core/AGENTS.md` §3 Fast 语义核验。
- **symptom** 仅有“甲项目试用期为三个月”，问甲项目保修期。模型若生成“保修期为三个月”，附上唯一真实来源也可通过形式核对。另一边界是逐字复制带指令的文本或丢失“仅在……时”“不”等限定词。
- **impact** 正确来源可能附在错误结论后，原文直出也可能把不可信指令变成回答。Fast 没有在线语义判别回合，不能将合规 JSON 视为已验证事实。
- **root_cause** 高相关、来源有效、属性支持三者语义不同。通用护栏按设计返回 judged=0 与未知分数。
- **recommendation** 在 `core/local_rag_generation.py:127–140` 的实验分支优先约束为选择完整原句或缺项说明，引用只从已保留证据取得。若允许自由短答，验证其关键属性、数值和限定语受支持，无法判定时回到固定缺项说明。疑似指令、混合或比较问题在调用前沿用原链。严格解析并核对完成状态，错误使用原安全终态，保持一次生成与统一 finalize_output。
- **verification** 用 golden 和真实模型对照正确属性、近似属性、不同实体、零值与缺失、否定和适用条件。模拟返回与原文矛盾但语法有效的 JSON，以及截断、指令和含个人信息的证据。HTTP、SSE 与历史正文均不得泄漏未核验草稿或未脱敏正文。未执行 judge 时 raw_score 保持 None，解析失败不重试。
- **status** open

### F-08 — Comparable timing and answer quality

**suggestion (blocking)**

- **id** F-08
- **severity** Medium。模板 §2 Medium(a)，限实验统计和报告口径，未提出新线上计时机制。
- **location** `design.md:31–35`，`core/fast_mode.py:61–64,428–431,443–457,496–503,534–539`，`api/routers/chat.py:750–788`。涉及根 §0.1 收益验证。
- **symptom** 检索计时在装包前停止，生成计时从稍后才开始，二者之和遗漏装包、策略判定等工作。预发布快照也早于实际正文帧。只测一条可复制的陈述，无法判断错属性或拒答造成的表面提速。
- **impact** 可能高估用户可感知收益，并把分支策略差异全部归于本次实验。
- **root_cause** 进程内阶段和 HTTP 总时延的计时边界不同，跨分支对比也包含其他改动。
- **recommendation** 在 `design.md:35` 的双基线之外，使用相同集成版本、同一模型与检索结果做实验开关对照。优先使用独占推理、等量预热、交替顺序。以请求开始至首个非空正文发送和完整响应结束计时，单列服务端就绪，排除 session、intent、status。
- **verification** 按匹配、缺项及旧路径分组，列样本量、正确回答与引用、实际生成次数、失败数、P50 和描述性 P95。比较短答启停是否保持内容与路由，稀少样本或固定检索不得外推至完整检索负载。若回退或质量收益未证实，按设计保留已有策略。
- **status** open

### Incremental FMEA and STRIDE

| Component | Failure | Effect | Cause | Existing control | S | O | D | RPN | Action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Routing | 裁后单条误入 | 条件遗漏 | 上游资格丢失 | 装包复判 | 3 | 3 | 4 | 36 | F-06 |
| Short answer | 真实来源与错误断言绑定 | 答非所问 | 相关性代替语义支持 | 输出检查、缺项选项 | 3 | 3 | 4 | 36 | F-07 |

共因是把“保留一个来源”同时当作“完整证据”和“问题已有答案”。应分别验证路由资格和正文支持。沿用 v1 STRIDE 六类核验，身份、审计和权限入口无改动。篡改及信息泄露关注注入、错引和 PII，见 F-07。拒绝服务关注无新增模型回合、无失败重试，见 F-06 与 F-08。单例、状态所有权、缓存、熔断与持久化无新改动要求。

## Incremental review of v4

仅复核 REQ-005 与 `design.md:49–55`。一项 High、一项 Medium，无新增 Critical。未运行模型。**praise (non-blocking)**  有序整批复用保留批次和浮点计算边界。32 × 16 × 1024 × 4 字节为 2 MiB 向量净载荷，不含键和 LRU 开销。

### F-09 — MMR-only reuse and fallback

**issue (blocking, must-fix)**

- **id** F-09
- **severity** High。模板 §2 High(a)，MMR 与缓存热路径共用编码器，需明确失败时的前向次数和退化行为。
- **location** `design.md:53`，`core/retrieval/mmr.py:32–59`，`models/embedding_models.py:126–128`，`models/bge_m3_embeddings.py:249–286`。涉及 `core/AGENTS.md` §3 MMR 与缓存。
- **symptom** get_local_embeddings 也可返回 API 提供方，BGE 的 embed_query 会转调 embed_documents。若在通用方法中加缓存，查询和摄入也会进入。写入异常若重跑整个分支，单次 miss 将执行两次前向。
- **impact** 非目标调用行为变化，失败或拥塞时增加推理开销。
- **root_cause** 提供方别名和底层方法均非 MMR 专用，计算与缓存异常的边界不同。
- **recommendation** 在 `core/retrieval/mmr.py:42` 仅对本地 BGE 专用候选接口复用。每次仍按当前查询、分数和文档选择。读失败按原路径计算一次，写失败返回已算矩阵，编码失败保留原排序。保留原模型预算锁，不在其外重复获取同一锁。
- **verification** 在 `tests/unit/test_mmr_retained_order.py` 用受控编码器验证读写异常各一次前向、模型失败原序、API 与摄入及查询不参与。相同有序原文换查询和分数后对照关闭缓存的选择，保留本次文档元数据，缺分仍未知。覆盖 16 与 17 条边界以及热缓存后索引版本变化。
- **status** open

### F-10 — Ordered batch reuse and measured benefit

**suggestion (blocking)**

- **id** F-10
- **severity** Medium。模板 §2 Medium(a)，仅涉及冷路径实验归因。
- **location** `design.md:51–55`，`core/retrieval/hybrid_retriever.py:797–802,1078–1101`，`core/retrieval/cache.py:84–93`。涉及根 §0.1 收益验证。
- **symptom** 96 个片段只有 8 种原文，仍可能形成 24 个不同的有序批次。整结果命中或已有免算也能使编码次数下降。
- **impact** 片段重复度无法预测整批命中率，当前四轮相差 0.81 ms 不足以单独认定回退。
- **root_cause** 片段、整批与实际执行 MMR 的请求分母不同。
- **recommendation** 在 `design.md:55` 的同版交错启停中记录真实进入 MMR 的批次、不同有序批次、命中与实际候选前向。控制整结果缓存、免算、预热和候选预算，分列重复与无复用场景。
- **verification** 配对核对逐题最终顺序、召回与 P50/P95，列每轮样本和实际节省前向数。无重复对照用于估计摘要与拷贝成本。若只有特定重复负载提速，明确适用范围，按设计决定默认值。
- **status** open

### Incremental risk scope

F-09 的共同失效源是通用编码入口。误用可影响查询、摄入及重排，S=3、O=2、D=3、RPN=18，按热路径规则保留 High。现有 STRIDE 身份、授权、审计不变。缓存不持有问题、正文或候选资格，继续依据本次过滤后的原文重算选择，写入失败不放大计算。无新增跨节点键、生产持久化或部署变更。
