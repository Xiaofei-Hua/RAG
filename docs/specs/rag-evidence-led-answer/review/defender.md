# Defender Report — rag-evidence-led-answer

**Review date**: 2026-10-25
**Reviewed material**: requirements/design/tasks v1、当前Fast模板与主体遍历、CR4正式r1/c1保存的结果和模型输入、所引两项研究及公开实现。未运行模型/测试，未创建或曝光下一批新留出；当前30题已经暴露，只作回归和开发材料。

## Independent Decision

单次可见证据先行、再组织结论及将规则置于human末尾，是针对已观察遗漏的可检验替代，设计没有把研究效果直接搬成本机收益。Prompt方案可进入有界验证；v1的泛化“启动”前缀存在D-01归属High，不能直接照此实现。主Agent已提出收窄到直接字段“启动输入功率”的替代，待requirements/design落盘后可复审准入；当前不把提议当已修复。

## Findings

| ID | Severity | Location | Symptom / impact | Root cause | Recommendation | Verification | Status |
|---|---|---|---|---|---|---|---|
| D-01 | High | design v1:24；`core/retrieval/comparison.py:119-149` | 新增“启动”泛化继承后，未知第三方中间字段可以保留原主体，令后续缺项被误归属，造成错误facet支持 | 现有未知所有格清owner条件要求`的`后包含所问全部属性词；中间句通常是另一属性，保护不触发 | 收窄新增路径到有明确值形式的直接字段“启动输入功率”，不接受“启动测试第三方…”；或同等保守替代，不扩NER | 原芦原正例、已知乙中间句负例、未知丙中间句加后续目标缺项负例永久红绿；原peer/所有格/缺项witness回归 | accepted；替代已提出，设计落盘与实施pending |

## D-01 — Five-step Adjudication

1. **Fact**: 当前`:121-129`通过通用前缀判断字段续句，v1拟添加任意“启动”。`:139-147`只有所有目标词都在最后“的”之后，才将不明第三方所有格清owner。未知第三方不属于`:136`的已知peer提及集合。因此“已知其他实体与未知第三方保护仍在”不能直接证明新增宽前缀安全。
2. **Trigger**: 比较甲设备/乙设备的额定加热功率，正文为“甲设备规格。启动测试丙设备的输入功率为100 W。额定加热功率未提供。”现有规则在启动测试句清owner；若泛加启动，则该句成为续句，丙不在peer，`的`后为输入功率而非目标额定加热功率，owner继续为甲，后句缺项会被错误归给甲。这里是按当前控制流推导的可达反例，尚未运行测试，不冒称已经取得红日志。
3. **Cost versus impact**: 这是拟放宽规则直接引入的归属失效，可能使本应未知的facet获得错误支持；只需收窄新增继承入口与一组定向回归，不需要改阈值、通用NER或模型识别。
4. **Scope**: 属REQ-004的主体正确性，且由本次新前缀触发。没有将其他历史句法限制扩成独立项目。
5. **Alternative**: 接受主Agent提出的最小方向：不加通用启动前缀，只识别直接“启动输入功率”后接明确值连接/数值的记录。启动测试乙/丙…不进入新增分支，继续原owner清除。字段名是已复现属性而非题目实体/答案，符合最小修复；应同步收窄REQ-004，不声称支持所有启动属性。设计实际修订后可标defended-with-alternative；实现仍需先红后绿和真实候选复测。

## Evidence and Strategy Assessment

独立核对`/tmp/rag-readiness-20261025/fast-formal-v1-r1-CR4/fast-c1/{result.json,model-inputs.jsonl}`：扫描题system确有条件提醒，human保留两个扫描仪原文的A4/灰度/150 dpi及第三份干扰记录，输出只给38/24和方向，遗漏共同条件。记录站题实际两个来源都含固件V3.4，正文15秒/72小时未保留版本。生成失败原因不能归为该限定未检索到或未绑定提示。

缺额定加热功率题则不同：已取回芦原完整“启动输入功率…本记录未提供额定加热功率”，facet仍unknown/missing，state=weak、should_generate=false，未找到该题生成HTTP。应分别修正归属与生成策略，不用新的生成规则解释一个没有生成调用的失败。

[ReClaim论文](https://arxiv.org/abs/2407.01796)研究交替生成引用与声明；[公开实现](https://raw.githubusercontent.com/pdxthree/ReClaim/main/generate/inference_IG.py)包含adapter切换、KV重置及受限引用token选择。当前方案只是借鉴证据先行的组织次序，不是复现该算法或其质量数字。[Anthropic原始实验](https://www.anthropic.com/news/prompting-long-context)支持把相关引句提取和输入位置作为实验因子，也披露延迟成本；其模型、上下文长度和任务与本机不同，只能形成假设。未发现设计把这些来源当成本地通过证据。

可见的原文依据是最终答案的一部分，不要求内部思考，也不新增逐句核验调用。先写保留参数限定的引文再给结论，可能降低裸数值遗漏；但普通提示无法保证逐字引用或不串用相邻条件。人工审阅必须继续检查引句本身、归属、比较结论及引用支撑，而不是因为引用已列出便忽略后面的无据概括。

human规则应在原问题/重读之后、/no_think之前，保持原不可信证据定界和实际编号。新开关off须逐字保留旧输入；缺key/坏模板按现有fallback合同，不能伪装成E成功。三入口共用模板，缓存只存静态配置；不得产生额外生成或在程序端补结论。C/E同时开启不在本轮资格内，不能由E单独结果外推组合。

## Experiment Admission Boundaries

- 先完整结束并审阅旧360，保留旧手工判据及失败。旧12并入暴露开发集，不再作为新盲留出。后续新12仅在候选文字/算法选择冻结后独立创建；本Agent本轮没有创建新题。
- 开发必须按生产真实保留的原文、编号、来源头和安全定界输入，包含第三份干扰记录，不还原成理想两文档。首个开发模型请求前，manifest须给出每题采用哪一臂/轮次/并发的原输入、缺项修复输入来源、固定顺序/调用数/共同模型参数；不按候选输出挑选输入，诊断调用另记。
- CR4/E开发共享同一修复后的检索配置及同一context，仅切换提示策略；正式E对9F是部署组合比较。应在manifest明确typed开关，而不是由E简称推断。global有效预算和judge用途实验继续独立关闭，不混入该提示收益。
- REQ-003提出本阶段英文正文目标，可以在新开发前冻结为更严格目标，但不能据此重写旧18题语言仅诊断的历史裁决。新留出按其自身原manual执行；原文引句、固定应用中文声明和证据编号不独立构成正文语言失败。
- 质量保持事实/单位/条件/版本/关系/缺项范围/引用及无新增无据陈述的逐样本审阅，unknown和无生成不通过。证据段完整而结论错误仍失败；英文答复不能掩盖单位或否定丢失。不得根据模型输出修正manual或以关键词代语义。
- 性能与质量分开报告；正式使用同轮9F和相同42题，不能拿旧30题总分位数作收益比较。沿原首受检正文P50/P95最多恶化10%的门槛，保留所有失败耗时；无生成None不计作0秒。增加可见证据预计可能增加输出成本，因此同时保留token、总耗时和物理HTTP，不事先承诺更快。

## Remaining Work

D-01替代需先落盘复审，随后仍需归属和prompt的unit/进程内E2E红绿、三入口实际序列化与PII/引用回归、真实检索诊断、冻结开发与新留出、完整矩阵/Ruff和独立实施评审。这里不授予默认启用、第3步调度或第4步分段发布资格，也不将完整360尚在执行中的结果提前写成已完成。

## Critic F-01 Adjudication

已读取独立critic的48行报告。F-01与本报告D-01是同一归属问题，只追踪一个缺陷。事实与触发均由上述当前owner控制流及完整三句负例支持；修复成本低、影响证据支持且属REQ-004范围；收窄直接字段是等价保守替代，五步裁决沿D-01，接受critic结论，不因身份而免核验。

critic关于真实输入选择/捕获调用计数、精确flags、语言历史边界与新42题分母的意见，均属于现有首调用前manifest落实项。按两臂×42题×两并发配置×三轮，正式计划应为504槽位，不能延用360分母；此处不增加原设计未要求的模型轮次。当前REQ-004/design仍写泛化启动，因此F-01/D-01状态保持alternative accepted in discussion / design revision pending，不提前标closed。除此之外没有新增Critical/High设计阻断。

## Revised Design Admission

**Review date**: 2026-10-25。已复读落盘后的REQ-004:10及design:24-26：新增继承只认直接“启动输入功率”字段及紧接的明确值连接/数字，不再泛化任意启动属性。未知丙、已知乙的中间字段加后续目标缺项均列为永久负回归；真实芦原原文为正回归。原peer/所有格/None/阈值/预算边界保持。因此D-01与同项critic F-01现标 **defended-with-alternative（设计缓解已落盘，实施/验证pending）**，不标修复closed。

当前无剩余Critical/High设计阻断，允许按修订设计进入最小红绿。design:33明确固定r1/CR4/c1首请求输入，修复后捕获调用单列、CR4/E共享typed/context且预算因子off；新语言硬门槛不回写旧360。design:34明确新42题/504槽位、同轮9F部署组合归因及新的独立留出时序，解决原执行前说明。Prompt文字/开发manifest仍须在该轮首模型调用前冻结，候选未选择前不创建新留出。

设计准入不等于归属实机、答案质量、性能或默认通过。旧360已完成这一事实由主流程提供，本defender随后按原语言/手工门槛审其非比较204槽位；不将新设计目标追溯成旧实验新增评分条件。

## Evidence-led Implementation Review

**Review date**: 2026-10-25。只读实现、golden/unit/E2E、保存红绿日志、窄字段实际捕获及冻结开发输入；未运行测试/模型，未修改实现或创建新留出。开发120请求在主流程执行中，本节不预判E的60样本质量。

**Decision**: 未发现新增Critical/High实施阻断，可继续冻结的开发对照。D-01/F-01的保守替代已实现并有定向正负回归和单题真实召回证据，状态为implemented/targeted verified；修复commit、最终完整矩阵及tracking仍pending，不以本节标最终closed。

### Prompt and Scope

`core/fast_mode.py:246-301`将E作为默认false的独立flag；启用时只在原human与可选reread之后、原/no_think之前追加DomainProfile的`fast_evidence_led_rules`。规则文字与冻结设计及`tests/fixtures/fast_evidence_led_prompt.json`一致，没有内嵌题名/预期值，没有新增LLM步骤或程序补结论。既有C仍按当前请求决定system提醒，C/E组合未获本轮资格。

规则单源位于`core/prompts/domain_profile.py`；模板在构造时验证，不可用走原_stream_prompt/False。`test_fast_answer_contract.py:182-213`覆盖reread有/无的完整消息golden、context仅一份、问题出现次数、E关闭后逐字恢复；坏key/空key/错误模板也纳入旧fallback回归。`scripts/control_call_options.py`将新flag纳入隔离选项，未指定实验明确false，避免非E基线继承。

`test_fast_citation_prompt.py:66-158`覆盖sync/async/stream，含E比较与非比较，检查一次生成、请求预算、受检正文、引用保留、PII清理和grounding=None/judged0。`test_control_policy_e2e.py:13-159`覆盖两模型、JSON/SSE、引用开关及比较/缺项入口的真实SDK到mock HTTP；E文字到达human，仍1 HTTP，模型none与旧预算字段保持。E2E其中C同时开启是在验证组合可渲染，不等于已授予该组合真实资格；本轮实际开发E明确C=false。

### D-01/F-01 Implementation Adjudication

`comparison.py:121-129`新增路径是`启动输入功率\s*(?=为|是|:|：|[+−-]?\d)`，没有新增通用启动前缀。目标属性、peer和未知所有格的原检查未删改；数值字段本身不冒充所问额定加热功率，只让后续明确缺项保持原主体。

`test_typed_comparison.py:235-259`保存直接字段三种写法正例、启动测试已知乙/未知丙加后续目标缺项负例、启动输入功率参考丙负例，以及芦原完整原文正例。按五步复核：原泛化失效已确认可达；收窄后该两类测试句均不入新增分支，原owner清除保持；修复只增加一条精确字段路径、成本低且属于REQ-004；不需要NER；因此接受已落地替代。

独立读取`/tmp/rag-readiness-20261025/evidence-capture-v1/fast-c1/result.json`：原缺项题恢复accept、should_generate=true、两facet supported、无unknown/missing、3份kept文档，只有一次generate completed，记录为两个facet检索操作。对比旧正式同题的weak/0生成，证实该实际触发路径得到修复。该1题是预先单列的输入捕获，不能冒称完整回答质量、30题召回或新留出通过；日志1/1自动规则也不代人工验收。

### Saved Tests and Frozen Inputs

已读保存日志：evidence-led-red为40 failed/129 passed；首轮green为2 failed/172 passed，失败在golden测试将真实换行误写成转义文本；当前断言使用真实换行，evidence-led-green-verified为174 passed、3 warnings、13.63s。保留此前失败，不将不同集合或测试夹具问题混报为同一完整矩阵全绿；本Agent没有重跑。

`development-manifest-v1.json`在首开发调用前冻结30题、CR/E→E/CR两遍120调用、4短warmup及1次单列真实capture/1次capture warmup。参数9B/T0/none、旧max_completion_tokens4096、原重试/60秒均未混入有效预算实验；CR/E共享修复后的typed与同一原文context。新阶段所有英文正文硬门槛明确，但旧360评分保持原语言规则。唯一E须60/60并逐样本不退步才可选定。

已逐项核对actual-inputs-v1的30份original_payload都出自指定捕获文件：29份来自固定r1/CR4/c1，1份来自单列窄字段capture；formatted_context均完整包含在原human中，没有遗漏安全定界、来源头或第三文档。另读取新开发r1-CR实际30条HTTP输入，messages与对应original_payload逐字相同，30/30匹配。此为输入身份/格式证据，不代替生成效果。Prompt重放不包含实际检索成本与应用发布可用性，不以其首token或guardrails后文本冒充生产首受检正文收益。

新12留出继续待E选择后独立冻结；未选择前不创建或暴露。正式504、端到端质量/性能、最终矩阵和第3/4步资格仍待后续原门槛，不由当前实现复核授予。

## E v2 Independent Design Review

**Review date**: 2026-10-25。独立只读REQ-007、design v2、`validation/evidence-rules-v2.txt`、已归档v1质量记录及研究原文；未运行测试/模型，未修改源码，未创建新留出。Thinking QA在运行中，本节不授权中途改代码。E v1的44/60严格通过不足以选择；旧120计划实际只有90次生成，另一30个准备失败槽位继续保留。

**Initial decision**: 独立语言目标、明确比较输出项及保留原字段含义，针对v1实际失败，方向可检验且没有增加模型调用。但仅凭同形祈使词或According to前置短语不能高把握判断英语，D-02/critic F-02需在设计中收窄后才能准入；实施、实测及默认仍pending。

### D-02 / Critic F-02 — Language Prefix Is Not a Main-language Decision

| ID | Severity | Location | Symptom / impact | Root cause | Recommendation | Verification | Status |
|---|---|---|---|---|---|---|---|
| D-02 / F-02 | High（同一前缀误判链，不重复计） | design初始v2:53-56、REQ-007 | 法/西语同形祈使词或中文主句前的According to会触发额外英语指令，覆盖原问题主要语言，违背保守回退合同 | 词首或来源引导语被当成完整英语句式；没有继续验证主问题结构 | 同形祈使词要求额外独立英语结构；According to仅跳过到首个逗号/中文逗号，余下主句仍须符合已批准英语结构，否则退原规则 | Compare les、Describe la、Compare 模式下、According to + 中文主句均负例；中文来源名+明确英文主句为正例；顺序/并发缓存链不串语言 | accepted alternative in discussion；主句限制落盘前不标设计已关闭 |

1. **Fact**: 初始design:55把Compare/List/Describe/Explain及According to列为英语前缀。前三个真实自然语言反例不需要检索正文或模型输出即可触发判定：法语“Compare les pressions nominales de la pompe A et de la pompe B.”、西语“Describe la presión nominal del equipo.”、混合问题“According to 文档，青岚模块的版本是多少？”。critic另外指出“Compare 模式下，青岚模块如何配置？”，属同一过宽前缀。
2. **Trigger**: 这些问题没有独立明确的中英作答指令，故显式目标优先/冲突回退不能挡住该路径；把余下整段中文疑问都当设备名也不成立。这是设计层的可达反例，不伪称尚未实现代码已有红日志或模型已经误答。
3. **Cost versus impact**: 新逻辑会主动追加错误目标语言，而非单纯漏识别。critic按REQ-007边界未闭合标High有依据；修复只需收窄已选分支并添加几个永久正负例，成本小，不需要语言库、全文NER或LLM。
4. **Scope**: 属本次明确新增的每请求语言提示，直接影响已经冻结的语言资格和用户原要求，不扩展为任意语言理解或翻译功能。
5. **Alternative**: 接受主Agent提出的有界替代：Compare/List/Describe/Explain后须接独立结构the/how/why/whether，不凭单个同形词；According to只消费前置来源短语，到首个英文/中文逗号后重新使用已批准主句结构，无分界或不清楚即通用。显式其他语言/翻译/多目标/引用中的语言词继续优先退通用；“漏掉可识别英语但保留原要求”是诚实召回边界，不为提高覆盖扩大规则。祈使词收窄已于本次复读design:55落盘，According to主句限制仍待复读，不以聊天中的同意代替落盘。

### Research, Semantics and Cost

独立浏览[作者主页](https://www.ruder.io/about/)、[EMNLP 2024论文§4.3及§6.3](https://aclanthology.org/2024.emnlp-main.380.pdf)、[作者公开评测仓库](https://github.com/Cohere-Labs-Community/language-confusion)。论文区分语言偏离粒度，观察独立语言指令比嵌入式任务中的语言要求更易遵循，并显示few-shot效果随模型/场景而变。这只支持把语言目标单独呈现的本地假设；没有证明本机9B、T0、中文RAG上下文或该规则一定通过，也没有证明两个比较输出项的效果来自这篇论文。

v1非比较34条中，E的原文依据已保留DC和V3.4，却有6条英文主体失败及2条无据将V2.1限为“文档版本”。v2的原字段含义规则直接对应后一个已复现失效；两个比较项将记录数值关系与同条件推断分开，对应比较侧的关系遗漏。三项属于一次策略修订，E1/E2对照只能归因于该整体差异，不能单独宣称语言解析、规则位置或输出标签各自的收益。

规则不注入实体、数值、期望答案或检索文件名。只从原question取有限语言提示，异常/不确定退原要求；引用和设备名保持原文不会自动导致语言失败。原文依据是可见答案而非隐藏思考，仍只一次生成；完整正文中的限定计保留，但正确证据段不能抵消后面错误版本分类、缺项或无据结论。

字符成本可直接核对：当前v1规则202字符，v2冻结文字以“英语”填目标约288字符，以通用回退文字填目标约310字符（含其换行，不是token数，也不是最终完整消息长度）。增加约86至108字符的提示和一次小范围字符串判定，没有新增模型/翻译调用或依赖；双输出项及引证可能继续增加生成长度。真实输入/output tokens、原首受检正文与完成耗时仍须保存，不能从一次HTTP或更明确的规则推断更快。

### Execution and Qualification Boundaries

`design:58-62`保持每请求无状态render，缓存只存模板，不能冻结第一题语言；E关闭逐字原输入，坏E模板沿旧fallback，C独立且C+E未授资格。明确语言、混合语句、引用短语与未知语言回退、同缓存链顺序和并发、完整消息golden及三入口/HTTP一次调用是必要的实现验证；不以解析标签代替答案语言人工审阅。

开发仍用同30个已冻结实际上下文及原来源/定界，E1/E2与E2/E1两遍120计划槽，预算/解码/typed/C/R均按原确切组合。临时E1覆盖必须逐字重现原v1消息，仅用来固定旧对照；生产E2规则继续DomainProfile单源。首次调用前冻结新manifest及最终文字；不选择更容易的上下文，也不改manual或旧360语言口径。E2必须60/60且逐项不退步才允许选定后创建新12留出；未来504正式请求仍需同轮9F、同42题和原质量/性能门槛。

准备失败保留全部未执行槽、状态/body及unknown计时，不能补成功样本或以0ms参与分位数。此设计没有授予E默认、全局预算、Thinking或第3/4步资格；当前QA结束并解除源码冻结后，才按准入设计先红后绿。

## D-02 / F-02 Revised Design Admission

**Review date**: 2026-10-25。再次独立复读权威`design.md:55,60`：According to现仅跳过首个英文/中文逗号前的来源短语，剩余主句仍须满足批准的英语结构；无可靠分界、中文主句或不明语言均退通用。Compare/List/Describe/Explain另须紧接独立英语结构，法语Compare les/西语Describe la及中文模式名不凭首词强制英语。中文资料名加明确英文主句的正例与中文主句负例已列入永久回归。

**Decision**: D-02与critic F-02同链的设计缓解已实际落盘，标 **defended-with-alternative（design admitted；implementation/testing pending）**。当前无剩余已识别Critical/High设计阻断，允许推进已授权的本地红→绿；没有授予实际模型效果、E默认、完整验收或第3/4步资格。此前“According to主句限制待落盘”的状态由本节更新，实施、保存红绿、最终矩阵及新对照仍需后续独立核验。

Thinking QA已因基础设施故障中止，不再处于运行中源码冻结阶段，因此可继续不依赖模型的E2实现与本地回归；这不等于GPU已恢复或QA已通过。E v1未获资格、E2首调用前manifest、全部60样本质量与逐项不退步、新12只能选定后独立冻结、后续504正式验证等边界保持。没有创建新留出，也没有运行测试/模型或修改实现。

## E v2 Independent Implementation Review

**Review date**: 2026-10-25。独立读取language helper、Fast render、DomainProfile、unit/golden/HTTP E2E及保存日志，未先采用critic的实施结论。只执行了使用`uv run --frozen python`按文件载入纯helper的定向CPU检查；未运行pytest、模型、GPU探测或修改业务代码。实际E2模型输出尚未测量。

### D-03 — Unparsed Language Requests Must Veto the Hint

| ID | Severity | Location | Symptom / impact | Root cause | Recommendation | Verification | Status |
|---|---|---|---|---|---|---|---|
| D-03（与critic后来报告的F-03同根因） | High | `core/prompts/answer_language.py`初版`_INSTRUCTION/_EXPLICIT`与targets/英语fallback顺序 | 英文问句附加“不要用英语”“仅用法语”或分段语言要求，仍追加英语/中文单一目标，覆盖原用户要求 | 严格明确目标解析器没有覆盖的语言意图被当成没有语言要求 | 精确匹配只用于确认目标；其余未解释的回答/输出/翻译请求在targets与英语推断前统一退通用，不宽猜语言或增加语言目录 | 独立原9条probe、永久9条红绿及中文输出/写的直接对照；保留明确中英与引文非指令正例 | accepted；原9条已修复并复核，中文输出/写两条同链仍pending |

1. **Fact**: 初版只匹配句界后的answer/respond/reply in或有限中文指令。独立纯函数实际得到：`What is the rated voltage? Please do not answer in English.`、`Reply only in French.`、`Please use French.`及`请不要用英语回答。`后缀均返回英语；`Please reply in Chinese. ... Give the conclusion in English.`返回中文。全部按原REQ-007/design:54应保留通用要求。原结果完整保存于`/tmp/rag-readiness-20261025/evidence-v2-defender-language-probe.json`，不是从模型是否服从猜测此缺陷。
2. **Trigger**: 这些自然指令不在严格选择器的语法内，targets为空或只收集第一个目标，继而直接返回目标/英文前缀。新增的确定性目标行便与原问题冲突，现有196绿仅覆盖较窄语法，不能排除该路径。
3. **Cost versus impact**: High成立，因为本次生成热路径主动添加错误语言要求。把“能确定目标”和“发现未解释的语言意图”分开只需小范围字符串检查和已复现回归，成本低；不需要模型、翻译器、语言目录或通用NLU。
4. **Scope**: 属已批准的未知/多目标优先回退合同。不是要求识别任意语言，也不新增答案门槛；保守少提示仍可保留原问题和原语言规则。
5. **Alternative**: 接受精确已确认span mask后，对残余回答/输出/翻译线索先veto，再考虑targets和英语句式。已重新运行原独立9条probe，9/9与期望一致；保存永久回归`evidence-v2-language-red.log`为9 failed/21 passed，随后`evidence-v2-green-verified.log`为205 passed。另独立检验英文output/write的直接中文对应：`What is the rated voltage? 请输出法语。`仍返回英语，`Please reply in Chinese. What is the rated voltage? 结论请写英文。`仍返回中文。结果保存于`evidence-v2-defender-language-probe-after.json`，仅需补这两个已复现的中文线索与永久回归；同链尚不标实施闭合。

### Prompt, Request Scope and Invocation Count

独立解析源码常量，`DomainProfile.fast_evidence_led_rules`、冻结`evidence-rules-v2.txt`及`tests/fixtures/fast_evidence_led_prompt.json`规则逐字相同。仍是DomainProfile单源，不在helper中隐藏设备、数值、答案或不同题型的特例；helper唯一输入为原question，未读检索正文、manual、来源名或期望。

`core/fast_mode.py:269-309`继续在原human与重读后追加规则，原/no_think最后。静态模板验证允许语言占位，渲染时语言值为函数局部变量并复制values后填充，闭包只保存静态模板；C判断与E语言独立。`test_fast_answer_contract.py:216-252`确实经过同一个`_get_chain`顺序复用与async gather，覆盖英语、显式中文、未知法语及解析异常退通用，不是只重复构造新prompt。未发现第一题语言被缓存或请求间共享可变状态。

E默认仍false，正常off和坏规则回退由`test_fast_answer_contract.py:182-213,59-76`验证完整消息；E单独新增不改变system，context只一份，question次数与原R一致。显式语言指令保留在原问题中，helper不会翻译或改写用户问题。更保守veto可以降低提示召回，但不能用来覆盖或删除原始要求。

`test_fast_citation_prompt.py:66-163`走sync/async/stream三个入口，检查一次generate、请求budget生命周期、正文引用、PII清理及Fast grounding的None/judged0/degraded合同。`test_control_policy_e2e.py:13-158`经真实SDK到MockTransport，JSON/SSE均一条HTTP，原模型/none/旧预算字段与护栏保持。这里HTTP用例主要覆盖通用语言值；显式中英语言绑定由真实缓存链单元与完整消息golden覆盖，两者共用同一render。未把mock答案当作模型实际遵守英语或比较关系的证据。

### Saved Evidence and Pending Qualification

保存初红日志为3 failed/33 passed/1 error，包含尚无新helper模块；初绿为196 passed/4 warnings/12.60s。本次独立发现促成的语言红为9 failed/21 passed，随后205 passed/4 warnings/12.29s，原失败均保留，不以较大集合全绿抹去中途缺陷。warnings包含既有jieba/SWIG和当前NVML不可用；它们不证明GPU恢复。最终完整矩阵、Ruff及修复commit仍由主流程完成。

已读取`development-manifest-v2.json`与`development-inputs-v2.json`：同30实际上下文，E1/E2、E2/E1两遍120计划，4次原native warmup，T0/none/旧预算字段，C=false且judge/全局预算off。保存的`evidence-v2-input-replay-check.json`记录30份E1消息逐字复现以及7个英文问题获得英语hint；这里只确认该保存记录与配置，不据hint正确推断回答质量。后续新增指令回退必须继续保持这些原输入和E1基线，不改期望或使用历史成功输出替补同期失败。

D-03同链最后两条修复复核后，才可冻结实施进入GPU恢复后的真实对照。E2仍须全部60样本合格且逐项不退步，候选选定后才创建新12，随后504端到端验证；当前没有新留出，也没有默认或第3/4步资格。原GPU故障与中止QA记录继续独立保留。

### D-03 Continuation — Chinese Output and Quoted Code

原中文“输出/写”两条已由主流程加入永久红回归（`evidence-v2-language-output-red.log`为2 failed），当前 `_UNRESOLVED_REQUEST`已补这两个最小线索。独立再次运行前述全部11个纯helper检查，11/11与期望一致；因此先前中文两条的pending状态已解除，没有扩展语种目录或猜测目标语言。

随后独立核对critic指出的标准围栏引用：`What does this note mean?`后接三反引号或`~~~text`围栏，其中只有`Reply in Chinese`，当前仍返回中文。两种完整输入和实际结果保存在`/tmp/rag-readiness-20261025/evidence-v2-defender-language-probe-output.json`。这是同一“说明内容不能变成实际语言要求”边界：严格指令span识别把围栏内文字mask掉后直接选了中文，而非用户真正要求中文。接受检测到fenced内容即退None的最小替代，无需Markdown parser或增加模型。仍计D-03/F-03同一链；围栏回归修复前不把High标实施闭合。未并发运行任何pytest或全量矩阵。

## E v2 Final Implementation Admission

**Review date**: 2026-10-25。已独立复读最终`answer_language.py:31-52`：遇三反引号/三波浪号先返回None；完整肯定指令才用于目标选择，残余未解释线索仍先veto。中文输出/写及围栏均只触发通用回退，没有新增语种目录、Markdown parser或模型调用。重新执行保存的同13个纯helper检查全部通过，原期望未改；结果为`/tmp/rag-readiness-20261025/evidence-v2-defender-language-probe-final.json`。原失败文件均保留。

同时复核正式critic F-03（`review/critic.md:127-139`）：事实、可达路径和最小修复与本defender自行复现的D-03一致，按已有五步裁决合并追踪。**Decision**: D-03/F-03标 **implemented / targeted verified**；当前无剩余已识别Critical/High实施阻断，E2实施准入通过。修复commit和tracking四列尚待填，不标closed，也不把本地语言提示正确当作回答语言、语义或性能已验收。

准确测试范围：`readiness-backend-matrix.log`为2305 passed、6 skipped、4 warnings、480.98s，完成于最后围栏两行修订之前。围栏永久回归先2 failed/32 passed，随后`evidence-v2-language-final-green.log`为70 passed、1 warning、2.13s，覆盖语言helper与缓存prompt；本defender只另执行纯helper13例，没有重跑pytest或全矩阵。不能将较早矩阵表述为含最后修订的再次完整执行。

单源规则、每请求无状态绑定、缓存顺序/并发、正常off/坏模板回退、三入口一次生成与HTTP原护栏的前述复核结论保持。当前仅允许在GPU环境恢复且满足冻结manifest条件后执行既定E1/E2开发；准备失败留槽、E2全60合格及逐项不退步、选定后新12留出、504正式对照及默认off不变。未运行模型、未创建新留出、未修改业务代码。

## E v3 Independent Design Review

**Review date**: 2026-10-25。已重新读取`docs/specs/prompts/defender.md`、`core/AGENTS.md`、`tests/AGENTS.md`以及REQ-008、design v3/v3.1和tasks；独立检查现有E2的`_get_prompt`、DomainProfile、typed parser及缓存/golden/HTTP测试。除AST隔离执行既有纯正则提取函数外，没有运行测试、真实模型或修改实现。本节评审准入范围为v3.1提示策略，不授予实际回答质量、默认或第3/4步资格。

### Evidence, Strategy and Cost

本defender已全文审阅恢复后的非比较34组、68个实际样本：E1与E2均26/34。独立critic的比较子集两臂各18/26，合计均44/60；两轮同臂重复正文由各自真实记录映射确认。E2的manual与英语通过，仍被附加错误事实否决：晨星45摄氏度与暮云50摄氏度被说相同、实际三来源被排他概括成一个设备、已有电压值却宣布数值关系未知。细项保存在`data/eval/readiness-recovery-20261025/quality-v2-defender.json`和`quality-v2-critic.json`。因此删去所有问题固定套用的比较槽，保留证据/限定/语言且只对明确任务加关系提示，针对的是本轮实测错误；不需要新增修复生成或放宽完整性标准。

独立核对[Wenhu Chen主页](https://wenhuchen.github.io/)、[PoT原论文](https://arxiv.org/abs/2211.12588)与[单样本实现](https://raw.githubusercontent.com/TIGER-AI-Lab/Program-of-Thoughts/main/run_gsm8k_zs.py)：其关键机制确有模型生成程序及外部执行，当前策略并未实现该机制。因此仅把分离计算对象和结论关系作为本地假设可接受，不能借论文结果声称本策略获得确定性计算或同等收益。

也核对[Let Me Speak Freely原论文](https://arxiv.org/abs/2408.02442)、[作者代码与后续更新](https://github.com/appier-research/structure-gen)和[Will Kurt的回应](https://blog.dottxt.ai/say-what-you-mean.html)。后者质疑提示不同和二次模型解析带来的归因；该争议支持本轮保留同实际输入、原始全文和人工语义审阅，不能推出所有结构限制必然有利或有害。本次将无条件槽改为条件指导及缩短基底是组合策略；E2/E3两臂不是“门控一个因子”的纯消融，不应分别量化门控、删槽或关系符号的独立贡献。

成本核对：按design:88-93待冻结文字，英语目标下E2规则288字符、E3非比较177、E3比较320；通用语言目标下分别310、199、342。也就是非比较少111字符，比较分支反多32字符。这是字符诊断而非token计数或速度证明。`metrics-development-v2.json`实际首受检正文E1 P50/P95为1522/3747ms，E2为2385/5073ms；两臂usage均缺60条，必须保持unknown。design:95的本地处理小于1ms是待验证预算，不是已测SLA；后续仍应分别观察两分支输出长度与实际延迟，不能因为规则更短或移除槽位预称总体提速。

### Findings and Adjudication

| ID | Severity | Location | Symptom / impact | Root cause | Recommendation | Verification | Status |
|---|---|---|---|---|---|---|---|
| D-04 / critic F-04，同一根因 | High | 初版`design.md:80,93`；`core/retrieval/comparison.py:29-55` | “不要比较”、引用短语解释及多属性输入也触发“本题明确要求比较”，直接违背原问题并重引入非比较污染 | 中文使用非锚定`re.search`；返回attribute字符串不证明单属性，更不证明肯定命令 | 在提示选择层添加有界肯定位置与否决条件；不修改共享检索parser，未知只用基底 | 独立AST纯函数复现4负例、2正常/单位前置正控；永久回归及实现待完成 | defended-with-alternative；v3.1设计已落盘，允许红绿，未closed |
| critic F-05 | Low | 初版`design.md:74`研究署名 | “原作者复现实验”容易把外部回应作者误作原论文作者 | 引用标签不准确 | 明写“.txt作者Will Kurt的复现/回应” | 原文章页首署名Will Kurt，论文作者名单不含该人；design:74已改 | accepted；文档修订已核验，无编码阻断 |

### D-04 / F-04 Five-step Decision

1. **Fact**: 在收到critic正式发现前，独立读取`comparison.py:32-55`已识别提取与命令判定的差距。随后仅抽取原函数AST、注入stdlib `re`执行：`不要比较甲设备和乙设备的额定压力，只报告甲设备的数值。`返回两设备与`额定压力`；`请解释“比较甲设备和乙设备的额定压力”这个短语，不要进行实际比较。`返回两设备与`额定压力”这个短语`。中文`额定压力和额定流量`及英文`voltage and power`也都返回非None。由此确认critic事实，不依赖其权威或模型猜测。
2. **Trigger**: 初版design:80把任一非None用作附加design:93强指令的唯一条件。前两题实际要求不比较或解释短语，却被追加肯定比较；后两题不满足REQ-008的单属性前提。属于E启用后的可达新增路径，已有retrieval witness并未在此判断原请求意图。
3. **Cost versus impact**: High成立，原用户否定会被系统新增任务冲突覆盖。采用只控制可选提示的窄选择器成本低，不需要第二模型、通用NLU、实体识别或单位解释器，也不必改变已有检索行为。
4. **Scope**: 这是本设计“非比较不附比较任务”和保留原问题的直接边界。不是借机修共享typed的所有语法，也不要求覆盖所有合法语言表达；保守退基底仍能把完整原问题送给原单次模型。
5. **Alternative**: 已复读`design.md:106-117`。新增`core.prompts.answer_task.comparison_instruction_applicable`只接收原question，先拒绝引号/反引号、明确否定及非肯定命令位置；只允许有界单位处理前置分句，原typed提取后再拒绝并列属性。正常中文/英文比较和实际单位前置题仍为正控。异常只退基底，语言/证据指导与完整原问题保留，不读context/manual、不回填设备或数值，不改共享parser。替代恰好处理已复现触发，不宣称普适意图证明。故设计决策为**defended-with-alternative**，准入实现红→绿；永久回归、独立实施核验、修复commit与tracking四列尚未具备，不标closed。

F-05同样按五步核验：署名事实为真、错误归属在原标签可触发、纠正成本只是一处文字、属于本轮研究证据范围、准确标注外部回应作者即为充分修正。当前design:74已采用该文本，不需要额外研究或另立工作项。

### Hot-path and Validation Boundaries

`design.md:82-85,99`保留DomainProfile单源、每次render计算当前语言/比较值、缓存只存模板。实现需沿用真实`_get_chain`的顺序与并发交错回归，覆盖比较、非比较、未知、异常，不能只各建新模板；两个新占位必须完成静态验证，缺key/坏模板按现有旧模板回退。E关闭应验证整个消息逐字原样。三入口及JSON/SSE均应维持一次HTTP、原/no_think、引用/PII、预算和Fast `None/judged=0/degraded`合同。选择器返回不适用只意味着不加可选指导，不能变成回答质量0或禁止正常生成。

v3.1只读原问题，不触碰主体witness、0.35阈值、候选池、检索终态、changed retry、裁剪/publication、shared_state、API及持久化。新规则说“有可确证同维度数值时”是模型任务条件，并不代表程序已验证证据归属、换算或共同工况；出现关系符号仍需逐句审阅，其他属性、物理规律或整体性能不得因此补入。默认E关闭，C/E组合继续不授资格。

认可`design.md:101`的同期E2/E3→E3/E2两遍120计划：同30实际上下文/来源编号、T0、none、引用/R/typed、旧预算字段及C/global/judge预算关闭。首调用前冻结最终文字、选择器和manifest，并验证E2实际完整消息仍逐字重现旧输入；profile新增key不得暗改对照。保留每臂独立进程、16token预热及全部失败/unknown槽，原manual、全局附加事实/引用和英语正文硬门槛不变。不以最近一次成功答复替换失败、不用二次模型补结论。E3全60严格通过且逐题不退步后才可选择并创建新的12盲留出，后续504对照仍对同轮9F判断默认性能；不能用慢E2的改善替代该资格。

当前QA恢复run已停止且其原report保留，这不授予Thinking验收。运行身份的临时输出排除修复由主流程处理，本设计不扩展为通用快照/一致性工作；重新运行前应冻结实际源码和实验身份。设计v3.1已无剩余已识别Critical/High阻断，允许已授权的最小实现及红绿；真实模型效果、最终矩阵、默认与第3/4步仍pending。没有创建新留出或更改任何质量门槛。

已交叉读取正式`review/critic.md:153-199`：F-04/F-05与上述独立事实和裁决一致，tracking状态仍可保持open；本节的design admitted仅说明替代方案已写明，不等于实施完成或真实验收。

## E v3.1 Independent Implementation Review

**Review date**: 2026-10-25。独立复读`core/prompts/answer_task.py`、`core/fast_mode.py:244-336`、DomainProfile、永久selector回归、prompt/golden、三入口和HTTP E2E；再交叉核验正式`review/critic.md:202-220`。没有执行pytest、模型或GPU任务。纯CPU核对只从当前源码AST载入既有typed与新selector函数，未改实现、测试或实验数据。

### F-04 / D-04 Final Bounded Implementation

初版31行selector已按v3.1在提示层拒绝引号、明确否定、非肯定命令开头及并列属性，只允许有限单位处理前置句。独立8项正负例全部符合；当时实际30个问题也只选13比较、17非比较。不过，critic随后报告的两条无引号元语言输入仍能命中，不能用原8项通过为此辩护。

对此同链续项按五步裁决：

1. **Fact**: 独立纯执行确认`比较甲设备和乙设备的额定压力这句话是什么意思？`及`比较甲设备和乙设备的额定压力；这里只解释这条指令的含义。`原返回True；typed前者attribute为`额定压力这句话是什么意思`，后者为`额定压力`。critic事实成立，属于已批准解释/转述回退边界。
2. **Trigger**: 问题以比较开头、无引号、没有既有否定线索，故通过命令位置并获得“本题明确要求比较”。原问题实际解释短语/指令，强提示与任务不同；不是单纯解析召回不足。
3. **Cost versus impact**: 仍为F-04/D-04同一High链。两行保守否决可处理已复现输入，不应重新扩充共享检索parser或构建意图分类系统。
4. **Scope**: `design.md:112,119`已将此类解释请求及覆盖成本写明；只撤掉可选提示，原问题和基底不变。普通“比较…并解释比较结果”应继续作为正例，不能对所有“解释”字样一律禁止。
5. **Alternative and verification**: 当前`answer_task.py:13-14`只针对“这/那/该＋句话/个句子/条指令/个短语”退False。独立重查前8项、两条新负例及普通解释比较结果正例，共11/11符合，未改期望。两条新例已进入永久测试并先红后绿。新正则不会输出实际任务、实体或数值，覆盖较复杂合法比较的损失已披露，不宣称穷尽元语言理解。

**Decision**: F-04/D-04本次已复现问题标 **implemented / targeted verified**，无剩余已识别Critical/High实施阻断；可以继续主流程完整矩阵和冻结后的真实实验。tracking可保持open；提交、最终矩阵和真实效果尚未由本节证明，不标closed。

### Prompt Binding, Fallback and Calls

新helper只接收question；空白压缩、前置句删除均为局部匹配变量，未写回送模型的原问题。两个对象和attribute由现有typed语法候选提供，原检索parser/witness、阈值、候选池和终态没有修改。helper只返回可选指导是否适用，不进行换算、排序答案、证据抽取或缺项判定。

`_get_prompt:252-266`仅在E启用时要求两项profile文字非空，并以无参数format检查固定比较文字；`278-295`验证两个动态占位。缺项、未知占位或非法格式均落现有`_stream_prompt, False`，没有增加外抛路径。E关闭时不读取或验证新key，完整off消息仍由golden对照原路径。此处bool用于选择提示，不是grounding分数，不将不可用写为0。

`render:307-327`分别计算当前请求的language与comparison，selector异常只留下空比较文字并记录异常类型，不影响原问题、context、证据基底和已计算语言。最终复制values后绑定，不修改调用者字典。缓存保存静态rules和Runnable；语言/比较值均为每次局部变量，未写单例或shared_state。`test_fast_answer_contract.py:221-265`真实复用同一`_get_chain`并交替、并发处理比较/非比较/未知语言，验证文字只出现在适用请求；异常回退同时核对原问题仍出现两次，保留原R重读。

独立AST常量检查证明DomainProfile的基底/比较文字、两份冻结v3规则、golden及design待冻结文字逐字一致；没有在helper或模板中放设备、答案、题号或expected。`test_fast_citation_prompt.py:66-166`在E=true/C=false下覆盖同步、异步和stream的比较及非比较分支，断言一次generate、预算正常关闭、正文引用、PII清理及Fast grounding为None/judged0/degraded。`test_control_policy_e2e.py:13-168`经client与真实SDK MockTransport覆盖JSON/SSE一次HTTP、none/原预算字段和护栏；该现有交叉矩阵中C=true，验证独立组合接线，不能据此把C+E授予真实质量资格。没有生成后补写、额外检索或第二次模型调用。

### Saved Checks, Actual Inputs and Cost

准确保存范围：`data/eval/readiness-recovery-20261025/evidence-v3-red.log`为36 failed/104 passed；`evidence-v3-green.log`为174 passed/1 warning/10.09s。随后新增元语言红为2 failed/18 passed/1.58s，修订后`evidence-v3-metalanguage-green.log`为60 passed/1 warning/2.20s，覆盖helper和缓存prompt。174项结果先于最后两行修订，不能冒称最终版本已重跑全后端矩阵；本defender只读这些日志，未并发重跑测试。

最终两行修订后，独立再对实际30个冻结问题执行纯selector：13个comparison题为True、17个非比较为False，无不符。按该最终helper做900次暖CPU调用：比较390次P50/P95/max约0.00459/0.01078/0.02633ms；非比较510次约0.00210/0.00426/0.02288ms。该局部测量不含模块冷导入、LangChain render、检索、推理或受检发布时间，只验证有限输入上的选择成本，没有普适时延承诺。前述非比较少111字符、比较多32字符的提示成本限定仍成立，必须由真实输出决定总收益。

`evidence-v3-input-replay.json`保存E2原30次system/human逐字一致；本defender读取该结果并核对`run_answer_contract_probe.py:47-56`确按E1/E2显式加载v1/v2冻结文本。`development-inputs-v3.json`原继承的baseline_rules_path误写v1并未被该probe消费，没有发现实际对照载荷错误；首次模型调用前已改为v2，当前字段与manifest一致。此项为已修正的实验描述，不另升为业务High。

已读取v3 manifest：同30实际输入，E2/E3→E3/E2、120计划生成、4次原16token预热、每臂独立进程、T0/none/引用/R/typed、C与全局/judge预算关闭，全部失败/unknown槽保留。E2通过临时profile覆盖固定旧规则；E3使用生产单源。没有把manual送入提示或使用理想检索文档替换实际context。真实调用尚未据本节授予通过，E3仍需60/60且逐项不退步，之后才可创建新12留出并执行504正式对照；默认、Thinking及第3/4步资格均不变。
