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
