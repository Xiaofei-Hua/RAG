# Design

## Evidence and Research

实际证据与首轮问题见../next-stage-notes.md。完整Fast504还在归档实审；最终报告将用所有504槽，不拿初步c1替代整体。

沿[Ines Montani主页](https://ines.io/)到[spaCy官方规则匹配](https://spacy.io/usage/rule-based-matching)及[EntityRuler实现](https://github.com/explosion/spaCy/blob/master/spacy/pipeline/entityruler.py)检查规则与模型组合。可借鉴有限结构用明确模式、精确实体边界优先；复杂不确定匹配不能靠放宽正则伪造支持。不引入spaCy、额外模型或新依赖，文献不替代本地效果验证。

## Stages and Hypotheses

Stage E6只修已复现可解释语法路径。comparison.py原owner被硬件型号/固件版本/待机输入功率赋值清空，随后正确数值或明确未提供被误报unknown。只将这三个字段加入现有field-led分支，并保留赋值边界；不通配任意“X为”。记录标题已含完整主体和版本，不借source文件名或放宽entity匹配。对方实体切换、陌生实体句、peer提及、归属的字检查、长度、真实kept、原相关性阈值全不变。原启动输入功率字段行为保留。针对F-02直接反例，固件字段额外受原主体版本约束：当前owner就是anchor且anchor有唯一明确V版本时，只在该字段给出唯一、完整同一V版本时保留owner；不同、复合或无法确定版本都清owner并continue，不转移给peer或从文件名补主体。版本按完整token身份比较，大小写不敏感但V5.2不等于V5.20，不转float。没有显式V版本的主体仍按原字段延续范围处理；仅这项固件字段规则承担新增版本边界，不泛化其他字段。修复之后该请求可能从4次检索/0生成变为2次检索/1生成，必须单列这份完整回答成本，不声称调用总数一定下降。

语言仅扩原_ENGLISH_MAIN的how long+助动词形态，不新增“任何ASCII等于英文”的宽判断；所有现有显式语言/冲突/引句/其他语言/None回归保留。数值prompt只增不输出数据定界符，原计算内容/保留原文/工况关系不改，旧E5实际payload在探针中从冻结旧模板复放，不让历史臂随生产更新。旧E5臂同时冻结原comparison.py的owner函数、原English regex及原numeric规则；注意numeric模块静态导入的owner函数别名也须恢复旧函数，不让baseline偷用E6修复。首调前以原实际HTTP mock逐字复放及旧weak两槽0生成的进程内回归核对。

Stage E7独立新增FAST_COMPACT_EVIDENCE_ENABLED=false，只在FAST_EVIDENCE_LED_ANSWER_ENABLED=true下选DomainProfile的新fast_compact_evidence_rules。候选模板把必要原文事实作为直接答复的一部分，每项仅说一次并邻接引用，不再强制先一节原文依据、再一节重复回答。原比较guidance、数值表达式、语言hint、证据原文/编号、question reread和/no_think保持。语义要求文字完整保留，不去掉单位/条件/范围以换速度。处理模板前局部验证占位参数，不可用就选旧evidence-led，不能使整个_get_prompt降成无引用基线。原flags关闭时不改prompt。模型和输出检查均不新增调用，发布仍等完整答复检查完成。

核心假设：E6可让原来已召回的完整资料得到原安全路径处理；E7通过消除重复答句缩短解码，仍保留E3证据约束带来的准确性。不能只凭输出短或引用存在认定成功。

## Data, Failure and Safety Contracts

无新shared_state键、持久化、接口字段或部署默认变化。helper输出契约不变，缺支持仍unknown/None，不把缺值当0或改成答所问值。原其他实体防串扰、正文不可信定界、PII、局部guardrail和检查后发布不变。新flag仅实验控制；关flag并重建相关对象可回滚E7，E6为原默认关闭实验路径的窄修复。不修改现有真实数据或重算历史分数。

## Validation Plan

先将本草稿逐字归档到docs/specs/fast-record-answer并完成独立并行critic/defender闭环，再编码。QA36运行中仅允许本ignored草稿和独立读审，不改任何被测代码/协议或HEAD。

红绿：永久unit用完整真实句序复现两类owner失联，保留同主体任意实际值，不写样本答案；负控覆盖对方/陌生实体起句、仅出现名称、版本不同和明确缺项不能偷换待机功率。F-02永久负控固定完整句序“某盒V5.2配置记录。固件版本为V5.7。在连续输出模式下，同时输出通道数为10路。”：witness不得支持V5.2、对应coverage信号保持None；同V5.2正控、V5.2/V5.20边界、无法确定字段、无显式版本主体及原peer/陌生主体回归保留。红绿过程要确认这是新增分支直接触发的版本边界，而非修改期望来救新留出。how long及According前缀正控配既有显式语言/其他语言反例。prompt golden E6与E7分别列diff；E7关闭或无evidence-led完全复放旧输入，模板失败保留旧引用/语言、上下文编号不变。进程内API用真实Generate/检索workflow边界加mock后端，验证原weak变为有可靠来源的完整生成，一次生成，无额外LLM；缺支持/未知分数仍原降级。稳定unit+E2E全矩阵、Ruff；无前端改动。

真实先冻结6个诊断问题：已暴露版本比较、明确缺方、Sable英语缺项、Cobalt不同工况、原fact、原multi_claim；完整57语料通过原真实API摄入。E5/E6/E7分别独立进程和存储，三轮顺序在首调用前固定，总54用户请求与9原16token预热；T0、原backport/同权重、预算字段和none不变，c1。旧E5复放冻结代码行为/提示，E6只规则修复，E7在E6上仅新compact，观察具体调用数，不能把诊断代表全42。

诊断要求E6/E7完整18/18、逐项不退步（E5原失败保留），E7相对E6的首受检正文P50和P95、生成区间墙钟P50和P95均不恶化（比值≤1.0，判定前不舍入）。统计取各臂全部18计划槽；首正文用真实client ttft_ms，生成墙钟用唯一generate operation_span的end-start，按(N−1)q线性插值。先需两臂18/18完整质量、18槽全部真实发生且完成单次生成、这些测量18/18可用，才可做该选择；任一缺测为None/不确定，不写0或仅用成功子集选候选。旧E5的0→1生成、失败和未测单列，不混入E6/E7分母。此处只明确原“不恶化”的唯一诊断选择口径；正式资格仍以原同轮9F全流程P50/P95≤+10%为准，不放宽质量或正式性能门槛。合格后原42按固定两轮E6/E7→E7/E6完整168真实请求回归（每臂84），旧12不再称独立。全部事实/条件/关系/引用/语言和附加声明满足才选择候选；不以单题少字选取。

最终需要独立新留出验证，规模在开发资格通过后按既有12题原则冻结，并以同轮9F完整API/并发1和4、三轮确认质量与原P50/P95≤+10%预算。初步预期54题/648，但尚未新建数据或首调，正式协议须独立确认合并和计数；不得反过来改旧504或把已暴露42当盲测。所有耗时用完整原槽、实际生成子集、0→1生成及检索次数分别报告，缺值None。新程序和所有历史观察器/未测预热日志归档。

## Readiness

当前仍不授默认或3/4。只有精确组合的质量和既定性能资格合格，再按原混合负载排队/背压证据与段落重放要求决定3/4；不把wall-time中的生成区间等价成纯推理或排队。
