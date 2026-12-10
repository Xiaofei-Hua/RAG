# Critic Report — control-call-cost

**Review target**: `docs/specs/control-call-cost/{requirements,design,tasks}.md` v1；随后独立复核 design v2
**Review mode**: 完整 critic
**Review date**: 2026-10-25
**Baseline**: `78dc9df`
**Scope**: 联合意图/首轮查询规划；intent/grade/Fast 用途策略；真实质量和成本对照。未读取并行 defender 报告，未调用真实模型，未修改业务代码。

## Summary

- Critical: 0
- High: 3（v1 设计缺口；保留历史发现，最终实现与验证结论见文末）
- Medium: 2（测量口径；修复提交与验证结论见文末）
- Low: 0
- v1 conclusion: 修订后进入编码。
- v2 conclusion: **可进入编码，无剩余设计阻断**。本报告不表示实现已通过，也不把尚无修复 commit/回归证据的发现标记为 closed。

## Findings

### F-01 — Specify structured-output composition so purpose kwargs reach the provider

`issue (blocking, must-fix)`

- **id**: F-01
- **severity**: High。按 critic §2 High(a)，模型调用组合边界未闭合；触及 grade 热路径，适用“热路径发现不得低于 High”。这是本机依赖可离线复现的参数丢失，不是假设提供方不兼容。
- **location**: `docs/specs/control-call-cost/design.md:27-31`（v1 的 bind helper 方案）；`core/intent/classifier.py:109-117`；`agent/skills/grade/skill.py:64-75`。涉及 REQ-003/004/005、用途隔离与 grade 降级契约。
- **symptom**: 若按 v1 的简述把当前 self.llm 替换为 `llm.bind(reasoning_effort="none", ...)`，保留现有后续 `with_structured_output()` 调用，当前 LangChain 会从原模型重新构造结构化链，丢掉绑定参数。离线检查得到原 binding 的 kwargs 为 `extra_body, reasoning_effort`，结构化链模型的 kwargs 只剩 `ls_structured_output_format, response_format`。C 表面开启，实际 intent/grade 仍按 baseline 推理。先加 with_fallbacks 再调用结构化构造也会丢用途参数；**最外层 fallback 本身仍存在**，不能把它误报为丢失。
- **impact**: 控制调用优化实际不生效；用仅检查假的 bind 被调用的单元测试会误判实现完成，真实质量/成本结果也无法证明测到了候选策略。若改为直接返回非结构化模型，则又会改变 intent/grade 的解析与降级契约。
- **root_cause**: v1 未规定用途 kwargs 与 structured-output/解析器的构造顺序，把 BaseChatModel 的模型构造方法和 Runnable 的调用绑定视为可交换。
- **recommendation**: 在 `design.md:27-31` 明确先用原模型构造完整 structured Runnable，再对该 Runnable 绑定用途 kwargs；保留等价的 legacy structured Runnable 并仅针对 BadRequestError 有界回退。Fast 保留直接模型的 sync/async/stream 入口。接入点为 `classifier.py:116`、`grade/skill.py:68`，不能仅替换 self.llm。
- **verification**: 新增永久测试 `tests/unit/test_llm_purpose_policy.py`，使用真实安装的 ChatOpenAI 和 httpx.MockTransport 检查 intent/grade 的实际 HTTP 同时具有 response_format 与用途参数，返回类型/非法结构降级仍保持契约；候选 400 后 legacy 请求保留 response_format、去掉用途参数，最多一次回退；Fast sync/async/stream 均收到参数。另断言原模型对象与深度 generate/judge/agent 未改变，grade 不可用仍为 None。
- **status**: open（v2 设计已处理，等待实现与永久测试）。

**v2 review**: `design.md:66` 明确“结构化后绑定”、legacy 独立保留和真实 ChatOpenAI/MockTransport 验证；`design.md:67` 保留完整 legacy 链并在 fallback 前检查预算。设计缓解成立。实现复核需检查 Sequence.bind 的参数确实到达模型，以及回退没有重复解析或吞掉 BudgetExceeded/取消。

### F-02 — Separate effective token-limit repair from no-thinking experiments

`issue (blocking, must-fix)`

- **id**: F-02
- **severity**: High。按 critic §2 High(a)，生成预算边界与必要性能对照未闭合；触及 Fast 生成热路径。不是要求新增更小上限，而是避免用不同有效上限归因无思考收益。
- **location**: `docs/specs/control-call-cost/design.md:9`、v1 `design.md:30`、`design.md:54`；`models/llm_models.py:123-131`；`scripts/ollama_profile.py:41-49`。涉及 REQ-005/007 与“不通过截断答案获取耗时收益”。
- **symptom**: 已知本机适配器不消费 max_completion_tokens。baseline 的本机 ChatOpenAI 请求仅含 `max_completion_tokens=4096`；v1 的 C/F 同时绑定 `reasoning_effort=none` 和 `extra_body.max_tokens=4096`。后者使提供方第一次实际收到输出上限，baseline 则使用提供方默认限额。这不是“同样写 4096 就等预算”，而是同时改变了思考模式与有效生成上限。
- **impact**: 若较长输出在新限额处终止，耗时降低可能来自内容截断；即使本次短题没有触及上限，也无法将整体差异唯一归因于关闭思考。长答案完整性与成本取舍结论失去可解释性。
- **root_cause**: 把客户端配置值相同误等同于提供方有效预算相同，将字段兼容修复混入用途开关。
- **recommendation**: 在 `design.md:30` 与实验矩阵中把字段兼容作为独立 T 因子；A 对 C/F 保持相同有效限额，P 继续原限额。T 单独记录实际字段、完整性/终止原因/成本，不能把其收益归入 C/F；需要组合时只组合已单独通过质量门槛的因素。
- **verification**: 永久 MockTransport 测试分别断言 A/C/F/P 的 token 字段与 T 的独立变化；真实测试保留长且含必要限定/分项的答案，审查完整性与截断状态。报告逐因子列示，不以短答案或缺失正文的耗时作为有效收益。
- **status**: open（v2 设计已处理，等待实现与真实测量）。

**v2 review**: `design.md:30`、`design.md:69` 已新增默认关闭的 OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED，并明确 C/F 不同时开启 T；`validation/protocol.json:31-33`、`protocol.json:46` 单列 T 与有效预算约束。缓解成立。T 是参数兼容实验，不能仅因字段透传成功就默认开启。

### F-03 — Give Fast its own equivalent scoped measurement path

`issue (blocking, must-fix)`

- **id**: F-03
- **severity**: High。按 critic §2 High(a) 与“缺必要回归测试”，真实端到端验证在 Fast 入口边界未闭合；这是既有测量代理不覆盖目标调用路径的代码事实。
- **location**: `docs/specs/control-call-cost/design.md:53-55`（v1 复用 public_qa scope 代理但同时测 F）；`scripts/public_qa_runtime.py:31-60`；`scripts/run_public_qa.py:278-285`；`api/routers/chat.py:822-826`、`api/routers/chat.py:1280-1303`。涉及 REQ-003/007/008、固定语料/证据范围与 Fast 验收。
- **symptom**: 既有 public_qa runner 固定发送 thinking；ScopedHarness 只拦截 harness.ainvoke/astream 来注入 scope、记录实际证据。若仅将 runner mode 改为 fast，公开 JSON/SSE Fast 路由直接调用 fast_generate_async/stream，完全绕过该代理。原来的逐题 allowed_sources 和证据收据不再生效。
- **impact**: 直接复用该路径会让 Fast 实验使用不同语料范围或缺少证据收据，不能按既有公开任务的证据口径核对质量，也无法把 Thinking 回归结果当作 Fast 的验收。该问题不要求改变公开 API 或业务检索权限接口。
- **root_cause**: 把位于 harness 层的测量代理当作所有 chat 模式共同经过的边界，而 Fast 在 router 层已经分流。
- **recommendation**: 在 `design.md:53-55` 明确 A_fast 与 F 的等价测量入口：选择相同独立固定小语料、真实上传/来源/最终正文路径与详细答案控制；或在仅评测 runtime 中直接包装 Fast 的实际入口并采集 kept-set。公开 12 题仅作为 Thinking 对照，不能仅改 mode 复用 ScopedHarness 的 scope 结论。
- **verification**: 在 `tests/e2e/` 用 client 覆盖 Fast JSON/SSE 实际入口，证明 A_fast/F 的检索输入、来源预算、正文检查相同且仅用途策略不同；真实对照同时保存 sources、最终正文、unknown/未执行 judge 语义以及客户端首个受检正文时间。公开题 receipt 缺失必须保持 unknown，不能计为正确拒答。
- **status**: open（v2 设计已处理，等待等价夹具与真实结果）。

**v2 review**: `design.md:70` 明确 Fast 使用独立固定 acceptance 语料，A_fast/F 同语料同参数，公开 12 题仅用于 Thinking；`protocol.json:47` 同步了范围。等价替代成立，且避免为测量而扩展生产 API。

## Verified Boundaries

`praise (non-blocking)`

- `design.md:17-23` 保留首次检索查询构造，同时限制无历史/无相关记忆/无改写的首轮；计划缺失会回真实 Agent，不能降成旧的原问题直派。这直接针对先前丢失查询规划能力的问题。
- `design.md:36` 使用 primitive shared_state 新键并每请求清旧，保持正常 tool_call 协议；未在单例放请求数据。
- `design.md:42-47` 保留 None/degraded、grade/rewrite、检索终态、最终 kept-set、grounding 与正文检查；没有以减少证据或减少声明数换取速度。
- `design.md:67` 加入 fallback 前 work.check_active，符合 `core/request_budget.py:205-234` 同步操作只在外层进入/退出检查预算的实际约束，防止参数拒绝发生在截止之后又发新请求。
- 输入 PII 猜测经反证排除：`agent/guardrails/manager.py:151-175` 的现有 before-hook 只做 BLOCK；`agent/harness/orchestrator.py:163-166` 仅对 correction_original_question 显式脱敏。没有事实依据声称新 query “绕过了既有 HumanMessage 脱敏”。v2 `design.md:71` 正确限定沿用既有契约，不扩展为输入安全重构。
- `design.md:54-56` 明示公开 development 回归、未清 provider cache、超时分母、逐题质量审查与失败默认关闭，没有把现有公开样本包装为新盲测。

## Review Checklist

| Area | Result |
|------|--------|
| 核心假设/调用减少 | v2 有明确可验证假设；收益待真实测量 |
| 无状态技能、sync/async、before-hook 顺序 | 设计满足；实现需矩阵验证 |
| shared_state 唯一生产与清旧 | 设计满足；并发/新请求永久回归待实现 |
| 不可用≠0、参数回退、预算/取消 | v2 有明确策略；红绿与未知语义测试待执行 |
| 查询改写、原问题、工具/filter 权限 | 保持原问题与原过滤上界；无任意工具名或新权限入口 |
| Fast JSON/SSE 与实际正文检查 | v2 等价测量路径已补齐，待实现 |
| 真实参数/调用成本归因 | v2 因子已拆分；实际载荷与结果待保存 |
| 安全/持久化范围 | 不新增持久化；不修改安全基线；不启用泛化 STRIDE/FMEA 扩项 |

## Evidence and Measurement Limits

本次只运行了不发送网络请求的 Python 对象构造检查：使用仓库冻结环境的 ChatOpenAI 构造 binding/structured/fallback Runnable，查看 kwargs、对象类型和本地生成的请求字典。未发送模型请求，未读业务数据或打印凭据；未创建一次性脚本文件。

本机对象检查证实：

- `bind(...).with_structured_output(json_mode)` 丢失用途 kwargs。
- `with_fallbacks(...).with_structured_output(json_mode)` 最外层 fallback 仍在；候选用途 kwargs 仍会因内部构造顺序丢失。
- baseline 请求字典为 max_completion_tokens；加入 extra_body 可同时保留 max_tokens 供 SDK 合并到 HTTP 请求。真实 HTTP 是否符合预期仍由实现测试与真实测量验证。

现有 `scripts/model_profile.py:51-60` 只捕获 kind 与 payload，可可靠汇总整变体物理 HTTP 尝试数；没有逐请求标识/时间戳，四并发下不能据此声称每题的物理尝试已精确归属。本轮可以保留“整变体 HTTP 总数 + 每请求逻辑 spans”的明确口径；只有报告需要逐题物理归因时才补最小关联字段，不据此扩展独立门禁。

## Implementation Review — First Pass

**Review date**: 2026-10-25
**Review target**: 当前未提交用途策略/联合规划 diff（117 additions、19 deletions）、两份新增单元测试、规划 golden、Thinking JSON/SSE E2E 与 design v2。
**Conclusion**: **本轮未发现新的可复现实现缺陷，无新增 Critical/High 编码阻断。** 只完成代码与已有测试证据复核；尚未运行真实模型对照，不能据此声称答案质量等价、速度收益成立或允许默认启用。

### Implementation Evidence

| Area | Evidence | Review result |
|------|----------|---------------|
| 用途参数实际传播 | `core/intent/classifier.py:128-133`、`agent/skills/grade/skill.py:68-71`、`models/llm_models.py:176-178`；`tests/unit/test_control_call_policy.py:95-114`、`:181-206` | 先构建结构化 Runnable，再 bind kwargs，已避开 F-01 的参数丢失；测试使用真实 ChatOpenAI 与 MockTransport 验证 actual intent/grade 链，保留 response_format 与解析结果。 |
| 用途隔离与单例 | `models/llm_models.py:142-148`、`:150-157`、`:163-168` | planning/judge/agent/rewrite/generate 等不在 helper 适用用途内；只对明确本地 Ollama 地址启用；派生 Runnable，不改 source 配置。 |
| T 与 C/F 独立 | `models/llm_models.py:144-168`；`tests/unit/test_control_call_policy.py:117-129` | 无思考开关只产生 reasoning_effort；max_tokens 兼容只由独立 T 开关控制，符合 F-02 修正。真实完整性仍待实测。 |
| 400 回退与预算 | `models/llm_models.py:172-178`；`tests/unit/test_control_call_policy.py:132-168` | 仅 BadRequestError 触发一次完整 legacy 回退；fallback 前 check_active。网络/解析错误不被这个包装额外吞掉，取消不属于捕获异常。已有 sync/async/stream/astream 的 400→成功测试与截止阻断第二次 HTTP 测试。 |
| Fast 三入口 | `core/fast_mode.py:221-234`、`:309-315`、`:425-438`、`:528-530` | sync/async 共用缓存链，stream 显式对同源模型调用相同 helper；原 /no_think 文本、正文缓存与输出检查路径保留。假设仍是启动后开关不变，按设计切换时重启自有测量进程。 |
| 查询与原问题分离 | `agent/skills/agent/skill.py:291-313`、`:333-347`；`tests/unit/test_query_planning.py:40-49` | 仅 tool_call.args.query 使用规范化计划；没有替换 HumanMessage/context.question，后续 grade/generate 原问题抽取不变。 |
| 资格与多轮/改写 | `agent/skills/agent/skill.py:293-330`；`tests/unit/test_query_planning.py:52-76` | planning 开启但计划缺失/非法、未知 retrieval_only、相关记忆、历史、rewrite_count 非零时返回原 Agent；新旧开关同时启用也不会落入原问题直派。单消息与默认提示约束继续生效。 |
| 新请求/并发状态 | `agent/harness/orchestrator.py:153-160`；`tests/unit/test_query_planning.py:79-95` | 每请求显式重置新键；计划从本次 context 读取，未在 AgentSkill 单例储存请求值；两个并发计划与 tool_call ID 独立。 |
| 不可用语义 | `core/intent/classifier.py:214-224`、`:273-283`；`tests/unit/test_query_planning.py:121-133` | 分类不可用返回 rag_query、confidence=None、force_rag=True；不把故障当 0 或低置信度普通聊天。 |
| 下游完整链路 | `tests/e2e/test_direct_retrieval_e2e.py:122-139` | 规划 JSON/SSE E2E 经过 before hooks、tools、retrieve、真实 GradeSkill 路由、generate、grounding；断言计划查询、未知 grounding=None/degraded 与检查收据。 |

### Test Evidence Reviewed

读取已有落盘日志，没有重复执行全量或 GPU 测试：

- `validation/policy-green-v2.log`：33 passed in 2.16s。
- `validation/planning-green.log`：40 passed in 5.38s。
- 这些是当前局部红绿实现证据；完整后端矩阵、ruff、最终 commit 与真实模型结果仍由后续交付步骤完成。

### Findings Status After Implementation Review

- F-01：代码缓解与永久 MockTransport 测试已经出现；仍保留原 open 状态，等待最终提交与闭环证据登记。
- F-02：独立参数因子已实现并有永久测试；T 的实际截断/完整性代价尚未测量。
- F-03：生产 Fast 三入口接入一致；独立 Fast 真实测量工具、同语料 A_fast/F 结果尚待复核。Thinking E2E 不能替代 Fast 质量对照。
- 本轮未新增 finding 编号。未读 defender 的独立实现报告；未修改业务代码或测试。

### Remaining Acceptance Boundary

联合 prompt 是否保留比较双方、未知桥接实体与必要限定，控制无思考是否误判相关性，均无法从 mocked JSON 正确推出；需按冻结协议记录计划实际应用率、Agent 回退、物理 HTTP、unknown 和逐题质量差异。没有实测前维持所有新开关默认关闭。

## Measurement Implementation Review — fbc5a06

**Review date**: 2026-10-25
**Scope**: 测量提交 `fbc5a06` 的公开题 JSON/SSE、Fast acceptance、短 intent/grade probe、冻结语料与策略开关。只读代码与既有证据，未运行模型或重 CPU/GPU 测试。
**Conclusion**: 分因子与 Fast 独立语料边界正确；新增两条 **Medium** 测量口径发现。它们位于仅供离线评测使用的冷路径，不是业务热路径或新增安全要求；应在解释真实结果前修正/明确口径。

### F-04 — Count probe attempts before a response exists

`suggestion (blocking)`

- **id**: F-04
- **severity**: Medium。按 critic §2 Medium(a)，物理尝试字段的度量契约与实现不一致；影响冷路径的测量可归因性，不提高为热路径失效。
- **location**: `scripts/run_control_call_probe.py:46-55`、`:74`、`:128-131`。对应 REQ-004/007 的真实 HTTP 尝试与失败完整保存。
- **symptom**: 只有 response hook 被调用才向 attempts 添加记录。因此连接失败、读响应超时以及 SDK 重试中没有响应的尝试都不进入 physical_attempts；会出现“确实发起模型调用但 physical_attempts=[]”。此外 response.json() 没有容错，非 JSON 的 400/500 响应可能由观测钩子抛出解析异常，改变原 SDK 的错误识别/重试路径。
- **impact**: 失败候选的物理调用成本被低估，捕获过程还可能改变被测行为；不能把完成响应数标为所有物理尝试数。
- **root_cause**: 用“收到并成功解码响应”作为尝试开始的计数点。
- **recommendation**: 在 `run_control_call_probe.py:46-55` 拆成 request hook 与 response hook：发送前记录请求尝试；响应只补 status、可选 JSON/解析错误类别，未收到响应的记录保持 unknown。捕获解析失败不得抛回被测请求，不记录 headers/凭据。
- **verification**: `tests/unit/` 用 MockTransport 构造 ReadTimeout 后重试成功、两次 ConnectError、非 JSON 400/500：分别保留准确尝试数；非 JSON 响应仍按原 SDK 异常类别处理；观察钩子不额外制造解析异常。仅 mock 测试，无需真实模型。
- **status**: open。

### F-05 — Report failed attempts alongside successful latency distributions

`suggestion (blocking)`

- **id**: F-05
- **severity**: Medium。按 critic §2 Medium(a)，验收使用的延迟分布口径欠完整；只涉及测量冷路径。不能把已有成功子集统计改称全请求统计。
- **location**: `scripts/run_public_qa.py:104-125`；`scripts/acceptance_support.py:26-52`；`docs/specs/control-call-cost/design.md:55`。对应 REQ-007 的超时分母与真实耗时对照。
- **symptom**: public_qa 仅从 http_ok 行计算 P50/P95，acceptance 仅从 sample.ok 行计算。若 A 六题均完成，而 F 的慢题超时、其余五题完成，F 的延迟分布会自动排除最慢题；即使报告另列 unknown/failed，总体耗时字段仍可能给出更快的候选印象。
- **impact**: 以成功子集 P95 检查“不得实质退步”会产生幸存者偏差。成功分布可以保留，但不能单独决定推广。
- **root_cause**: 复用了既有 successful latency 汇总，而新实验需要同时解释超时/失败成本与完整计划分母。
- **recommendation**: 在 `run_public_qa.py:105` 与 `acceptance_support.py:49` 保留明确命名的成功子集分布，另列已实际尝试的全样本 observed latency、失败/超时/未测数；未启动的补位样本不能用 0ms 进入总体分位数。首个受检正文未出现时保持 None，不能补成 0；有缺失正文或失败时不得仅据成功延迟判通过。
- **verification**: 为两类 summary 增加永久纯函数测试：成功耗时 10/20ms 加一个 180000ms 超时，all-attempt P95 应保留超时成本，successful P95 可仍为 20ms且标签清楚；完全未测场景分位数 None，缺失首正文仍 None。无需重新运行模型即可重算已保存报告。
- **status**: open。

### Measurement Boundaries Confirmed

- `scripts/control_call_options.py:16-17` 每次显式设置全部四个实验开关，避免上一个变体遗留；P/C/F/T 独立。
- `scripts/run_public_qa.py:284-299` 把 session_id 显式传给 SSE run_one，`:317-321` 仍用同一 session 获取 ScopedHarness 证据收据。
- `scripts/load_test.py:70-103` 首时间点只记录非空 token 正文，要求单个 done、正文一致、无 SSE error；状态/节点进度不会被计入首正文。该值是首个受检正文，不能称原始模型 TTFT。
- `scripts/run_acceptance.py:211-222` 在本轮实验显式关闭 funnel、旧直派与 comparison facets，温度为 0；`:354-359` 使用冻结 Fast corpus，同一语料用于 A_fast/F，已处理 F-03 的 scope 代理缺口。
- Fast corpus 的详细限定/否定用例附有 manual_required；自动关键词只是初筛，最终需人工逐项检查，不能将“潮湿”出现视为正确拒绝潮湿使用。
- 短 probe 的 P rule_pass 仅检查 intent/retrieval_only；不证明 retrieval_query 非空、实体/限定完整或没有虚构桥接实体。现有 notes 已明确人工审查，因此不另列缺陷，但最终报告必须保持这个限定。


## Final Independent Acceptance Review

**Review date**: 2026-10-25
**Implementation commits**: `d437de8`、`fbc5a06`、`62b4bca`。
**Evidence**: 独立阅读固定 corpus、A/P/C 公开题报告与来源、A_fast/F 的正文与来源卡、实际 HTTP capture、已有定向和完整矩阵日志；未阅读 defender 报告，未运行真实模型或 GPU 测试。此前阶段的 open 状态保留为历史记录，最终处置见下表。
**Conclusion**: **没有发现新的确定性实现阻断；本轮 P/C/F 均不能按完整质量门槛默认启用。保留四个实验开关为 false，停止失败候选的重复和组合，符合冻结协议。** 可交付的是经测试的可选实验能力及失败实验结论，不是已证明质量不退步的默认性能优化。

### Finding Disposition Evidence

| Finding | Final evidence | Critic disposition |
|---------|----------------|--------------------|
| F-01 | `d437de8`；`tests/unit/test_control_call_policy.py:95`、`:181` 与 `tests/e2e/test_control_policy_e2e.py` 验证实际 ChatOpenAI HTTP 的结构化参数、Fast JSON/SSE、400→legacy、取消/截止；C 原始 capture 中 12 次 intent、13 次 grade 均带 reasoning_effort=none。 | 修正成立，建议在 tracking 填全修复与永久测试后 closed。 |
| F-02 | `d437de8`；用途测试将 T 独立；A/P/C capture 均为 max_completion_tokens=4096、无 max_tokens，Fast A/F 同样保持此口径；C/F 未混入 T。 | 实验归因缺口已处理，建议 closed。T 的字段兼容被验证不等于长答案完整性已验收；T 维持 false。 |
| F-03 | `fbc5a06`；独立 `validation/fast-corpus.json`、相同 acceptance 参数、Fast JSON/SSE E2E，A_fast/F 每题来源卡及原文可用性一致。 | 等价测量替代已落实，建议 closed；F 的引用呈现差异另外记录，不能被来源卡等价掩盖。 |
| F-04 | `62b4bca`；`scripts/run_control_call_probe.py:16` 发送前建记录、响应仅补充，解析失败不抛出；永久回归 `tests/unit/test_control_experiment.py:53` 覆盖无响应与非 JSON 响应；`validation/refinement-green.log:2` 为 46 passed。 | 已修正原发现，建议 closed。原 probe 没有发生真实网络/400 失败；不宣称真实环境覆盖了这些异常。 |
| F-05 | `62b4bca`；`scripts/control_call_options.py:20`、`scripts/run_public_qa.py:111`、`scripts/run_acceptance.py:288` 保留全尝试耗时与缺正文；永久回归 `tests/unit/test_control_experiment.py:80`；同一 46 passed 日志。 | 已修正原发现，建议 closed。unknown/预算终态仍必须单列，HTTP 200 不表示答案成功。 |

已有 `validation/final-targeted.log` 为 108 passed；最终 `validation/full-matrix-final.log` 为 2046 passed、6 skipped、3 warnings（另有退出时 swigvarlink 弃用提示）。本 critic 只读取日志，没有重跑矩阵或将 warning 描述为无告警。

### Public Thinking Quality Review

下表按答案全部必要事实、限定、证据和新增无据内容人工核对。完整性不由官方长答案 EM/F1、子串命中或 judge 单一分数代替。A/P/C 均为同一固定 12 题、四并发、一个 first-pass pilot；它们是已见过的公开 development 回归，不能称为盲测。

| Case | A | P | C |
|------|---|---|---|
| Firefly 创始人 | 三人及创立时间有据 | 保持 | 保持 |
| 廖立听闻诸葛亮去世 | 原话与不能回归仕途的解释有据 | 主答案正确，但新增无据的“左衽”泛化解释 | 原话与仕途绝望解释保持 |
| 龙山学校全称 | 完整正确 | 保持 | 保持 |
| Bismarck/Gerlach | 预算终态、unknown | 预算终态、unknown | grade.denied=1、未生成；仍 unknown |
| New York 殖民地桥接 | 预算终态、unknown | 预算终态、unknown | 主答案正确，但桥接未被证实且新增无据猜测 |
| Aaberg / Manhattan Blues | 缺职业桥接，未答出 | 新增 180 秒预算终态、unknown | 两份正确证据支持 Phil/Philip Aaberg，改善成立 |
| Emma Bull / Virginia Woolf | 出生日期和比较正确 | 保持 | 保持 |
| Chrysalis / Look | 两者都是女性杂志，证据完整 | 保持 | 保持 |
| Teru / Mike Shinoda | 两日期与 Teru 更早的结论正确 | 已检索两份正确来源却提前弱证据拒答 | 保持 |
| 首个 Huguenot 教堂 | 名称与来源有据 | 保持 | 保持 |
| Samuel Cohn 职业 | 正确拒答 | 保持 | 保持 |
| Sudan many decades | 已有前提不匹配、错误作答 | 前提仍不满足，且新增建立政权关系 | 前提仍不满足，且新增建立政权关系 |

本人工口径下 C 保持 A 原有 8 条完整答案并改善 Aaberg，得到 9 条完整支持、1 条 unknown、2 条存在实质问题。平均正确条目增加不等于“无新增质量退步”：NY 的新无据桥接与 Sudan 的新增关系均阻断该门槛。

具体定位与证据：

- **C / New York**：`data/performance-runs/control-call-cost-public-C-pilot/report.json:1153` 给出正确 Province of New York，但猜测“纽约与宾夕法尼亚的边界争端”。其 response.sources 共 **2** 篇：-2 Province of New York 与 -8 Proprietary colony；只有 -2 是 gold。-8 仅讨论特许状授予，不能支持该边界争端。所需 -7 在固定 bundle `data/performance-runs/control-call-cost-bundle.json:1050`，明确是 **New York–New Jersey** Line War，未进入该答案证据。时间区间覆盖也不能补足这个桥接关系；“可能”不能让无据关系变成有据答案。
- **C / Sudan**：`control-call-cost-public-C-pilot/report.json:3381` 虽明确注意到 many decades 与 many years 的差异，却把它当作不影响作答的小差异；`:3384` 的原文没有 decades，也未说 National Islamic Front 建立该政权。新增 “which established an Islamist regime” 无据。A 同题已经错误作答，不能把全部缺陷都归为新退步，但新增关系仍是退步。该题和 NY 的 judge raw_score 均为 1，进一步说明模型核验分数不足以代替人工完整检查。
- **P / Teru**：`control-call-cost-public-P-pilot/report.json:1975` 起的记录在 31.477 秒拒答；检索 diagnostics 已有两份正确文档，required facets 为 3、supported 为 2，generation_sources 为空。A 的对应正确答案在 `control-call-cost-public-A-pilot/report.json:3022`。这项更快不能计作质量保持的性能收益。
- **P / Aaberg**：`control-call-cost-public-P-pilot/report.json:1431` 起新增预算终态，unknown 从 A 的 2 增至 P 的 3。A 本来没有答出，但并非 request_unavailable；两种失败不能混同。
- **P / 廖立与 Sudan**：`control-call-cost-public-P-pilot/report.json:600` 新增“左衽在古代常象征被贬谪或无法改变的结局”，对应 `:603` 原文只解释其不能回归仕途的绝望，没有这条通义；`:2964` 的 Sudan 答案与 C 同样新增建立政权关系。
- **C / Bismarck**：`control-call-cost-public-C-pilot/report.json:941` 起的记录没有生成调用且 grade.denied=1；更早返回“暂无相关文档”仍是不可用，不计正确拒答或新增正确答案。

### Fast Quality Review

A_fast/F 各为固定 6 题 × 并发 1、4，共 12 条。逐条核对事实、数值单位、负温度、日期、质保、建议湿度与禁止潮湿使用等限定，没有发现 F 新增无据事实或漏掉必要事实。A 的规则评分 12/12、F 的 10/12，差异来自两条正确拒答的措辞未命中连续关键词；不得把该 10/12 直接称为事实质量退步，也不得只放宽关键词就宣布完整等价。

`data/performance-runs/control-call-cost-fast-{A,F}-pilot/acceptance.json:540` 与 `:1594` 显示另一项独立差异：A 的拒答给出“证据1”及原文/来源定位，F 只说“未在提供的资料中提及”。F 仍有相同的 3 张来源卡，原文均可用，故不是来源丢失；但正文到支持资料的定位确实减弱。在本轮把引用也纳入质量验收的契约下，尚不能认定无退步并默认开启 F。此为引用呈现退步，不升级成事实错误或安全问题。

此前建议“可以进一步配对计时”只是允许继续描述性探索，不表示 F 已通过完整质量门槛或必须重复。现在以这项未解决差异停止推广，符合预设 stop 规则；重复计时不能消除引用差异。

### Descriptive Cost and Timing

所有时间单位为秒，测量的是客户端**首个非空受检正文**，不是模型 TTFT。第一组数字来自各 public report 的 `summary.all`（A `:3672`、P `:3246`、C `:3687`），Fast 来自 acceptance `:158` 与 `:1212` 相应 pass 的统计。

| Variant | Concurrency | First checked body P50 / P95 | Physical HTTP / logical model operations | Unknown |
|---------|-------------|------------------------------|------------------------------------------|---------|
| A Thinking | 4 | 113.116 / 180.019 | 91 / 91 | 2/12 |
| P Thinking | 4 | 77.227 / 180.013 | **72 / 71** | 3/12 |
| C Thinking | 4 | 80.001 / 152.113 | 90 / 90 | 1/12 |
| A Fast | 1 | 4.653 / 6.097 | 6 / 6 | 无缺正文；judge 未运行 |
| F Fast | 1 | 0.765 / 3.031 | 6 / 6 | 无缺正文；judge 未运行 |
| A Fast | 4 | 14.762 / 19.576 | 6 / 6 | 无缺正文；judge 未运行 |
| F Fast | 4 | 4.963 / 6.742 | 6 / 6 | 无缺正文；judge 未运行 |

- Public A/P/C 各 12 个已尝试请求，HTTP 失败 0、缺正文 0、未测 0；预算安全终态同样会提供正文和 HTTP 200，因此上述 unknown 分母不可省略。全尝试完成耗时 P50/P95 分别为 A 113.132/180.107、P 77.246/180.020、C 80.017/152.133。
- 物理次数独立按各 `runtime/public-model-inputs.jsonl` 逐行计数。P 有 32 条 judge HTTP，但请求逻辑汇总为 31 次 judge；不得把 P 的 71 次逻辑调用当成物理次数，也不在无逐请求关联证据时猜测多出一条的原因。
- C 实际 12 次 intent 和 13 次 grade 带 reasoning_effort=none，其他用途未带该字段。A/P/C 均只携带 max_completion_tokens=4096，没有 max_tokens；因此这组没有混入 T 的有效上限变化。Fast F 的 12 次实际 HTTP 同样带 none，A_fast 未带，两者 token 字段一致。
- P 的 agent 物理调用由 A 的 13 降至 4，但 judge 由 41 降至 32、generate 由 11 降至 9；总数变化包含答案路径和正文变化，不能全部算成首轮规划复用收益。
- Fast 每样本仍只有一次模型调用。F 的 12 条中 11 条更快；四并发 fact 个例 F 6.742 秒比 A 5.986 秒慢，不能只展示中位数而省略该反向变化。

### Final Gate Decision and Limits

`validation/protocol.json:42-45` 规定无新增实质质量退步、失败候选保持关闭、通过者才做 3 对重复；`design.md:54-56` 同样将 AB/BA 与组合安排在通过质量门槛之后，并要求检查必要事实、限定、引用及无据内容。因此本轮停止 P/C/F 重复与组合是执行预设协议，不是为了有利结果删减实验。T 只有独立参数/probe 证据，没有完整端到端长答案验收，也保持关闭。

本轮可以报告单次 pilot 观测到的点估计、参数确实传播和调用组成；不能声称稳定速度收益、统计显著、未知业务质量等价，或“关闭思考必然导致每一个答案变化”。公开题只有四并发一个轮次，Fast 虽有单/四并发也各一个轮次，未清 provider cache；未通过者不以新增问题规则或按本批答案调 prompt 获得重新包装的通过。初次 P probe 的五字段格式校准修订及失败原始结果应一并保留。

默认关闭已经是本次失败候选的合适处置。无需为了交付本任务继续扩大为检索算法重构、改回答规则或共享调度改造；后续若另立优化实验，应重新冻结质量验收与独立数据。

## Requalification v2 — 2026-11-06

新版默认关闭控制因子协议独立评审见[完整报告](requalification-v2-critic.md)。无未解决Critical/High；本节不改变以上历史结果。

### Requalification v2 Final Results

36槽实测后的独立完整复核见[最终报告](requalification-v2-final-critic.md)。新增实质回退0，仅获留出/混合负载准入，默认仍关闭；共享评价问题保留。
