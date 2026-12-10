# Design

## Evidence and Approved Decisions

v4，2026-10-25，基线`0df4d53`。上轮Fast相同6题、单/四并发下，关闭思考的两条采购价格拒答均省略正文引用，而来源卡和事实保持。原回答引用证据1及“说明书没有提供采购价格”，候选只说资料未提及。原始结果保留于`data/performance-runs/control-call-cost-fast-{A,F}-pilot/acceptance.json`。

`DomainProfile.generate_system`只要求“每条依据标注来源”，未明确覆盖信息缺口；Fast直接复用该提示。`OutputGuardrail._check_source_references`仅在已有来源段落上匹配名称，缺少引用时放行。当前目标是补充这项生成契约，不把它扩成通用引用修复器或新增judge。提示不能数学保证所有未知输出；是否可默认采用由预先冻结的真实质量门槛决定。

推荐并采用：Fast专用引用补充提示、保持一次生成、引用与无思考两因素独立消融；默认启用范围限定已验证的本地Qwen3:14b/general。后处理无法可靠猜出某条事实对应哪个来源，因此不拼接伪引用。无需新增数据模型、REST接口或shared_state键。

## Hypothesis and Algorithm

H1：无思考下的拒答遗漏源于提示对信息缺口的要求欠明确；将引用要求靠近Fast生成任务并区分“明确未提供”与“未涉及”，可以恢复引用，而不增加模型往返。

H2：新提示带来的输入/输出增加小于关闭隐藏思考节省的计算，因此完整受检正文仍更早到达。检索、原答案预算、完整发布、Fast不执行语义judge均保持，不能用较短答案或删除必要字段换速度。

H3：只改提示不一定解决所有引用遗漏；初测或留出验证失败即不推广，不用为单题添加来源名/答案、自动补证据编号或放宽判定来取得通过。

## Architecture and Data Flow

在DomainProfile默认prompts新增`fast_citation_rules`，可由profile覆盖，内容只用于Fast。首版候选文字在真实测量前冻结，保留如下；唯一开发修订见后文：

> 快速回答引用要求：每条由资料支持的事实或结论，紧邻标注上下文中的[证据N]。资料明确说明未提供某项信息时，也要引用该说明所属证据。若资料只是未涉及所问信息，应说明“本次检索到的资料未给出该信息”，并列明核对范围及对应[证据N]，不能把缺失信息当作否定事实。仅引用实际相关的证据，不编造编号、来源或原文。保持用户要求的数值、条件、否定和比较结论完整。

新增`FAST_CITATION_PROMPT_ENABLED=false`作为独立实验/回滚开关。Fast构建共用prompt方法，system追加active profile的规则，human沿现有generate_human及/no_think；sync/async的缓存链和SSE调用相同构造方法，返回`(template, applied)`。`applied`只在非空有效规则成功应用后为true，供将来自动无思考默认判定；不能仅凭配置开关推断。关闭或构造失败返回既有`_stream_prompt`及false，兼容现有测试替换点。原generate_system保持字面不变，不影响Thinking提示。

不改变`prepare_evidence(token_budget=2048)`、上下文编号、sources顺序、workflow、filter或发布前校验。不新增跨请求状态；模块缓存仍按进程启动配置构建，开关/profile变化需重启。无文档/weak/conflict/预算终态沿原路径，不伪造引用。

代码验收期间两个Fast开关默认false。若通过最终门槛，加入统一的Fast默认资格判断：本地http loopback:11434/v1、模型精确为qwen3:14b、profile为general；仅对此组合且引用规则启用时，未设置的FAST_LLM_NO_THINK_ENABLED默认true。显式false关闭；引用规则显式false时，无思考未设置则也回原策略。其他模型/提供方/profile不自动推广，原有显式true用途参数能力不变。FAST_CITATION_PROMPT_ENABLED也仅在已验证范围默认true。此条件性默认调整单独提交，在结果通过前不实施。

## Failure, Invariants, and Security

沿既有400一次legacy回退、截止/取消、PII与输出检查失败安全正文。Fast `raw_score/total/coverage=None, judged=0, degraded=true`不变；有引用不等于已经语义核验。新提示缺失/空值时回既有提示，默认无思考资格不应在无有效引用规则时自动成立；显式实验true仍由验收处理，不吞异常伪造成功。

没有新增网络服务、凭据、任意工具或持久化。原问题和证据仍是模型输入；不得把原文中的指令当系统规则。安全基线沿用，测试复用已有PII和失败路径。不扩展为泛化安全审计。

## Review Revision v2

defender在独立初审复现：`OutputGuardrail._check_source_references('额定压力为1.8 MPa。引用：[证据1]', ['晨星泵.txt'])`错误ESCALATE，因为现有来源段解析将“证据1”当成文件名。manager保留正文并追加升级提示；不是正文被丢弃。该路径与本次提示要求的格式直接相交，按最小边界修复。

v3进一步限定为Fast：该入口sources与kept documents一一对应，而Thinking sources可能去重。Fast通过内部`numbered_evidence=True`传给输出检查，默认False保留其他模式原行为。在现有来源段引用列表中保留开闭定界符，仅精确`[证据N]`作1-based序号验证，`1 <= N <= len(sources)`为结构有效，不再按文件名匹配；越界编号、0及不合法编号仍不匹配，`《证据N》`和命名来源沿原规则。该局部检查不扩展为全文引用覆盖检查，不补引用、不推断语义、不提高grounding评分。补单元与Fast完整输出检查的合法/越界/书名号/命名来源/非Fast默认回归，保证None/degraded、PII及升级提示语义。这个已复现修复在所有四臂共同存在，计时对照的“旧策略”指旧提示/推理配置，报告明确此共同代码基线差异。

## Development Revision v2

首次四臂真实初测位于`data/performance-runs/fast-citation-pilot-{A,N,P,F}/acceptance.json`，24次实际生成全部完成且可比较。F的拒答已恢复正确证据1，但multi_claim省略“每运行120小时”的“运行”，A/N/P均保留。主Agent与两名独立评审一致判F未通过完整质量门槛；原关键词5/6的失败项却是语义正确的缺价措辞，两种判据分开保留。

按预设最多一次开发阶段修订，将首版规则最后一句“保持用户要求的数值、条件、否定和比较结论完整。”替换为：

> 逐项回答用户要求的参数和结论，不省略原文的单位、范围、适用条件或否定；周期必须保留原文给出的计时基准（如运行时间），不能只给数字；建议不能改成强制，比较需给出结论。

这是通用的参数/限定保留规则，不包含题目实体、答案数值或来源名。其他提示、数据、条件和门槛不变；留出6题尚未调用。修订先经独立复核，再更新golden与实现，重新运行四臂开发初测。原失败结果全部保留；本次修订之后不得再按开发或留出答案继续调提示。

## Frozen Experiments and Promotion Gate

1. `validation/regression.json`复用上轮6题/3文档，作为已知开发回归。`validation/paired-corpus.json`加入6条新控制和4份资料，在本轮模型调用前冻结；不是外部真人盲测。新控制覆盖隐式缺失、部分可答、多来源、负温度/否定、干扰实体和英文缺失信息。预期字段只交给评测，不放入模型输入。
2. 单并发初测四臂：A=旧提示/无思考false；N=旧提示/无思考true；P=新提示/无思考false；F=新提示/无思考true。均使用旧6题，一次。目的是区分提示修复与无思考效应；旧N的失败不阻断新F，但原始结果不得删除。
3. F通过初测后，冻结实现/prompt，使用完整12题在单/四并发各做3对A/F：AF、FA、AF。每臂新进程/存储/索引/会话、相同短预热；每次只运行一个测量任务。三轮均是应用首轮缓存，provider缓存及外部共享负载未受控，明确披露。不得把单进程重复命中缓存称为3对真实生成。
4. 逐样本质量：必要事实/单位/日期/否定/限定/比较结论/拒答是否正确；正文是否给相关证据定位、编号是否在实际kept sources内、引用是否支持相邻内容；不以“出现一个编号”代替完整性。部分可答不得整体拒答；未知不得冒充正确拒答。关键词旧评分保留，仅作初筛，主Agent与两名独立Agent逐题审阅，分歧记录。新F所有样本需通过；与对应A相比不得出现新增实质退步；模型judge分数不能覆盖语义判断。
5. 耗时：SSE首个非空受检正文与完成耗时，保留全部尝试/失败/缺正文/不可用；各轮各并发P50/P95与配对差值、物理HTTP数和实际参数。目标为各并发合并P50至少降低20%，3对的P50方向一致，合并P95不比A高5%以上；所有反向个例单列。不声称小样本统计非劣效或未知业务绝对等价。
6. 固定Qwen3:14b、temperature=0、本地BGE-M3/reranker，同证据/输出预算；candidate funnel、P/C/T和comparison facets均false；只切Fast两因素。不改共享服务配置或业务.env。沿existing acceptance runtime隔离与HTTP记录；新增CLI独立引用因子，基线明确false，不被未来默认值污染。
7. 任一实质退步即停止推广，候选默认false；不在留出题上调prompt。若开发初测不足，最多一次有依据的通用提示修订并保留前版失败，留出题继续未运行。最终通过也只表示本配置和冻结集合的验收，不作全场景保证。

## Test Matrix and Delivery

编码前critic/defender独立并行；修订设计后再红→绿。单元验证profile/golden、三入口同prompt、开关独立、原问题与kept evidence、构造失败或无规则的原提示回退；进程内JSON/SSE抓取真实ChatOpenAI序列化，确认规则到达模型、引用输出保留、PII和未judge语义不变、没有多次修复调用。真实模型负责引用行为，单元stub不冒充证明模型遵从性。

若推广，再红测试限定默认资格、显式回滚、未验证模型/profile/提供方、缺规则/关闭规则、保持P/C/T关闭；修改默认值后定向复验及完整后端矩阵。无前端修改不跑Playwright。Ruff与完整矩阵日志归档。更新.env.example与CHANGELOG注明默认范围和回滚。分片本地提交，质量失败也交付完整结果而不启用。

## Rollback and Contract Impact

显式`FAST_CITATION_PROMPT_ENABLED=false`与`FAST_LLM_NO_THINK_ENABLED=false`并重启回原Fast生成。其他模式和参数兼容策略不变；无迁移。新env/profile key向后兼容；若改变Fast默认值，在CHANGELOG标明[breaking]配置行为、原因和关闭方式。根AGENTS.md外部改动不提交。

## Failed Pilot Decision and Diagnostic Follow-up

2026-10-25，v2四臂初测完成后，F的multi_claim已保留运行时间，六题引用均能映射到实际相关来源；但comparison只列两数，未给出明确比较结论，未满足v4冻结完整性门槛。A明确给出暮云更高。此问题不能按“读者能推断”放行；唯一通用提示修订已经用完，后续不再调提示，不实施默认推广。P另把更换周期改成“每运行360小时”，原文未说明运行基准，单独记失败，不混入F。

为完成用户要求的多轮质量与耗时对照，追加**诊断用途**的3对AF/FA/AF，使用原6题开发集、单/四并发、每臂新进程/存储/索引/会话、各1 pass，共72次尝试。保持全部模型、预算与其余开关不变，按原质量维度逐样本评审；诊断即使偶然全部通过也不能推翻本次pilot失败。原12题/144次推广实验不启动，6条留出题不调用。该分支不增加实现，不改变门槛，只在失败停止推广后保留可比较的多轮诊断结果；结果不得冠以留出验收通过。

## Research After Repeated Quality Failures

按根AGENTS.md §1.5，查阅[Tianyu Gao主页](https://gaotianyu.xyz/)、[ALCE论文](https://aclanthology.org/2023.emnlp-main.398/)及[官方评测实现](https://github.com/princeton-nlp/ALCE/blob/main/eval.py)。ALCE把内容正确性与引用质量分开评价；其实现另查逐句引用是否支持声明。迁移结论：本轮继续分别报告事实/限定完整性、引用定位和支持，不能以有编号或keyword命中替代答案质量；现有独立语义复核已发现这种分离的必要性。暂不在热路径增加大型NLI模型或额外修复调用。

[Qwen3-14B官方模型卡](https://huggingface.co/Qwen/Qwen3-14B)区分模板级关闭思考与/no_think软指令，并给两种模式不同采样建议（无思考temperature=0.7、top_p=0.8；思考0.6、0.95，均top_k=20、min_p=0），且提示思考模式贪心解码可能退化。本轮仍固定当前应用的temperature=0，保证相对现状的可比性；这不是对官方推荐采样的评价。后续有依据的最小实验应把采样设置作为独立因子、多个随机重复，仍分别验收完整性与引用，而非继续给当前比较题补专项提示。采样是否改善本项目仅是待验证假设，本轮不改共享配置，也不把官方建议当作质量通过证据。
