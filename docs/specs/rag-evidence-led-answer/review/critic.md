# Critic Review

## Review Scope and Decision

**Review date**: 2026-10-25。目标为requirements/design/tasks v1；完整critic模式，涉及typed证据归属与Fast生成热路径，不是新安全基线或故障诊断领域扩展。已读当前comparison/fast_mode实现及既有评审，独立核查所引原始研究；未运行测试/模型，未改业务、其他报告或留出。当前CR4的360请求继续按原协议执行，不由此报告改变其配置或评分。

**Decision**: 证据先行、同次human末尾组织与实际应用输入重放的方向可以继续；v1的通用“启动”归属扩展有一个High边界未闭合，须在编码前将已同意的最小替代写入设计并固化回归。此为下述F-01，与defender D-01同一问题，不重复计作两个缺陷。除该项外未发现新增Critical/High；未授予真实质量、默认启用或第3/4步资格。

## F-01 — 新增通用启动前缀可跨第三方中间字段继承主体

**Label**: issue (blocking, must-fix; same issue as defender D-01)

- **id**: F-01
- **severity**: High。按critic §2的边界路径未闭合，影响混合检索/证据覆盖热路径及REQ-004归属合同；该风险可按当前状态机逐句重建，不是泛称词法不能保证语义。
- **location**: `design.md:24`、`requirements.md:10`；当前`core/retrieval/comparison.py:112-156`的field_led、unknown possessive与owner沿用。
- **symptom**: 目标属性为“额定加热功率”，正文“甲设备规格。启动测试丙设备的输入功率为100 W。额定加热功率未提供。”。v1增加启动后第二句被当甲的字段续句；丙不是已知peer，且“的”后只有输入功率而不含完整目标属性，现有所有格guard不会清owner。第三句遂把缺额定加热功率错误归给甲。原未加启动时第二句会清owner，后续不会建立甲支持。
- **impact**: 一份实际发生主体转移/归属不明的原文可被算作甲方面支持，候选覆盖可能放行本应None/weak的信息；问题不是生成措辞，不能由新prompt补救。相关core降级边界要求归属未知不能冒充可用支持。
- **root_cause**: 新通用前缀承担了“允许继续主体”的作用，但未知第三方清除逻辑仅在当前句包含所问属性时生效；其他属性中间句会把错误owner带到下一句。
- **recommendation**: 接受主Agent提出的更小替代：不把任意“启动”放入通用前缀；只允许已复现、领域无关的“启动输入功率”直接字段，后接明确值连接/数字时保留原owner。“启动测试乙/丙…”不匹配，沿原规则清owner；不改既有peer/所有格/明确缺项语义，不增加NER或模型调用。同步收窄REQ-004和design，不以题名/实体/数值特判。
- **verification**: 原缺项文档完整正例须保留owner并支持后续明确未提供；上面完整三句未知第三方负例、对应已知peer负例均不得建立甲支持，方面分数应None而非0。新增字段没有数值/仅标题/非直接描述不得扩大准入。原同文双主体、自身所有格、第三方、裁剪丢标题、显式缺项与候选预算回归保持。
- **status**: accepted alternative in discussion; pending requirements/design revision before implementation。此时不记修复或真实召回已通过。

## Research and Strategy Assessment

**praise (non-blocking)**: 本轮区分了“证据未召回/不被接受”与“已在真实模型输入中但回答遗漏”，将启动字段修复与生成组织分开；旧30题转开发，新的12题必须重新冻结，没有把已开封数据再称盲验。这比用理想两文档开发结果代替真实上下文资格更有针对性。

独立读取[ReClaim论文](https://arxiv.org/abs/2407.01796)及[官方推理代码](https://raw.githubusercontent.com/pdxthree/ReClaim/main/generate/inference_IG.py)，确认其引用和claim生成交替，使用两个adapter、引用候选限制及切换时清KV。当前E只有一次普通生成中的可见证据组织，是借鉴结构的独立假设，不是复现该方法，更不继承论文效果数字。

[Anthropic原始长上下文实验](https://www.anthropic.com/news/prompting-long-context)支持研究“先抽相关引句”与指令位置，也记录输出/延迟取舍。其模型、选择题和长上下文设置不同于本机9B短文档，设计明确这些限制，未把研究当本机效果保证。只改变结构和规则位置后，CR4/E对照可观察整套策略差异；它不能分别证明先引证、语言文字或human位置的单因子收益，design:18已作此限定，无需额外扩大三臂/多模型实验。

## Prompt and Invariant Boundaries

E定义为F引用/none＋原R＋新增evidence-led，关闭C；已有CR4作开发对照。可见依据先行不等于内部思考输出，不需要新JSON协议、逐句生成、双adapter或新增核验调用。必须保留原context的完整实际安全定界、编号和裁剪结果；追加human任务文字应在原问题/重读之后、原no_think之前，不能把原文重新筛成理想两文档再称生产输入。

E off应逐字返回原配置消息；坏规则继续既有回退。C/E同时开启时保留各自语义但不授该未测组合资格。实际计时与调用记录须明确E的typed=true、C=false、原预算因子off，隔离选项应显式重置新flag，避免基线继承。三个入口、真实模拟HTTP一次生成、PII/编号引用及None/weak/预算取消回归均在设计中，有对应实施检查点；本设计不新增shared_state或持久化。

引用原句可能使条件、版本、单位自然进入可见正文，但质量仍审整段：有依据引句不能掩盖结论漏关系、不同工况下无条件排序、附加无据事实或缺项范围错误。只评关键词或只评引用是否存在不足以证明效果。完整引用带来的输出长度与受检全文等待可能增加，应保留实际token/长度及首受检正文/总耗时；未完成当前最终检查的第一段不得当作已发布正文加速证据。

## Execution Preconditions

以下是design已要求的首调用前manifest落实项，不是新的质量放宽或要求额外模型：

1. 先完整归档当前360，保留其旧18语言诊断/新12逐manual的原评分口径。新REQ-003如要求所有英文问题/显式语言都遵循，应在新开发/正式协议先明确，不能回写旧结果。原文引句与固定应用声明不被误作正文语言违例。
2. 从已完成正式记录选择实际输入须使用预先固定的规则，例如每题同一轮/臂/并发记录，不从360条中挑最易通过的上下文。原文、编号、定界与干扰资料保留，CR4/E用同一输入。失败缺项的修复后输入在provider调用前捕获，或将实际捕获调用单列冻结；不能先发生未计数生成再声称首调用前已冻结。
3. manifest明确30题、每题采用哪些实际输入、顺序、两遍CR4/E→E/CR4、总调用数、warmup及参数。仅E全必要项通过且无逐项退步才能选定；提示对照隔离结构替换，正式9F对照则同时包含typed检索及该prompt，不能把全端到端收益全归为提示。
4. 候选选择后独立冻结新12题，之前不得据其调优；原30已暴露。按当前设计30+12、两臂、c1/c4、三轮将是504个请求槽位，执行前正式manifest应明确这个分母。性能门槛仍为同轮同42题原9F比较，继承原P50/P95不恶化超过10%的要求，不拿旧30分位数替代；所有无生成/不可用None和实际生成子集成本单列。

以上设计准入不代替真实召回、生成质量、新留出、性能或默认裁决。第3/4步继续等待合格精确配置和原混合负载/受检段落证据，不因可见依据先行就允许提前发布未经原最终检查的段落。


## Narrow-field Revision Admission

**Review date**: 2026-10-25。重新只读核验当前REQ-004与design:24-26、33-34。

**Decision**: F-01/defender D-01的设计风险已按更窄替代闭合，可进入既定红绿阶段；当前无剩余Critical/High设计阻断。仍遵循先完成当前360结果与独立审阅归档的执行顺序，不在旧运行中改代码，也不授予实现或真实质量通过。

REQ-004现明确只认“启动输入功率”直接字段与值连接/数字；design不再把泛化“启动”加入字段前缀。已知peer与未知第三方的“启动测试乙/丙设备的输入功率”不匹配，仍在该中间句清owner，后续目标缺项不能借甲主体通过。design:26要求完整原文正例及两类完整中间字段负例，原所有格/peer/裁剪/None/阈值与预算保持。接受此 **defended-with-alternative at design stage**；具体代码、红绿、真实召回与tracking提交证据仍待核验，不标真实缺陷closed。

开发输入已固定为r1/CR4/c1每题首次记录，排除从360里择优；无生成项的修复后捕获调用单列，两个prompt臂共享修复后的typed配置和相同上下文。E明确typed=true、C=false、预算因子off。新的所有英文硬语言要求先写入本阶段，旧360仍按旧18诊断/新12原manual，不回写历史。正式分母现明确42题、504槽位、同轮42题9F性能比较，且标为部署组合对照；首次开发及正式调用前仍分别冻结精确manifest与新留出。


## Implementation Review — Narrow Attribution and Evidence-led Prompt

**Review date**: 2026-10-25。独立只读代码、永久回归、保存日志、冻结输入及单独capture；本critic没有运行测试或模型，也未阅读本轮120开发答案。审阅范围为本feature新增差异，不把此前CR4已评审的条件选择重构重复计为新功能。

**Decision**: 未发现新增Critical/High实施阻断，可按已冻结120次开发继续；不授默认、最终质量、性能或第3/4步资格。F-01/defender D-01的窄替代已落地且有对应红绿及真实召回观察，完整矩阵、提交与tracking四列仍待主流程完成，不以本报告宣称整feature closed。

**praise (non-blocking)**: `core/retrieval/comparison.py:121-133`仅增加直接“启动输入功率”加值连接/数字的分支，没有添加泛化“启动”。“启动测试乙/丙设备的输入功率”仍不符合字段续句而清owner；其后的额定加热功率缺项不能继承甲。既有peer/未知所有格保护、逐clause属性判断、None、相关性阈值、候选池与retry上限没有被本次修改。

`tests/unit/test_typed_comparison.py:235`起覆盖“为/冒号/直接数字”三正例、已知peer和未知第三方的完整中间句负例、“参考丙设备”负例，以及芦原原文的完整正例。这些断言检查后续目标属性缺项的归属，而非只检查字段是否匹配，直接对应F-01触发链。

`core/fast_mode.py:244-303`新增flag默认false；新规则由DomainProfile单源取出，在human原内容及可选重读之后、原`/no_think`之前追加，system原引用规则不因E改变。E不新增模型调用、后置拼答案、JSON输出或请求状态；C/E同时开启时保留原条件选择，但该组合不因此获运行资格。所有启用规则的空值/格式失败继续回旧模板；正常off路径及缓存链只保存静态模板，不缓存请求证据或答案。原资料定界、编号、裁剪和最终输出护栏均沿原调用链。

永久golden核对完整规则文字、开关关闭逐字输入、重读开/关的顺序与问题/证据出现次数；坏E模板纳入既有回退用例。三入口单元回归覆盖E的比较/缺项正文、一次调用、正文引用、PII清除及grounding仍None；HTTP E2E覆盖JSON/SSE、两模型、引用开/关和比较/缺项，断言none、原预算字段、一次HTTP及原护栏。测试证明规则送达与边界，不证明模型会保留全部条件或服从语言要求。

**Saved red/green evidence**: `/tmp/rag-readiness-20261025/evidence-led-red.log`为40 failed/129 passed；首次`evidence-led-green.log`保留2 failed/172 passed，失败是golden期望使用字面换行转义，未把它计作成功；修正后的`evidence-led-green-verified.log`为174 passed、3 warnings、13.63s。最终完整矩阵/Ruff仍pending。

**Actual input boundary**: 独立数据核对`validation/actual-inputs-v1.json`的30个`original_payload`：29个与指定`fast-formal-v1-r1-CR4/fast-c1/model-inputs.jsonl`中原始载荷逐字相符，唯一原weak题与单独`evidence-capture-v1/fast-c1/model-inputs.jsonl`相符；每题保留实际formatted_context与原问题。未从其他轮次择优，也未改回理想两来源输入。capture使用原38文档；保存结果显示accept、should_generate=true、两次检索、一次生成、无纠正重试，说明此例归属阻断已解除，不能把这次输入捕获当答案质量验收。

冻结manifest明确CR/E、E/CR两遍共120次测量、4次短预热，CR与E共享实际输入和typed设置，E关闭C，所有预算/控制/judge因子保持off。新阶段所有英文主体要求是预先声明的新门槛；旧360的旧18诊断/新12原manual口径未变。120次答案仍需逐条人工审核及随后新留出、端到端成本验证；这一阶段的原始token/受检正文耗时是固定证据重放指标，不含检索或发布可用性。


## v2 Design Review — Explicit Comparison Slots and Per-request Language

**Review date**: 2026-10-25。独立核对REQ-007、design:44-62、`validation/evidence-rules-v2.txt`及本轮已完成质量证据；未修改代码、测试、提示或任何期望，未创建/读取新留出。

**Decision**: 记录值关系/同条件推断拆分、原字段含义约束与独立语言提示是针对已观察失败的有界下一实验。新增F-02指出仅凭前置短语强制英语会违背REQ-007；父任务及独立defender已接受更窄替代。该边界须在权威design落盘后，才完成v2语言算法设计准入。当前QA源码/参数/HEAD继续冻结，v2编码只能在其结束后按既定红绿推进；不授默认或真实效果通过。

**praise (non-blocking)**: v1候选60次完整执行仅44通过，不能因共同扫描条件/直流/固件恢复就选定。v2六行规则分别要求记录数值关系与适用范围，正对Cedar/Birch遗漏前半问题；“按原字段含义回答”正对无依据把版本拆为文档/产品后宣布产品未知。没有写入设备名、测试数值或答案，不增加逐题修补调用。这里只能验证整项E2策略的收益，不能把三处同时改变的效果分别归因于语言、结构或某个词。

已直接核对[EMNLP原论文§4.3及§6.3](https://aclanthology.org/2024.emnlp-main.380.pdf)：论文讨论独立语言指令与嵌入式指令的位置差异，以及few-shot在不同模型上的结果；它未验证当前Qwen9B、中文RAG模板或本语言解析器。设计仅将其作为待测假设且不混改解码参数，引用范围合理。该研究不代替本机逐条质量判定。

原问题是语言提示的唯一输入、值仅为常量目标或通用回退；检索正文/文件名/manual不参与，是正确边界。显式未知语言、多目标、翻译或歧义先回退，再考虑英语句式；不能先匹配英语前缀后忽略后续显式要求。明确引号内容应不抢指令优先级；模板缓存只保留规则，每次render重新解析当前question，顺序/并发及sync/async/stream必须保持同一结果。实现可用有限次数线性扫描/固定正则处理问题，不扩成语言分类器或词典，不增加模型调用、依赖或shared_state。

E关闭消息逐字不变、坏模板旧路径、一次HTTP、PII/引用/None和原条件边界仍必须回归。E1/E2两遍120计划、相同30个实际上下文/原顺序/预热、同参数、E1原消息逐字重现是可执行对照；任何准备失败仍留槽，不把历史E1替补成同期实测。候选60全部通过且逐项不退步才可选，新12须选定后重新冻结，504端到端仍单独验证。语言识别标签不能代替英文正文人工审阅。

### F-02 — 英语前置短语不能覆盖中文主问题

**issue (blocking until accepted boundary is recorded, must-fix)**

- **id**: F-02（与defender D-02同属“前缀不足以识别英语”的误判链，合并追踪而非重复统计）
- **severity**: High。按critic §2边界路径未闭合且影响Fast生成热路径：确定性错误语言提示会与用户原问题主要语言冲突；无需依赖模型偶然不服从才能触发。
- **location**: `design.md:53-56`、REQ-007；拟新增每次render的fast_response_language选择。
- **symptom**: 按初版“According to”英语前缀，`According to 文档，青岚模块的版本是多少？`会提示英语；其主问句明确中文，没有显式英语要求。单词Compare也可作中文模式名：`Compare 模式下，青岚模块如何配置？`。不能把剩余整段中文问句当设备名。
- **impact**: 新E在原语言本可正确处理的混合技术问题上产生错误的高优先目标语言，违反高把握才提示/未知回退原则；属于新增退步而非仅少覆盖一种优化。
- **root_cause**: 来源前置短语或跨语言同形词被直接当作整个主问题语言的证据，未检查后续真正的问句结构。
- **recommendation**: 采纳父任务已提出的窄替代：According to只跳过截至首个英文/中文逗号的来源前置短语，剩余主句仍须匹配已批准的英语结构；无界限或剩余不明确退通用。Compare/List/Describe/Explain要求紧随the/how/why/whether等已限定英语结构，中文模式名以及法语Compare les/西语Describe la退通用，不扩通用语言识别库。
- **verification**: 上述两个完整中文主句为通用回退；`According to 晨星泵说明书, what is the rated pressure?`为英语正例；没有逗号的模糊According to短语退通用。保留显式中英优先、未知法语/翻译/冲突回退、引用内指令不抢优先级，以及真实缓存链顺序/并发三入口回归。
- **status**: accepted-by-defender。父任务已接受上述精确替代，当前读到的design:55仍写“另有According to”；权威文档修订、实施及红绿pending，不标closed。


## F-02 Revised Design Admission

**Review date**: 2026-10-25。独立复读权威`design.md:55`，现已明确：According to仅可跳过首个英文/中文逗号前的来源短语，剩余主句仍需满足批准的英语结构；无可靠分界或中文主句退通用。祈使词还需独立英语结构，Compare les/Describe la等不自动判英语。

**Decision**: F-02/defender D-02的确定性语言覆盖风险已在设计上按最小替代缓解，v2设计准入通过。允许推进已授权的本地红绿，落实报告中的According to正负例、中文模式名负例、显式语言优先/未知回退、真实缓存链顺序并发及三入口合同；本critic未执行测试。F-02仍为accepted-by-defender/设计替代已记录，实施、回归证据、提交及真实模型效果均pending，不标closed，不授默认、模型实验完成或第3/4步资格。

本次准入仅针对设计边界，不把因GPU故障中止的QA当作有效Tj/TjJ质量或性能对照；已执行预算终态和未执行槽继续分别保留，基础设施恢复与后续真实实验由主任务处理。


## E v2 Implementation Review

**Review date**: 2026-10-25。核对 `core/prompts/answer_language.py`、`core/fast_mode.py:_get_prompt`、`DomainProfile.fast_evidence_led_rules`、unit/golden/HTTP E2E 与冻结开发输入；仅运行独立加载纯正则 helper 的 CPU 检查，没有调用模型、GPU 或测试矩阵。用户原有 `AGENTS.md` 未修改。

**Decision**: 记录值与适用范围分项、原字段含义和请求级语言渲染符合 v2 设计。F-03 是确定性语言提示覆盖原问题的同一缺陷链，父任务和 defender 已接受最小回退修复；现已逐项核验最终实现及永久回归，E2 实施准入通过，可在 GPU 恢复并满足冻结环境条件后执行既定实验。无新增未缓解的 Critical/High；真实模型、完整质量门槛及默认推广仍未通过。

### F-03 — 未解析的语言要求与引用指令不能变成强制目标

**issue (blocking until accepted fallback is verified, must-fix)**

- **id**: F-03（与 defender D-03 合并追踪；三组已复现输入属于同一显式要求/说明文本优先级边界，不重复计数）
- **severity**: High。按 critic §2，Fast 生成热路径的边界语义错误会确定性填入与原问题冲突的语言要求；不依赖模型随机行为即可触发，违反 REQ-007 的不明确/多目标/其他语言回退约定。
- **location**: `core/prompts/answer_language.py:5-52`、`core/fast_mode.py:300-309`；设计 §v2 Explicit Output Slots and Language Hint 第 2/3 项与 REQ-003/007。
- **symptom**: 初始 helper 对 `Could you answer in Chinese? What is the rated voltage?`、`What is the rated voltage? Please respond only in Chinese.` 等返回英语；对 `What is the voltage? Please answer in English. Please respond only in Chinese.` 先返回已知英语，忽略后半未解析目标。首轮修复后，中文 `请输出法语`、`结论请写英文` 仍不触发 veto。再修复后，英文主问 `What does this note mean?` 后的三反引号或 `~~~text` 围栏内 `Reply in Chinese` 仍被识别成实际作答指令并返回中文。这些输入均由纯 helper 实际复现；普通引号内同句的英语正控保持通过。
- **impact**: E 开启时，最终 human 尾部会出现错误的固定“正文语言”要求，覆盖原请求或把引用材料提升为用户指令；这属于新增语言退步，而非仅英语提示覆盖率不足。
- **root_cause**: 只承认窄肯定指令而把未识别语言要求当作无干扰；原提前返回还跳过后续要求，且引号剥离不覆盖代码围栏。
- **recommendation**: 严格确认完整指令 span 后 mask；在返回 targets 或推断英语前，对残余作答/输出/翻译线索统一返回 None。对已复现的中文输出/写线索同样 veto；含三反引号或三波浪号围栏直接退通用，不解析其内容。不扩语言目录、Markdown parser 或模型调用。宽词可能使 `output voltage` 等技术问题退通用，这是已披露的优化覆盖成本。
- **verification**: 永久参数回归覆盖两位评审原 9 条、中文输出/写 2 条、两类围栏 2 条；同时保留明确中英、未知法语、冲突/翻译、According to 正负例及引用内说明的正控。代码缓存链用真实 `_get_chain` 顺序与 async gather 交错英语/中文/通用请求，验证逐请求目标和解析异常的通用回退；三入口及 JSON/SSE 保持一次调用与输出检查。
- **status**: accepted-by-defender；最小替代已实现并由 `test_language_hint_is_bounded_and_explicit_instruction_has_priority` 与缓存链回归验证。父任务接受全部已复现项，独立 defender 同意合并同链；提交与 tracking 四列未闭合前不标 closed。

### Implementation Evidence and Limits

- `_get_prompt` 仅在 E 启用时填语言；输入只用当前 question，且复制 values，不存储首次请求的语言。同步/异步共享无状态 render。当前代码没有新增模型调用、翻译调用、依赖、API 或 shared_state。
- E off 返回原路径；规则缺失、未知占位/格式错误回到原模板，helper 异常回到通用原语言要求。golden 对照整个 human 消息及 system 不变，保留上下文一次、R 重读与最后 /no_think。请求内语言只会是常量中英或通用要求。
- `DomainProfile` 六行规则与 `validation/evidence-rules-v2.txt` 逐字一致。记录值关系与同条件推断分两项，保留字段含义，不包含题号、设备答案或测试数值。该整体策略效果不能拆归因于某个句子。
- `tests/unit/test_fast_answer_contract.py:216` 实际缓存链顺序/并发回归覆盖语言隔离和解析异常；`test_fast_citation_prompt.py` 覆盖 sync/async/stream；`test_control_policy_e2e.py` 的真实 MockTransport JSON/SSE 校验一次 HTTP、原预算/none、PII、引用及 None。它们证明接线和回退，不证明模型最终遵循语言或完整回答。
- 已读取日志：原 9 条红 `evidence-v2-language-red.log` 为 9 failed/21 passed；修复后 `evidence-v2-green-verified.log` 为 205 passed/4 warnings/12.29s。中文两例红 `evidence-v2-language-output-red.log` 为 2 failed/30 passed。critic 独立纯 helper 已确认这 11 例当前回退。后续围栏红 `evidence-v2-language-fenced-red.log` 为 2 failed/32 passed；加入仅两行的围栏检测后，`evidence-v2-language-final-green.log` 为 70 passed/1 warning/2.13s，覆盖语言与缓存提示回归。critic 再独立执行两种围栏均返回 None，普通引号说明仍为英语、明确中文指令仍为中文。没有把较早 205 绿误写为含围栏修复的验证。
- 独立比较冻结输入的全部 30 个 case：query、formatted_context、evidence、manual、original_payload 均与 `actual-inputs-v1.json` 相同；再以当前模板、profile 加载时原有人工纠错规则和冻结 E1 规则用纯 stdlib 重建，对原 E1 真实 model-inputs 的 system/human 分别得到 30/30 逐字相等；保存的 `evidence-v2-input-replay-check.json` 同时显示 7 道英语问题获得英语提示，其余通用。冻结 manifest 仍为 E1/E2、E2/E1 两遍 120 计划槽；准备失败保留 null，不能用历史结果替补。
- 全后端 `readiness-backend-matrix.log` 为 2305 passed/6 skipped/4 warnings/480.98s，完成于最后围栏两行修订前；修订后使用上述 70 项定向验证，不能声称最终版本又重跑了完整矩阵。v2 输入的 manifest 指针也已改为 `development-manifest-v2.json`。
- 所有模型效果仍 pending；需在 GPU 恢复后执行被冻结对照并按原要求人工审核。候选 60/60 且无逐项退步才可选择，再冻结新的 12 题及 504 次端到端验证。当前不授默认、质量/性能资格或第 3/4 步实施许可。


## E v3 / v3.1 Request-specific Comparison Guidance — Design Review

**Review date**: 2026-10-25。按完整 critic 模式重新加载 `docs/specs/prompts/critic.md`、`core/AGENTS.md`、`tests/AGENTS.md`，审阅 REQ-008、design v3/v3.1、tasks 及当前 E2 代码。复现仅通过 AST 隔离执行原 `typed_comparison` 纯函数；未调用模型、GPU、pytest，未修改业务或测试文件。

**Summary**: Critical 0；High 1（F-04，已接受设计替代，实施待验证）；Medium 0；Low 1（F-05，来源署名已修订）。v3.1 设计准入通过，可进入已授权红绿；不把设计缓解或提示命中当作实际质量通过。

**praise (non-blocking)**: E2/E1 全部 120 槽均已保留，两臂各44/60且E2更慢，设计没有用英语改善抵消新增无据事实，也未授予失败候选资格。删除非比较请求中的比较/适用范围栏目，对应已观察的额外比较和范围断言；保留数值关系与同条件表现的区别，对应英文单位题遗漏。新的固定文字不包含实体、数值或答案，不增加生成后补写、检索/模型调用或单位解释器。

[PoT 原论文](https://arxiv.org/abs/2211.12588)及[单样本实现](https://github.com/TIGER-AI-Lab/Program-of-Thoughts/blob/main/run_gsm8k_zs.py)实际依赖生成程序和外部执行，不能替当前提示证明计算或证据归属正确。[格式限制论文](https://arxiv.org/abs/2408.02442)与[.txt 回应](https://blog.dottxt.ai/say-what-you-mean.html)确有不同结论，回应明确批评提示差异及第二模型解析。当前设计只取任务表达与实验归因的启发，不迁移模型效果或执行代码，范围合理。

### F-04 — 解析候选不等于明确肯定的单属性比较请求

**issue (blocking until bounded selection is recorded, must-fix)**

- **id**: F-04
- **severity**: High。按 critic §2，Fast 生成热路径的边界请求语义未闭合：比较提示会与用户明确否定或引用解释请求冲突，触及 REQ-008 及 core §3 的生成/输出边界。触发可由纯解析确定，不依赖模型偶然出错。
- **location**: 初版 `design.md:80,93`；`core/retrieval/comparison.py:29-55`；拟新增 E 请求内提示选择。
- **symptom**: 实际隔离执行原函数，`不要比较甲设备和乙设备的额定压力，只报告甲设备的数值。` 返回两对象/额定压力；`请解释“比较甲设备和乙设备的额定压力”这个短语，不要进行实际比较。` 也返回候选；`比较甲设备和乙设备的额定压力与额定功率，并分别给出数值。` 返回包含两属性的字符串。若只判断非 None，前两类会收到“本题明确要求比较”，第三类不满足设计声称的单属性前提。
- **impact**: 本轮本要减少非比较污染，却在可复现的否定/引用边界重新强塞比较任务；输出可能回答未要求或明确禁止的内容，单纯分支命中计数不能证明任务识别正确。
- **root_cause**: 共享 `typed_comparison` 是语法候选提取器，中文使用 re.search，未判断指令极性、引用层级或属性并列。
- **recommendation**: 保持共享检索解析器不变，只在本次 prompt 层增加保守适用入口。仅明确位于开头的肯定比较命令（或受限单位处理前置分句）才继续；引号/反引号、明确否定、并列属性、未知或异常只用基底。原问题完整保留，不扩大为通用意图识别、不输出计算结论。
- **verification**: 永久固化上述否定/引用/多属性真实复现；增加中英文多属性、普通中英比较与带单位前置句/不同静压的正控。实际缓存链先非比较后比较及相反顺序、并发交错均须只在适用请求增加文字；原问题、E off、坏key/异常回退、三入口一次调用及PII/引用/None契约继续回归。
- **status**: open。父任务接受最小替代并落盘 v3.1，独立 defender 已核验并接受设计替代；仅设计准入通过，实现、红绿、提交和真实效果均 pending，不标 closed。

### F-05 — 复现回应的作者身份应与原论文作者区分

**nitpick (non-blocking, corrected in design)**

- **id**: F-05
- **severity**: Low。仅研究文档的来源署名，不触及运行热路径，按 critic §2 属文档准确性。
- **location**: `design.md:74` 的 Say What You Mean 来源文字。
- **symptom**: 初版称“原作者复现实验”；实际[回应页面](https://blog.dottxt.ai/say-what-you-mean.html)署名 Will Kurt，与 Let Me Speak Freely 的 Tam 等作者不同。
- **impact**: 会把独立复现/争议误读为原论文作者自证，降低研究结论的可审查性；不影响代码行为。
- **root_cause**: 将原始回应作者与被回应论文作者混写。
- **recommendation**: 明确“.txt作者Will Kurt的复现/回应”，保留原论文和回应两方链接，不以任一方结论替代本机实验。
- **verification**: 已重新读取设计第74行，现为“.txt作者Will Kurt的复现/回应Say What You Mean”；与页面署名及论文作者列表相符。
- **status**: open；文档已按建议修正并由critic复核，等待常规归档，无编码阻断。

### Revised Design Admission and Remaining Evidence

已复读 `design.md:106-117`：新 `core.prompts.answer_task.comparison_instruction_applicable` 仅选择固定指令；明确肯定位置、受限单位前置、引号/否定/并列属性保守回退均已落盘。它不改共享检索候选、原上下文或终态，也不读manual/expected。复杂合法表达和带引号设备名可能失去可选提醒，但原问题仍完整交给基底；该覆盖成本比注入与请求矛盾的强提示更符合 REQ-008。F-04 的本次复现已在设计层缓解，无新增未缓解 C/H，可进入红绿。

设计保持一次模型调用，DomainProfile 是两项文字的单一来源；请求内只生成语言常量和条件文字，不存入单例缓存或shared_state。坏profile回旧模板、选择器异常仅移除可选比较文字，不能同时丢失原问题/证据/语言要求。未知分数和缺值仍是 None，不可用不变成零。新增 key 的格式验证及真实缓存链并发测试要证明这一点，不能只测孤立helper。

v3 同时更换基底并加入条件选择，因此 E2/E3 两遍120可判定整体策略是否改善，不能单独归因于“门控”“符号”或某个句子；本轮不要求为此扩成多臂模型实验。低于1ms是本地提示选择预算，需与实际生成/受检正文成本分开记录，不意味着总延迟降低。E2 临时覆盖必须重现冻结v2消息，不能随新模板污染对照。

E3必须60/60且逐项无退步；英文正文、完整关系/单位/条件、缺项范围、引用及每个附加断言仍逐条审核。关系符号出现不是自动通过，条件不同也不是免答记录大小的理由。准备失败/中断保留None和原槽，必要重跑另命名不拼接。只有开发通过后才创建新的12题留出及504正式对照；性能资格仍以同轮9F为基准，不能以胜过较慢E2替代原门槛。当前不授默认推广、第3步调度或第4步生产分段发布资格。


## E v3.1 Implementation Review

**Review date**: 2026-10-25。独立只读 `answer_task.py`、`fast_mode.py`、DomainProfile、selector/prompt/三入口/HTTP E2E 与 golden；使用 AST 隔离执行纯 CPU helper 和 stdlib 输入重建，未运行模型、GPU 或 pytest。只追加本报告。

**Decision**: F-04 本次已复现边界均已有最小实现和永久回归，未发现其他未缓解 Critical/High。实施准入通过，可以按原流程完成最终矩阵、冻结输入后执行候选实验；F-04 的提交/完整验证闭环及真实质量仍待归档，不在此标 closed。

初版实现已正确回退引号、明确否定、非命令开头和并列属性，18 项纯 helper 对照全部符合。但本 critic 又复现同链无引号元语言输入：`比较甲设备和乙设备的额定压力这句话是什么意思？`、`比较甲设备和乙设备的额定压力；这里只解释这条指令的含义。` 仍返回 True。二者是解释句/指令的请求，不能据开头的“比较”注入“本题明确要求比较”。此残留归并 F-04，不另造重复 finding。

父任务已把两例永久固化，并在 `core/prompts/answer_task.py:13-14` 增加“这/那/该＋句话/个句子/条指令/个短语”保守回退，设计同步披露合法复杂比较可能失去可选提醒的成本。不改变共享 `typed_comparison` 或推断真实意图。critic 再次独立纯执行确认两例 False、全部20项正负控符合预期；修后原30实际问题仍仅13比较命中、17非比较不命中。

请求内选择符合边界：helper 只读原 question，压缩空白的 text/command 仅用于判断，模型收到的原问题不变。它只返回 bool，不读取context/manual、抽取答案或进行换算。`_get_prompt` 在当前 render 填固定指导文本与语言，复制 values；缓存保存模板而非第一次请求的选择。比较解析异常只清空可选指导，语言/证据/原问题继续保留；两项profile缺失/无效则沿原旧模板回退。E off 不校验新key、不改变原消息。代码不新增模型、检索、shared_state 或输出后补结论。

已核对真实缓存链的顺序/并发交错、异常回退与原问题保留断言；三入口与 JSON/SSE MockTransport 继续核对一次生成/一次 HTTP、原 none/预算字段、PII、引用及未知分数。两份文字与 golden 一致；这些证据证明接线/隔离/降级，不证明模型遵循比较要求或没有附加事实。prompt key 为固定指令，格式验证不把用户文本拼入系统模板。

保存红绿证据分阶段记录：`evidence-v3-red.log` 为36 failed/104 passed；小修前 `evidence-v3-green.log` 为174 passed/1 warning/10.09s；新增元语言 `evidence-v3-metalanguage-red.log` 为2 failed/18 passed，修后 `evidence-v3-metalanguage-green.log` 为60 passed/1 warning/2.20s。最后60项覆盖helper和缓存prompt，不冒称最终版本重新通过完整后端矩阵。

critic 使用当前模板、原 profile 人工纠错附加规则、冻结 `evidence-rules-v2.txt` 和当前语言helper，独立重建旧 E2 的30个真实请求，system/human均逐字相等；与保存的 `evidence-v3-input-replay.json` 一致。该文件的900次 warm 纯helper中位0.003694ms、最大0.02369ms只说明选择器本身成本，不含冷导入、模型或受检发布时间，不推导端到端收益。

真实120尚未开始，本轮只具备实施准入。E3仍须60/60及逐项无退步，随后新留出/正式504与同轮9F性能门槛独立裁决；当前默认保持关闭，第3/4步不获提前实施资格。
