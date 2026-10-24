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
