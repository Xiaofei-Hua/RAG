# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
starting from 0.1.0.

## [Unreleased]

### Fixed — Thinking budget and acceptance

- Thinking 正常用完改写轮次后直接交付末轮证据，保留最后一次补检和既有故障记录。离线验收按所问属性、正文引用和原件判定中英文缺项陈述。真实预算拒绝与未完成请求仍为未知。[对照验证](docs/specs/thinking-budget-and-acceptance/validation.md)

### Fixed — Thinking attribute support

- Thinking 补检后保留原问限定，避免把租用期限答成最长续租期限或添加无依据的条件。首次补检保留。仅重排分上升时，需确认用户指定的唯一原件已全部取回、相关性核验仍否定，才省去下一轮改写。沿用两个现有开关，无需迁移索引。[实验与回退](docs/specs/thinking-rewrite-support/validation.md)
- Thinking 首轮核对容易混用的限定属性，避免把租用期限移作免费试用或退换期限。一次模型选择保留同义回答与真实来源，不新增模型调用。沿用 `LOCAL_RAG_SINGLE_PASSAGE=false` 回滚。[迁移对照和限制](docs/specs/thinking-attribute-support/validation.md)

### Fixed — Release checks

- 干净开发环境显式安装 PHM 测试使用的 `tokenizers`，API-only 依赖不变。Web 工作区在原版本范围内将 DOMPurify 锁更新至 3.5.1。[安装、审计与回归](docs/specs/main-ci-dependency-refresh/validation.md)

### Changed — Thinking retrieval

- [breaking] 默认启用 `THINKING_RETRIEVAL_EARLY_STOP_ENABLED`。保留首次补检，同范围证据无改善且核验仍否定时减少重复改写。内部 `shared_state.thinking_rewrite_round` 和检索诊断 `thinking_progress` 按请求重置，旧检查点无需迁移。依赖原改写次数的部署可设为 `false` 并重启。[验证与适用范围](docs/specs/thinking-retrieval-progress/validation.md)

### Changed — Main integration

- 本地 BGE-M3 在 MMR 中复用相同有序批次的向量，设 `RETRIEVAL_MMR_BATCH_CACHE_ENABLED=false` 可关闭。缓存限定在单个模型实例和索引版本内，每次重新排序。judge 收到空判词时保留未知。

- [breaking] 合格本地配置新增 `LOCAL_RAG_SINGLE_PASSAGE=true`。单段中文量值问题经模型确认后直接引用原句，避免在依据和结论中重复生成同一事实。未获支持时返回 `refused=true`、`reason=unsupported_passage` 和未知置信度。需要原格式时设为 `false` 并重启。[适用条件](docs/deployment/BOUNDED_LOCAL_RAG.md#single-passage-answers)
- 整合共享检索、模型队列、中文流程生成、PHM 组件与提供方配置。显式重排概率只解码一次。保留来源编号、检查后发布和历史完成状态。`RETRIEVAL_SUPPORT_GRADE_ENABLED` 默认关闭。[验收与成本](docs/specs/main-integration/validation.md)

### Fixed — Procedure relevance and opening rules

- 中文流程改为同次完整原文条款分类，排除同文无关信息并保留所问步骤、记录用途和未知；仅回连句首指代，避免独立许可被并入准备步骤。仍一次最终生成，完整检查后发布。
- [breaking] `LOCAL_RAG_SEGMENTED`默认true，仅作用于合格本地9B/general中文明确流程、非比较且未改写的问题；英文等其他路径保持完整生成。显式false仍优先，修改或移除并重启后才启用，设置false可回滚。
- 新留出关键内容18/18完整、严格首节12/18；6答许可位置后移是用户按整体质量标准接受的展示限制，未宣称全部修复。快速/深度正文等待中位数10.71/13.78→9.75/10.07秒，证据与失败历史见docs/specs/procedure-relevance-order/results.md。

### Fixed — Procedural step coverage

- 修复显式试用路径中准备、失败记录、用途与起算条件的遗漏：同次模型选择并排列原文条款，完整检查后发布，不增加生成或核验调用；流程选择temperature=0，普通生成参数不变。
- [breaking] `LOCAL_RAG_SEGMENTED=true`现在仅选择合格流程，非流程/比较/改写保留完整生成；旧非流程逐段行为不再开启。该阶段默认false，设置false并重启可回滚。新留出核心步骤12/12、严格全文6/12，无关信息尚未解决，详见docs/specs/segmented-procedure-coverage/results.md。

### Changed — Local scheduling and checked publication

- [breaking] 新增本地调度/分段配置`LOCAL_LLM_SCHEDULER=fair`、`LOCAL_RAG_SEGMENTED=false`（仅合格bounded范围）；单进程1槽/8等待/30秒等待，busy终止旧retry而非继续模型调用。通过off/false并重启独立回滚；多worker不能共享队列。
- [breaking] 新增generation_outcome/model_queue_outcome状态契约与API/history完成性metadata；未完成正文保留且generation_complete=false，客户端需识别busy/incomplete而不能把所有HTTP200当完整答案。界面支持停止并保留已显示段落。
- 显式开启分段后，非比较且未改写题目使用conditions→answer单次生成、检查后逐段展示；比较与改写保留已合格完整生成，避免精简导致明确比较结论遗漏。该阶段留出长流程有步骤遗漏，因此当时保持默认关闭；真实质量、首段/尾延迟与适用范围见docs/specs/local-scheduling-streaming/results.md。

### Changed — Bounded local RAG

- [breaking] 默认模型由`qwen3:14b`改为`qwen3.5:9b`；已有显式`LLM_MODEL`优先，需旧模型时显式配置即可。
- [breaking] 新增默认`LOCAL_RAG_POLICY=auto`：仅已验证本地9B/general/`0.24.0-format-backport`选择有界单次JSON作答，控制调用256、最终生成2048、无在线逐句judge，grounding保持`None/degraded`；其他配置维持legacy。设置`legacy`并重启应用回滚，部署/引擎补丁见`docs/deployment/BOUNDED_LOCAL_RAG.md`。
- 修复明确比较结论、正文来源映射、检查前流式草稿泄露及英文`which/this/within`误命中`hi`招呼的问题；完整质量/延迟证据及现有Fast检索覆盖限制见`docs/specs/bounded-local-rag/results.md`。

### Fixed — Retained retrieval evidence

- Fast 根据最终装入的原文决定生成和引用，预算紧张时优先保留有依据的片段。比较题补查缺项并保留同范围内仍可发布的首轮证据。Milvus 读回版本适用范围，普通检索在最终顺序已确定时省去重复的 MMR 编码。
- API-only 部署可设置 `RETRIEVAL_SUPPORT_GRADE_ENABLED=true`，在已有候选且缺独立信号时使用一次最多三段的模型判别。默认关闭。
- [breaking] 规则评测采用第 3 版评分口径。空正文记失败，只有结构信号时 `overall_score` 为 `null`，汇总单列 `unevaluated`。历史结果保留原口径。升级后用带 `answer_assertions` 的题集重新建立可比较的基线。

### Changed — Fixed personal RAG architecture

- [breaking] 兼容的本地 Qwen3.5:9b、BGE-M3 和原装通用领域默认采用在本机实测的个人架构，减少重复检索、生成和核验。既有安装省略 `RAG_ARCHITECTURE` 时仍可逐项覆盖。新部署用 `RAG_ARCHITECTURE=personal` 固定整套策略，迁回原单项行为可设 `RAG_ARCHITECTURE=configured` 并重启。沿用原语料、索引及会话。[架构与完整验收](docs/specs/fixed-personal-rag/validation.md)
- Fast、Thinking 和流式交付共用各自已确认的证据与核验结果。新旧规则并存时按实际保留的原件和勘误分别标注，远端和非默认模型按接入客户端的身份选择能力。
- WSL 和 Ollama 准备脚本支持同时打印服务端和客户端版本的本机 CLI，已有模型可直接通过准备检查。

### Fixed — Grounding disable switch

- 修复 `GROUNDING_CHECK_ENABLED=false` 未阻止生成阶段在线核验的问题；同步/异步入口在获取judge前返回 `None/degraded`，新配置实例读取当前环境，默认继续true。保留来源、PII与结构检查；默认关闭核验未通过真实质量资格，不自动启用。

### Fixed — CI merge readiness

- UI根路径在有/无`web/dist`时均不进入REST OpenAPI；`GET /`行为保留，API信息入口继续为`/api`。
- 在现有依赖范围内更新前端生产锁文件，修复DOMPurify、Vue服务端渲染及传递依赖的审计问题；未提高版本下限。

### Fixed — Complete comparison request scope

- 修复可选 typed comparison 只识别局部比较却覆盖整题检索方面的问题：附加保修或其他参数子问保留原计划，已支持的完整比较继续使用原预算；默认开关保持关闭。

### Added — Structural heading grounding experiment

- [breaking, opt-in] 新增默认关闭的 `GROUNDING_STRUCTURAL_HEADINGS_ENABLED`：在线核验仅跳过独立的有限纯结构标题（包括有限编号标题）及两条完整回答引导语，含事实的标题/引导语继续核验；正文和离线分句不变。启用后 `total/judged` 只计保留声明，纯标题答案为 `None/degraded`，不伪造支持分数。关闭恢复原行为；真实质量、耗时和留出未验收前不默认启用。

### Added — Shared final-generation experiment

- [breaking, opt-in] 新增默认关闭的 DEEP_EVIDENCE_LED_GENERATION_ENABLED：标准general本地最终生成复用完整引用、证据作答及比较结论规则，单独关闭该用途的思考；同步SDK、异步与降级使用同一构造器，保留各入口原预算、核验与检查后发布。定制模板/外部provider回旧路径。启停后重启实例；关闭恢复旧策略。真实全链路质量、耗时与留出未验收前不默认启用。

### Added — Complete comparison delivery experiment

- [breaking, opt-in] 新增默认关闭的 `FAST_COMPARISON_PLAN_ENABLED`：整问和完整证据均可确证的流量比较直接呈现原值、换算、引用、数值关系及静压限制，省去一次生成调用。其它问题保留原生成；预算、PII、检查后发布与未知核验分数保持。启用后调用数可能为0，模型时延不适用时应为None；关闭即可恢复旧路径，真实整体质量及留出通过前不默认启用。

### Added — Grounding source mapping experiment

- 新增默认关闭的 `GROUNDING_SOURCE_MAPPING_ENABLED`，单条核验时直接用本次保留证据的元数据判断纯来源对应声明，减少模型调用。事实声明、混合语句和无法确定的来源继续原模型核验；声明覆盖率、未知降级和检查后发布保持不变，真实组合仍待验收。

### Added — Grounded numeric comparison experiment

- 新增默认关闭的 `FAST_NUMERIC_COMPARISON_ENABLED`，在原有一次生成中提供有来源的精确记录值换算及大小关系，帮助回答明确比较结论。歧义、缺值或不能精确换算时回到原提示；原证据、工况限制与发布检查保持，真实质量及耗时仍待验收。

### Added — Single entailment contract experiment

- 新增默认关闭的 JUDGE_SINGLE_CONTRACT_ENABLED；本地单条核验在同一次调用使用统一的 supported/rationale 提示和 JSON schema。其他评测请求保持原格式；格式不支持或解析失败仍返回未知，不额外调用模型补写。真实效果待多轮验证。

### Added — Grounding source context experiment

- 新增默认关闭的 GROUNDING_SOURCE_CONTEXT_ENABLED；开启时将实际保留证据的原编号、来源和正文一起交给核验器，修复来源对应关系缺失的输入问题，调用数不增加。格式化失败沿原未知降级。
- [breaking, opt-in] 开启上述开关后，shared_state.retrieved_contexts 包含原证据身份和定界；关闭即可恢复原裸正文列表。原生成输入与默认部署行为不变，真实质量仍待验收。

### Added — Comparison answer experiments

- 可选的两实体共同属性检索与归属校验，修复比较缺方/假覆盖；快速回答新增单次结论约束和问题重读实验开关，均默认关闭，等待真实质量与留出验证。

### Changed — Default local model (`fast-answer-completeness`)

- `[breaking]` 未设置 `LLM_MODEL` 时，应用、部署示例和常用真实评测默认模型从 `qwen3:14b` 改为 `qwen3.5:9b`。显式环境变量和评测 `--model` 继续覆盖默认；已有部署修改模型配置并重启后生效，回滚可显式设置旧模型。历史14B实验记录保留，不作为9B质量结论。
- Qwen3.5不保证识别旧 `/no_think` 软开关；原无思考、引用提示、联合规划等性能实验继续默认关闭，模型迁移不会自动启用实验。
- 三轮真实对照与留出归档于 `docs/specs/fast-answer-completeness/validation/results.md`：9B引用/无思考组合缩短等待，但英文比较完整性及来源范围精度未达冻结质量门槛，维持关闭；9B全部实验关闭的运行组合也未验收通过。隔离评测等待每份文档处理和清理完成后才计时，避免已复现的准备阶段连接冲突，不改变生产检索并发。

### Fixed — Fast citation generation (`fast-citation-no-think`)

- 可选 `FAST_CITATION_PROMPT_ENABLED` 在 Fast 单次生成中明确事实及信息缺口的正文引用要求，保持实际证据编号、原问题和输出检查；真实多轮诊断恢复引用但仍遗漏比较结论，该开关与 `FAST_LLM_NO_THINK_ENABLED` 继续默认关闭。
- Fast 来源段中的合法 `[证据N]` 按实际保留证据序列核对，避免被当作不存在的文件名误报；越界编号及命名来源继续原检查，Thinking 默认检查不变。

### Added — Control call experiments (`control-call-cost`)

- 默认关闭的 `RAG_QUERY_PLANNING_ENABLED` 将首次纯检索查询规划合入意图调用，保留查询改写、多轮/记忆回退与原核验链。内部新增 `shared_state.intent_retrieval_query`，调用方无需提供；每请求重置，关闭开关恢复原路径。
- 默认关闭的 `CONTROL_LLM_NO_THINK_ENABLED` / `FAST_LLM_NO_THINK_ENABLED` 分别实验独立意图/相关性判断和 Fast 的提供方无思考参数；仅适用于本地 Ollama 11434/v1。独立的 `OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED` 沿用当前 token 额度修正字段映射，不能与关闭思考混淆归因。修改配置后重启。
- `[breaking]` 意图模型不可用时置信度从 0 改为 `None` 并保守进入 RAG，避免误走普通聊天。消费者须保留未知值，不能填 0；失败时不再采用自定义 `fallback_intent` 路由。

### Fixed — Cross-facet evidence selection (`reasoning-cost-quality`)

- Thinking 检索合并不同方面后，不再用混合 min-max 相对分数误删当前方面已获支持的证据。原绝对相关性门槛、正文 witness、scope、grade、逐条 grounding 和最终覆盖检查保持不变。
- 同一正文跨多个方面查询重复命中时，合并器保留最佳已知相关性对应的评分元数据，各方面支持仍独立核对，避免先到的低分覆盖后到强证据。
- TXT 摄入将相邻段落打包到既有小段落预算，避免短标题成为无法展开到正文的孤立证据；新摄入生效，长段仍使用原有切片流程。

### Added — Intent dispatch and natural comparison experiments (`reasoning-cost-quality`)

- 可选 `RAG_DIRECT_RETRIEVAL_ENABLED` 将首轮检索派发判断合入已有意图调用；默认工具包含计算/换算时须明确 `retrieval_only=true`，未知、低置信、多轮和自定义工具保持原路径。
- 可选 `RETRIEVAL_COMPARISON_FACETS_ENABLED` 为明确的自然英语两对象比较分别检索，含糊逗号列表保持旧规划；两个实验开关默认关闭，使用同题公开基准验证后再考虑推广。
- `run_public_qa.py` 增加两个独立开关和显式重排设备参数，保存失败、未知与完整核验分母，支持调用/比较策略消融。

### Added — Public QA measurement (`thinking-performance`)

- 固定 64 题 CMRC2018 / HotpotQA / SQuAD2 公开诊断集，保留完整来源与答案；隔离评测同时记录质量、证据、核验覆盖、不可用数量和耗时，不将 HTTP 成功当作质量通过。
- 补充答案包含率支持中文邻接的英文短语，修复空格边界漏计；规范结果统一离线重算为 v3，官方 EM/F1 与原始模型结果不变。
- 可选 `REQUEST_PROFILE_ENABLED` 请求级操作区间和本地 Ollama 重放工具，区分累计耗时、墙钟并集及无法解释的时间余量。
- 增加 `GROUNDING_BATCH_SIZE=1/2/4` 有界批量核验实验，严格按声明 ID 解析，未知与完整分母保持不变。本机 B=2/4 未达速度门槛，默认保持 1；不宣称已获得端到端加速。

### Fixed — English intent routing (`english-intent-boundaries`)

- 英文问候关键词按完整单词匹配，避免 `Which`、`Chicago` 等词中的 `hi` 将知识问题直接路由到普通聊天；继续既有模型分类，保留独立问候词与中文关键词语义。

### Fixed — Trust semantics (`trust-performance-closure`, Stage 1)

- Judge 布尔字段显式解析，非法或模糊输出保持未知；普通中英文事实、短步骤和数值参与依据核验。
- `[breaking]` 零可核验声明的 grounding score/coverage 为 `None` 且 degraded，不再满分。每回答最多核验 16 条、异步并发最多 2，剩余声明计入 unknown。
- `[breaking]` judge context precision 按累计 Precision@k 计算 AP，部分未知不填 0。新评测摘要携带 `metric_semantics_version=2`；旧摘要按版本 1 读取，跨版本比较拒绝通过，需重建基线。
- 已启用的安全免责声明与 unknown/ESCALATE 文本叠加，保留原判定和 PII 脱敏。

### Fixed — Facet evidence coverage (`trust-performance-closure`, Stage 2)

- 多方面检索按真实 filter scope 和 facet 标识核对每方面支持，保留与实际评分片段绑定的 witness；召回标签不再替代支持分数。
- 同片段多方面支持合并，父段展开、过滤和 token 裁剪后重新检查。Thinking/Fast 在最终证据缺少方面时安全停止生成，MCP 往返保留校验信息。
- `[breaking]` `retrieval_diagnostics.uncovered_facets` 改为 scope 绑定的方面身份；客户端使用通用缺资料提示，不展示身份字符串。`generation_coverage` 为 generate 独占的最终覆盖诊断，新请求清空。

### Fixed — Request work budget (`trust-performance-closure`, Stage 3)

- Thinking/Fast/HTTP/MCP 共享请求内模型、检索和核验次数限额；默认调度期限 180 秒，由 `REQUEST_WORK_TIMEOUT_SECONDS` 调整。同步线程不能强制终止，取消/超时后仍在途和远端完成未知分别记录。
- weak/conflict/empty 不再调用 grade；改写预算耗尽通过真实条件边停止模型循环。缓存命中仍检查请求是否已关闭；预算拒绝不污染 judge 熔断器。
- `[breaking]` 普通聊天 SSE 改为完整生成、思考标签清理和本地输出检查后发布正文；失败不发布部分草稿。意图预算不足时保守走检索，`intent_confidence=null` 表示未知，调用方不得把未知视为 0 或 1。
- `request_cost` 附阶段、各类调用次数/耗时和服务端正文就绪时间，不能代替客户端 TTFT 或物理 GPU 完成证明。会话锁等待、交错流、提前关闭、旧检索兼容路径与最后发布边界有永久回归。

### Fixed — Async memory and embedding reuse (`trust-performance-closure`, Stage 4)

- 异步 graph 的同步生命周期回调和最终检查移出事件循环，顺序与共享状态语义保留；取消/期限到达后 drain 当前状态修改回调，再释放会话锁，停止后续调度。
- 长期记忆采用有界文档向量 LRU，按实例/模型/全文摘要复用；每次 query 独立编码。坏批次/维度/NaN/零向量退化到 LIKE，最终 SQL 重读防并发删除/更新返回旧行。
- MemoryStore 与 embedding 初始化/reset 串行，BGE 两种入口共享实例；关闭中的缓存不返回旧记忆。

### Fixed — Document publication and citations (`trust-performance-closure`, Stage 5)

- 向量批次、写入回执、强一致完整清单读回和必需索引同步全部通过才公开文档代际；失败、重建和删除立即撤销可见性，暖缓存和可选检索通道遵循同一边界。publication 不可用保留 `null` 与降级原因。
- 原件按稳定身份和内容摘要保存，失败任务可从原件重建；支持同名新身份重传，历史删除不被自动重建复活。清理按 owned 主键，避免误删同内容或同来源的另一身份。
- `[breaking]` `DELETE /api/documents/{id}` 现在要求管理鉴权，失败清理返回 503 并保留重试定位；客户端使用 `X-Admin-Key`，不通过 URL 传密钥。
- 新增鉴权原件附件下载 `GET /api/documents/{id}/original?file_hash=...`；引用附加文档/代际/hash/chunk/page/section，JSON、SSE 和历史保持一致。UI 可展开摘录并验证版本后下载，旧历史引用为空。

### Fixed — Evaluation coverage and acceptance measurement (`trust-performance-closure`, Stage 6)

- `[breaking]` 离线 faithfulness、hallucination 和 context recall 的整体值要求完整声明判定；部分未知返回 `None` 并报告覆盖分母，纳入本次未发布的评测语义版本 2，需要重建旧基线。
- SSE 压测要求非空受检正文、唯一正常完成事件、无错误且终稿一致；缺首正文时间用 `null`，失败不得伪装成功或 0 毫秒。
- 增加隔离真实验收工具，记录代码（含未跟踪源码）、模型权重、受控语料、质量规则、请求成本和客户端时间；配对检索隔离 publication/originals，不读取生产文档注册表。
- 同一 BGE-M3 实例的三个编码入口互斥，避免并发入库首次设备迁移重入；排队期间已超时/关闭的请求不再启动编码。比较问题的纯表达要求尾句不再被当作额外证据方面。
- `[breaking]` 通用 grade 提示明确 JSON 字段，启动和状态接口签名包含 grade 提示。GradeSkill 的无法解析、矛盾输出或调用失败保留 `is_relevant=None`、PARTIAL/degraded；消费方需区分未知与 False/True，未知沿有限改写降级，不再伪造负判或默认通过。

### Added — Human correction examples (`feedback-answer-correction`)

- 回答下可提交完整纠错问答，普通提案待审核，管理员可立即发布；管理页支持搜索、审核、修订历史、编辑和停用。
- Thinking/Fast 共用领域与知识范围隔离的动态示例匹配；精确命中的已审核示例可在空库中作为人工来源，相关性分数保持不可用，近似匹配不解除拒答边界。
- `[breaking]` 旧 `POST /api/feedback` 的 `CORRECTION` 不再自动写入可生效记忆；历史记录不自动迁移。请补全问题并通过纠错管理审核发布。原点赞、点踩与评测候选回流保持兼容。
- `FEEDBACK_CORRECTIONS_ENABLED=false` 可关闭示例参与检索并保留数据；停用与修订立即影响后续请求。

### Fixed — Reranker quality and performance (`rerank-quality-performance`)

- `[breaking]` `rerank_score` now consistently contains a raw cross-encoder logit. The
  model uses explicit identity activation with current and v3 Sentence Transformers APIs;
  probability consumers apply sigmoid once. Clients treating this field as a probability
  must convert it once, and previous retrieval-quality baselines must be regenerated.
- Invalid or unavailable score batches preserve retrieval order and remove stale reranker
  scores without dropping candidates. Output documents preserve current identity and isolate
  nested metadata. Concurrent first access constructs and loads one shared model.
- Full retrieval caches follow reranker instance/generation changes and do not retain failed
  reranking, allowing transient prediction failures to recover on the next request.
- Optional bounded exact-score reuse (`RERANKER_SCORE_CACHE_SIZE`, default `0`, maximum
  `16384`) reduces repeated inference while keeping current candidates and attributes.
  Set `0` to disable reuse and batch deduplication; clear scores or recreate the reranker
  after modifying a loaded model in place. A CPU AB/BA study records work, quality and latency.

### Fixed — Answer publication boundary (`answer-publication-boundary`)

- `[breaking]` Thinking/Fast RAG emits progress while generating and publishes answer text only
  after required output checks. Clients should retain `status` feedback and wait for checked
  `token`/`done` content. Direct Harness callers must replace raw `messages`/`debug` stream modes
  with `updates`/`custom` (or `values`) so model chunks cannot bypass validation.
- Output checks precede persistence hooks, redact PII across chunk boundaries, and return a
  fixed safe answer when checking or guard construction fails. `answer_validation` records the
  action, degradation and grounding coverage; unknown scores remain `None`. Fast keeps one
  generation call and no semantic judge, explicitly reporting `reason=fast_mode`.
- Escalation preserves message identity and attributes, adds a visible review notice even if
  storage fails, and uses the current request's session. Explicit policy blocks stop the graph
  and finish its checkpoint with paired tool results. Failed cleanup blocks model execution
  until recovery; same-thread async runs serialize cleanup while other threads remain concurrent.
- Independent skill-wrapper calls keep their checked result when no graph stream is available.

### Fixed — Audit remediation (`audit-remediation-20261003`)

- `[breaking]` Document/session deletion returns HTTP 503 when required storage cleanup is
  incomplete and retains retry identity; active document ingestion returns 409. Callers must
  check response status before removing local UI state and may retry the same identifier.
  Session lists merge Redis/SQLite and expose `complete/degraded/backend`; an unknown message
  count is `null`, including when a configured Redis client cannot be initialized.
- Upload retries claim failed or orphaned records under a process-safe lease and continue to
  check actual index duplicates. Document deletion includes derived indexes and parent text;
  collection rebuilds accept only parent records attributable to currently indexed documents.
- Thinking mode dispatches ordinary and mixed tools with paired call IDs, a per-batch limit,
  request filter bounds and combined version-conflict checks. Failed tools never become
  evidence. HTTP tools verify the connected peer before sending GET and bound response reads;
  postponed numeric parameter annotations produce the correct tool schema.
- Parent evidence exceeding the token budget falls back to its original child. Grading uses
  all structured evidence, generation and grounding share the kept set, and MCP v2 preserves
  allowlisted identity/rerank/version metadata while retaining legacy payload compatibility.
  Request-owned tool evidence and retrieval diagnostics cannot leak between turns.
- `[breaking]` Evaluation summaries include case identities and per-metric coverage; missing,
  failed or incomparable runs fail regression checks instead of silently passing. Recreate
  legacy baselines with `--initialize-baseline`, then use `--fail-on-regression --baseline-file`.
  A run with no successful scores has `average_score=null`; output cannot overwrite its input
  baseline. Model-dependent workflows use prepared `self-hosted/linux/rag-models` runners,
  explicit baseline selection and dependency readiness checks.
- `[breaking]` Grounding `total` counts all claims, with separate `judged/unknown/coverage`.
  Partial checks retain the raw subset score but use effective faithfulness `None`, report
  degradation and propagate a qualification without repeating the judge call. Consumers must
  inspect coverage rather than interpret the subset score as complete support.
- Retrieval caches isolate returned objects and collection/model/head identities. Sync/async
  query execution preserves request context and aggregates diagnostic coverage; partial cache
  knowledge cannot claim a full hit. Async transforms no longer block the event loop, RAPTOR
  retries respect its switch, BGE initialization is serialized, and explicit LLM models win.
- Session switches cancel and invalidate old stream/history responses. Admin credentials stay
  in page memory, failed operations remain visible, and default persistence paths resolve at
  construction time. ResourceWarning filtering now takes effect. Compatible lockfile updates
  raise DOMPurify to 3.4.16 and nanoid to 3.3.19, and patch development-only brace-expansion
  and js-yaml advisories without changing dependency ranges.


### Fixed — RAG provider contracts

- Aligned the general relevance prompt with the existing `binary_score` JSON contract.
- Added explicit `LLM_API_DIALECT=ollama` serialization so configured and per-call output budgets
  reach Ollama as `max_tokens`; new PHM bundles opt in. The default `openai` dialect is unchanged.
- Included whole-context grading prompts in startup and prompt-status signatures.

### Added — Focused Qwen3.5 9B evaluation

- Added paired long-context PHM question and native tool-call cases, with frozen input budgets,
  independent fact/citation/protocol scoring, raw streaming evidence and shared RAG residency checks.

### Added — PHM component deployment and capacity evaluation

- Added isolated, loopback component bundles for headless RAG, pinned OpenCode, Ollama and the
  current PHM Web entry; generated environments are consumed by the actual launch commands.
- Added a RAG-owned external Vite adapter for unchanged upstream Web sources, with generated
  declarations/cache/output and Entity runtime assets kept inside RAG.
- Added reproducible native-model and real OpenCode evaluations, plus 8K–128K synthetic PHM
  histories with attributed provider usage, tool evidence, isolated truth and independent report
  validation. Historical replay observations retain their explicitly unverified live-system status.
- Added an optional live PHM evaluation path using original Java/DM readback and fresh upstream
  algorithm execution, with process/source/route ownership, input attribution, persistent failure
  quarantine and an independent full-chain evidence gate. All runtime adapters stay in RAG.

### Fixed — Component connection and test isolation

- Isolated each Milvus manager's SDK connection and finalized only owned clients, so short-lived
  health checks no longer disconnect subsequent retrieval.
- Kept headless and built-UI OpenAPI schemas consistent, and sealed legacy tests against runtime
  model endpoints, document registries and persistent stores.
- Resolved memory/escalation default paths at construction and isolated the small Markdown parser
  test, with unchanged runtime database fingerprints across the final regression matrix.

### Fixed — Frontend contract hardening (`frontend-contract-hardening`)

- `[breaking]` Public chat contract v2 removes raw `reasoning`, `intent_reasoning` and exception text,
  rejects empty post-filter model output, and makes `include_sources=false` authoritative for synchronous
  and SSE Thinking/Fast responses. Deploy RAG v2 before PHM; older or mixed clients must treat missing v2
  fields as unknown rather than saved or complete.
- Chat persistence now writes stable, atomic, replay-safe exchanges, merges Redis/SQLite history with
  deduplication, and exposes `history_persisted` plus history `complete/degraded/backend` availability.
  Storage failure still degrades safely and never becomes a synthetic zero-confidence result.
- Feedback keyed by non-empty session/message IDs is atomic and idempotent, so retries return the original
  record and do not repeat correction-memory or evaluation-flywheel side effects.

### Fixed — FlagEmbedding deployment closure (`flagembedding-deployment-hardening`)

- Local BGE-M3 deployments keep FlagEmbedding in the locked `local-models` profile and now validate the
  exact lock version, installed payload, import closure and adapter signatures before model/service work;
  development uses a lightweight startup guard, WSL rechecks cached releases, and offline bundles verify
  both the isolated cache venv and target venv without network resolution.
- Fixed the BGE-M3 1.4.0 adapter to pass the public `devices=` constructor argument instead of silently
  losing CPU/single-device selection in `**kwargs`. Query-representation failures now propagate degraded
  state through retrieval execution/workflow while surviving BM25 evidence retains real scores and missing
  relevance remains `None`.
- `[breaking]` Removed the drifting root `requirements.txt`; Python dependencies are sourced only from
  `pyproject.toml` + `uv.lock`. Migrate unofficial pip automation to
  `uv sync --frozen --extra local-models` (or `--extra api-only` for the zero-local-model profile).

### Added — WSL local deployment (`wsl-local-deployment`)

- Added a standalone Windows 11 + WSL2 Ubuntu 24.04 local-model guide covering pinned tool setup,
  systemd, localhost verification, all 39 explicit HTTP method/path contracts, built-in/optional MCP
  tools, operations, backup, upgrade, rollback and bounded troubleshooting without Docker.
- Added `deploy_wsl.sh` with strict WSL/path/tool/GPU preflight, mode-0600 generated configuration,
  inactive versioned releases, atomic model publication, owned root-staging systemd installation,
  content-based no-op behavior, consistent SQLite backups and composite Ollama/Torch/application gates;
  both 8000 and 11434 are verified from their real listening sockets, not configuration alone.
- Pinned Ollama 0.24.0 in both WSL preflight and model preparation, moved the Torch architecture/CUDA
  gate before service activation, and made first-install failure rollback remove only newly created owned
  unit/drop-in files while upgrades restore the previous owned versions.
- Added a production `LOCAL_ONLY_DEPLOYMENT=true` branch that requires Admin/profile plus all-loopback
  origins and enables literal-loopback Trusted Host enforcement. Normal production retains its existing
  non-loopback-origin requirement.
- `[breaking]` Direct `python api/main.py` startup now binds `127.0.0.1` instead of `0.0.0.0`; reviewed
  public/proxy deployments must continue to use an explicit Uvicorn bind and production security design.
- MCP execution and retrieval logging no longer records raw argument values, query snippets or raw
  exception text; failed `MCPToolResult.error` retains the exception class but not sensitive details.
- Removed the logger's unused import-time `logs/` directory creation so the application can start from
  the read-only versioned release enforced by the WSL systemd sandbox.

### Security — Deployment hardening (`deployment-documentation-hardening`)

- `[breaking]` Production startup now requires explicit `DEPLOYMENT_ENV=production`, a non-empty
  `ADMIN_API_KEY`, a concrete non-loopback `ALLOWED_ORIGINS`, and a valid immutable domain profile.
  Admin loopback fallback remains development-only; migrate production environment files before restart.
- Replaced root/remote-installer/legacy package paths with pinned uv/Node/npm, frozen sync, workspace
  `npm ci`, non-executing environment validation, verified process-group identity, and bounded readiness.
- Explicit production mode now takes precedence over test markers; offline sources must match a clean
  `HEAD`, record that commit, exclude untracked files, and reject broad or symlink install targets.
- Added non-root API-only Compose with file-mounted secrets, isolated profile configuration, finite restart,
  least-privilege systemd/Nginx assets, platform-bound checksum-verified offline bundles, and separate
  liveness/readiness contracts.
- Added authoritative development, bare-metal, API-only Docker, offline and operations guides; `/rag/`
  frontend API calls now derive from Vite's base path and are covered through a real stripping proxy.
- Prefixed static assets now avoid Starlette's nested mount/root-path double composition, so stripping
  `/rag/` deployments serve hashed JS/CSS assets as well as SPA and API routes.
- Refreshed the transitive PostCSS lock to a patched 8.5.x release without changing the manifest floor;
  the production dependency audit and registry-provenance contract now fail closed on regressions.
- Updated the development build chain to Vite 6.4.3 and `vue-tsc` 2.2.12, and refreshed all
  `brace-expansion` locks; the complete npm dependency audit now reports zero vulnerabilities.

### Changed — Retrieval documentation closure

- Synchronized the README, HTTP API guide, technical report, engineering contracts, Skill/test guides and
  spec index with the default-on adaptive/corrective workflow, BGE-M3 defaults, judged MS MARCO correction,
  isolated benchmark results and default-off frontier channels.
- Added the in-process MCP retrieval contract, including the default `{documents, diagnostics}` response,
  legacy list-only rollback shape, filter semantics and terminal states.

### Added — Retrieval frontier optimization (`retrieval-frontier-optimization`)

- `[breaking]` The shared adaptive/corrective `RetrievalWorkflow` is now default-on across
  Fast, Thinking and MCP retrieval after isolated four-dataset AB/BA benchmarks passed the
  quality and warm-P95 promotion gate. Set `RETRIEVAL_WORKFLOW_ENABLED=false` to restore the
  legacy path without deleting indexes.
- Added independent candidate/rerank/selection/final budgets, request-local BGE-M3 query
  representation reuse, facet-aware parent backfill, typed fail-closed filters, structured
  authority/version ordering and weak/conflict/empty terminal semantics. Unavailable relevance
  remains `None`, never a synthetic zero.
- Added reversible, default-off ColBERT MaxSim, transactionally published RAPTOR generations,
  source-filtered bounded Graph PPR/short paths and all-page hash-addressed ColPali indexing with
  OCR/text fallback. Runtime never downloads optional visual models.
- Added contextual `index_text`/`display_text` migration into a new collection, isolated AB/BA
  benchmark orchestration with corpus/store hash verification, and specialized frontier
  microbenchmarks. Static enlarged funnels/contextual indexing and all frontier channels remain
  default-off because their real-model/domain promotion gates have not been met.

### Added — Retrieval benchmark expansion (`retrieval-benchmark-expansion`)

- Added a local-only named matrix for BM25-only, dense-only, hybrid RRF, hybrid+reranker,
  production legacy, workflow, funnel and contextual variants. Balanced rotations, complete
  requested/effective configuration attestation, isolated stores/caches, stage resource metrics,
  position warnings and quality-latency/resource Pareto sets prevent order or cache artifacts from
  being mistaken for retrieval gains.
- Added atomic `ir_datasets` conversion bundles and a versioned `ir_measures` evaluator for Nano-BEIR
  SciFact/NFCorpus/FiQA plus sampled-local MIRACL-zh. Public quality depth is separated from production
  performance, and official/full-local/sampled-local/synthetic evidence cannot be conflated.
- Final clean four-dataset AB/BA keeps the shared workflow default-on with zero recall loss, higher or
  equal MRR/nDCG, about 57% fewer query embedding forwards and lower warm P95 on every dataset. Public
  results remain distribution-dependent, so sealed deployments should calibrate channels on their own
  private golden set.

### Fixed — MS MARCO benchmark ground truth

- The legacy public benchmark adapter no longer accepts `No Answer Present.` rows or rows without a
  selected passage. It previously assigned the last unrelated passage as ground truth, creating a
  false workflow recall regression and incentivizing worse retrieval. Ten unjudged checked-in cases
  were removed from the supervised quality set; their corpus passages remain available as distractors.
- Added permanent generator and checked-in dataset contract tests, with red→green evidence and a clean
  balanced/AB-BA rerun.

### Fixed — BGE-M3 hybrid-head asset integrity

- The offline BGE-M3 downloader now preserves the repository snapshot and requires the trained
  `sparse_linear.pt` and `colbert_linear.pt` files. A base AutoModel-only directory previously made
  FlagEmbedding randomly initialize both heads in every process, which caused native-sparse RRF
  quality drift. Missing heads now retain deterministic dense retrieval and safely degrade sparse /
  ColBERT instead of indexing random weights.
- Native-sparse benchmark preflight rejects incomplete checkpoints, cache and collection identities
  include the trained-head fingerprint, and adding/replacing the heads therefore requires rebuilding
  the sparse collection. Existing local BGE-M3 users should rerun `scripts/download_bge_m3.py` before
  migration.

### Fixed — CI dependency routing (`ci-index-routing`)

- GitHub-hosted backend, Playwright and API-only Docker jobs now install a frozen, hashed
  dependency export from the official PyPI index without reusing the canonical lock's Aliyun
  artifact URLs. Index environment inputs are isolated, uv is pinned to 0.11.8, and dependency,
  job and Docker-build budgets fail closed with recorded cold/warm timings.
- `[breaking]` A base install is now genuinely torch-less: FlagEmbedding and its CUDA/model stack
  live only in the `local-models` extra. Local BGE-M3 users must install with
  `uv sync --extra local-models`; API-only and dev/CI profiles no longer download that stack.

### Security — Web sanitizer lock (`web-sanitizer-lock-refresh`)

- Updated the locked DOMPurify resolution from 3.4.7 to 3.4.12 within the existing manifest
  range, closing the known production sanitizer advisories without raising the dependency floor.
- The production Docker web builder now consumes the canonical root workspace lock with pinned
  Node/npm and `npm ci`; CI gates registry provenance, production audit, malicious HTML rendering,
  and the builder's actually installed DOMPurify version.
- API-only images retain the versioned `data/profiles` YAML files while continuing to exclude
  runtime databases, so `DOMAIN_PROFILE` no longer silently falls back inside the container.

### Fixed — RAG core correctness (`rag-core-correctness`)

- Structured `retrieval_evidence` and token-budgeted `generation_evidence` now keep
  thinking, fast, grounding, confidence and REST sources aligned; untrusted evidence
  is bounded, sanitized and safely delimited in generate and grade prompts.
- Markdown heading parsing now restores the nearest legal parent across heading-level
  rises, drops and skips; Graph relations use `(id, source)` identity with transactional
  v1→v2 migration so identical relations from different sources coexist. Before the
  first migration, SQLite backup creates a v1 rollback image; with the service stopped,
  restore it using `scripts/restore_graph_v1_backup.py` (v2 observation-window writes
  are intentionally absent after rollback).
- Raw reranker logits now use a stable sigmoid while unavailable relevance signals stay
  `None` and reweight surviving signals instead of injecting synthetic zero/neutral scores.
- Request-scoped `shared_state` is reset symmetrically for sync/async invoke and stream;
  explicit empty history clears checkpoint history, and callers cannot inject producer-owned
  evidence, source, score or memory keys into a new request.
- Evidence consumers now rebuild bounded strict-msgpack-safe copies before checkpoint or
  generation, so nested unsupported values degrade locally instead of escaping the hot path.
- `[breaking]` Effective embedding defaults are provider-aware: local uses BGE-M3/1024
  with native sparse enabled; API-only remains DashScope `text-embedding-v3`/512.
  Custom local models no longer inherit the BGE-M3 path/dimension/sparse defaults: dimension
  is mandatory, native sparse is rejected, and registry/health/migration record the actual
  loaded model source.
  Existing collections without a matching model/dimension/sparse registry record are
  blocked for reads and writes and reported degraded. Rebuild into a new collection with
  `scripts/migrate_embedding_collection.py`, validate, then switch `COLLECTION_NAME`;
  retain the old collection and its explicit embedding settings for rollback.
- Runtime health and startup logs expose a secret-free configuration fingerprint;
  `MILVUS_DB_URI` now takes precedence over the legacy `MILVUS_URI`.
- Retrieval benchmarks now run three repetitions, report median/worst quality plus warm
  P50/P95, and fail closed against schema/config/dataset/corpus/embedding-validated baselines
  tracked in `data/benchmark/baselines/`; only `--update-baseline` can replace a baseline.
- REST source scores preserve nullable/true-zero semantics, while the UI displays the closed
  probability interval `[0,1]` as `0.0%` through `100.0%` and hides unavailable scores.

### Added — GraphRAG retrieval leg (`graphrag`)

A knowledge-graph retrieval leg (LightRAG-inspired) joins dense + sparse as the
hybrid retriever's third RRF leg. At ingestion time the local Qwen3:14b extracts
entities/relations into a SQLite graph store; at query time a dual-level
retriever (low-level entity ANN + high-level 1-hop relation traversal) feeds
graph hits into RRF. Targets multi-hop reasoning gaps (症状→故障件→排故程序)
that flat chunk retrieval cannot bridge. See `docs/specs/graphrag/`.

- **Default off** (`GRAPH_RAG_ENABLED=false`): when disabled the graph leg is
  never invoked and RRF normalisation excludes `graph_weight`, so behaviour is
  byte-for-byte identical to the pre-graph implementation (REQ-GR-008).
- **Air-gapped**: extraction uses the shared Qwen3 singleton + BGE embeddings,
  zero external API (REQ-GR-006).
- **Graceful degradation**: extraction/retrieval failures return empty and never
  block the main path (REQ-GR-003); filter_expr propagates to the graph leg
  (F-01); COW matrix concurrency (F-02); cold-start matrix rebuild (F-05);
  injection-defended extraction prompt (F-03).
- **Domain-adaptive**: entity/relation type seeds come from `DomainProfile`
  (aviation_phm profile seeds PHM types), no domain literals in source
  (REQ-GR-009).

New env: `GRAPH_RAG_ENABLED`, `GRAPH_RAG_WEIGHT`, `GRAPH_RAG_TOP_K`,
`GRAPH_RAG_EXTRACT_TEMPERATURE`, `GRAPH_RAG_MAX_CHUNKS_PER_DOC`. New modules:
`documents/graph_store.py`, `documents/graph_extractor.py`,
`core/retrieval/graph_retriever.py`. `DomainProfile` gains optional
`entity_types` / `relation_types` fields (backward compatible).

### Added — Retrieval backend modernization (`retrieval-backend-modernization`)

[breaking] Upgrades the embedding model from BGE-small-zh-v1.5 (2023, 512d) to
BGE-M3 (dense 1024d + sparse lexical_weights from a single forward), replaces
the self-implemented in-memory BM25 with Milvus native sparse retrieval, and
adds late chunking for global-context-aware chunk embeddings. See
`docs/specs/retrieval-backend-modernization/`.

- `[breaking]` **BGE-M3 default embedding** (Stage A): `EMBEDDING_MODEL` default
  → `BAAI/bge-m3`, `EMBEDDING_DIMENSION` → `1024`. Rebuild the Milvus collection
  after switching (`scripts/download_bge_m3.py` fetches the model; the schema dim
  change is detected by embedding_registry). `EMBEDDING_PROVIDER=api` (DashScope)
  is unaffected. To revert: set `EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5` +
  `EMBEDDING_DIMENSION=512` + `MILVUS_SPARSE_INDEX=false`.
- **Milvus native sparse search** (Stage B): the collection gains a
  `SPARSE_FLOAT_VECTOR` field + `SPARSE_INVERTED_INDEX`; the sparse retrieval leg
  uses `BGE-M3 lexical_weights` via Milvus `sparse_search` instead of BM25.
  `MILVUS_SPARSE_INDEX=false` reverts to BM25 (code retained). Filter goes through
  `search(filter=)` — a first-class param (NOT `hybrid_search`'s top-level filter,
  which pymilvus 2.5.18 silently drops; F-01).
- **GraphRAG embedding migration** (Stage C): entity vectors are persisted BLOBs;
  after the model switch run `scripts/rebuild_graph_embeddings.py` to re-embed all
  entities to 1024d (the dim-mismatch guard degrades the graph leg to empty until
  migration runs — never crashes; F-03).
- **Late chunking** (Stage D): large parent sections are embedded whole (token-level
  `last_hidden_state`), then mean-pooled per chunk span so each chunk carries global
  section context. Dense uses late pooling; sparse stays per-chunk (F-05).
  `LATE_CHUNKING_ENABLED=false` reverts to per-chunk embed.

New env: `MILVUS_SPARSE_INDEX`, `BGE_M3_USE_FP16`, `BGE_M3_MAX_LENGTH`,
`BGE_M3_DEVICE`, `BGE_M3_FLASH_ATTENTION`, `LATE_CHUNKING_ENABLED`,
`LATE_CHUNKING_MIN_TOKENS`, `INGEST_EMBEDDING_CONCURRENCY`. New modules:
`models/bge_m3_embeddings.py`, `scripts/download_bge_m3.py`,
`scripts/rebuild_graph_embeddings.py`. New dep: `FlagEmbedding` (local-models extra).
Adversarial review: 2 Critical + 5 High findings all closed
(`docs/specs/retrieval-backend-modernization/review/`).

### Fixed — Security & data-loss audit (Stage 1) (`audit-stage1`)

Five Critical/High bugs from the 2026-07 full-repo adversarial audit. See
`docs/specs/bugfix-2026-07-stage1/`.

- `[breaking]` **Admin auth gating** (B2): `GET /api/admin/eval/runs`,
  `/eval/runs/{run_id}`, `/eval/candidates`, `/retrieval-misses`, and the
  feedback endpoints `/stats/summary`, `/escalations/pending`,
  `POST /escalations/{id}/resolve` are now gated by `require_admin` — they
  were previously open, inconsistent with the already-gated `/inferences`
  endpoints. `resolve_escalation` (state-mutating) was fully unauthenticated.
  *Migration*: set `ADMIN_API_KEY` (production MUST) or call from loopback
  (local dev). Anonymous callers now receive 401/403.
- **Path traversal hardening** (B1): `eval_run_detail`'s `run_id` is now
  validated against `^[A-Za-z0-9_-]+$` plus an `is_relative_to` containment
  check before any filesystem read (defence-in-depth; malformed ids now 400).
- **Exception-text disclosure** (B3): SSE error frames, `HTTPException(500)`
  responses, and the error-handler middleware no longer forward `str(e)` to
  clients (which could include internal paths/DB URIs). A generic message is
  returned; the full detail is logged server-side with `trace_id`.
- **Circuit-breaker `success_threshold`** (B4): the HALF_OPEN→CLOSED transition
  compared against a cumulative success counter (never reset), so after warmup
  a single half-open success closed the circuit — defeating
  `success_threshold > 1`. Now tracks a dedicated `_half_open_successes` window
  reset on every transition.
- **Golden-case data loss** (B5): `append_cases` wrote a fresh top-level
  `cases:` key on every promotion; PyYAML `safe_load` keeps only the last
  duplicate key, so previously-promoted golden cases were silently lost. Now
  rewrites the file with a single `cases:` key, preserving all cases.

### Fixed — Concurrency & correctness audit (Stage 2) (`audit-stage2`)

Three Medium bugs from the 2026-07 audit. See `docs/specs/bugfix-2026-07-stage2/`.

- **time-decay pipeline order** (B6): the hybrid retriever ran
  `RRF → rerank → time_decay → MMR`, contradicting the `time_decay.py`
  docstring ("AFTER RRF fusion but BEFORE reranking/MMR"). Because MMR blends
  on `rerank_score`, the decayed `score` never reached the ranking signal when
  the reranker was on — time-decay had no ranking effect in the premium config.
  Reordered to `RRF → time_decay → rerank → MMR` (sync + async paths).
- **BM25 singleton concurrency** (B7): the BM25 retriever mutated three parallel
  lists in place (`add_documents`/`remove_by_source`) while `retrieve` iterated
  them with no lock; under concurrent indexing + query (BackgroundTasks vs
  executor) a reader could observe a half-updated index. Added an `RLock`;
  mutations are guarded and `retrieve` snapshots the index before iterating.
- **EscalationManager shared-DB lock** (B8): `EscalationManager` shares
  `agent_memory.db` with `MemoryStore`/`FeedbackCollector` (which lock for this)
  but had no lock — concurrent writes raised `database is locked`. Added an
  `RLock` + `_locked()` mirroring `FeedbackCollector`.

### Fixed — DoS hardening & Low sweep (Stage 3) (`audit-stage3`)

DoS hardening (B9/B10) and Low-severity cleanup (B11/B12). See
`docs/specs/bugfix-2026-07-stage3/`.

- **Unbounded `limit`** (B9): list/history endpoints (`/chat/history`,
  `/sessions`, `/admin/eval/runs`, `/admin/retrieval-misses`, `/documents`)
  accepted `?limit=1e8` and materialized it into memory. Added `Query(le=...)`
  caps (200/500); over-large values now return 422.
- **Upload size cap** (B10): uploads were read fully into memory with no bound.
  Added `MAX_UPLOAD_BYTES` (env, default 50 MB); oversize uploads return 413
  before the body is read (Content-Length pre-check + post-read backstop).
- **Bare-filename db crash** (B11): `InferenceStore` / `EmbeddingRegistry`
  crashed on a bare-filename `db_path` (`os.makedirs("")` → FileNotFoundError).
  Added the `or "."` guard the sibling stores already use.
- **Low sweep** (B12): `hallucination_score` rationale now uses the `judged`
  denominator (matching the score, with an "无法判定" suffix); graph
  fingerprint-drift now sets `degraded=True` so admin health surfaces model
  drift; `get_feedback_collector` uses double-checked locking to prevent a
  duplicate-instance connection leak on concurrent first requests.

### Changed — Milvus collection default renamed `[breaking]` (`collection-rename`)

`[breaking]` The default `COLLECTION_NAME` changed from `t_collection01` to
`rag_knowledge_base` — the old name was a placeholder (`t_` prefix, generic
`collection01`) with no project identity; the new name self-documents what the
collection holds (the RAG knowledge base) and aligns with the `rag-project`
package name.

- **What changed**: the code default in `utils/env_utils.py` +
  `documents/milvus_db.py`, plus all templates/docs (`.env.example`,
  `deploy.sh` incl. the offline `${COLLECTION_NAME:-...}` fallback, `README.md`,
  `docs/API.md`, `docs/technical_report.md`).
- **Why**: a persistent identifier should be formal and self-describing, not a
  scaffold artifact.
- **How to migrate**: existing deployments that already have vectors under
  `t_collection01` should **either** set `COLLECTION_NAME=t_collection01` in
  their `.env` (keeps the existing collection, zero data movement), **or**
  accept the new default (starts an empty `rag_knowledge_base` collection and
  re-import documents). A fresh deployment needs no action.

### Added — API-only deploy capability (`api-only-deploy`)

A new deployment profile ships a `< 4 GB` Docker image with **zero PyTorch**,
where all inference (LLM + embeddings) goes through Aliyun DashScope APIs and
the reranker is disabled. The capability is delivered inside the **unified
codebase** via an `EMBEDDING_PROVIDER` toggle — no long-lived fork.

- `EMBEDDING_PROVIDER` (auto|local|api, default `auto`): dispatches the
  embedding singleton. `auto` picks `local` when torch is importable, else `api`.
- New `models/dashscope_embeddings.py` — `DashScopeEmbeddings` implements the
  LangChain `Embeddings` interface over the DashScope native API (httpx, no SDK,
  no torch). Uses `text_type` query/document distinction (a quality feature the
  OpenAI-compatible mode drops); chunks to ≤10 texts/request with `text_index`
  reassembly; echoes the response dimension to fail fast on mismatch; retries
  transient HTTP errors, raises on exhaustion (never a zero vector).
- New `DASHSCOPE_API_KEY`, `DASHSCOPE_BASE_URL`, `EMBEDDING_PROVIDER` env vars.
- `get_embeddings()` unified entry point; `get_local_embeddings` kept as an alias.

### Changed — embedding dependency split `[breaking]` (`api-only-deploy`)

`[breaking]` The torch-coupled embedding/reranker stack is **no longer
installed by a bare `uv sync`**. `torch`, `sentence-transformers`,
`transformers`, and `langchain-huggingface` move into a new `local-models`
optional-dependency extra; a new empty `api-only` extra names the API-only
install profile.

- **What changed**: a bare install (or `--extra api-only`) now produces a
  torch-less environment where `EMBEDDING_PROVIDER` auto-resolves to the
  DashScope API. `deploy.sh` (bare-metal) and CI now install
  `--extra local-models` so local inference is unchanged.
- **Why**: a `< 4 GB` image is impossible with torch in base deps
  (~3.8 GB torch/CUDA + ~2.3 GB reranker weights + ~9.3 GB LLM weights).
- **How to migrate**:
  - Local-inference / GPU deploys: `uv sync --extra ocr --extra local-models`
    (deploy.sh and CI already updated). Behaviour with torch installed is
    unchanged (`EMBEDDING_PROVIDER` defaults to `local`).
  - API-only deploys: `uv sync --extra api-only` (or a bare sync) + the
    `Dockerfile` (multi-stage). Set `DASHSCOPE_API_KEY` / `OPENAI_API_KEY` /
    `ADMIN_API_KEY` at runtime — they are never baked into the image.
- **Security note**: the embedding API sends document text to DashScope; the
  input guardrail only covers the chat path, so PII compliance for ingestion is
  the operator's responsibility (design §9 / F-12).

### Changed — main pipeline domain-generalization (`domain-generalization`)

`[breaking]` The platform's default pipeline is now **domain-agnostic**. All
aviation/PHM content is confined to the optional `data/profiles/aviation_phm.yaml`
example profile; the main code path, branding, docs, eval golden set, and test
fixtures no longer carry any aviation-specific assumptions. The `DOMAIN_PROFILE`
mechanism (`DomainProfile` + `data/profiles/*.yaml`) is fully retained —
`aviation_phm` remains a loadable example proving the system can embed an
aerospace domain.

- **What changed (breaking)**:
  - **API response metadata**: the key `diagnosis` → `structured_answer`. A new
    sibling key `section_labels` (the active profile's `section_template`)
    accompanies it so the UI renders profile-specific captions instead of
    hardcoded generic labels.
  - **`StructuredAnswer` fields renamed** (positional slots, semantics unchanged):
    `conclusion`→`summary`, `possible_causes`→`details`,
    `troubleshooting_steps`→`steps`, `safety_risks`→`notes`,
    `evidence_sources`→`sources`, `info_gaps`→`gaps`.
  - **`PHMDiagnosis` type alias removed** (backend `api/routers/chat.py` and
    frontend `web/src/stores/chat.ts`).
  - **PII operational-id detection has no built-in domain fallback**. A profile
    that omits `pii_operational_patterns` now yields no operational patterns even
    when `PII_DETECT_OPERATIONAL_IDS=on` (previously it inherited built-in
    aircraft tail-number/MSN regexes). This "default behaviour unchanged"
    conclusion rests on `PII_DETECT_OPERATIONAL_IDS` defaulting to `off` — do
    **not** flip that default without re-reviewing this contract.
  - **`DomainProfile.pii_operational_patterns_declared` field removed** (it
    existed only to gate the legacy fallback).
- **Why**: the platform is domain-adaptive; the main pipeline must not couple to
  any single domain. Field/key names carried diagnosis/medical bias; the PII
  fallback silently propagated aviation behaviour to any new profile that forgot
  to declare the key.
- **How to migrate**:
  - API/frontend consumers reading `metadata.diagnosis` → read
    `metadata.structured_answer`; field accesses `conclusion`/`safety_risks`/etc.
    → `summary`/`notes`/etc. The frontend store + `ChatView` already updated.
  - A third-party domain profile that relied on implicit aircraft tail-number/MSN
    redaction must now **explicitly declare** its `pii_operational_patterns` in
    its YAML (no code change). The bundled `general` (empty) and `aviation_phm`
    (declared) profiles are unaffected.
- Tests added: `tests/unit/test_pii.py::TestOperationalIDsNoBuiltInFallback`
  pins the no-fallback contract; field/key renames pinned by existing
  characterization tests. See `docs/specs/domain-generalization/` for the full
  spec + critic/defender review.

### Changed — reranker default-on + device auto-detect (`reranker-default-on`)

`[breaking]` The cross-encoder reranker is now **enabled by default** and the
embedding/reranker **device defaults to `auto`**. Previously both were opt-in
(`RERANKER_ENABLED=false`, `EMBEDDING_DEVICE=cpu`, `RERANKER_DEVICE=cpu`,
`RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L-6-v2`, `RERANKER_MODEL_PATH=""`).

- **What changed**: `RERANKER_ENABLED` defaults to `true`; the default reranker
  model is `BAAI/bge-reranker-v2-m3` (multilingual, Chinese-capable) loaded from
  the shipped local path `models/local_models/reranker/bge-reranker-v2-m3`
  (air-gapped self-contained — no network download); `EMBEDDING_DEVICE` /
  `RERANKER_DEVICE` default to `auto`, which resolves to `cuda` when the
  installed torch wheel actually ships a kernel for the GPU's compute capability
  (`sm_xx` check, mirroring the e2e skip guard) and silently degrades to `cpu`
  otherwise. The exported device is always a concrete `cuda`/`cpu`, never the
  literal `auto`, so `device=` consumers need no changes.
- **Why**: the reranker is part of the shipped retrieval stack, not an opt-in
  extra — a Chinese-capable cross-encoder measurably improves final ranking
  precision after RRF fusion, and `auto` lets GPU-equipped hosts use it by
  default while CPU-only / air-gapped hosts stay safe. Loading from the local
  path avoids a cold-start network download on offline deploys.
- **How to migrate**: no action required for new deployments. Existing
  deployments keep their current behaviour if a `.env` overrides these vars.
  To opt out, set `RERANKER_ENABLED=false`; to force CPU, set
  `EMBEDDING_DEVICE=cpu` and `RERANKER_DEVICE=cpu`. Note `HybridRetrieverConfig()`
  with no args now defaults to `enable_reranker=True` with a wider candidate
  pool (`dense/sparse_top_k=10`).
- New regression tests pin the defaults (`test_reranker_defaults_on`) and the
  `auto` probe logic across cuda/cpu/degrade branches (`test_auto_device_resolves`).
  Deploy templates (`.env.example`, `deploy.sh` incl. the offline-bundle
  `:-` fallbacks) and docs (README env table/quickstart, API.md admin/config,
  technical report) are updated to match. See
  `docs/specs/reranker-default-on/` for the full spec.

### Fixed — routing & grading defense (`routing-and-grading-defense`)

A general capability question ("你能解决什么问题") was misrouted to knowledge-base
retrieval and answered over 3%-relevance docs — a 5-layer defense-chain failure.
This adds depth-of-defense so any single layer catching the input prevents the
bug. See `docs/specs/routing-and-grading-defense/` (incl. adversarial review).

- **What changed (breaking)**:
  - `[breaking]` **Routing is now confidence-gated**: a `rag_query` classified
    below `LOW_INTENT_THRESHOLD` (default 0.5, env-overridable) falls back to
    `general_chat` instead of entering the graph. The domain-query override
    (`_looks_like_domain_query`) is retained as a stronger signal that still
    forces RAG. Migration: if you relied on low-confidence rag_query reaching
    retrieval, raise classifier confidence or set `LOW_INTENT_THRESHOLD` lower.
  - **Capability/identity detection moved to the domain profile**:
    `_is_identity_capability_query` now reads `capability_keywords` +
    `capability_patterns` from the active `DomainProfile` instead of a hardcoded
    regex list (was `api/routers/chat.py:340-356`). Custom profiles can tune
    which self-referential questions get the canned `identity_response`.
  - **Rerank score threshold (dual sieve)**: the main retrieval path now filters
    docs by `sigmoid(rerank_score) < min_rerank_prob` (absolute floor, default
    0.35) AND batch-internal min-max (`min_rerank_score`, default 0.3). An
    all-weak batch is correctly emptied and pushed to the A/B shunt. The filter
    lives in `RetrieveSkill` (does not pollute the hybrid-retriever cache).
  - **Graph A/B shunt**: when retrieval yields only unusable docs, the generate
    node distinguishes a genuine KB miss (high-confidence → refuse) from a
    misrouted general question (low-confidence → `fallback_general_chat`
    sentinel; the chat router re-runs the `general_chat` LLM path).
  - **`shared_state` plumbing**: `AgentHarness.invoke/ainvoke/astream` accept a
    `shared_state` seed; the chat router injects `intent_confidence`. New keys:
    `intent_confidence`, `intent`, `max_rerank_prob`, `fallback_general_chat`
    (all backward-compatible; missing → None).
  - **Intent prompt + signature**: the intent classification prompt now carries
    an explicit capability/identity rule. The prompt signature
    (`/api/chat/prompt-status`, startup log) aggregates generate + intent
    prompts so edits to either are detectable.
- **Why**: every safety net (identity shortcut, intent classifier, score
  filter, grade node, refuse-on-low-score) either missed the input or was
  disabled by design; the answer was the generate node faithfully producing
  text from 3%-relevance context.
- **How to migrate**: no data migration. Operators tuning routing should set
  `LOW_INTENT_THRESHOLD` via env and watch the `rag_hardcompare_*` golden
  regression cases (they pin genuine rag_query against downgrade).

## [0.1.0] - 2026-06-27

First tagged release. Consolidates the domain-adaptive refactor, the
retrieval/faithfulness/recall quality work, the Chinese retrieval stack, and
the engineering-governance hardening batch. See the linked specs for design +
adversarial-review records.

### Changed — engineering governance hardening (`engineering-governance-optimization`)

A cross-cutting batch of CI / repo-hygiene / test-discipline / tooling fixes,
each driven by an adversarial critic+defender review (7 rounds, see
`docs/specs/engineering-governance-optimization/`).

- **CI gate now fails on test errors**: removed the `|| true` mask on the
  unit+perf step and merged the two duplicate `pytest` invocations into one
  fail-on-error call (verified locally: 462 passed, 0 failures were masked).
- **`backend-nightly` is no longer a dead job**: it was guarded by
  `if: github.event_name == 'schedule'` but the workflow had no schedule
  trigger, so it never ran. Added `workflow_dispatch` + a gated `if` (NOT a
  ternary `runs-on`) so it can be triggered manually; a schedule cron is
  intentionally not added yet (nightly activation is tracked as
  `issue-KNOWN-GAP-1` in `review/tracking.md`).
- **Mandatory nightly-failure alerting**: `backend-nightly` now runs an
  `env-canary` (probes Ollama + the configured model) before tests and opens a
  GitHub Issue on failure, upserting by label (`runner-env-not-ready` vs
  `nightly-regression`) so the alert lands in-repo rather than a single
  author's email. backend-nightly is NOT a PR required-check.
- **Coverage gate (non-blocking baseline)**: `fail_under` lowered from 80 to
  60 = the real baseline (mock-based e2e cannot cover real-LLM paths); CI now
  runs `coverage run` + a separate `coverage report --fail-under=60` step so a
  test failure and a coverage regression surface distinctly.
- **Test hang guards**: the SSE-streaming e2e test and two threading unit
  tests had no timeout; a hung generator / deadlocked thread would block CI
  until the 6h ceiling. SSE now consumes on a daemon thread with
  `Event.wait(30)`; the joins use `timeout=10` + `assert not is_alive()`.
- **Benchmark gate bounded**: the per-PR retrieval benchmark step (cold-ingests
  the corpus into Milvus Lite) now has `timeout-minutes: 5`. Kept on the PR
  (not demoted to nightly) — it is the only PR step exercising the real
  retrieval stack.
- **chat.py metadata dedup**: extracted `_build_metadata()` to consolidate 6
  near-identical per-route metadata dicts across `chat()` and `chat_stream()`.
  Behavior-preserving; characterization tests pin trace_id / prompt_profile /
  route / confidence_level / refused.
- **Repo slimmed**: `git filter-repo` purged `web/node_modules/`,
  `models/local_models/`, `data/*.db`, and historical `uv.lock` from git
  history — `.git` went from 4.2 GB to ~2.5 MB. The 92 MB embedding
  `safetensors` is now downloaded by `deploy.sh` on first run (it was already
  gitignored at HEAD).
- **mypy + eslint enablement (non-blocking)**: mypy added with a conservative
  `exclude` list and a `continue-on-error` CI step; eslint v9 flat config added
  for `web/` with `eslint-plugin-vue` + `typescript-eslint`, and the broken
  `lint` script (`--ext` is removed in v9) fixed. Both report-only for now.
- **time.sleep(20) → poll**: the script-style tests/api + tests/integration
  tests now poll document status until indexed/failed instead of a fixed 20 s
  sleep.
- **KNOWN-GAP-1**: real-backend HTTP full-chain regression (upload→chat→
  stream→session→hybrid retrieval) is still not exercised in CI; it needs a
  uvicorn + Milvus warmup step on the self-hosted runner. Registered as an
  open backlog item with explicit Stage-2 acceptance criteria.

### Changed — all-domain completion (`domain-adaptive-completion`)

The platform is now domain-agnostic by default. The domain-adaptive
infrastructure (DomainProfile loader + `data/profiles/*.yaml`) already existed;
this stage removes the residual aviation coupling in defaults, identifiers,
the public API contract, docs, and the frontend. Aviation PHM remains fully
supported as an opt-in profile.

- **[breaking] default domain profile is now `general`**: `DOMAIN_PROFILE` no
  longer defaults to `aviation_phm`. A fresh deployment is domain-agnostic.
  Aviation PHM deployments MUST set `DOMAIN_PROFILE=aviation_phm` in `.env`
  to preserve previous behaviour (set `profile_suffix: diagnosis_v1`, which
  the profile already declares, keeps `metadata.prompt_profile=phm_diagnosis_v1`).
- **[breaking] `PHMDiagnosis` → `StructuredAnswer`**: the public API/TS type
  for structured answers is renamed to be domain-neutral. A `PHMDiagnosis =
  StructuredAnswer` alias is kept for backward compatibility (response shape is
  unchanged). `docs/API.md` updated accordingly.
- **[breaking] `core/prompts/aircraft_prompts.py` → `core/prompts/profile_prompts.py`**:
  the prompt-source module is renamed. Internal importers updated; the old
  module is removed (no external consumers known). Migrate by updating the
  import path; `PHM_IDENTITY_RESPONSE` is renamed to `IDENTITY_RESPONSE`.
- **residual aviation hardcoding removed**: the retrieve-skill query-transform
  heuristics (`_ATA_RE`/`_FAULT_CODE_RE`/`_SYMPTOM_RE`/`_DIAG_RE`) now read
  `query_anchor_patterns`/`diagnostic_keywords`/`symptom_keywords` from the
  active profile; `core/fast_mode.py` empty-context fallback reads
  `profile.empty_context_message`; the PII operational-id fallback no longer
  leaks aviation tail-number/MSN regex under an explicitly-declared-empty
  profile. Aviation behaviour under `DOMAIN_PROFILE=aviation_phm` is unchanged
  (the patterns moved verbatim into `aviation_phm.yaml`).
- **`_diagnosis_v1` label suffix is now configurable** via `profile_suffix`;
  aviation keeps `phm_diagnosis_v1`, general now emits `general_v1`.
- **startup log** prints the actual active profile instead of a hardcoded
  `PHM Prompt Profile: phm_diagnosis_v1`.
- **frontend** welcome text, quick actions, and profile labels are
  domain-neutral (aviation examples removed from defaults).
- **docs** (README, AGENTS.md family, technical_report, API.md, specs/prompts)
  updated to present the system as an all-domain platform; aviation now appears
  as the first/example domain rather than the product definition.

### Fixed — eval closure metric accuracy (`eval-closure-metric-accuracy`, stage D)

Three metric-truthfulness fixes so Stage 0–C improvements are measurable:
- **context_ids never passed**: EvalRunner._extract_result now extracts chunk ids
  (sha1 of normalised text) from retrieved contexts and passes them to the scorer;
  was always None (the scorer's `retrieved_context_ids` param was declared but never
  fed). Deterministic context precision/recall now works when golden cases carry
  `expected_context_ids`.
- **intent_accuracy was always False**: the graph has no intent node and eval
  bypasses the API router where intent is classified. EvalRunner now classifies
  the query directly via the real intent classifier (`get_intent_classifier`),
  so `intent_accuracy` reflects actual classification instead of a constant empty.
- **judge faithfulness polluted by boilerplate**: the output guardrail appends
  safety disclaimers / structure hints / caveats to the answer; the judge then
  treats them as ungrounded claims → false-unfaithful. The scorer now strips
  known boilerplate before feeding the judge.

### Fixed — generation faithfulness (`generation-quality-faithfulness`, stage C)

faithfulness is the dominant end-to-end eval dimension (weight 0.4). Four fixes:

- **grade yes-default** (top killer): `Grade.binary_score` defaulted to `"yes"`,
  so when the LLM returned an unrecognised JSON key (e.g. `{"score":"no"}`) the
  doc was silently judged relevant and generated over → hallucination. Default
  is now `"no"` (conservative: bias toward re-retrieval, not hallucination);
  `_parse_relevance` extracts from known keys instead of whole-string substring
  match (`{"score":"not relevant"}` no longer mis-read as relevant).
- **agent tool-call fallback**: when the LLM answered directly without a
  tool_call, `tools_condition` routed straight to END, bypassing retrieval /
  grounding / refusal (output guardrail skips non-generate nodes) — an
  unverified-answer hallucination path. AgentSkill now nudges one retry.
- **thinking token budget + truncation detection**: Qwen3 thinking shared
  `max_tokens=4096` between reasoning and content, truncating six-section
  answers mid-【排查步骤】 with no `finish_reason` check. Generation budget is
  now 6144; `finish_reason=="length"` triggers a `/no_think` regeneration; the
  structure guardrail now checks the LAST section (truncation signal), not just
  the first two.
- **refusal no-evidence**: `_should_refuse` returned `False` (pass-through) when
  retrieval returned context with no parseable scores → generated over
  unchecked evidence. Now refuses. (Score-normalisation reverted: it broke the
  "all-low-scores refuse" semantics; the absolute threshold is kept.)

### Added — recall quality + precision (small-to-big) (`recall-quality-hyde-parent-store`, stage B)

- Wired `parent_store` small-to-big retrieval (was dead code: read side ready,
  write side never connected). `markdown_parser._chunk_documents` and
  `documents._split_documents` now tag every chunk with a `parent_id` and store
  the parent section text, so `expand_to_parents` swaps small-chunk hits for
  full-section context at retrieval time — improves both precision (small chunk
  hits the gold id) and generation quality (parent gives full context).
- `_maybe_expand_parents` now defaults ON when chunks carry `parent_id`
  (callers can still opt out via `shared_state["expand_parents"]=False`); old
  indexes without parent_id are a no-op.
- Wired HyDE / multi_query query transforms (were implemented but never
  triggered — `shared_state["query_transform"]` had no producer).
  `RetrieveSkill._decide_transform` picks a transform by heuristic: ATA/fault
  code -> none (precise anchor); diagnostic question -> hyde; short abstract
  symptom -> multi_query. Explicit `shared_state["query_transform"]` overrides.
- Added an LRU cache for query-transform LLM calls so the rewrite loop doesn't
  re-transform the same query.

### Fixed — benchmark source granularity (`recall-quality-hyde-parent-store`, stage B)

- `scripts/prepare_benchmark.py` set `source` to the dataset name ("cmrc2018"),
  so `--dedup-source` collapsed every article into one chunk — a metric artifact,
  not a recall gain. Now uses document-level `source` (`cmrc2018_wiki_{i}`) so
  dedup-source collapses only sibling chunks of the same article. Precision
  numbers measured before this fix were not meaningful.

### Fixed — Chinese retrieval stack (`retrieval-stack-bm25-reranker`, stage A)

- Restored the BM25 sparse retrieval leg for Chinese: `jieba` was never declared
  as a dependency, so `bm25_retriever._tokenize` silently fell back to a regex
  that collapsed whole Chinese sentences into a single token — Chinese queries
  shared zero terms with documents (BM25 score always 0, sparse leg empty,
  hybrid retrieval degraded to dense-only). Declaring `jieba` makes the
  already-written jieba path run; the regex fallback now `log.warning`s instead
  of degrading silently. (REQ-RS-001/002/006)
- `BM25Config.min_token_length` split into `min_token_length_zh=1` /
  `min_token_length_en=2` (script-aware): high-value aviation单字 (泵/阀/轴)
  survive while English single letters are dropped. (REQ-RS-003)
- Measured: CMRC2018 hit_rate 0.5→1.0, recall 0.5→1.0, answer_overlap
  0.835→0.967. (context_precision unchanged at 0.25 — a chunking bottleneck,
  not a ranking problem; deferred to stage B.)

### [breaking] — multilingual reranker (`retrieval-stack-bm25-reranker`, stage A)

- Switched the reranker from the English-only `cross-encoder/ms-marco-MiniLM-L-6-v2`
  to the multilingual `BAAI/bge-reranker-v2-m3`. The English model emitted noise
  logits on Chinese and reordered RRF output worse than chance. `.env` keys
  changed: `RERANKER_MODEL`, `RERANKER_MODEL_PATH`, `RERANKER_BATCH_SIZE` 8→4
  (CPU OOM defence, bge is ~568MB vs ms-marco 90MB). Air-gapped deployments must
  bundle the new model. (REQ-RS-004/005)

### Added — domain-adaptive agent (`domain-adaptive-profile`)

- New `core/prompts/domain_profile.py` `DomainProfile` layer + loader. The agent
  is no longer hardcoded to aviation PHM: prompts, routing keywords, output
  structure, identity text, refusal/empty messages, and the safety disclaimer
  are all sourced from the active domain profile (`data/profiles/<name>.yaml`),
  selected by the `DOMAIN_PROFILE` env var (default `aviation_phm`, preserving
  existing behaviour). (REQ-D-001..007)
- New domain profile `data/profiles/general.yaml` — a domain-agnostic profile
  (neutral prompts, no forced output sections, no domain keyword fast-path) so
  the same codebase serves any knowledge base. Switch with `DOMAIN_PROFILE=general`.
- New E2E coverage tests (`tests/e2e/test_e2e_coverage.py`) and domain-profile
  unit + switch tests (`tests/unit/test_domain_profile.py`,
  `tests/e2e/test_e2e_domain_switch.py`).

### Changed — bugfix-batch-2

- `astream` / `ainvoke_fast` now reset the per-run trace contextvar and emit the
  run summary, matching the other invocation entrypoints (was leaving the
  contextvar pointing at a finished collector). (B1)
- RAG streaming loop guards against non-dict stream events so a list-shaped
  payload no longer aborts generation mid-stream. (B2)
- RAG streaming `done` event now carries `confidence` / `confidence_level` /
  `refused`, matching the non-streaming response. (B4)
- `fast_generate_stream` empty-corpus `done.full_response` now carries the
  empty-corpus message (was an empty string). (B5)
- Document upload temp path is now the module-level `UPLOAD_TMP_DIR` attribute
  (was hardcoded `/tmp`), redirectable by the test fixture. (B6)
- Orphaned `processing` registry rows are recovered to `failed` before blocking
  re-upload, so a dead background worker no longer wedges documents. (B7)
- Degraded-response metadata now includes `route="degraded"` (parity with the
  eval capture and other routes). (B8)

### [security] — checkpoint serde compatibility (`checkpoint-serde-compat`)

- Closed CVE-2025-64439 (langgraph-checkpoint `JsonPlusSerializer` json-mode
  deserialisation RCE, CVSS 7.4), CVE-2025-67644 (checkpointer SQL injection),
  and CVE-2026-27794 (cache-layer RCE) by aligning `langgraph-checkpoint-sqlite`
  2.0.10 → 3.1.0 (which restricts json-mode deserialisation to an allow-list and
  uses `dumps_typed`/`json.dumps`). `langgraph-checkpoint` stays on 4.1.x.
  (REQ-CS-004)
- Forced strict msgpack deserialisation (`_enable_strict_msgpack_deserialization`
  in the orchestrator) so the msgpack path is no longer permissive by default —
  closes the remaining unregistered-type RCE surface. (F-CS-06)
- Pinned `aiosqlite<1.0` (it was a transitive dependency with no upper bound);
  the async saver relies on aiosqlite's private `_thread` attribute for liveness
  checks, which a 1.0 refactor could remove. (F-CS-06)

### Fixed — checkpoint serde compatibility (`checkpoint-serde-compat`)

- Resolved an `AttributeError: 'JsonPlusSerializer' object has no attribute
  'dumps'` that made every thinking-mode `invoke()`/`ainvoke()` (and thus the
  whole end-to-end eval, 15/15 cases) fail: `langgraph-checkpoint-sqlite 2.0.10`
  called the removed `.dumps()`/`.loads()` API. The two prior monkeypatches
  (import-time `_patch_jsonplus_serde_compat` + the `astart()` `is_alive`/dumps
  shim) are removed now that 3.x uses `dumps_typed`/`loads_typed` + `json`.
  (REQ-CS-001/002/007)
- `HarnessConfig.checkpoint_path` now resolves via `field(default_factory=...)`
  backed by a module-level `DEFAULT_CHECKPOINT_PATH`, so `tests/conftest.py
  tmp_data_dir` can redirect it (was a hardcoded dataclass default that ignored
  monkeypatch — AGENTS.md §10 persistence contract).
- `langgraph-checkpoint-sqlite 3.x` brings a new transitive dependency
  `sqlite-vec` (native C extension); offline/air-gapped deployments must bundle
  this wheel. (F-CS-04)

### [breaking] — checkpoint serde compatibility (`checkpoint-serde-compat`)

- Session checkpoints (`data/checkpoints.db`) are **not readable across the
  2.x↔3.x boundary**: the new `writes.idx`/delta semantics differ. After
  upgrading, **existing sessions cannot resume their context** (users must start
  a new session — a functional downgrade, not data corruption). Back up
  `data/checkpoints.db` before switching and delete it on first run with 3.x.
  (F-CS-05/07)

### [breaking] — domain-adaptive agent (`domain-adaptive-profile`)

- `metadata.prompt_profile` values are now derived from the active domain
  profile's `profile_label` (`<label>_diagnosis_v1` etc.). Under the default
  `aviation_phm` profile the label is `phm`, so existing values
  (`phm_diagnosis_v1`, `phm_fast_v1`, `phm_general_v1`, `phm_identity_v1`) are
  unchanged. Switching to a different profile changes these labels. **Migration:**
  none required for the default profile; consumers that hard-match `phm_*`
  should match the `profile_label` instead.
- New env var `DOMAIN_PROFILE` (default `aviation_phm`).

### Changed — bugfix-batch-1 (post adversarial review)

Architecture & contracts:
- Skills are directory-only (`agent/skills/<name>/skill.py`); the legacy flat
  `*_skill.py` shims have been removed. (F15)
- `api.main` exposes an `create_app()` factory; the module-level `app` is now
  factory-built. (F16)
- `LLMJudge` exposes public `entail`/`aentail`; the grounding guardrail no
  longer reaches into the underscore-private methods. (F17)
- Hybrid retriever cache helpers (`_cache_key_for`/`_cache_get`/`_cache_put`)
  centralise version folding + deepcopy so the sync/async retrieve paths cannot
  drift. (F19)

Correctness:
- BM25 read path now consumes the shared `get_bm25_retriever()` singleton (it
  previously built a private instance that never saw document mutations), and
  document add/remove bumps a retrieval-cache version so stale results are not
  served. (F01)
- `_get_doc_id` hashes the full page content (was first 500 chars), so chunks
  sharing a long header are no longer collapsed in RRF. (F18)
- `grade` conditional-edge path logs an error if state is produced on either
  loss channel (before-hook increment or skill `state_updates`), instead of
  silently dropping it. (F02)
- Removed a duplicate `from utils.log_utils import log` in `agent/context/state.py`. (F04)

Security:
- Admin auth compares the key via `hmac.compare_digest` (no length oracle), and
  `api.main` lifespan refuses to start in a production-unsafe config (no
  `ADMIN_API_KEY` + default CORS + not under `PYTEST_RUN`). (F05)
- `ExternalAPIToolsServer.http_get` disables redirects and verifies the
  post-connect peer IP against the resolved public set, closing the SSRF
  TOCTOU + redirect-follow window. (F06)
- Chinese prompt-injection patterns added to `INJECTION_PATTERNS`. (F07)
- PII detection tiers: human PII (incl. passport) detected by default; aircraft
  operational IDs (tail number, MSN) are NOT PII by default (gated behind
  `PII_DETECT_OPERATIONAL_IDS`); an opt-in `PII_LLM_PASS` reuses the judge
  circuit breaker and degrades to regex-only when unavailable. (F08)
- Calculator switched from `eval()` to an AST whitelist; `abs`/`pow`/`min`/
  `max`/`round` now work and injection attempts are rejected. (F09)
- PII redaction composes with ESCALATE (a hallucinated answer containing PII
  stays ESCALATE *and* is redacted on the served message), instead of
  pre-empting the escalation. (F10)

Concurrency / performance:
- Hybrid retriever's parallel executor is instance-scoped with configurable
  `RETRIEVAL_PARALLEL_WORKERS` (default 4) and shut down in `close()` (wired
  into lifespan shutdown). (F11)
- Sync `invoke()`/`stream()` serialised by a process lock so the shared sync
  SQLite checkpointer is not written concurrently across threads. (F12)
- Retrieval cache deepcopy cost benchmarked (`tests/perf/`). (F13)
- Per-run trace isolation on the singleton harness guarded by a concurrent
  test. (F14)

Dependencies / release:
- `paddlepaddle`/`paddleocr` moved to an optional `[ocr]` extra; `deploy.sh`
  installs it so the offline bundle retains OCR. (F20)
- LangChain/LangGraph pinned with compatible upper bounds. (F21)
- `.gitattributes` routes new model files (`.safetensors`/`.bin`/...) through
  Git LFS; the existing tracked `model.safetensors` is NOT migrated (would
  rewrite history). (F22)
- `CHANGELOG.md`, ruff config, and pre-commit hook added. (F23)

### Testing
- New unit/perf/e2e tests covering every finding above.
- `requires_ollama`/`requires_backend` markers registered; live-Ollama skill
  tests are skipped by default.
- `testpaths` extended to include `tests/perf`.
