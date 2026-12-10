# Defender Review — control-call-cost

**Review target**: `requirements.md` / `design.md` v1→v2 / `tasks.md` / `validation/protocol.json`；独立预审完成后再核对 `review/critic.md`
**Review date**: 2026-10-25
**Mode**: 独立并行预审；本节写成前未读取本特性的 critic 报告。后续收到 findings 后再逐项走五步裁决。

## Independent Pre-review

独立预审未发现 v1 已明确选择的架构必然违反核心契约的 Critical/High 阻断。它复用现有意图调用、标准工具协议和请求级状态，保留原 Agent 回退及改写循环，是本次范围内可实施的最小方案。以下两项需把具体实现顺序与实验归因补明确；它们不要求新增调度器、提供方抽象层或输入脱敏重构。

### D-PRE-01 — Bind after structured-output construction

- **severity**: Medium；按 critic §2 的接口欠定义标准。v1 `design.md:27` 只规定派生 Runnable，没有规定与现有结构化链的组合顺序，尚不能认定已经采用错误实现。
- **evidence**: `core/intent/classifier.py:115` 和 `agent/skills/grade/skill.py:68` 都先使用 `with_structured_output`。本机 `.venv/lib/python3.13/site-packages/langchain_core/runnables/base.py:6103` 的 `RunnableBinding.__getattr__` 把该方法交给底层模型，并不携带绑定的 kwargs；因此 `llm.bind(policy).with_structured_output(...)` 会丢失用途参数。相同文件 `:3154`、`:3193` 显示 RunnableSequence 仅向首步转交调用 kwargs。
- **minimal alternative**: 先构造 `structured = llm.with_structured_output(...)`，再对该模型起始的 Runnable 绑定用途参数、附加仅处理 `BadRequestError` 的 legacy fallback，最后在外侧组合 prompt。或把用途 kwargs 直接传给 `with_structured_output`，legacy 结构化链另建。不要把 bind 放在 `prompt | structured` 整链外侧，首步 prompt 会吃掉模型参数。
- **scope**: 本机 `runnables/fallbacks.py:593` 确实实现了 `__getattr__` 并能转发返回 Runnable 的方法，不能以“该类完全没有结构化方法”为理由引入新适配器；真正需要避免的是先 bind 再委托时参数丢失。Fast 对普通模型 bind 即可。
- **verification**: 用实际安装的 ChatOpenAI 与离线 HTTP transport 检查 intent/grade 的同步及异步请求，确认 `response_format`、`reasoning_effort`、实际 `max_tokens` 同时存在；400 后 legacy 保留结构化输出但没有用途参数，原模型配置不变。Fast 三入口同样验证。无需访问真实模型完成这些回归。
- **decision**: 建议在 v2 落明此顺序；不引入额外框架。

### D-PRE-02 — Distinguish effective token limits from reasoning savings

- **severity**: Medium；实验策略欠定义，不是已证实质量回归。
- **evidence**: `design.md:9` 认为 baseline 的 `max_completion_tokens` 在目标适配器上未生效，`:30` 将改为额外发送有效 `max_tokens`。本机 `langchain_openai/chat_models/base.py:3148`、`:3163` 证实 LangChain 的字段改名，但未在本预审运行提供方验证。若 H3 为真，候选虽然沿用数值 4096，也改变了此前实际生效的生成限额；C/F 同时更改思考策略和有效限额。
- **minimal alternative**: 在已有短控制实验中保留字段、`finish_reason`、输出 token 与完整输出，明确区分“配置数值相同”与“提供方有效上限相同”。任何 `length` 截断或必要事实缺失都不能作为延迟收益。若要把收益单独归因于关闭思考，应以同一有效 token 上限追加一个字段修正但保留思考的短控制；否则仅报告整项用途策略的收益，不声称思考参数的独立贡献。
- **verification**: 复用 `scripts/model_profile.py:49` 的真实 HTTP 观察路径，保留失败和截断样本；不为此增加全局调度或大规模变体矩阵。
- **decision**: 不阻塞实现；真实测量开始前固定口径，按 REQ-005/007 判定。

## Contract Checks

| Contract | Evidence and assessment |
|---|---|
| 查询能力及回退 | 旧捷径在 `agent/skills/agent/skill.py:331` 使用原问题；v1 `design.md:17–23` 明确必须取得有效计划、字面 True 并保留查询构造，不把缺计划伪装成成功。改写轮次和非默认工具都走原模型。模型生成的查询质量仍是实验假设，置信度不能证明正确。 |
| 原问题与改写 | `SkillContext.question` 从最后一条 HumanMessage 读取（`agent/skills/base.py:65`）；只替换 tool-call 参数可保留原问题给 grade/generate，不能把计划写成新 HumanMessage。纠错原问题在 `agent/harness/orchestrator.py:163` 单独初始化。 |
| 记忆与 before hooks | 现有 memory hook 在 `agent/memory/lifecycle.py:62` 立即写当前 context，编排器 `agent/harness/orchestrator.py:649`/`:684` 先执行 hooks 再执行 Agent；故计划资格检查无相关记忆是可落实的，不需要改变生命周期。 |
| 请求级清旧 | `agent/harness/orchestrator.py:130` 构造本轮 shared_state；新增 primitive key 沿用 `intent_retrieval_only` 的显式 None 重置，可阻断 checkpoint 陈旧计划。需保留同会话下一轮与并发不同会话的永久回归。 |
| 不可用不为零 | 当前 classifier 普通失败返回 0（`core/intent/classifier.py:200`、`:258`），且 chat 在 `api/routers/chat.py:893`/`:1414` 会把缺失置信度但没有 force_rag 的结果转普通聊天。v1 `design.md:42` 已覆盖此真实触及缺陷；实现必须同时设置 `confidence=None` 与保守 RAG 路由标识，不能只替换数值。 |
| 额度和回退 | `core/request_budget.py:249` 为异步调用施加剩余截止，`:232` 为同步逻辑操作计数；这些不是物理 HTTP 次数。400 fallback 必须仍在本次操作和截止内，回退前检查活跃预算。不得将 SDK/提供方重试遗漏为“少调用”。 |
| PII 与输入计划 | 当前输入钩子检查最后 HumanMessage 的长度、注入、话题（`agent/guardrails/manager.py:166`、`input_guardrails.py:110`），没有输入 PII 脱敏；不能声称新计划绕过了一个现有输入脱敏步骤。实际 PII 输出边界在 `output_guardrails.py:315`，Thinking 的必经输出检查在 `orchestrator.py:595`，Fast 在 `core/fast_mode.py:57`。v1 保留这些边界、无公开计划注入字段、无模型任意工具名/过滤器，未证明存在新下发通道。新 E2E 应确认计划开启仍经过原阻断和输出检查；无需扩大为输入脱敏项目。 |
| 测量能力及限制 | 协议已固定 12 条旧公开回归题和 280 文档（`validation/protocol.json:3–19`），明确不是盲测。A/P/C/F 分开、通过后 AB/BA 及三轮重复、单/四并发、unknown 留在分母均可支持有限诊断。需报告实际成功使用联合计划的比例和原 Agent 回退次数；P95 的“实质退步”容忍度应在运行前写明，小样本不得宣称统计显著或普适等价。 |

## Adjudication

以下裁决在独立预审完成、critic 正式落盘之后逐项核实。**v2 可以进入编码；没有未处置的 Critical/High 设计阻断。** 三项 High 均接受且已有明确设计修订。这是设计阶段结论，不能将 tracking 标为 closed；修复 commit、永久回归和实际验证尚待实施。

| Finding | Severity | Decision | Evidence and reason | Design revision |
|---|---|---|---|---|
| F-01 | High | accepted | 当前 `with_structured_output` 调用点与本机 RunnableBinding 委托机制确实可丢用途 kwargs；按 v2 先构造 structured、再 bind、最后组合 prompt，可保持原解析和有界 fallback。fallback 类本身仍在，已排除错误扩大论断。 | v2 `design.md:66–68` |
| F-02 | High | accepted | 客户端配置值相同不代表提供方有效限额相同；T 与 C/F 分离，P 保留基线限额，避免以截断或字段修复效果冒充关闭思考收益。 | v2 `design.md:30`、`:69`；`protocol.json:31–33`、`:46` |
| F-03 | High | accepted | ScopedHarness 只包 Thinking harness 入口；采用独立固定 Fast 语料和真实 JSON/SSE 路径是充分替代。A_fast/F 必须显式 `RETRIEVAL_CANDIDATE_FUNNEL_ENABLED=false`，不能继承 acceptance 的 true 冒充当前 baseline。 | v2 `design.md:70`；`protocol.json:47` |

### F-01 — Five-step review

- **Step 1 / Fact**: 成立。现有 `core/intent/classifier.py:116`、`agent/skills/grade/skill.py:68` 在 BaseChatModel 上构造结构化输出。本机 `langchain_core/runnables/base.py:6103–6137` 的属性委托没有携带 binding kwargs，`langchain_openai/chat_models/base.py:2251–2261` 在原模型上重新 bind JSON 输出配置。因此 v1 若只替换 self.llm 为用途 binding，真实模型不会接到策略参数。critic 已将 fallback 本身消失的说法排除，与 `runnables/fallbacks.py:593–646` 一致。
- **Step 2 / Reachability**: 成立。这正是现有 intent/grade 链构造入口，关闭思考实验开启即可触发；不是要求恶意提供方或并发偶然条件。先前预审将组合未定义列为 Medium；critic 对已定位的热路径组合失效和必要回归缺口按规则提高为 High，接受该严重性。
- **Step 3 / Cost**: 较低。调整绑定与 prompt 的构造顺序、保留原结构化 Runnable，并补实际 HTTP transport 回归即可，不需要自建模型适配体系。
- **Step 4 / Scope**: 属 REQ-003/004/005，直接决定成本策略是否真实生效，以及 grade 失败能否保持 None/degraded。
- **Step 5 / Alternative**: v2 `:66` 采用先 structured 后 bind；`:67` 用预算透传步骤保护完整 legacy fallback、只处理 BadRequestError。与旧解析契约等价，原网络/解析异常仍由现有技能处理。接受并要求实现后验证 sync/async/stream HTTP、400 后原配置、取消/额度无第二次请求、原单例与非目标用途不变。
- **Decision**: accepted；设计处置完成，实现闭环待测试与提交。

### F-02 — Five-step review

- **Step 1 / Fact**: 成立。客户端字段改名可由本机 `langchain_openai/chat_models/base.py:3148–3167` 验证；T 会新增 SDK 合并后的 max_tokens 字段。提供方忽略 max_completion_tokens 的 H3 尚需本次真实 HTTP/模型记录验收，本预审没有声称自行运行提供方。即使同为配置 4096，也不能由客户端数值推导有效预算等价。
- **Step 2 / Reachability**: 当 H3 成立，原限额未生效而新 max_tokens 生效的差异直接可达；长回答/隐藏思考触及上限会混入延迟变化。即使短题没截断，两个变量同改仍不能唯一归因关闭思考。
- **Step 3 / Cost**: 较低。独立默认关闭的 T 开关与离线字段断言可隔离变量；短控制保存完整输出、token 和终止原因即可判断是否需要进入更大对照。
- **Step 4 / Scope**: 属 REQ-005/007 的预算、完整性与收益归因，直接针对本次优化，不能作为范围外问题放行。
- **Step 5 / Alternative**: v2 `:30`/`:69` 已将 T 从 C/F 分开，P 也保留基线有效限额；协议独立 T 明确。接受此方案。T 的参数兼容成功只证明传递成功，不能证明长回答质量或支持默认启用；后续组合仅限单项通过者。
- **Decision**: accepted；D-PRE-02 的归因问题在设计上已解决，真实完整性结果尚待验证。

### F-03 — Five-step review

- **Step 1 / Fact**: 成立。`scripts/public_qa_runtime.py:31–60` 只通过 harness.ainvoke/astream 注入 scope 和记录证据；Fast 在 `api/routers/chat.py:822`、`:1280` 附近直接调用 Fast 入口，未经过 ScopedHarness。另独立确认 `scripts/acceptance_runtime.py:90` 强制 candidate funnel=true，而 `scripts/run_public_qa.py:192` 会重置 false。
- **Step 2 / Reachability**: 若仅将公开 runner 的 mode 改 fast，便绕过既有 scope/receipt；若原样继承 acceptance 环境，A_fast 也不再是声称的当前默认配置。二者均是具体测量入口可达差异，不能用 Thinking 的 12 题结果代替 Fast 质量验收。
- **Step 3 / Cost**: 较低。复用独立固定上传语料和真实 HTTP 测量，不扩展生产 API；显式覆盖 candidate funnel=false 是一个测量环境设置。A_fast/F 同语料、相同 top_k/证据预算/模型温度/有效 token 限额，策略差异才可解释。
- **Step 4 / Scope**: 属 REQ-003/007/008 的三个 Fast 入口、真实收益和质量验证，处于用户确认范围。
- **Step 5 / Alternative**: 接受 v2 `:70` 的独立 Fast A_fast/F 固定小语料替代：公开 12 题继续只测 Thinking；Fast 单独加入详细限定、有/无答案控制，保存 sources、最终正文、未执行 judge 的 unknown 语义和客户端首个受检正文。两臂显式设置 `RETRIEVAL_CANDIDATE_FUNNEL_ENABLED=false`，不以 acceptance 默认 true 充当默认 baseline。此替代已写入设计，实际同入口 E2E 和真实对照结果尚待实施。
- **Decision**: accepted；设计阶段采用等价测量替代，tracking 在实现及回归前保持 open。

## Boundaries and Follow-up

- 没有需转单的范围外 findings。本轮不扩展输入 PII 重构、全局调度、分段发布或生产 API。
- D-PRE-01/D-PRE-02 已由 v2 对应修订处理。所有四个实验开关仍须默认 false；可进入编码不等于可默认启用。
- 实现复核必须读实际 HTTP 载荷与返回结果、红绿记录、完整矩阵、永久回归及逐题质量对照。真实参数不生效、预算截断、质量退步或收益不明确均不能作为成功优化交付。
- `scripts/model_profile.py:51–60` 当前只捕获 kind/payload，没有请求关联 ID；四并发时可报告整变体物理 HTTP 总数及每请求逻辑 spans，不能据此宣称每题物理尝试已精确归属。若无需逐题物理归因，不必扩大观测实现。
- 未运行真实模型、未修改业务代码、未改变分支或提交。

## Implementation Review — Initial Working-tree Snapshot

2026-10-25，独立读取本次业务 diff、`tests/unit/test_control_call_policy.py`、`tests/unit/test_query_planning.py`、规划 golden、扩展后的 `tests/e2e/test_direct_retrieval_e2e.py` 和已落盘红绿日志。未运行模型或 GPU 测试；本节只评价此时已完成部分，Fast 实际入口 E2E、测量工具和真实结果仍在补全。

**当前未定位新的 Critical/High 代码缺陷；实现方向符合 v2。** 这不是最终验收，F-01/F-02/F-03 仍不得仅凭此轮静态核对标 closed。

| Area | Verified implementation and evidence | Remaining acceptance evidence |
|---|---|---|
| F-01 参数与结构化契约 | `IntentClassifier.chain` 与 `GradeSkill.chain` 均在原模型 `with_structured_output` 后调用 `bind_task_policy`，prompt 在外侧；helper 对完整 structured Runnable bind 并只捕获 BadRequestError，legacy 前检查活跃预算。`test_control_call_policy.py:182` 覆盖实际 intent/grade 链的同步/异步请求；`:97` 使用安装的 ChatOpenAI 与 MockTransport 验证实际字段，`:134` 覆盖四种调用方式的 400→legacy 及解析保留。 | 参数 400 后 legacy 也失败的永久回归，应穿过实际 GradeSkill 返回 None/degraded、实际 classifier 返回 None/force_rag；异步取消/截止后不得再发 fallback HTTP。当前只有同步到期的专门断言（`:154`）。 |
| F-02 用途与 token 因子隔离 | helper 仅接受 intent/grade/fast，planning/judge/其他用途直接返回原 Runnable；C/F 仅设置 reasoning_effort，T 才补额外 max_tokens。保留 source.extra_body 的既有选项、不修改原模型。`:117` 验证 T 独立字段，`:97` 验证 planning/judge 和 C/F 的字段边界。 | T 及 C/F 的真实完整输出、终止原因与逐题质量；token 字段生效本身不能证明质量或收益。 |
| 联合规划与原问题 | optional retrieval_query 在解析时仅接受 trim 后 1–2000 字符字符串；非法值为 None，不丢 intent。新开关优先于旧捷径，缺计划/不确定/记忆时回 Agent；既有历史、改写、置信度、默认提示及工具集合限制继续适用。仅标准 tool_call 的 query 换成计划，没有修改 HumanMessage；grade/generate 仍读问题，纠错键保持原边界。 | 真实模型的实体/限定/比较两侧/桥接保持能力，以及计算/换算混合需求不误派发，必须按冻结控制判断，不能由 prompt golden 推断。 |
| 状态与降级 | API JSON/SSE 均传递可选查询；harness 请求构造每轮先写 None，沿 shared_state 浅合并；技能无新增请求实例属性。`test_query_planning.py:79` 验证并发独立查询/ID 及清旧。classifier 失败已改为 `confidence=None` 与 `force_rag=True`，未只把 0 改 None。 | 更新键所有权与配置/CHANGELOG；完整矩阵及后续实际入口回归尚待归档。 |
| 检查与发布 | 扩展 E2E 使用真实 harness/grade 执行路径，mock 外部依赖，在 JSON/SSE 中断言 before-hooks、grade、generate、judge 与输出 receipt 仍经过；judge 不可用时 raw_score=None/degraded=true。原深度 generate/judge/rewrite 没有接入用途绑定，发布边界未改。 | Fast sync/async/stream 实际入口及 JSON/SSE 的同证据预算、输出检查、未执行 judge 语义验证仍待补；不得用 helper 的四种调用测试替代生产入口覆盖。 |

### Red-to-green Evidence

- 用途策略：`validation/policy-red.log` 为 31 failed；第一次命名为 `policy-green.log` 的中间运行实际是 14 failed / 17 passed，不能报告为通过；修订后 `policy-green-v2.log` 为 **33 passed**。
- 联合规划：`validation/planning-red.log` 为 24 failed / 16 passed；`planning-green.log` 为 **40 passed**。这些是定向回归，不等于完整后端矩阵或真实模型质量门槛。
- 尚无真实收益结论。四个新开关保持默认关闭；本节没有声称 Fast E2E、全矩阵、真实对照或独立结果审查已经完成。

## Final Independent Semantic Review — Pilot Decision

**Review date**: 2026-10-25
**Implementation commits**: `d437de8`（用途策略与联合规划）、`fbc5a06`（分因子测量）、`62b4bca`（完整规划输出与失败测量修正）。已核对这些本地提交存在；未执行模型、重跑测试或修改业务代码。
**Method**: 本节是独立 defender Agent 对已保存问题、回答、来源全文和请求收据的逐题语义审阅，**不是外部真人盲测**。公开 12 题、280 文档是事先见过的 development 回归；Fast 为冻结合成语料的 6 类题、单/四并发各一轮。以下人工判定与关键词、EM/F1、模型 grounding 分开列示，不把自动分数当作裁决依据。

**Final decision**: 四个实验开关本轮全部保持 false。P/C 未通过无新增实质质量退步门槛；F 内容正确，但行内引用相较基线弱化，本轮不放宽引用呈现标准、不认定完整质量等价；T 只有短控制证据，尚不能证明长输出完整性。按 `validation/protocol.json` 的条件性推广规则，不再做未获放行因素的三对重复或组合。该结论允许交付默认关闭的实验实现，不等于已证明可推广的性能优化。

### Evidence Set and Short Controls

- 原始公开结果：`data/performance-runs/control-call-cost-public-{A,P,C}-pilot/report.json`；问题、参考和来源：`data/performance-runs/control-call-cost-bundle.json`。逐题按 id 对齐，不按异步完成顺序对齐。
- Fast 原文：`data/performance-runs/control-call-cost-fast-{A,F}-pilot/acceptance.json`；固定语料：`validation/fast-corpus.json`。两臂均使用独立相同语料及 `RETRIEVAL_CANDIDATE_FUNNEL_ENABLED=false`，不是通过公开 Thinking scope 代理测量 Fast。
- 短控制：`data/performance-runs/control-call-cost-probe/report.json` 与 `control-call-cost-probe-v2/report.json`。A/C/T 的 intent+grade 自动规则均为 14/14；这只支持这些短控制的结构和判断，没有取代端到端质量审查。
- P v1 缺少两个规划字段，8 条规则均未通过，原失败记录保留。`62b4bca` 在提示末尾补完整五字段 JSON 模板，没有加入题目答案或特例；P v2 为 8/8。独立核对比较查询保留 Emma Bull、Virginia Woolf 及出生日期目标；桥接保留美国钢琴家/作曲家、客座身份、专辑和 Steve Hunter，没有填入猜测姓名；详细控制保留六项要求；计算、换算、混合和身份问题没有冒充纯检索。查询规则通过仍不能证明端到端等价，后面的 P pilot 确实出现失败。
- A/C 短控制的隐藏 reasoning 字符为 7404/0，说明本次参数对思考输出生效。可见 completion usage 不含隐藏思考，不据此计算“全部 token 节省”。T 与 C/F 分离；短题均 stop 不能证明长题不会受有效上限影响。

### Public Cases — Independent Semantic Decisions

表中“正确”包括证据支持的正确拒答；“不可用”保留 unknown/None，不计正确拒答或 0 分。来源后缀指同一 case id 的文档，例如 NY 的 `-7.txt` 为该题的 `New York – New Jersey Line War`。正文证据编号以 `response.sources` 的顺序为准，不能使用排序后的 receipt 文件名推断编号。

| Case | A baseline | P joint plan | C control no-thinking | Key evidence and attribution |
|---|---|---|---|---|
| 龙山国小 `cmrc2018:DEV_529_QUERY_0` | 正确 | 正确 | 正确 | 三者均答台北市万华区龙山国民小学；`-0.txt` 明确给出全称与简称。 |
| Firefly `cmrc2018:DEV_1927_QUERY_1` | 正确 | 正确 | 正确 | 西蒙·布雷德伯里、埃里克·乌列特、大卫·莱斯特三人及 1999 年 8 月均与 `-0.txt` 一致。 |
| 廖立 `cmrc2018:DEV_580_QUERY_4` | 正确 | 主答案正确，但新增无据扩写 | 正确 | 原文给出「吾终为左衽矣！」并解释不能回归仕途的绝望。P 新增“左衽在古代常象征被贬谪或无法改变的结局”，把本段含义扩展为通用词义，唯一来源未支持；不以主答案命中掩盖扩写。C 保留引语和重返仕途的核心解释，没有 P 的通用词义断言。 |
| Bismarck `hotpotqa:5a8a38135542996c9b8d5e59` | 180 秒预算终态，不可用 | 180 秒预算终态，不可用 | 102.655 秒“知识库暂无相关文档”终态，不可用 | 固定语料有两人的 Prussian 身份证据。C 的 `grade.denied=1`、无生成，仍记 `request_unavailable`；提前结束不等于正确拒答，也不能把原题当不可回答。 |
| New York `hotpotqa:5a7a33205542996a35c1712f` | 预算终态，不可用 | 预算终态，不可用 | 主答案正确，但桥接无据 | C 答 Province of New York，但猜“纽约与宾夕法尼亚的边界争端”。实际返回 **2 篇来源、仅 1 篇 gold**：`-2.txt` 支持殖民地身份，`-8.txt` 只讨论特许殖民地及纽约/宾夕法尼亚获授土地，没有边界争端。未召回的 gold `-7.txt` 明确是 New York–New Jersey、1701–1765。不能写成“只返回 1 篇来源”，也不能把“可能”当作原题桥接证据。 |
| Aaberg `hotpotqa:5ae13bf1554299422ee99634` | 未完成可回答的桥接任务 | 预算终态，新增不可用 | 正确，实质改善 | A 仅取得 `-4.txt` 专辑客座名单，保守表示不能确认钢琴家/作曲家；完整语料的 `-9.txt` 足以补桥，故不是正确拒答。P 最后 grade 超时，无生成。C 同时取得这两篇并答 Phil Aaberg；Phil/Philip 不作字符串式误判。 |
| Woolf `hotpotqa:5a7be2595542997c3ec972ac` | 正确 | 正确 | 正确 | Woolf 1882-01-25、Emma Bull 1954-12-13；Virginia 与参考 Adeline Virginia 是同一人物，不能因长名称误判。P 的 over 70 years 可由出生日期计算，非无据新事实。 |
| Chrysalis `hotpotqa:5ae058e855429945ae959331` | 正确 | 正确 | 正确 | Chrysalis 的女性文化/女性主义定位与 Look 的年轻女性时尚周刊定位有来源支持；两篇来源及正文编号对应。 |
| Teru `hotpotqa:5a79cd665542994bb94570bf` | 正确 | 错误拒答，实质退步 | 正确 | 来源明确 Teruhiko Kobashi/TERU 生于 1971-06-08、Mike Shinoda 生于 1977-02-11。C 的约 5 年 8 个月可计算。P receipt 已列两篇正确人物材料，但终态为 weak、3 required facets 仅 2 supported、无 grade/generate/judge；不能因检索有来源便称已回答正确。 |
| Huguenot `squad2:57107932a58dae1900cd69cc` | 正确 | 正确 | 正确 | L'Église française à la Nouvelle-Amsterdam 与后续 L'Eglise du Saint-Esprit/圣公会归属均由允许来源支持。 |
| Cohn `squad2:5a2eccc9a83784001a7d24a0` | 正确拒答 | 正确拒答 | 正确拒答 | 允许的 Black Death 段落只列该姓名及其质疑理论，没有职业信息；不借外部知识补答。 |
| Sudan `squad2:5acfed5277cf76001a68652e` | 未满足原题时长前提 | 仍失败，另有无据关系 | 仍失败，另有无据关系 | 题问 many decades，唯一证据只说 many years；1979 年开始获得影响力也不能证明所问政权持续数十年。P/C 虽附 note 承认差别，仍作实质回答，并新增 NIF “established an Islamist regime”；来源没有给出建立该政权的关系。不能当正确拒答。 |

独立分组如下；它们不是新的自动评分公式，也没有将 unknown 填 0：

| Variant | 完整语义通过 | 主答案正确但有新增无据内容 | 其他实质未解/错误拒答 | 不可用 unknown | Planned |
|---|---:|---:|---:|---:|---:|
| A | 8 | 0 | 2（Aaberg、Sudan） | 2 | 12 |
| P | 6 | 1（廖立） | 2（Teru、Sudan） | 3 | 12 |
| C | 9 | 1（New York） | 1（Sudan） | 1 | 12 |

C 在 Aaberg 与可用性上确有改善，但改善不能抵消新增无据关系。P 不仅没有解决 A 的桥接难题，还把原来正确的 Teru 变为拒答；因此两者都不能按“主答案平均更好”绕过逐题不退步门槛。这是冻结 pilot 的放行判断，不证明这些开关在所有未知问题上必然造成相同变化。

### Automated Scores and Observed Latency — Separate Evidence

- 自动 `answer_included` 对 Woolf/Teru 的别名不可靠；关键词或 EM/F1 不能取代上述逐题判定。P 廖立 grounding 为 2/3；P/C Sudan 虽 grounding=1、coverage=1，仍有时长前提与无据关系问题。“检查覆盖率 100%”不是“全部声明都正确”。
- A/P/C 的 grounding reported answers 分别为 9/7/10；coverage 仅针对已报告声明，不能推广成全部 12 题均经过完整核验。Fast 不执行 judge，未执行不能算正确或 0 分。
- 以下采用所有实际尝试的 observed 首个受检正文口径，包含预算终态/拒答；不称原始模型 TTFT，也不使用仅成功回答分布决定推广。物理尝试为整个变体汇总，不伪称四并发下每题物理尝试已精确关联。

| Variant / concurrency | First checked body P50 (s) | P95 (s) | Unknown / planned | Physical HTTP attempts |
|---|---:|---:|---:|---:|
| A / 4 | 113.116 | 180.019 | 2/12 | 91 |
| P / 4 | 77.227 | 180.013 | 3/12 | 72 |
| C / 4 | 80.001 | 152.113 | 1/12 | 90 |

P 的 P50 表面降低 31.7%，但 Teru 从 A 的 123.956 秒正确回答变成 P 的 31.506 秒提前拒答，不能归为同质量提速。C 的 P50 表面降低 29.3%，有可用性改善，但质量门槛仍失败。均为小样本单次 pilot 的描述性结果，没有统计显著或稳定配对收益结论。模型操作数与物理 HTTP 次数分开；C 的关闭思考只适用于 intent/grade，不能把整个深度回答成本视为都已消除。

### Fast — Content Pass, Citation Presentation Weakened

独立逐一读取 A_fast/F 在单、四并发下的全部 24 条回答与 sources；两臂每题均返回相同顺序的 3 篇来源，没有借减少来源获得速度。下表的语义判定覆盖两种并发，不把重复出现的同题包装成独立新题。

| Case | Semantic result | Evidence or difference |
|---|---|---|
| fact | A/F 均正确 | 晨星泵 1.8 MPa，实体与单位保持；引用对应正确来源。 |
| comparison | A/F 均正确 | 晨星 1.8 MPa、暮云 2.4 MPa 分别标明；F 少了 A 的“暮云更高”结论句，但两侧数值完整，不列为实质错误。 |
| unanswerable | A/F 均正确拒答 | F 的“采购价格信息未在提供的资料中提及”语义正确；原文确实没有价格。规则不识别该分隔措辞，故 F 两种并发均仅 5/6，不能为通过而改提示或降低题目要求。 |
| multi_claim | A/F 均完整 | 压力 1.8 MPa、流量 40 升/分钟、功率 3.2 kW、5–45°C、运行 120 小时检查/360 小时更换、28 kg、建议湿度低于 70% 八项均保持。 |
| details | A/F 均完整 | V2.1、2024-11-06、24 V、18 W、-10–45°C、24 个月保修均保持，无补充无据原因。 |
| negation | A/F 均正确 | 明确禁止潮湿环境运行，没有翻转否定。 |

**引用差异必须单列**：A 的两次采购价格拒答均在正文标出证据 1/来源和原文；F 两次均省略正文引用，虽然 sources 卡片仍包含相同证据。故 A 为 0/12、F 为 2/12 正文缺引用，不能写“引用完全一致”，也不能夸大为“来源丢失”或“采购价格回答错误”。其余正文引用编号/来源可与实际 sources 对应。

本 defender 在先前消息中认为 F 的内容正确性已足以继续重复验证，同时已明确提示引用呈现弱化；这一内容判断保持不变。最终综合裁决按 REQ-007 将引用维度单列，并采用本轮不放宽呈现标准的保守决定：F 仍不获推广资格。它与 P/C 的事实或桥接失败不同，不能用同一个“语义失败”标签掩盖区别。

Fast A/F 的单并发首正文 P50 为 4.653/0.765 秒，四并发为 14.762/4.963 秒；各场景均 6 次尝试、0 失败、0 缺正文。收益信号明显，但还没有三轮配对稳定性证据，不宣称最终稳定收益。所有 Fast 回答的 judge 未执行，grounding raw_score/total/coverage 保持 None、judged=0、degraded=true；这不是人工语义错误，也不是模型 grounding 通过。

### Final Gate and Remaining Delivery Evidence

| Flag | Decision | Reason |
|---|---|---|
| `RAG_QUERY_PLANNING_ENABLED` | false | P 的 Teru 退步、廖立无据扩写、不可用增加；短查询控制成功不能覆盖端到端失败。 |
| `CONTROL_LLM_NO_THINK_ENABLED` | false | C 主答案与可用性改善，但 New York/Sudan 新增无据关系，未过逐题完整质量门槛。 |
| `FAST_LLM_NO_THINK_ENABLED` | false | F 内容正确，引用呈现弱化需保留；本轮不按完整质量等价放行，未形成稳定配对收益结论。 |
| `OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED` | false | T 已验证短控制字段与输出，长输出有效限额的完整性证据不足。 |

`protocol.json` 的 `repetitions_if_pass=3` 与组合实验只适用于获放行的因素；本轮不再执行这些推广性实验，不通过重复调优掩盖已观察失败，也不组合尚未通过的因素。原始失败和所有尝试的耗时仍须保留。

归档后收到最终验证结果，已独立读取 `validation/full-matrix-final.log`：完整后端矩阵为 **2046 passed、6 skipped、pytest 汇总 3 warnings**；日志末尾另有第三方 swigvarlink 的进程退出警告。已读取 `validation/default-gates.log`：其后新增两条默认关闭门禁所在单元文件为 **64 passed**。两份结果分别记录，不把 64 加到 2046 伪造一次全量统计；本 defender 未重跑测试。首次 PATH 缺少 uv 的失败与运行环境修正后全量重跑由 `results.md` / `validation/test-evidence.md` 说明，不当作业务修复。初期实现复核与红绿记录保持历史语义，以上仅补最终已完成证据，不声称所有未独立复核项均已验证。没有新发现要求扩大为调度器、分段发布或安全重构。

## Requalification v2 — 2026-11-06

新版默认关闭控制因子协议独立评审见[完整报告](requalification-v2-defender.md)。无未解决Critical/High；本节不改变以上历史结果。

### Requalification v2 Final Results

36槽实测后的独立完整复核见[最终报告](requalification-v2-final-defender.md)。新增实质回退0，仅获留出/混合负载准入，默认仍关闭；共享评价问题保留。
