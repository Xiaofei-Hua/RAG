# Critic Report — control-call-cost

**Review target**: `docs/specs/control-call-cost/{requirements,design,tasks}.md` v1；随后独立复核 design v2  
**Review mode**: 完整 critic  
**Review date**: 2026-10-25  
**Baseline**: `78dc9df`  
**Scope**: 联合意图/首轮查询规划；intent/grade/Fast 用途策略；真实质量和成本对照。未读取并行 defender 报告，未调用真实模型，未修改业务代码。

## Summary

- Critical: 0
- High: 3（v1 设计缺口；v2 已给出可执行缓解，等待实现与永久回归验证）
- Medium: 0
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
