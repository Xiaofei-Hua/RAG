# Design

## Hypothesis and Evidence
E7/E8六次Cobalt均遗漏0.9→3240换算来源，尽管代码已正确计算并送达实际HTTP；单温度24诊断也未闭合该遗漏。当前numeric helper只把机器事实作为提示，最终答案仍由模型自由组织，NLI只检查已生成声明。因此主线改为程序持有完整比较任务及证明，直接渲染整份回答。预期适用题省去一次模型生成，记录关系/转换来源不会随机遗漏；成本是适用范围保守、词法解析O(kept总文本)、未覆盖问题仍需原模型。

调研依据：[Wenhu Chen主页](https://wenhuchen.github.io/) → [Program of Thoughts](https://arxiv.org/abs/2211.12588)及作者代码，把计算与自然语言分离。此处更窄：不执行LLM代码，不增加调用，不声称论文证明本方案质量。现有独立根因报告在 rag-decoding-root-cause/validation/core-bottleneck-critic.md。

## Complete Task Grammar
新 core/retrieval/comparison_plan.py 是纯函数 build_comparison_plan(question,evidence)→ComparisonPlan|None 与 render。禁止只以 typed_comparison/numeric_comparison 非None判断整问覆盖。

首版只接管：
1. 英文 Compare [the] ATTRIBUTE of [the] A and [the] B, express both in UNIT，后可完整接 and state whether these records establish which fan/blower/device/one has greater airflow at the same static pressure。支持单数/复数属性由现有numeric识别；末尾标点允许。其它尾部（保修、原因、另一属性、指定语言/格式等）整题回原路径。
2. 中文 [将单位统一为UNIT，] [请]比较/对比 A和/与B[记录]的ATTRIBUTE [，统一为UNIT]，单位须恰好提供一次；后可完整接 并说明能否据此判断相同静压下谁的风量更大。其它尾部回原路径。
3. 属性限定已支持流量词组（标称风量、记录风量/风量、recorded airflow rate(s)、nominal flow rate(s)）；单位只用已有体积流量精确换算。实体来自整问捕获，不用实体名、case ID或文件名常量；实体为有限普通文字/数字/空格/连字符，不能携带引号、冒号、语句或指令。
4. 主语言由完整语法决定，英文→英文正文，中文→中文。显式其它输出要求不在语法内，回原路径。仅 name=general、section_template 为空且完整 prompts 与 DomainProfile.general().prompts 相等时可接管；这覆盖被新分支绕过的生成约束。默认YAML的refusal/empty/identity/路由关键词差异不影响此成功分支，继续由原路由/终态处理；免责声明和PII继续原finalize。定制任何prompt或领域结构均保留原模型；不能读取可变active文件自比。

这是有限自然语言接口，不是通用问答解析；未接管原因和适用率在实验报告中列出，所有未接管题留在整体质量/性能分母。

## Evidence Proof and Plan
输入严格为 _prepare_documents 之后本次kept证据，沿用编号与原顺序。新辅助还接收本次原documents，只作资格检查：原/kept数量及逐项完整page_content必须一致，否则无计划。这使已复现的4000字符截断、预算丢块、child替换/重排均只能关闭新分支，不从被裁掉的原文提取事实。旧_prepare_documents返回及通用evidence不改；缺少原documents时不得授权计划。不得从历史、文件名、未保留来源推导事实。调用现有numeric_comparison复用Decimal精确转换、唯一属性值、归属及关系；不改旧helper/旧因子含义。

新增更严格的全记录识别：含任一请求实体（有词边界）的每份资料都必须全篇匹配一条该主体的受支持测量记录，而非只抽取有利句。相关资料恰好两份且一实体一份；同文多主体、相关重复记录、第三份相关资料或任何未消费的条件/版本/否定/附言→无计划。无请求实体的资料不参与此窄计划；原workflow/coverage仍优先。

受支持测量语法由实体、属性、精确数值/单位和可选静压字段组成：
- 英文：可选 Entity [airflow] measurement record. + [The] ATTRIBUTE is VALUE UNIT [at a static pressure of VALUE Pa]. + 可选 This record contains no airflow measurement at VALUE Pa.；或者 Entity [ATTRIBUTE is ...] 的直接主语记录。
- 中文：可选 Entity风量记录。+ [测试静压为VALUE Pa时，] ATTRIBUTE为VALUE UNIT。+ 可选 此记录未提供VALUE Pa静压下的风量。；或者 Entity[的]ATTRIBUTE为VALUE UNIT。
- 缺测声明若与本条实际静压相同则矛盾，回原路径。任一显式同静压追问必须两份记录都有明确静压；缺失则回原路径。未要求静压时仍保留已出现静压和明确缺测原句。
- 原值/原单位、转换值/目标单位、来源序号与现有numeric记录逐项来自同一原记录，必须一致；任何不匹配返回None。这是新交付证明，不是一般防御对账扩展。
- Plan持有两个完整原证据字符串（非casefold片段）、实体/属性、原值/单位、转换值/单位、关系、各自静压及明确缺测（缺失为None）、任务义务和语言。不可在单例缓存请求计划，不跨节点、不新增shared_state或持久化。
- 相关资料任何异常/Decimal不精确/不支持单位均无计划；不得截断、补猜或选择有利来源。负值/零/相等按现有精确数值语义，不先验改成不存在。

## Deterministic Delivery
渲染两条事实：实体、原记录数值及单位、若单位变换则明确“换算为/converted to”目标值；每条就近引用[证据N]；静压字段及原缺测信息保留。另给对象绑定的完整 >/< /= 关系及引用，说明仅比较记录值。若整问要求同静压：不同静压明确不能据此判断同静压下谁更大；相同静压只说在该记录静压下的数值关系，不能声称其它条件相同或整体性能。没有自由LLM补充，避免与计划冲突。输出无需内部字段名或定界符。

新独立开关 FAST_COMPARISON_PLAN_ENABLED=false。core/fast_mode.py 三入口共用一个 _planned_result(query,documents,kept_documents,workflow_result,retrieval_ms) 辅助；在现有coverage及空证据检查之后、get_llm之前尝试。无计划返回None继续旧链，已成计划经 work.check_active → render → _finalize_answer，再构造FastModeResult。预算失效返回既有SAFE_BUDGET_MESSAGE；不能把BudgetExceeded捕获为继续调用LLM；取消仍传播。builder异常记录类型并返回无计划，最终检查异常走既有安全正文。

stream适用分支只发布最终sanitized正文，之后done与非流一致；复用source/answer_validation/request_cost等形状。不伪造grounding=1或judge调用：既有Fast assessment保持None、judged=0、degraded=true。generation_time_ms表示当前生成阶段本地构造+检查耗时，不声称模型服务时间；request_cost里没有生成模型操作；实验单独记录model_latency=None和actual_model_calls=0。旧生成路径及其model计数保持不变。

无新外部REST字段、没有撤销检查。env按仓库规范CHANGELOG记录新增opt-in语义/回滚false，部署/.env不修改。输入/来源/PII仍经既有边界，窄完整语法不执行资料指令。代码复杂度目标新增纯逻辑<250行、接入<55行，测试与规格可独立提交；不做通用正则语义纠错器。

## Tests and Validation
先红测试再编码。永久golden覆盖真实CN/EN两例及原值/换算/条件/否定/引用/明确结论；反序证据、0/负/相等、反向单位/不精确、相同/不同/缺静压、未知版本/额外条件、额外追问、第三相关记录、同文多主体、非general/定制任意prompt/输出结构与开关false均保守；真实load_domain_profile加载仓库general.yaml是正控。另经真实_prepare_documents复现合法记录+空白填满4000+尾部条件，typed关闭/无facet时新分支仍退原生成，防截断误当全记录；child替换/丢块同测。不适用旧输入和唯一HTTP调用保持；适用三个函数及client JSON/SSE零模型、同正文、PII/先检后发、取消预算、检查失败安全降级、None不是0；并发请求无串扰。复用现有本地模型HTTP替身，不需真实服务。

首次真实调用前冻结新0/1调用协议，不复用E9“一律一次生成”的旧协议：
1. 已曝光原6题/57资料，E8旧完整行为 vs E10=E8+plan，3轮AB/BA/AB，串行同运行时与GPU，6次原短预热，原质量manual不变。候选全部18整题合格且无逐项退步；其中适用题0生成，不适用1；18全槽客户端受检正文P50/P95相对E8<=1.10，另列有效适用题收益。基线E8原缺陷不作为降低候选质量的理由。
2. 通过后才验证原42曝光题与独立新12留出；独立reviewer冻结新题，代码/规则冻结后读取，变更后则暴露题不再冒称盲验。所有失败留计划分母，人工核对完整答案和实际kept/请求，不以规则关键词代替。
3. 同轮9F质量/性能及c1/c4正式门槛仍需满足后才能谈默认；这里小规模通过只取得下一验证资格。拒绝大矩阵前重复已知失败机制。真实实验具体控制臂与规模在小试后按范围明确归档，不擅自授默认。
4. 完整后端unit/E2E/perf及Ruff在真实计时前完成，无前端变动不跑Playwright。独立并行critic/defender设计及实施复核归档。

## Step 3 and Step 4
本阶段解决的是一类实际GPU任务的省略及答案完整性，并不宣称所有比较或Thinking循环已修复。单温度诊断无资格；Thinking下一独立最小因素可以是仅最终资料生成关闭隐藏思考（保留agent/grade/judge），因为实际多源和数值问题无需用长推理重述证据，但必须有自己的设计/对照/难题留出，不与本因子混算。3/4保持原质量、混合排队和完整段落核验条件；没有合格全组合前不启用。

## Design Review Revisions v2
F-01改为实际绕过的生成约束资格，默认loaded general正控与定制prompt负控；F-02仅新分支对本次准备前后文本完整性作必要资格判断，不扩通用sanitizer、不改变旧裁剪行为。High设计裁决与永久测试待review/tracking闭环。

## Broad Regression Protocol
36诊断已独立PASS（E10 18/18、E8 15/18，0退步；全组checked P50比0.74043/P95比1.02194）。下一步冻结development-protocol-v1：原42完整题/manual/57语料不变，E8/E10一配对轮共84API、2原短预热，仅广覆盖质量回归。原6题已三轮，广回归不为重复量而机械扩至168；这不替代同轮9F/c1/c4三轮性能门槛。候选42/42整题且无配对退步才可揭示已独立冻结12新题，并按三轮对照验证。所有0/1调用、不可用None、全槽位及不适用题保留。代码1edbf40保持，协议在首调前独立复核。

## Full Fallback After Broad Results
84广回归实际E10 37/42/E8 34/42，三个计划答案完整且39回退实际输入/正文/kept相同；五项共同失败来自compact回退：双缺项错误开头、扫描条件遗漏、两处版本遗漏、检查建议性遗漏。因此不揭示新12、不把程序比较的成功外推到compact策略。

下一E11保留已有ComparisonPlan，FAST_COMPACT_EVIDENCE_ENABLED=false，恢复现有完整evidence_led规则，不新增提示句、不改源/阈值/计算/生产代码。对照E6为已有冻结full规则与旧numeric短规则；E11使用当前生产numeric规则，但三项有derived数据的题均走计划0调用，39回退均没有derived数据，因此应与E6完整actualpayload相同。该事实须在实际记录逐条确认，不能把未实测匹配当证明。

full-fallback-protocol-v1沿原42/57/全部manual、两臂一配对轮84API/2预热，E11全部42整题且无退步才能揭新12；时延全组描述并保留原正式性能门槛。42曝光回归先筛掉已知失败，三轮新留出与最终9F/c1/c4仍后续，不为每次config重复已通过全代码矩阵。默认保持false；不再叠加prompt修复紧凑文本。

## Manual-only Evaluation Adapter — 2026-11-06

封存12题使用完整manual而无可选keywords标签。未读取题目；用无业务实体的合成manual-only样本已复现scripts/run_acceptance.py:97的KeyError('keywords')。该异常在整场请求完成后汇总时发生，会使既有异常处理落成未测槽，阻碍保存原始实测。这是已复现的冷路径工具兼容缺陷，不改在线RAG或数据题义。

最小修复：保留原失败/降级和unanswerable分支；普通样本没有keywords键时quality直接返回None，然后才执行原关键词/来源检查。不替留出题补空关键词，不把manual传进模型，不改既有带标签的真/假及拒答语义。仅新增一个存在性判断，O(1)、0模型调用、无热路径性能成本；不扩展其他未复现字段或重写评测器。

红绿验证：单元使用合成manual-only成功样本复现KeyError→None，同时通过summarize_samples证明实际回答/耗时仍保留、manual-only不计关键词通过；已有带标签/拒答诊断回归不变。复用既有进程内JSON/SSE E2E验证完整发布/None边界，运行相关测试文件和Ruff；无前端或生产源码变动，不为本冷路径缺键修复重复完整2587矩阵。修复前完成独立并行critic/defender，修复后复核。

该修复属于后续留出执行准备，不改变已冻结/完成的control-grade-exploratory-v2记录。最终两个模式的候选与新留出协议仍须在首次揭题前冻结；此段不授默认资格、不改变原题或旧结果。回滚即撤回此存在性判断；没有新状态、持久化、公共API或安全边界变化。
