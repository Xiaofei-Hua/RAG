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
