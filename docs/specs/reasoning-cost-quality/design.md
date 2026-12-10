# Design

## Hypotheses and decisions

H1：API 已判 rag_query 后 AgentSkill 再选检索工具是可消除的重复决策。原始问题直接检索可能同时减少改写丢失比较实体。首轮无历史、rewrite_count=0、当前唯一 HumanMessage、shared.intent=rag_query、intent_confidence 为有限数值且 >= 既有 LOW_INTENT_THRESHOLD（budget/parse fallback 的 None 不允许）、无自定义 system_prompt，且工具集合完全属于 rag_retrieve/rag_search_dense/rag_search_sparse 或单个 rag_retriever 时，生成一个标准 AIMessage tool_call（UUID ID，query=原问题），优先 rag_retrieve。不绕过 agent 节点、memory before-hook、tools/retrieve/grade/generate/output-check。模型缓存和预算语义不变。

H2：自然英语二对象比较缺少方面检索，导致一侧证据漏失。仅当原 query_type=SEMANTIC 时增加保守语法解析（不抢占 visual/global/exact 等路线）：`Who/Which/What ... , A or B?`、`Are/Have ... A and B both relation?`、`predicate both A and B?`、`Among/In between A and B who/which predicate?`。输出最多两个“对象 + 共同关系”查询，交给现有 facets 检索/重排/覆盖流程。要求完整匹配；对象内剩余 and/or、对象/关系为空或三对象时不拆。v4：捕获对象中含逗号一律回原语义检索，因为地名内部逗号和无 Oxford comma 的三对象列表无法用此小语法可靠区分；不猜测实体边界。不使用基准答案、来源名、ID 或特定实体规则。不改变 witness 阈值、最终 top-k、retry_budget，也不自动多次调用 LLM。此阶段主要面向 comparison，桥接问题单独报告。

两个独立环境开关：RAG_DIRECT_RETRIEVAL_ENABLED、RETRIEVAL_COMPARISON_FACETS_ENABLED，实验期默认 false，支持立即关闭回滚。只增加可选开关和 runner CLI，不改变现有接口默认契约。shared_state 的 v3 新可选键见下节；无新增持久化、依赖和前端改动。

## Revision v3: default utility tools

进程内 E2E 复现默认 tools 另含 calculator/unit_convert，v2 纯检索集合条件会使真实默认部署完全不命中。修正为融合已有 intent 调用中的派发决策：仅在 RAG_DIRECT_RETRIEVAL_ENABLED=true 时，在 DomainProfile 单源追加 intent_retrieval_decision 指令，要求额外 retrieval_only 字段；仅明确只需知识库检索且不需计算/换算/其他工具时 true，含糊或混合需求 false。不新增一次模型请求；keyword shortcut / 缺失 / malformed 字段均 None，无资格绕过默认 utility 工具。字段输入不合规只变 None，不能连带破坏已有 intent 结果。

IntentResult 新增可选 retrieval_only（旧调用方默认 None）；API JSON/SSE 把它映射到 shared.intent_retrieval_only，harness 每请求清 None，agent 只读，输入契约与 intent 一致。标准 retrieval-only 工具集合仍可用既有高置信意图；当另有默认 calculator/unit_convert 时，必须额外字面布尔 True 才直接派发。任何自定义工具保持原路径。custom agent prompt、history、rewrite、非有限/低 confidence 条件不变。

H1 因素因此包含 intent/tool 两决策合并，不能将实测变化全部归因于代码省一跳；比较原始意图路由、完成率、计算/换算负例 golden，原 grade/judge 无变化。新增字段为兼容可选字段、默认关闭；不改变 REST 请求结构。必须补模型输出 schema/golden、默认真实工具集 client E2E 和数学/换算/缺字段回退测试。

## Data flow and degradation

AgentSkill 在已有消息合法性检查后尝试确定性 dispatch，sync/async 共用纯请求级 helper，工具发现异常回退现有模型路径。不得修改技能实例的请求级状态。已有 intent、history 只读。正常 ToolMessage 配对与 filter_expr 权限上界由原路径执行。

Planner 在已有 plan try/except 中使用可选解析，返回既有 COMPARISON 与 facets；异常使用安全默认 plan 并标 degraded。检索方面缺失、最终上下文裁剪丢失、judge 不可用的原终止行为不变。

## Experiments and budgets

Baseline 来源 aab43912b0dffd6bb47e734a9f8e5b2bfcc3b344，使用不可变 git archive，在隔离数据库运行；保留现有 Ollama，不更改部署配置。开发集合预先冻结：现有 18 HotpotQA development（9 bridge/9 comparison）、前 3 CMRC、首个可答 SQuAD + 前 2 不可答 SQuAD；全 280 文档，SQuAD 原段落范围。温度 0、concurrency=4、grounding batch=1、max claims=16、原请求时限；所有运行使用同一原始顺序。评测样本为小规模公开诊断集，既有 holdout 已看过，不能称新的盲测。

A=现状；B=仅 direct；C=direct+comparison。先 A/B 24 题，再在比较子集固定同样负载做 B/C 对照（必要时补全 24），保留两个因素的消融；不把不同负载延迟直接作因果比较。通过后固定 16 题既有 validation 集复核（baseline/candidate 同条件），重复相同固定小集反序运行以识别共享模型波动。实验失败可早停候选。

质量门槛：同题可评分集合官方 F1 和证据 recall 不下降、错误拒答/错误支持人工逐题核对无新增、未知/预算超时数不增；逐 case 检查 baseline-known→candidate-unknown，任何新增退化均不默认推广，不能用其他题恢复抵消。未评分不得补 0。多跳质量成功需 comparison 答案 F1 或经原文核对正确率提高且证据覆盖不降，bridge 单独披露。调用优化需实际减少 agent operations；性能成功需 matched workload P50 至少改善 10%、P95 不恶化 >5%，并重复趋势一致。样本小不推断统计显著性。

核验门槛：grade 路径保留、grounding reported/total/judged/unknown 分开披露，完整逐条核验标准不改；缺失 assessment 不当 100% coverage。生成变短导致 judge 数量不同需披露总声明分母，不能归因为跳过核验。

## Tests and review

红绿：AgentSkill sync/async 省调用与保留模型边界；并发两个请求 query/tool ID 隔离；工具发现失败回退。自然比较 parser 用新造实体 fixture（不是训练公开金答案）；非比较/模糊句回退；scope/unknown 方面终止回归。进程内 client 测试真实 harness 决策与 grade/generate/output gate（mock 外部模型/检索）验证必经阶段。独立 critic/defender 并行评审后实现；最终定向回归 + 全 unit/e2e/perf。不修改生成/judge prompt；新增 intent 决策 prompt/schema golden 与确定性 tool-call/plan fixture。

## Invariants and security

不改变权限、LLM judge、输入/输出安全基线、共享状态所有权。直接检索仍沿 tools→retrieve，原 filter 为权限上界。首轮仅一个 HumanMessage 及显式 intent 防止把续问当独立问题；自定义工具/提示保持既有语义。无新增外部网络目的地或凭据。


## Revision v5: preserve adequately supported facets

真实 A/B/C 暴露 C 的 Emma Bull/Virginia Woolf 问题：已分别检索，最后 receipt 只保留 Emma 来源，facet_gap 拒答。`RetrieveSkill._filter_by_rerank_score` 在 workflow 选完方面证据后，再对所有方面 raw logits 做混合 min-max。可复现实例：两方面 raw=4、3（sigmoid≈0.982、0.953，均显著高于既有0.35），混合归一化却成为1、0，较低一方被 min_rerank_score=0.3 丢弃。不同检索问题的相对分数不宜跨方面直接比较。

最小修复 H3：私有 filter 接收当前 workflow diagnostics。原绝对 sigmoid floor 不变；只有当前 diagnostics.plan.facet_ids 中的 witness、其score达到 max(原prob_floor,0.35)、正文仍实际包含witness 的文档，可免受跨方面混合 min-max 次级筛选。复用 core.retrieval.coverage.coverage，不自造新阈值或把None当0。非方面计划、未知支持、弱证据、失效witness、其他scope的facet均按旧规则；parent展开后保留witness才有效。grade与grounding、完整支持覆盖终止策略仍原样执行，不减少核验工作。

sync/async 入口传同一已有 diagnostics，不新增shared键。该修复也覆盖既有中文facet路径；可整体关闭自然比较flag回退新增英文触发，已有facet修复可回退对应commit。单元先用强相关双方面构造红测试；包括弱信号/未知/无关scope/剪裁witness；进程内真实harness E2E验证双证据进入生成且完整核验、弱一侧仍安全拒答。C完成后D=C+H3同24题重跑；B/C/D明确独立因素，不将更少拒答误作弱化核验。此项只针对已复现的错误筛选，不改文档切片或通用相关性策略。


## Revision v6: coherent plaintext context and device diagnosis

H4：B/D 的原始 generation 输入复现文件级 evidence recall 的盲点：`Emma Bull` / `Amon Göth` 等裸标题作为独立 Document，没有传递对应人物段落。TXT 摄入在空行处分段后各自建 parent；已有 small-to-big 因 parent 本身就是标题而无法恢复上下文。最小修复：进入 `_split_documents` 前，按原顺序将相邻非空段落连同两个换行贪心打包，单包至多既有3840字符预算；超过预算的单段保持完整交给原 splitter。单个上传文件内部操作，不改变格式解析器或跨文件合并，不删除短事实，不做标题猜测。大段落前后按原序 flush；最终索引顺序由既有 splitter 管理。文本仅按原行为剥除段落边缘空白。小文整篇含标题与内容成为同一父段；同一文件总字数不增加。新上传生效，历史库需用户选定后重摄入，本轮只操作隔离评测库。

验证：单位测试给虚构标题+正文，先复现孤立标题，检查边界3840、超长段回退、空段、来源、内容守恒；真实 client 上传→混合检索读取（mock embedding/Milvus）验证正文可见、parent 可展开，不弱化相关性门槛。不改变 grade/grounding/max claims/预算。

D 同样出现密集180秒超时；Ollama日志只证实客户端断连与500，未证明模型内部故障。GPU显存约15.6/16.3GB，模型推理与BGE/CrossEncoder同卡，显存竞争目前仅假设。固定公开输入做原生timing诊断，记录原生load/prompt/eval及未归因residual（不是精确排队时间）；可在隔离评测中使用既有RERANKER_DEVICE=cpu，仍是同一模型/既有精度配置/候选预算与核验，比较质量和总延迟，不把设备改变归因于H1/H2。实验runner可新增显式`--reranker-device`参数默认原配置，写入settings和子进程环境，便于复现；不改部署默认值。只为本机资源归因，不新造全局调度层。

A/B/C/D完整保留。后续先固定故障题与代表题小集合验证H4是否恢复事实，再按同负载完整24题验证候选；若设备调整有收益，基线也用同设备重跑，禁止跨硬件路径宣称算法收益。质量失败依旧不推广可选派发/比较开关。


## Revision v7: preserve the scoring provenance during facet deduplication

E修复TXT后Woolf仍facet_gap，静态追踪发现另一可复现路径：selector把同一个child/text的多方面命中合并时只合并facet_support，保留第一次命中的rerank_score。假设Emma查询先给另一人物-4，而另一人物自己的查询给3；合并后其支持记录含sigmoid(3)，但绝对筛选却读到旧-4，于是正确绝对门槛删除了正确的另一面。v5仅豁免后续相对筛选，无法修复这个元数据来源错误。

H5最小修复：在selector同child且相同正文的现有合并分支，先保存合并后的facet_support/matched_facets。用既有evidence_relevance比较两个来源的有限已知相关性，只有新命中已知且比旧命中更高（或旧未知）时，采用新命中的完整metadata，再写回两份合并的支持记录。未知不覆盖已知、相等保留原先；不把这个最强分数传播成所有方面都支持，各方面仍读取各自score/witness。保留输入Document不被修改。最终绝对门槛0.35、相关性次级门槛、grade、完整grounding全部不变。此处只为合并证据选正确来源的元数据，不更改阈值。

红测试先经真实RetrievalWorkflow→RetrieveSkill sync/async：每个方面都返回同两份文档，自己方面强、另一面弱，初始顺序交换都必须保留两个强支持来源；另测未知不能覆盖已知、弱+未知不能伪造成强支持、输入未污染。client真实harness测试增加重叠facet回包，使现有原生成上下文/完整核验断言覆盖本场景。E完整保留；F=E+H5，同一CPU重排、24题/280文档/并发4，与正在运行的A-CPU比较；不在A-CPU问答计时中跑测试/额外模型。若旧机制无法复现，不实施该修复；真实Woolf改善单独验证，不仅凭受控例断言。


## Revision v8: avoid unnecessary claims before verification

A-CPU/E-CPU共用设备对照中，模型操作180→166但P50 121.36→123.49秒，E发表的核验分母66→82条，且有新的无据旁支（纽约边界、地理坐标）。保留原agent查询改写比盲目去掉该调用更稳。H6不删核验：新增可选general_focused领域配置，仅覆盖generate_system，引导先直接答案，再提供足够支持结论的最短证据链；比较保留两对象必要事实，桥接保留中间关系。禁止扩展未问的背景、人物生平和时间线、重复结论或无据猜测；用户要求详细解释/完整列表时仍完整回答全部子项。保留原上下文限制、信息不足说明、来源标注；不强制词数上限、不改token/claim/时间预算、不改grade或judge。Prompt保存在既有data/profiles单源，general默认仍不变。

runner新增显式--domain-profile（默认general）传入隔离子环境并记录settings；除此不改运行时接口或模型配置。G使用8a283af后的确定性修复+general_focused，但direct/comparison两个开关均关闭，使用原agent检索改写路径；CPU重排/24题/280文档/并发4其余条件同A-CPU。G与A-CPU是组合候选对照，不能把全部差异归于prompt；仅当全质量/未知门槛与延迟通过后才进入既有16 validation/重复确认。失败则保留可选profile，不推广默认值。

验证：profile渲染golden确保原约束和完整多跳/详述例外仍在；client真实harness两证据→generate→原逐条judge回执（mock模型）保证新配置正确进入生成且核验/None路径仍必经；既有profile不变。真实公开逐题检查答案、必要证据链、已要求子项及附带无据断言，不能只因短答案F1变高就算质量收益。补少量明确详细请求的真实模型控制例，核对两侧事实与理由完整；控制例不得与定时QA重叠。报告模型HTTP尝试数、主答案正确、实际核验分母、unknown与长度变化；更少无关声明不能隐瞒为每条核验更快。


### Revision v8.1: detailed control rejection

真实详细比较控制中v8.0 focused虽保留6项事实，却加入资料未给的敏感性、结构/材料、降温与校准效率等可能原因，并重复表述；该候选判失败，原始响应与prompt已保存focused-controls-v1.json，不进入完整QA。修订明确详细要求只展开上下文支持的事实与必要推导，不授权添加可能原因；原因未载明则如实说明。同一事实只解释一次，以行内来源支持直接答案，避免答案/依据/总结多重重复。没有字数/声明硬上限或核验修改。先复测同两条详细控制，失败则停止该候选，不能拿marker全出现冒充正确；通过后才启动G。


### Final disposition after v8.1

v8.1 的真实详细比较控制仍把差异归因于资料未给出的设备设计要求，独立 critic/defender 均判失败。因此停止 H6，移除 focused profile、对应 CLI 参数与原型测试，不启动 G；上文 v8/v8.1 仅保存实验设计历史，不是当前实现说明。保留两轮输入/输出与裁决用于复现。最终业务代码为 `8a283af`，测试矩阵1971通过/6跳过/3警告；H1/H2保持默认关闭。三类确定性证据处理修复保留，整体成本/质量联合收益尚未达标，见 `results.md`。
