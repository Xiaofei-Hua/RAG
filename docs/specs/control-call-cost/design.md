# Design

## Approved Decisions and Hypotheses

v2，2026-10-25。以78dc9df当前默认行为为baseline。用户已确认第1、2步及真实模型对照，授权范围包括必要实现/测试/隔离测量；不修改业务数据库、部署配置或共享Ollama服务。所有实验开关初始false，独立回滚。未通过质量门槛不默认启用。

H1：在现有intent调用中保留Agent查询构造能力，可将纯检索首轮4+m次逻辑模型操作降至3+m（m为核验声明数），避免先前直接使用原问题跳过Agent的质量损失。
H2：独立intent/grade的简短结构化判断可尝试关闭隐藏思考；Fast已有/no_think提示，显式提供方设置是否进一步获益必须实测。联合规划、深度生成、judge首轮不改推理策略。
H3：本机Ollama0.24.0只读取max_tokens，而安装LangChain会映射成max_completion_tokens；用途绑定须验证真实HTTP载荷，不预设较小答案上限。

性能目标为深度首段P50相对降低25%、Fast20%，P95超过同配置baseline的5%视实质退步（仍报告所有差值，不称统计显著）；目标不是保证，先逐因子再按通过项组合。保持完整受检正文发布，所以本轮首段改善来自处理时间缩短。

## Architecture

### Stage A: Query-preserving joint planning

新增RAG_QUERY_PLANNING_ENABLED=false，与旧RAG_DIRECT_RETRIEVAL_ENABLED独立；新开关开启时不得在规划缺失后落入旧的原问题直派捷径。复用IntentClassifier的一次结构化调用，在DomainProfile单源加入intent_query_plan提示与可选retrieval_query字段，并要求字面retrieval_only=true；字段只允许非空有界字符串，其他值变None，不丢失已解析intent。

提示明确保留实体、关系、数值、日期、比较两侧、否定和用户要求，输出检索查询而非答案/假设事实；计算/换算/混合/不确定需retrieval_only=false及query=null。不是新增独立规划调用。关键词捷径没有生成计划，保持原Agent。

chat JSON/SSE只把解析出的可选查询传到shared_state.intent_retrieval_query。AgentSkill在原before-hooks之后检查资格：既有rag_query+有限置信度门槛、rewrite_count=0、无conversation_history、无relevant_memories、仅一个当前HumanMessage、默认system_prompt；工具集合严格为既有rag检索工具及calculator/unit_convert，且retrieval_only必须为True。仅rag_retrieve或唯一rag_retriever可被复用；其他工具集回原模型。把标准AIMessage tool_call query替换为规划查询，原context.question不改，工具调用ID仍独立生成。每次执行均从context读取，不在单例保存请求数据。

范围选择意味着多轮和记忆增强请求仍走Agent；classifier即使产出建议也不会跳过它们。联合规划提示只基于当前问题，不声称已消费未提供的历史/记忆。模型路由与查询效果仍需真实对照，置信度不构成正确性证明。

### Stage B: Purpose-bound model policies

新增CONTROL_LLM_NO_THINK_ENABLED=false（独立intent、grade）、FAST_LLM_NO_THINK_ENABLED=false（Fast sync/async/stream）。通过models层小型bind helper派生Runnable，不修改get_llm单例或共享config。
联合规划开启的intent使用planning用途，不关闭思考；其他intent/grade可绑定reasoning_effort=none。Fast保持已有/no_think文本，同时实验显式参数。深度generation/judge/agent/rewrite等不接入这些用途绑定。

另设OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED=false，仅用于intent/grade/Fast用途的独立参数兼容实验T。T沿用现有max_tokens配置值，通过extra_body.max_tokens匹配Ollama0.24.0实际字段；C/F无思考实验不同时开启T，保证与A的有效token预算相同。T单列完整性/截断/成本结果，不把恢复限额的收益归给关闭思考。真实请求记录确认字段映射。不将4096改成更小答案预算。限定对明确本地Ollama兼容配置显式启用，不推断所有提供方支持。
提供方BadRequestError时在同一操作内最多一次回退原模型配置，其他网络/解析失败沿原有重试和请求截止时间；不捕获取消或BudgetExceeded并继续。物理HTTP尝试记录包含回退与SDK重试，不能以逻辑操作数冒充物理成本。字段不支持及原路径失败均有回归。
配置按进程启动读取；改开关后重启自有评测进程，避免链缓存保留旧策略。

## State Contract

intent_retrieval_query：chat边界唯一生产，Agent只读；primitive str|None。harness每请求显式写None再合入本次受信任内部输入，checkpoint历史不能遗留本轮计划；公开ChatRequest无注入字段。历史/记忆仍作为独立状态提供。正常tool_call协议留在messages，计划元数据走shared_state浅合并整键。
不新增持久化、数据库或外部REST字段。prompt新增可选key保持现有profile默认兼容。新env语义与shared_state键在CHANGELOG标注迁移/关闭方式，agent/AGENTS记录所有权。

## Degradation and Invariants

- 新计划无效/资格不符/工具发现异常：原Agent；新开关优先，禁止降为旧直接派发。
- 分类提供方/解析失败：None置信度、保守rag降级，不能把失败当有效低置信度普通聊天；先用红测试验证触及路径。
- 参数400：一次legacy配置回退；额度/截止/取消仍终止，原有熔断不变。
- grade未知保留None，原有bounded rewrite不变。
- retrieval accept/weak/conflict/empty、filter权限边界、最终kept-set、grounding max16/batch1/concurrency2、PII及完整发布边界均保留。
- 新规划不能输出或放宽filter，不引入模型提供的任意工具名。
- 不实施全局调度或分段发送，不以更少来源、更少声明、较短答复预算换速度。

## Validation and Experiments

1. 红绿：模型字段/用途隔离/400回退/额度；intent_query_plan golden与严格可选解析；保留改写查询的标准工具调用；拒绝历史/记忆/计算/自定义工具/低置信度/缺计划；并发和新轮清旧；真实GradeSkill及client JSON/SSE贯通检查与grounding未知语义。
2. 真实提供方短控制：冻结分类、相关/无关/明确未给信息、计算/换算/混合、比较、桥接问题；相同权重/温度，A与用途候选轮换，观察真实参数、思考输出、结构完整、判定及token/耗时。失败完整保存。
3. 真实端到端：复用acceptance/public_qa的隔离存储与scope代理，既有公开题作回归，不称新盲测；固定公开development子集包含先前已失败的比较/桥接，以及中文事实和有/无答案，另加入未用于提示调优的独立详细控制。参考答案不得进入模型输入。
4. 先A默认、P仅联合规划、C仅控制无思考、F仅Fast显式无思考。每次仅一个本地模型测量任务，使用相同GPU设备、索引、证据预算/生成配置/核验配置。候选出现实质质量退步停止推广，保留默认off；通过者再做组合及AB/BA重复（至少3个配对轮次，单并发及四并发；二并发可作补充诊断）。重复问题单列，应用缓存每变体隔离，provider缓存未清空需明示。
5. 复用现有HTTP调用抓取与request_cost/profile。JSON用于质量逐题对照，SSE记录客户端首个非空受检正文和完整完成时间；两者口径不能混为TTFT。官方F1/EM辅助，自由长答案由主Agent及独立评审Agent逐题核对必要事实、限定、引用及新增无据内容，不称外部真人盲审；missing/unknown不得计正确拒答。超时保留计划分母。
6. 没有业务集时以公开+合成控制给出有限结论，不承诺未知问题绝对等价或直接默认推广。测试不得与计时共享GPU/争用CPU；独立评审仅审代码/落盘结果。

## Review, Delivery, and Rollback

完整critic+defender独立并行评审设计；修订后无未处置Critical/High才编码。实现后两方独立复核代码、测试和测量。tracking在有真实commit与永久回归证据后才closed。
以下可独立审查切片：规格；用途策略及回归；联合规划及回归；测量工具/报告可另片。每片控制非机械行数。只做本地commit，不创建远端PR或推送。
最终uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/及现有必要集成检查；定向ruff，完整矩阵结果落盘。无前端更改。每项实验关回false并重启可回滚；不自动改.env或重建业务索引。

## Review Revisions v2

- 结构化绑定顺序：intent/grade先在原BaseChatModel上构造with_structured_output完整模型/解析Runnable，再对该Runnable bind用途kwargs，最后组装prompt。不能先llm.bind再委托with_structured_output（本机版本会丢绑定参数）。legacy结构化链单独保留。Fast直接绑定原模型。使用本机真实ChatOpenAI+httpx.MockTransport验证sync/async/stream实际HTTP，不只测试假的bind函数。
- fallback只包装模型/结构化Runnable，限定BadRequestError；fallback前用一个纯透传的RunnableLambda检查work.check_active，再进入完整legacy链，因此原截止/额度已失效时不再发第二次HTTP。构造/未知配置异常回原Runnable，不吞取消。原网络/解析错误仍由技能既有重试处理。
- 本地能力范围明确为源模型openai_api_base的http loopback（127.0.0.1/localhost/::1）、端口11434及/v1路径。其他端点不绑定实验参数、不探测外部服务；显式记录未适用。用途kwargs不变更共享原模型对象，不覆盖已有extra_body中的其他选项。
- 将字段兼容T与关闭思考C/F拆分，避免改变有效输出限额后错误归因。联合规划P仍保留基线思考与有效输出限额；该调用使用planning用途。
- Fast实测使用独立固定小语料控制（复用acceptance的本地真实上传/来源/正文路径并新增详细限定控制），A_fast与F用同语料和参数，并显式设置RETRIEVAL_CANDIDATE_FUNNEL_ENABLED=false（acceptance工具自身默认true不能冒称当前默认）。不得仅把public_qa mode改fast：现有ScopedHarness不会拦截Fast路径。公开12题只用于Thinking，参考答案/scope不变。
- 当前input before-hook只做BLOCK，并未脱敏HumanMessage；不宣称其会脱敏联合查询。本轮沿现有输入/输出PII契约，correction_original_question继续既有脱敏；不扩展为输入安全重构。

测量同时报告联合计划实际应用次数及Agent回退次数；仅逻辑调用减少不能替代物理HTTP或质量收益。采用固定无正文的应用日志/技能metadata计数，避免引入新的跨请求可变状态。

## Final Experiment Decision

2026-10-25：[真实结果](results.md)、[独立评审闭环](review/tracking.md)、[测试证据](validation/test-evidence.md)已归档。P减少物理调用但出现错误拒答；C控制调用更便宜，但端到端仍有新增无据关系；F事实保留而正文来源定位减弱；T缺长输出完整性证据。因此四个开关全部默认false，不修改业务部署配置。

按预设条件，未通过质量门槛的候选停止重复和组合；没有可进入至少3对AB/BA的候选。单轮pilot的延迟变化只作描述，不宣称稳定收益。没有按失败题继续调答案提示、放宽质量门槛或实施第3、4步。

按新增Research When Progress Stalls规范，已在结果文档记录LLMCompiler与IRCoT的论文/作者实现、适用限制和下一步最小实验建议。本轮验证否定了“通用改写即可保持质量”的当前方案；依赖保留与原问题约束分离仍是待验证方向，没有据外部论文直接启用新策略。


## Decision Method Revision — 2026-11-06
后续探索准入参照[分层决策设计](../rag-evaluation-decision-gates/design.md)：关键回答/状态/发布契约仍严格，探索与默认资格分离，裁判诊断按实际下游影响分级，观察失败不直接等于因果归因。此说明不修改任何已冻结协议、原PASS/FAIL/None或默认；后续控制单因子须另冻新版本，不能冒称原三轮已完成。第3步的排队诊断/设计与第4步的安全段落收益分别判断。

## Control Requalification v2 — 2026-11-06

本节仅为原REQ-003/004/005/007/008的已实现控制因子重验，不改历史P/C/F/T结论、不新增生产代码或默认值。用户已授权自主完成和质量合格后推广；此次只授予隔离实验资格，不等同于上线。

### Hypothesis and Scope
D2已观察到的12条完整真实输出全部满足原契约，但原三轮实验仍不完整。控制阶段占当前受检正文等待55%–81%；验证intent/grade显式关闭思考是否能保持决策与端到端质量并降低首段等待。独立因子D2/C2仅CONTROL_LLM_NO_THINK_ENABLED不同；agent/rewrite、完整生成规则、P4核验、标题过滤、检索及预算相同。模型qwen3.5:9b，原生0.24.0-format-backport，默认关闭。

### Frozen Experiment
见validation/requalification-protocol-v2.json。复用原6道公开开发题和19份文档，3轮D2/C2、C2/D2、D2/C2，共36请求；每场新进程与存储，单并发，额外6次原native短预热分开记录。保持原工具真实调用、完整回答和所有原manual。独立12题仍封存，此前名为holdout_multisource的开发题已经暴露，不能再称盲测。
已恢复namespace rag-ready-20261106，使用原保存的backport和只读模型挂载。先于embedding装载做零token预载，服务keep_alive=1h且两臂相同，记录33/33 GPU实际驻留；防止原v2闲置卸载造成CPU混合运行。业务服务与.env不改。

### Decision and Stop Rules
主指标为受检正文P50降低至少25%；P95不超过基线1.05倍作为保护边界，同时报告总时延、失败及真实调用数。按实际全部计划槽记账，缺测None不填零、不剔除失败；6题的重复不是18个独立题，不宣称统计等效。
逐题先判用户明确任务、必要事实/条件/建议/否定/正文引用，再比较胜平负。候选新增实质退步阻止该范围推广；共享的非目标缺陷单列，不能要求本性能因子修复全部历史问题。核验错误若影响发布、阻断、警示或置信度，同属实质问题；只有确认无下游影响的内部措辞差异才记诊断。未知、正确拒答的None、未报告usage均保持原语义。
观察到候选实质错误即停止推广，凭配对输入/调用链判归因；归因不明保留未定。独立复核确认继续重复无信息收益才停剩余场次，全部未测槽仍为None，不以选择性补跑拼PASS。环境失效另记runtime_invalid。成功仅允许冻结独立留出和混合负载，不直接启用默认，不将本控制结论代替Fast资格。原draft及D2 v3缺失第三轮不追溯改判。

### Validation and Rollback
生产源码保持当前已验证版本，复用完整2587 passed、6 skipped的矩阵和既有控制用途/None/预算/400回退golden及JSON/SSE回归，不因文档和新测量重复全量。协议、源提交和临时runner在首请求前冻结；执行后主Agent及独立critic/defender核对原始实际证据，争议不乐观判分。所有实验开关继续默认false；停止自有隔离进程即回滚，不更改共享业务服务。

### Review Clarification v2.1
既有runner的summary与all_attempts部分分位数采用nearest-rank，且summary含成功样本筛选，因此只作诊断。正式重算读取每个(arm, round, case_id)原始sample，保留两臂各18计划槽及失败，使用线性(N−1)q计算受检正文与总延迟；缺测保留None并使资格未定。quality_pass和runner_exit同样不代表完整人工契约。无需改动当前runner或生产源码。

## Supported Comparison Relevance Recovery

### Evidence and Hypothesis
冻结U4实际Thinking的cp11：retrieval为accept/未降级，正确返回Westhaven 0.26 m³/s@45Pa以及Norwick明确“No airflow rate is specified”资料；grade原prompt已明确负证据也相关，模型仍在335ms返回no，随后rewrite经历两次60s HTTP超时及工作预算180s，最终只有限额文案。Fast同题正确交付936与未提供及不能排序。不是缺少提示规则，而是已经有确定相关证据后又由概率判断否决它，触发无信息收益的循环。
复用既有typed_comparison、comparison_witness与实际evidence_relevance作为受限相关性判据，取代这个重复控制调用。这里判断资料与对象/属性相关，不保证给出肯定比较或完整数值；生成仍需表达未知/冲突并接受已有核验。沿此前RAGChecker coverage/noise分解工作，不再叠提示或额外模型修订。

### Algorithm and State
将comparison_selection内现有“完整问题+原集合无metadata冲突+全部score已知+每对象有>=0.35原文witness”抽为公开模块内纯函数comparison_is_supported(question, documents)。selection复用它，继续检查原plan一致、保留所有含对象名的片段与现有跨源引用退回；selection行为不变，12题golden保持。
GradeSkill新增独立GRADE_SUPPORTED_COMPARISON_ENABLED（false）。在原_terminal与_approved_exact之后、模型grade之前调用。要求当前retrieval_diagnostics.state==accept、should_generate字面True、degraded字面False，retrieval_evidence为非空list；从当前HumanMessage取grade原本使用的问题，将实际结构化证据转为documents后调用该纯函数。原agent工具可能把问题简化为关键词，故不要求工具query的plan已typed；只以用户原问题与实际源文复验相关性，不依赖空facet列表宣称覆盖。
成立则返回普通SUCCESS/next_action=generate及comparison_supported=true诊断metadata；不制造模型评分、不写shared_state、不更新confidence，不改condition-edge契约。否则走原grade，包括未知与异常降级。函数异常log类型并False表示“没有快捷判据”，不是“不相关/0分”。不修改rewrite、重试、总预算或生成/核验/PII/发布。同步/异步同规则，纯请求局部计算，无新持久化/API。

### Budget and Validation
O(原final_k×两对象×文本长度)，0新增模型/检索调用；适用请求减少一次grade，同时避免其错误否定引起的rewrite，实际节省按HTTP与阶段时序记录。资格默认关闭；不是所有accept都跳过grade，未知语义/额外义务继续原路线。
先独立critic/defender，再red→green：实际grade在明确缺测时不能调用被设为no的模型；同步/异步、default off、None分数、额外追问、弱/冲突/降级和异常保持原路径；沿既有12题证据golden检查相关性范围。进程内真实harness+API用fake单例验证无grade/rewrite而保留generate/检查后发布，不用Ollama。
完成针对grade/retrieval/JSON-SSE的定向矩阵，非必要不因这处范围修复重复全部2647后端项目。然后新冻结U5（U4+本独立flag）实际Thinking暴露12题；Fast helper抽取以原选择golden/定向API验证，并在新留出两模式共同实测。U4原180s失败永久保留，U5不得冒充原U4已通过。新8题目前未被主线程读取，修复与配置在首次揭示前重新冻结；作者不依据当前答案修改题目。

### Review and Rollback
作用域只为此次实证的比较相关性循环；无新安全边界，关闭GRADE_SUPPORTED_COMPARISON_ENABLED即回到原grade链。新候选质量/净收益按独立评审的新资格协议决定，失败不开默认。已有select默认false及scope/冲突/None回退不变。

### Complete Comparison Plan in Thinking
独立完整审阅U4另确认cp02/cp06漏明确已记录值大小关系、cp12把0.375×3600误写2700并错误排序；不能称仅修grade即可闭合。三个问题在Fast已有ComparisonPlan精确交付（cp12为1350=1350）。复用已经通过全记录/整题边界验证的同一个build_comparison_plan/render_comparison_plan，不继续叠数值提示，不新增计算模型或事后改写。
新增DEEP_COMPARISON_PLAN_ENABLED默认false，独立于grade开关。GenerateSkill在现有工作流终态、kept准备与coverage、拒答检查之后，使用纯helper计算可选planned_answer；入口要求general原profile/无section_template、默认prompt字典与生成prompt、既有本地shared-generation入口成立，prepared未truncated/degraded且kept正文与原retrieval_evidence完整保留，无历史注入/普通工具证据。使用实际prepared.evidence编号构建/渲染既有plan，任何范围/异常返回None；不扩展其问题/记录语法，不改变Fast算法。
同步生成环节在调用_invoke_with_reasoning前取planned_answer；异步在work.stream_run之前取。若有计划则answer=planned_answer（无推理串），没有计划继续现有模型调用。后续add_conflict_notice、深度NLI、confidence、work.check_active、AIMessage/shared_state写回与mandatory输出检查全部共用原路径，不复制成提前返回的轻检查分支。只发布原固定status，直到检查通过才有正文。故少一次generate但不会把Fast的弱核验搬到Thinking。
两开关可分别消融：完整计划只覆盖cp02/03/06/08/10/12；负证据cp11仍正常完整生成，仅靠grade相关性复用解除错误改写；双属性、保修、温差、同主体多记录等走原模型。单元红绿须直接复现cp02/cp06漏关系、cp12错误换算的模拟输出在开启计划后不再被调用，并检查关闭/自定义profile/有历史/混合工具/裁剪/异常回原。进程内JSON/SSE实际harness验证0 grade或0 generate时仍执行grounding，保留None/PII处理和最终发布/持久化；定向回归覆盖原comparison_plan与公开生成契约。U5因此为U4+两个独立开关，共18候选因素；首次揭示新8题前重新冻结精确实现，不将U4失败翻判。

## Independent Control Release Boundary (2026-11-06)
本次按独立release critic/defender归档决策执行：旧CONTROL-only36实际API（18对正文/生成输入/核验一致）与fresh v2全量实际控制收据分开合并证据，不改写旧探索/失败标签。fresh仅比较实际payload只差reasoning_effort的控制调用，不归因18因素最终答案。

采用最小两题集成确认：ih2_01是原生成完成后legacy judge耗尽180s预算，ih2_06是原生成耗尽预算。复用原完整17文档，经正常API导入，只开CONTROL，其他实验flags全false，保持原60s provider/180s工作/240s客户端。每题一次、无补跑；可继续安全超时，不把安全通知当有效首正文。不要求两个自由生成必须变成完美答案；核对原控制语义、路由、检查/发布和是否有新增实质错误。若出现新的已发布错误则不晋级，并记录精确边界。

本次16调用跨引擎诊断表明已有0.31.2替换不足以修复生成故障，因此不升级引擎或重跑其大矩阵；CONTROL匹配已验证native0.24 backport。原问题、新增scope fix在实验flags关闭时不改变legacy输入。独立评审结束且上述最小边界满足后，才修改精确配置；现在默认仍false。

推理置信.98到.95不能自动判为回退，须核原阈值和外显数值。原完整权重下intent占.2，差值对总置信为-.006；grounding未知时保留其真实重分配，不伪造完整P0终态。所有None和已发生尝试保留。延迟以已证实控制成本为主要收益，旧共享优化生成配置P50 -67.29%不能外推legacy全链。

## Local Deployment and Rollback
本机当前模型服务为systemd ollama.service，原二进制/usr/local/bin/ollama版本0.24.0，当前无驻留模型；本地.env模型已为qwen3.5:9b，没有应用systemd服务。已验证的format-backport二进制源来自runtime-ollama024-backport/release/bin/ollama，继续使用同0.24已安装CUDA库，保留原二进制。安装独立/usr/local/bin/ollama-rag-format-backport，用新drop-in /etc/systemd/system/ollama.service.d/20-rag-format-backport.conf仅覆盖ExecStart；不改原service或override.conf的环境/网络/用户/其它模型数据。服务启动后仅验证版本、本地端点可达、沿用原监听和已有同一模型；原服务停启仅用于加载精确匹配已测试runtime，不启用0.31.2。

在独立两方确认CONTROL证据充分后，原工作区保留用户已有未提交改动，合入经过设计/实现/测试的任务提交。仅将本地未跟踪.env的CONTROL_LLM_NO_THINK_ENABLED设为true；库默认false、其它实验开关原样，不把该本机结论推广远端/其它模型/其它runtime。按新进程实际加载配置检查用途隔离，并在主模型服务回放两题各intent/grade原完整控制载荷共4调用，核实际JSON语义/格式/无隐藏思考；不再次启动6分钟整答对照来确认已验证的配置。

回滚：本地CONTROL设置false；移走本次新增20-rag-format-backport.conf并daemon-reload/restart，恢复原/usr/local/bin/ollama；原模型blob、override.conf和原二进制未修改。环境原文件备份只保存在本机受限路径，不提交、不记录其敏感值。若实际主服务重放控制失败，则立即恢复原配置/服务，不继续默认启用。正式应用首段速度仅引用已有受控实验，不把这4个部署确认当全链性能对照。
