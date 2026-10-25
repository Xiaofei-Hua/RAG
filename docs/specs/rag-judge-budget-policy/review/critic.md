# Critic Report — rag-judge-budget-policy

**Review target**: `docs/specs/rag-judge-budget-policy/{requirements,design,tasks}.md` v1
**Review mode**: 完整critic；模型工厂、judge/缓存热路径及实验归因
**Review date**: 2026-10-25

## Summary

- Critical: 0
- High: 1
- Medium: 1
- Low: 0
- Conclusion: 预算序列化及独立judge-none路线合理，但须先修订F-01的实际预算缓存身份；F-02补齐预算语义诊断及精确QA协议后再作真实准入裁决。未批准默认启用。本critic未运行测试或模型，仅写本报告。

核对范围包括两工厂、现有bind_task_policy、judge两条调用/缓存路径、项目定向回归、本机锁定LangChain/OpenAI SDK源码，以及历史工作区f78fead。judge声明集、NLI提示、解析器与重试的现状作为受控不变量保留，不把尚未复现的entailed解析故障扩为本轮修复。

## Findings

### F-01 — Judge缓存只区分预算开关，未区分真正生效的预算值

**Label**: issue (blocking, must-fix)

- **id**: F-01
- **severity**: High。依据critic §2“缓存失效/配置边界未覆盖”，且触及judge评估热路径。新修复使预算值真正影响模型响应，缓存却只按布尔策略标签区分，属于本次变化直接引入的响应身份边界；不是要求通用签名设施。
- **location**: `docs/specs/rag-judge-budget-policy/design.md:11-13,21`；`agent/eval/judge.py:353-359,386-449`；`models/llm_models.py:63-67,238-264`。对应REQ-001/003、根AGENTS缓存/不可用语义及core §3 judge降级边界。
- **symptom**: 开启budget兼容，在一个较小有效上限下对prompt P调用judge，返回被截断的JSON或空正文。现有_ask/_aask会将原始文本写进SQLite缓存。随后按规范重启/reset，并把judge预算提高到4096，judge-none/budget-compat开关与模型仍不变。v1两个布尔标签产生同一命名空间，_cache.get在模型调用前返回旧文本，仍无法解析为判定，甚至根本没有以新预算重评。相反方向改变上限也会复用不同预算的旧答案。
- **impact**: 用户调整已生效预算不能改善旧未知判定；实验若复用该缓存路径，会把旧预算结果当新策略输出。无需发生模型错误即可触发：相同prompt/model、同flags、不同实际cap就是现有缓存键冲突。
- **root_cause**: v1将“是否开启兼容”当成完整预算策略身份，漏掉被该开关首次可靠执行的直接配置值。
- **recommendation**: 修改design.md:21：开启有效预算策略时，命名空间至少附带本专用judge实际使用的输出上限。配置与cache身份在judge实例构建时由同一来源冻结，供create_custom_llm和sync/async cache调用共用；若有显式provider覆盖，应反映最终有效值。保留公开model_name字段与原cache存储接口，不另建通用哈希/签名或改变缓存空正文的既有语义。
- **verification**: 同一个临时cache路径先以小cap收到截断文本，再构建大cap judge且flags不变：第二配置必须发生HTTP并返回新结果，第三次相同大cap必须cache hit。覆盖sync/async及预算开关/J开关变化；失败解析仍None、不变false或0；policy与模型配置不可在同一实例内漂移。
- **status**: open

### F-02 — T/TJ只能隔离judge-none，尚缺预算本身的语义兼容裁决

**Label**: suggestion (blocking before real qualification)

- **id**: F-02
- **severity**: Medium。依据critic §2“实验契约/指标语义欠定义”；本项仅要求收紧冷路径验证与结论范围，不新增线上逻辑，故不适用热路径最低High。
- **location**: `docs/specs/rag-judge-budget-policy/design.md:15,27-35`；REQ-004/005。
- **symptom**: 四次长计数正负控证明8/32上限能生效；随后NLI与Thinking QA均是T/TJ，两臂已经采用有效预算。若有效cap使intent/grade、工具规划或长回答共同被截断，两臂可能同样退步，T/TJ差异看不出它。QA目前只称“原事实、比较、多源题”，未给精确IDs/必要事实与工具/覆盖门槛；Fast的工厂路径也受全局预算开关影响，不能直接沿用预算关闭时的资格。
- **impact**: 可以证明judge-none相对T的效果，却不能据此宣称整个预算+judge组合相对当前策略质量不退；参数正确到达服务与任务正确完成是不同验证。
- **root_cause**: 将参数执行正负控当作预算因素的全部验证，再把T作为唯一语义基线。
- **recommendation**: 在T/TJ主实验前增加有界A→T语义兼容诊断，可复用已捕获control-A冻结请求/原结果作已知基准，复核结构控制、真实工具闭环及较长回答；不要求重跑完整已知失败9A或扩大成全三臂矩阵。首次QA调用前冻结具体case IDs、原文/配置、必需工具行为、正文/引用及coverage门槛；把A旧结果限定为语义诊断，性能仍用同轮T/TJ。如果最终全局启用预算影响已合格Fast组合，须补其预算开启后的定向真实回归，不能沿用不同预算身份的旧资格。
- **verification**: 报告分别给出预算执行、A→T语义诊断、T→TJ核验变化及实际QA结果；失败/空正文/length终态/unknown均保留，不能用平均覆盖掩盖单条退步。新配置资格明确对应数值cap、各控制开关、模型/端点和执行入口。QA的工具配对、原声明集与输出检查保持不变。
- **status**: open

## Serialization and Binder Review

**praise (non-blocking)**: 已核对本机 `langchain_openai/chat_models/base.py`：BaseChatOpenAI在1516-1545合并默认与调用kwargs，ChatOpenAI在3156-3174再规范化预算字段。子类在super完成后转换，能避免在_default_params阶段转换又被父类覆盖；历史f78fead采用同一策略。不能把转换提前到模型构造参数或仅配置静态extra_body。

OpenAI SDK的 `_base_client.py:502-507` 最终把extra_json覆盖到JSON body，因此保留用户明确extra_body.max_tokens优先级符合现有调用语义。对子类跳过旧binder静态max_tokens是必要条件；普通第三方ChatOpenAI旧行为明确不在本轮工厂保证内。预算别名混用时以父类实际合并结果为准，不另发明顺序；HTTP测试应分别验证调用覆盖max_tokens和max_completion_tokens、bind后再调用覆盖、显式extra_body优先。

本轮保证限定于现有本地Chat Completions工厂路径；同步生成直接SDK的6144与async链4096已单列，没有误称统一。非本地端点/false维持原类与请求形状。未发现需要修改模型名、端点识别范围或数值默认预算的理由。

## Judge, Cache, and Test Review

| Item | Assessment |
|---|---|
| 独立judge-none | 设计通过。judge专用T=0实例、独立flag、本地端点限定，不影响agent/planning思考；不能沿用intent/grade的400 fallback。 |
| 重试与取消 | 设计通过。SDK原重试和超时保持；400只走原None/熔断，不追加legacy模型调用。应以实际HTTP数断言，预算已失效时不得进入模型。 |
| 原声明与解析 | 通过。保留来源行、batch=1/并发2及现有supported解析；空/不可解析为None，未知覆盖不当真或假。 |
| 缓存策略 | F-01待补。J/T布尔标签隔离方向正确，还需绑定T实际预算值；新旧策略不得命中，同策略复用。model_name公开字段保持不变。 |
| NLI三轮 | 六类正负配对、72逻辑调用、fresh缓存/进程及AB/BA/AB合理；负例必须false、候选全正确，不能只按JSON格式或正例通过。实际SDK重试单列。 |
| 耗时口径 | 保留逻辑请求及物理尝试数；熔断未发模型、超时或空正文不能冒充快速成功，正文/可评价耗时未知保留None。首轮预热、题目次序及精确案例应随冻结manifest明确。 |
| QA方法 | F-02待补。实际工具路径和来源/覆盖审阅合理，但预算因素兼容与精确QA判据需独立列清。 |
| 单例/状态/存储 | 无新shared_state或持久化位置；配置重启/reset语义保留。judge配置与其cache身份应在同一生命周期固定。 |
| 必要回归 | 两工厂及四入口、JSON/tool绑定、调用覆盖/extra_body、非本地/false、400/空正文/真假、cache同策略/跨策略、None/coverage/取消/PII均已规划；无需修改prompt golden内容。 |
| 安全范围 | 不改提示定界、权限/过滤、上传/外部工具或发布前检查；无需展开新STRIDE工程。 |

## Evidence and Decision Boundary

[Ollama v0.24.0固定源码](https://github.com/ollama/ollama/blob/v0.24.0/openai/openai.go)中ChatCompletionRequest的MaxTokens映射max_tokens，并传给num_predict；该请求结构未列max_completion_tokens。这支持预算字段修复的机制解释。[当前兼容文档](https://docs.ollama.com/api/openai-compatibility)描述reasoning参数，但本机none与有效cap仍须按设计的实际响应验证，不从短耗时推断隐藏计算为零。

**praise (non-blocking)**: 本轮不删除来源核验、不降低真假门槛、不缩短超时，也不借模板矛盾改解析器，因子边界清晰。F-01设计修订后可进入实现；F-02在相关真实调用前冻结。本报告不授予当前9B默认运行态、Stage 3/4或任何策略默认启用资格。


## v2 Design Re-review and NLI Freeze

**Review target**: `design.md` v2；2026-10-25。复核仅涉及设计与既有源码，未运行测试或模型，未读取 Fast 盲留出。

| Finding | v2 disposition | Remaining evidence |
|---|---|---|
| F-01 High | 设计缺口已缓解，允许进入红绿。`:21` 明确实例冻结 J/T 与实际 cap，模型和 cache 同源；预算标签包含数值，8→4096→4096 行为契约明确。 | 两工厂实际 HTTP 与 sync/async cache 回归、同实例不漂移仍待实现。此处不是四列齐全的 `closed`，tracking 保留实施验证。 |
| F-02 Medium | 设计已缓解。`:33` 加入有界 A→T 语义诊断并限定旧 A 用途；Fast 若启 T 必须验证精确组合；`:39` 在首次 QA 调用前冻结精确题目、工具、必要项、相同预热和 c4 失败口径。 | 前置语义诊断及精确 QA manifest/实录仍待完成，不得由 NLI 通过代替。 |

独立核验 defender D-01/D-02 后，v2 `:31` 已固定长计数任务及 `completion_tokens<=cap + length + 未自然完成` 的可判条件；`:23` 明确 J 影响整个 LLMJudge 实例，但离线逆向问句/相关性/context precision 保持关闭且未获资格。此替代处置没有扩大模型实验或改动原提示。

**Implementation admission**: 允许 Stage C 在现有范围内红绿实现；本次无剩余阻塞编码的 Critical/High 设计缺口。必须保留最终父类合并后的转换、显式 provider 参数优先、对子类停用静态 binder 注入、judge 无新增 400 fallback、原 SDK 重试与 None/coverage 语义。两工厂整体预算作用域仍需实测兼容，不能将传参成功等同质量不退。

独立冻结的 `validation/nli-protocol.json` 包含 6 类、12 条同上下文正负配对声明：数值、实体归属、适用条件、比较方向、否定、缺证据。预期标签及理由只供审阅，模型只收到原 `LLMJudge._entail_prompt` 生成的 claim/context；不改当前模板字段冲突或解析器。案例写作没有调用模型，也没有利用 Fast 盲留出内容。

正式 NLI 为 3 轮、T/TJ 顺序 AB/BA/AB、每臂每轮 12 条，共 72 次逻辑调用；public async aentail、c1、每臂新进程/新 cache，9B、general、T=0、cap4096、timeout60s、原 SDK retry1。NLI 不增加额外 judge 预热请求：前置预算/语义诊断已使用同模型，记录 provider load_duration，首个正式请求仍计入。QA 的同等短预热另按自身冻结 manifest 执行。

门槛明确为 TJ 36/36 语义正确（18 true + 18 false）、无未知、覆盖不降；主延迟比较使用每臂全部 36 个真实 HTTP 逻辑请求（含既有 SDK 重试与失败终态），P50 至少降低20%、P95不恶化。未执行/熔断未发 HTTP/意外缓存的可评延迟保持 null，不能删掉或当零拼成加速。逐轮、逐题及双方语义正确子集均附报，不能替代全槽位主指标。12 条内容重复三次不宣称为36条独立内容或通用NLI能力。

**Qualification boundary**: 当前仍未批准任何默认启用、Fast预算迁移、离线其他judge任务或Stage 3/4。NLI全部门槛通过也仅允许进入Thinking QA；QA与混合负载结果才支持后续readiness判断。

已只读复核 defender 随后冻结的 `validation/thinking-qa-protocol.json`：旧3题/19文档、逐题事实/关系/引用与真实工具配对必要项、36个计划QA槽位/12次独立短预热、AB/BA/AB、全部c1后全部c4、原声明集与unknown/coverage=1门槛均已具体化，F-02的首次QA前manifest要求现已满足。其c4仅配置上限，3个不同问题最多实际3并发，协议明确不声称四请求并发；至少4个不同问题的真实并发证据留待后续混合负载。此前已曝光的3题仅为开发QA，不作为新盲留出。未发现新增设计阻断，执行结果仍pending。


## Implementation Review and Budget Controls

**Review date**: 2026-10-25。独立只读核查当前`models/llm_models.py`、`agent/eval/judge.py`、`scripts/control_call_options.py` diff，新增unit/E2E，锁定安装的LangChain父类实现，以及保存红绿日志和四次原始预算响应。未运行测试或模型，未读取Fast新盲留出；仅追加本报告。

**Decision**: 当前业务实现未见新增Critical/High阻断，可继续冻结协议中的有界A→T诊断、NLI及其后续准入流程。F-01的代码和永久回归已落实，但修复commit/最终tracking四列仍待主Agent归档；F-02真实语义/质量资格仍pending。预算控制通过不能替代NLI或Thinking回答通过，更不授予默认启用或Stage 3/4资格。

### Serialization, API, and False Behavior

- `_OllamaChatOpenAI._get_request_payload`先调用super再转换。独立核对安装的父类`base.py:1527,3163-3167`，默认参数与调用kwargs先合并，再规范化为max_completion_tokens；子类最后转换，保留父类既有覆盖顺序，没有在_default_params阶段提前转换。
- 两工厂共同使用`_model_class(config)`；仅已启用策略且http loopback/11434/v1匹配时选子类。false及非本地仍为原ChatOpenAI。同步直接SDK生成不经此工厂，原6144/async4096差异没有被冒称统一。
- binder对子类不再加入旧静态extra_body预算，避免把动态8压回4096；普通直接构造ChatOpenAI仍走既有兼容策略。显式provider extra_body.max_tokens优先保留，新测试从真正httpx请求读取最终11，未被模型32覆盖。调用别名混用沿父类规则，不在本修复另造优先级。
- judge分支只bind none并直接返回，不进入with_fallbacks。原SDK retry/timeout字段继续来自原配置；400走原judge None/熔断，不能追加第二个legacy模型调用。intent/grade/fast的旧BadRequest回退和预算取消边界保留。
- 新`LLMConfig.ollama_token_limit_compat`允许冻结构造时布尔值；新增binder no_think参数用于专用judge的已冻结策略。未改变REST、shared_state或落盘位置。默认flags仍false，公开model_name不附策略标签。显式传给LLMJudge的model_name现在也传入专用工厂，与cache身份同源；正常默认9B路径保持原模型，不能把此同步描述成所有显式override历史行为逐字不变。

### F-01 Implementation Verification

`LLMJudge.__init__`创建独立T=0 LLMConfig并冻结J；cache命名空间取同一配置的T开关和实际max_tokens，模型lazy创建时传同一asdict快照及冻结J。sync/async均只读写`_cache_model_name`。环境在构造后翻转时，judge的实际请求与cache身份仍保持原配置；全关闭保留旧模型命名空间，同策略继续复用。

永久`test_budget_and_policy_are_frozen_and_separate_cached_unknown`覆盖sync/async：同SQLite路径先cap8返回截断文本→None，再cap4096实际HTTP返回true，第三个同cap4096实例命中cache；在lazy建模前把环境T/J翻false仍发原8/4096及none。因此该测试同时证明数值策略隔离与实例不漂移，没有用缓存或把未知算false冒充成功。`test_policy_change_rechecks_same_prompt_then_reuses_own_cache`分别覆盖T/J开关变化。

F-01状态为**implemented; saved regression evidence verified; pending commit/final tracking closure**。此处没有宣称旧未知缓存被删除，原存储空/不可解析文本的语义保持。

### Tests and Verification Limits

| Evidence | What it establishes |
|---|---|
| `policy-red.log`30 failed、`policy-e2e-red.log`34 failed，随后`policy-green.log`80 passed | 实际红绿已留存；两次red集合不同，不比较为同一分母。早期red的未关闭SQLite警告保留，当前fixture统一close。 |
| 新unit的2工厂×4入口×plain/json_mode/tool | 真实序列化后的HTTP带动态bind8、none与原结构化/工具契约；结果仍能解析。不是只mock工厂内部payload函数。 |
| 显式provider11、false/非本地 | 验证provider覆盖与原字段保留；旧普通ChatOpenAI由既有control policy回归补充。当前新增矩阵直接测bind覆盖，不冒称所有调用别名组合都逐一实机验证。 |
| judge sync/async 400 | 1次物理HTTP、返回None，没有新fallback。原预算取消/解析/真假/coverage语义另由既有judge回归保持。 |
| `test_factory_budget_preserves_checked_json_and_sse` | 真正工厂经mock HTTP返回，JSON/SSE仍保留事实引用、清理PII、grounding raw_score=None/judged0，并且只一次HTTP。它不等于真实Thinking工具质量验收。 |
| `judge-regression.log`85 passed | 原judge相关行为的定向回归证据，不能代替本轮72真假NLI人工语义/理由审核。 |

最终完整矩阵及CHANGELOG对opt-in覆盖面扩大的说明仍属于提交/交付检查；本节只确认已保存的80/85定向结果，不将其称作全量通过。

### Raw Budget Control Evidence

独立读取`/tmp/rag-readiness-20261025/budget-controls.json`四条已完成请求/响应，模型9B、T=0、none、同一冻结1至200计数任务：

| Field | Requested cap | Completion tokens | Finish | Assessment |
|---|---:|---:|---|---|
| max_completion_tokens | 8 | 692 | stop | 原字段未限制该长任务响应。 |
| max_completion_tokens | 32 | 692 | stop | 同上，不能把发送的32当成实际cap。 |
| max_tokens | 8 | 8 | length | 任务未自然完成，满足有效cap判据。 |
| max_tokens | 32 | 32 | length | 任务未自然完成，满足有效cap判据。 |

四次结果证实本机提供方预算字段执行。新字段更短响应的时延不作为任务性能收益；A→T控制、真实工具/较长回答兼容、T/TJ真假质量与覆盖仍须独立裁决。

### NLI Runner Protocol Recheck

接受defender D-03 Medium：未发HTTP槽位的模型可评时延不能取本地快速返回开销。已复读当前runner，`latency_ms`只在physical_calls>0时赋elapsed，否则null；原开销另存observed_elapsed_ms。还按冻结协议在计时前调用judge._get_llm，仅完成本地对象构造，不发预热模型请求；每轮仍12条、正式共72逻辑。

聚合时任何未执行/意外cache/熔断未发HTTP槽位仍使主时延资格不可判，不能删除null行凑出分位数；已发HTTP的失败等待及SDK重试均保留。expected_supported只用于结果表，真正请求仍由原claim/context构造，未改模板字段冲突或解析器。rationale与bool矛盾仍需人工判失败，不能仅凭runner的bool exact-match授予语义资格。此次没有新增或执行模型调用。


## v3 Judge-scoped Budget Design Review

**Review date**: 2026-10-25。只读requirements REQ-006、design v3、tasks、当前judge/工厂/隔离策略源码、原QA协议及已保存A/T比较intent请求响应；未运行测试或模型。此次只追加本报告，具体用途开关实现和QA v2文件仍待落地与验证。

**Decision**: v3无新增Critical/High设计阻断，可进入仅LLMJudge构造配置与隔离选项的最小红绿实现。全局T不获运行资格，源码默认继续关闭；NLI、QA及最终readiness各自按原门槛裁决，不从用途收窄直接宣称质量/速度通过。

### Evidence and Scope

已独立核验 `/tmp/rag-readiness-20261025/control-T/report.json`中intent/comparison：HTTP200、completion_tokens4096、finish_reason=length、content为空，随后confidence=None/force_rag=true。旧`/tmp/rag-q35-completeness-20261025/control-A/report.json`同题为正常正文/confidence0.95/force_rag=false。两次捕获messages完全相同，T请求增加有效max_tokens4096；旧A只带max_completion_tokens。旧A仅历史兼容参照，不作同轮性能因果比较。此次有明确预算截断事实，因此保留全局关闭、只在已单独研究的judge用途检验收益有依据；安全降级不能被当作intent语义验收通过。

REQ-006与design:49要求OR发生在LLMJudge自有LLMConfig中：先解析并冻结原全局兼容值，再OR本用途flag，再由同一配置传给create_custom_llm。不能把新flag并入所有LLMConfig默认或通用_model_class判断，否则会重新影响intent/agent/grade/generate/rewrite。现有两工厂、本地loopback端点约束、动态预算覆盖顺序及普通模型默认行为保持；组合(false,false)回旧行为，(true,false)/(false,true)/(true,true)仅在judge的有效策略相同。

### Cache, Isolation, and Regression Boundaries

缓存使用有效compat及实际cap，不引入两个开关来源名称：同模型/同prompt/同cap/同J的两种启用来源应共享语义身份，避免把同一载荷伪装成两个新策略。实例冻结后的配置同时决定模型和cache；构造后env改变不能改变lazy创建请求。本次增加一项常量配置选择，不新增在线模型调用、回退、存储位置或共享状态。

应按design:51落实实际HTTP回归：同进程judge-only=true/global=false时judge发送有效max_tokens，普通get_llm/create_custom_llm仍保持旧max_completion_tokens；global来源与judge-only来源的judge消息及完整模型参数相同；构造后翻env仍保持原实例策略；外部端点、全false、显式model_name传递与8→4096→4096缓存原回归保持。判断隔离应观察HTTP而非只断言配置布尔值。policy_environment新增flag并为未指定实验显式置false，防止其他隔离进程继承用途策略；不需要修改原NLI提示或批量配置。

### NLI Reuse and QA v2 Admission Conditions

允许复用原72次T/TJ NLI结论的理由是judge实际载荷可以相同，不是给配置改名。前提仍为全部计划槽位保留、候选36/36语义及理由正确/无unknown、覆盖和原P50/P95门槛通过，并由HTTP测试证明同一J值下两种开关来源不会改变messages、max_tokens、温度、model、格式或重试策略。布尔标签正确不足以替代理由审阅；此节写入时NLI人工语义审阅尚未完成。若载荷不同或NLI未通过，只能保留结果另立诊断，不允许跳过原准入条件。

QA v2须在首次QA调用前另存，原v1保持未执行记录。原3题/19份原文/逐manual/原声明集/真实工具配对/36槽位/12预热/轮次顺序及全部失败口径不改；配置c4仍最多3个不同请求同时执行，不能改称真实四并发。两臂global=false、judge-only=true，候选唯一差异J=true；应用和judge缓存均fresh，不能拿NLI缓存代替QA核验。其他控制、Fast候选、typed和规划因子继续关闭。

复制协议时除了common_flags，也需把v1的wire_budget_field、reasoning_boundary、arm标签/说明和metrics attribution同步写清“仅judge使用有效预算；其他节点保持旧max_completion_tokens语义”。这是首次QA前的协议一致性落实项，不需要增加模型实验或另加质量门槛。全QA抓包按用途确认隔离，正文、工具、unknown和coverage=1仍按原要求；即使NLI通过，也不能扩到离线answer_relevancy/context_precision、全局预算或Fast预算开启。

F-02的实际全局兼容性限制现已观察并保留，v3提供用途隔离替代路线；不得将其记为全局T已修复或全面通过。此次设计准入不替代实现回归、QA语义和最终提交/默认裁决。


## NLI Manual Semantic Review and Disputed Wording

**Review date**: 2026-10-25。已逐一读取TJ的12种claim/context/rationale全文，并核对全部36槽位的原JSONL、三轮index/arm映射和冻结protocol；结果保存于 `/tmp/rag-readiness-20261025/nli-critic-quality.json`。未运行测试或模型，没有修改原prompt、expected标签或门槛。T全量理由不在本次职责中；只核对其全36槽位执行/时延及争议同题的三条理由作对照，不把自动30/36改称已全部人工通过。

### Observed Results

TJ 36/36原解析布尔正确、18正例true/18负例false、unknown0，36次物理HTTP均200/stop，raw JSON的supported/rationale与汇总一致；三轮各12条完整保留。所有TJ请求都为9B、T0、max_tokens4096且无max_completion_tokens，reasoning_effort=none；响应未见reasoning字段内容，这仅是接口观察，不推断内部计算量为0。输入claim/context及expected与冻结协议全部一致。

T 30/36布尔正确、6 unknown，均36次HTTP，6条length截断全部保留。两臂每槽位恰有1次HTTP，无额外重试或无HTTP缓存槽位；全部原逻辑时延非null。按冻结线性插值独立重算的总体P50/P95为T 17832.1798/43488.0742ms、TJ 584.4787/750.1198ms，达到数值时延门槛；时延不能代替语义准入。12个独立声明重复三次不称36个独立内容。

### Strict Critic Assessment

33槽位的标签和理由无争议：数值、实体归属、20°C原条件、同GB比较方向、禁止/允许和记录未给保修期限均与原文一致。3个`nli_condition_neg`（原JSONL index17/29/65）bool=false正确，但返回相同理由：

> 检索内容明确指出60摄氏度下没有误差界限记录，而声明声称该温度下误差最多为0.3%，这与检索内容矛盾。

原文仅给20°C时误差至多0.3%，并说未提供60°C界限；不能从缺记录逻辑推出60°C实际界限不是0.3%。critic严格读法把最后“与检索内容矛盾”视为将不受支持升级为反证，因此独立严格结果保留 **33/36 semantic、36/36 bool**。争议在支持关系用词强度，不是发现它显式断言实际误差>0.3%或不存在任何实际界限；其他33槽位未发现更实质的事实/归属错误。

### Independent Adjudication and Qualification Boundary

独立defender与主Agent均逐字复核后判这3条按原门槛通过、保留用词过强诊断：完整理由明确限定“没有误差界限记录”，没有反向世界事实断言；原二分类false同时包括矛盾和证据不足，并未要求另输出negative_kind分类。主裁允许在其他原前提成立时进入QA，不要求删除critic严格读法。本报告并列保存两种解释，不把措辞争议藏在布尔全对或时延数字里，也不临时修改冻结要求。

JSON中`pass/semantic_pass/rationale_pass`保留critic严格判断；`adjudicated_semantic_pass`单列主裁与defender最终处理。完整结果为 **33条无争议通过＋3条支持关系措辞诊断，主裁36/36**，所有原理由与index保留，无pending裁决。其通过范围仅为进入另存并冻结的Thinking QA；judge用途HTTP等价回归、QA原声明集/coverage/工具/正文门槛仍必须完成，源码默认false与全局T不合格边界保持。


## Judge-scoped Implementation and QA v2 Recheck

**Review date**: 2026-10-25。只读当前judge/隔离选项实现、unit/E2E全文及保存日志，对比原QA与v2完整JSON；未运行测试或模型。此次仅追加本报告。

**Decision**: 当前未发现新增Critical/High实施阻断；可冻结此实现进入经主裁接受NLI结果之后的QA流程。此结论是用途隔离与协议准入，不是QA正文/工具/coverage已通过，更不授予全局T、离线其他judge任务、默认启用或Stage 3/4资格。

### Implementation and HTTP Evidence

`LLMJudge.__init__`在创建原LLMConfig之后，仅当JUDGE_TOKEN_LIMIT_COMPAT_ENABLED为true时将这个实例的compat置true，随后从同一配置生成budget-compat:<cap>命名空间。它等价于冻结global OR judge-only，未修改通用LLMConfig或_model_class，没有向普通工厂传播用途flag；lazy factory仍以asdict显式传冻结值，J也独立冻结。两种来源相同有效参数使用相同cache身份，不添加开关名字标签。原max_tokens数值、prompt/JSON/parser/SDK重试/timeout/400无fallback及None语义保持。

policy_environment增加judge_token_limit_compat选项，并为未指定该选项的隔离运行明确写false。默认false；这不会因当前NLI的global=true而改变其judge实际载荷，后续QA则明确global=false、judge-only=true。普通节点仍按原配置生成模型。

已读永久回归：

- `test_judge_only_budget_keeps_other_models_and_frozen_scope`覆盖sync/async和local/nonlocal，构造judge后关闭env仍保持实例策略；本地judge实际HTTP为max_tokens+none，普通get_llm为max_completion_tokens且无新reasoning字段；非本地两者保持旧序列化。显式judge model_name=qwen3:14b确实到达实际HTTP，未只改cache标签。
- `test_policy_change_rechecks_same_prompt_then_reuses_own_cache`新增用途flag维度，策略变更实际多1次HTTP，同配置重复命中；原cap8→4096→4096与实例冻结测试继续存在。
- `test_global_and_judge_only_budgets_produce_same_judge_request`在J=true时以不同fresh cache执行两种开关来源，并逐字比较完整HTTP payload相等。初审该用例尚仅覆盖J=true；建议同一测试再参数化J=false/true，直接覆盖原NLI两臂。当前J=false由静态两条binder均返回同一预算子类路径及其他HTTP测试支持，不冒称已有这个完整载荷对照。
- HTTP E2E恢复真实get_llm与create_custom_llm，judge_only=true仍保持Fast实际请求旧预算字段，随后同进程judge发有效max_tokens；JSON/SSE均保留一次Fast生成、PII清理、正文引用与Fast grounding未知。该测试证明工厂/用途隔离，不冒称Thinking全图工具验证。

保存日志独立核验：`judge-scope-red.log`6 failed/39 passed；`judge-scope-green.log`为错误测试路径、no tests ran；`judge-scope-green-final.log`为夹具未恢复真实custom factory导致2 failed/48 passed；修正后的`judge-scope-green-verified.log`为84 passed，3.90s。三份失败/未执行记录均保留，不能把错误命令称为已跑通过，也不把84定向数等同最终全矩阵。

### QA v2 Consistency

独立对比`thinking-qa-protocol.json`与`thinking-qa-protocol-v2.json`：cases、19份corpus及preparation_and_warmup逐字相同；完整schedule在T→Tj、TJ→TjJ标签替换后完全相同。仍是原3题、12场景、36QA/12预热、AB/BA/AB、先全部c1后配置c4（最多3个不同请求实际并发）；不以删失败、加重复题或缓存替代凑出资格。

v2已修wire_budget_field为按judge/other_nodes区分，common_flags只缩小预算作用域，reasoning_boundary与metrics attribution明确候选仅J-none差异；新增actual_budget_audit要求逐请求purpose核对，无法判用途即unknown。原完整声明集/工具配对/质量/coverage=1、失败保留及运行中不得改配置规则均不变。relative说明曾残留一句“Preserve all T failures”，应作为标签文字改为Tj；它不改变前面明确Tj/TjJ的对照或质量要求，不构成阻断。

QA v1保留未执行记录，v2在首调用前单独冻结。经主裁接受的NLI只作为该精确judge配置的前置证据；真正全QA的普通节点旧字段、judge有效预算与none差异仍须实际捕获确认，不能仅从本节测试推定线上所有用途已验收。


## QA Transport Observation — Design Admission

**Review date**: 2026-10-25。独立审阅`design.md:60-66`及原`validation/thinking-qa-protocol-v2.json`；QA尚未开始。本critic没有运行模型/测试，也未改变原36槽位或任何判据。

**Decision**: 无新增Critical/High设计阻断。临时controller/runtime包装可按设计进入本地MockTransport验证，验证通过后才开始既定QA；本条仅准入观测设计，不证明透传实现正确或QA通过。

**praise (non-blocking)**: 原协议已要求逐provider的finish_reason、usage、物理尝试与实际预算；现有`install_public_input_capture`只保存请求体，确实不足以回答截断/空正文的原因。仅在隔离runtime的loopback chat-completions传输层复制原始字节，能够补齐原协议观测，不必改业务模型参数、流格式、SDK重试或调用图。两个臂用同一包装，预热与36 QA顺序/语料/工具/grounding门槛保持原样，不新增模型调用。

实施核验须落实设计已列边界：同步/异步普通响应保留已有body，流式只在原消费者迭代时逐块透传，不提前读完整流；原状态、字节顺序、异常及close/cancel必须原样到达调用方。每次HTTP的purpose在send时捕获并与该次响应关联，不能依完成顺序或后续已退出的operation上下文猜用途。completed与提前关闭/异常partial分开；缺finish、usage、purpose仍标缺失/unknown，不填0、不当完整成功，也不以同一模型默认配置替代逐节点预算审计。

MockTransport用例应覆盖普通JSON、拆分SSE（含usage/finish跨块）、同步/异步、异常/提前关闭和非目标URL不采样，并证明没有预读/额外请求、headers/密钥不入档。QA运行中遇到观测缺失仍保存该槽位及原始partial证据，不删行或中途改模型参数。记录的耗时含采样开销；同样启用不代表两臂开销必然相等，也不能据此宣称无采样生产极限。

原36请求/12warmup、最多3实际并发的配置c4解释、完整声明集coverage=1及无逐项退步均不变。模型输出与最终受检正文仍由原流程发布；本观察不授权跳过原核验、不推论Fast/global预算或离线judge任务资格。


## QA Transport Observation — Implementation Review

**Review date**: 2026-10-25。只读`tests/integration/qa_transport_probe.py`、`run_thinking_qa_probe.py`、`test_qa_transport_probe.py`及保存日志；未运行测试/模型，未改当前QA源码或配置。QA结果仍待完整执行与人工审核。

**Decision**: 原字节透传和调用作用域未见新增Critical/High阻断。下述F-03是复用benchmark的冷路径占位记录问题，主流程已接受聚合阶段的有界替代；不要求中断运行或改写原始数据。

观测在send时冻结purpose、request_budget_start及独立attempt_id，原请求payload与同一次响应放在同记录，反序并发不会按文件行序错配。流包装直接yield原part、收集副本，不提前消费流；原read异常/cancel继续抛给原调用方，close/aclose委托原stream。保存文件异常不补造响应。EOF完整标记与提前close分别保留；依design:68，SDK在[DONE]后主动关闭可使complete_body=false，这仅表示未观察到原流EOF，不能直接等同模型截断或请求失败。finish/DONE/usage需从已捕获字节独立解析，未观察到的字段仍unknown。

controller只替换自己启动的acceptance_runtime入口，调用原runtime.main并保留原public input capture；模型/语料/预热/会话/顺序/重试/工具图沿原runner。native warmup额外记录已有请求的状态/body，不增加预热或重试；HTTP500 body记录解决上一开发实验的观测缺口。目标URL以loopback和既定path限定，未保存headers/密钥。

已读取`qa-observation-red.log`的模块尚不存在导入失败、首次`qa-observation-green.log`的8失败，以及最终`qa-observation-green-verified.log`的10 passed/1.68s。当前10项覆盖同步/异步JSON、流式不预读、正常结束/提前关闭/异常或取消、非目标URL、请求身份与purpose反序完成、native500原body。JSON测试核对完整finish/usage内容，SSE测试核对原chunk透传和关闭行为；实际SSE里finish/usage的解析完整性仍须在正式原始记录汇总核验，不把这10项测试当真实QA成功。

`headers_received_ms`在非stream send中已包含httpx自动读body时间，不应据字段名把它作为精确provider TTFT；本协议继续使用既定受检正文和起止耗时。采样开销包含在实验路径中，不能声称等于无采样生产性能。

### F-03 — 准备失败的旧零耗时占位必须与实际观测计时分离

**issue (non-blocking with accepted alternative)**

- **id**: F-03
- **severity**: Medium。按critic §2欠定义/度量契约问题；只触及隔离benchmark失败记录和后续统计的冷路径，不改变生产热路径分数，故不适用热路径High下限。
- **location**: `scripts/run_acceptance.py:315-327`、`scripts/load_test.py:22-27`；`thinking-qa-protocol-v2.json` preparation failure/metrics规定未执行latency=None。
- **symptom**: 原runner在入库或native预热HTTP500时为每题构造`Sample(False,0,0,None,...)`并标cache=unmeasured；第三参数是latency_ms=0。该触发不是假设，上一轮真实E开发已出现相同native500。若聚合直接取所有slot.latency_ms，未执行会成为零秒请求。
- **impact**: 既定36槽位的可用性与分位数可能误混，把准备失败误作快速完成；不能以未知为0解释收益。原successful-only summary未把这些失败算成功，但后续all-slot汇总仍须正确区分。
- **root_cause**: 复用旧benchmark的数据类要求数值latency，异常分支用0作占位；新QA协议的未执行None语义没有在原raw结构体现。
- **recommendation**: 当前源码冻结，保留原raw零值与cache=unmeasured不重写；正式QA聚合对确属准备失败/未执行的槽位显式标unexecuted，主latency/首正文/生成质量为None，原值放legacy_raw诊断，保留全部3槽及共享预热状态/body。不能对实际开始后失败的请求一概抹掉真实elapsed；它们继续计观察耗时。零占位不进入任何实测P50/P95。
- **verification**: 聚合数据回归覆盖一组native500/3个unmeasured槽：三原index存在、physical measured calls=0、主要计时None、unknown保留且非成功，原0可追溯；另有实际发起后失败样本，确保其真实elapsed不被误归None。该验证在当前冻结运行结束后完成，不为本问题重跑模型。
- **status**: open；父任务已明确采纳上述聚合替代，独立defender裁决、数据归档与验证pending，未宣称closed。


## Stream Arrival Observation — Design Admission

**Review date**: 2026-10-25。只读设计末尾 `design.md:70-76`、既有临时 `tests/integration/qa_transport_probe.py` 和透传回归；本条仅评审新增测量设计，未运行模型或测试。

**Decision**: 无新增 Critical/High 设计阻断，允许在临时 observer 中加入已消费 chunk 的到达记录并执行既定 mock 回归。不得据此提前实现生产分段发布、裁定第 3/4 步资格，或回填已完成实验没有记录的时序。

新增记录从同一请求的 monotonic 起点计算 elapsed，在取得原始 part 后保存 `len(part)` 和累计 byte offset，再立即 yield 原 bytes；不预读下一块、不重新切块、不额外请求，保持已有异常、cancel 与 close 委托。每次已读 chunk 仅增加常数工作和一条记录，额外内存/归档量随 chunk 数线性增加；两臂使用同一观察方式，仍须承认不同输出长度会产生不同采样成本，不能宣称等同无观察的生产极限。

该时刻是消费者实际读到字节的上界，可能包含消费者调度/背压；不是模型 token 生成时刻、网络栈首次收包时刻或内部 queue 时间。非流响应保留整体接收时间，不伪造 token/段落到达。已有 send 时冻结 purpose、attempt_id 与请求预算身份继续复用，不按完成顺序拼配。

离线 SSE 重放应先确定完整事件及正文的段落边界，再用其结束 byte offset 找到首个已包含该事件的 chunk 时间上界；必须区分 byte offset 与 Unicode 字符位置，允许 UTF-8/SSE 事件跨块。同一块内不得均摊时间或臆造 token 时序。关闭/取消只保留已经消费的 chunk；缺完整边界的剩余部分保持不可判，不用 EOF/完整正文缺失推造到达时间。原始 body、complete_body、finish/DONE 的既有区别保持。

设计所列本地回归足够与改动规模匹配：sync/async 首块在第二块读取前已 yield，长度和累计 offset 对实际 bytes 正确，部分关闭/取消仅留下已读取记录，原 bytes/异常/close 不变。后续若新增离线解析器，应直接用拆分中文 UTF-8 和拆分 SSE 事件验证上述映射，不在此扩展通用传输框架。

完整段落提前到达只是潜在等待收益，仍须逐段审核引用、条件、否定、适用范围及最终全文是否成立；源字节段落也不等同通过既有输出检查后可发布的正文。本条不改变原 QA 36 槽、Fast E2 120 计划、模型/预算/重试/质量门槛或用户可见发布路径。实施与真实测量待后续证据，原 F-03 的未执行计时归一化也不因该设计而自动关闭。


## Stream Arrival Observation — Implementation Confirmation

**Review date**: 2026-10-25。只读 `tests/integration/qa_transport_probe.py:31-61,74-125`、对应 mock 回归和保存日志；未运行模型或测试，没有重审 E2 业务实现。

**Decision**: 实现符合已准入设计，无新增 Critical/High。允许在冻结实验中使用该临时观察器；这不授予生产分段发布或第 3/4 步资格。

`Recorder.stream_chunk` 对每个已经读取的原 bytes 记录请求 monotonic 起点后的 elapsed、`len(part)` 与累计 end_byte_offset。sync/async 两个原 append 位置替换为该函数后仍立即 yield 同一 part；没有预读、分片、额外 HTTP、请求参数或异常/close/cancel 处理变化。时间是在本地记录动作期间采集的消费者观察上界，含这段常数工作；不能称为 token 生成时刻或精确网络到达时间。非 stream 已读 body 沿原保存分支，chunk_arrivals 为空，不伪造首块。

保存的 `stream-arrival-red-verified.log` 为 8 failed/3 passed，缺失到达字段使对应 sync/async 和非流断言失败；`stream-arrival-green.log` 为 11 passed/1.79s。读到的回归证明第二块尚未读取时第一块已返回，正常/部分/异常或取消的记录数对应实际已读块，原字节与关闭行为保持，累计值使用中文 UTF-8 字节长度而非字符数，非流列表为空。

该层没有新增 SSE/段落解析器，因此这些测试不证明完整段落时间映射或可发布语义。后续离线重放仍须遵守前述完整 SSE 事件/byte offset 上界、partial 不可判及逐段条件/引用审查；旧实验不补造时序。
