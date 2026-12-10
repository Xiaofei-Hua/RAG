# Critic Review — Answer Publication Boundary

**Target**: requirements/design/tasks，初版至 v4；对照当前实际源码。  
**Reviewer**: 独立 Critic，与 Defender 独立上下文并行。  
**Date**: 2026-10-03  
**Mode**: 完整 Critic + STRIDE；热路径、生成、grounding、会话与 PII。  
**Scope**: 只读业务代码与 inline fake 探针，仅新增本报告；没有修改业务或测试。

## Decision

初版发现 Critical 1、High 4。五项均已在 v4 或其前序修订中形成可接受的最小设计替代；AP-C05 的日志/判定原因脱敏约束已核对 v4 AP-D07 落盘。本 reviewer 认可设计门禁，可进入红测试与实现，无剩余设计阻塞。此结论不是实现验收：全部 finding 保持 open，commit、永久回归和完整矩阵仍待后续补齐。

`praise (non-blocking)`：完整生成→检查→发布与当前整答案 grounding 的粒度一致；Fast 明确保留一次生成、零语义 judge；None 与覆盖率不被伪造为 0；保留固定检索终态和现有 agent 直答 nudge 防护。这些取舍足以推进目标，不需要替换框架或扩大 general-chat 产品策略。

## Findings

### AP-C01 — A policy block must stop the whole graph

- **id**: AP-C01
- **severity**: High — `issue (blocking, must-fix)`；Critic §2 High(a)，条件边与后继路由的失效边界未闭合，且触及生成热路径。
- **location**: `agent/harness/lifecycle.py:176`；`agent/harness/orchestrator.py:489`、`:524`、`:605`、`:629`；REQ-AP-006/007，agent §2 优雅降级。
- **symptom**: 按初版方案让 Lifecycle 传播 GuardrailBlockError，实际 grade conditional wrapper 在 sync/async 都没有 catch。对 retrieve 普通 node 触发同一 block 时，其 catch 返回安全 AIMessage，但现有后继边仍调用 grade/generate，并覆盖安全文案。inline 使用真实 wrapper/StateGraph 与 fake skill，确认 grade 外抛，另一路 retrieve.calls=0、generate.calls=1。
- **impact**: 已被明确阻断的请求仍可能执行后续生成；或 API 返回普通错误而不是约定安全拦截回答。不能把“对应技能没执行”当作整请求已经安全结束。
- **root_cause**: 普通 node 的 catch 不改变图拓扑；条件边没有相同异常归一。
- **recommendation**: 普通 node 遇 typed block 继续向图外传播；invoke/ainvoke/stream/astream 统一转成清空本次 producer 状态的固定安全终态；grade 同样中止整图。一般观测故障仍降级。流式保持单模式/组合模式的请求形状。
- **verification**: 永久覆盖 agent/tools/retrieve/grade/rewrite/generate 的 targeted block，尤其 grade sync/async 与 retrieve block 后生成调用数为 0；四入口返回相同安全文案，普通观测 hook 故障仍继续。
- **status**: open — v2 AP-D01 已接受设计替代；尚未实现验收。
- **evidence_level**: 实际 wrapper + StateGraph + fake skill；日志 `/tmp/rag-ap-critic-probe.log`。

### AP-C02 — Native model stream modes bypass the proposed token gate

- **id**: AP-C02
- **severity**: High — `issue (blocking, must-fix)`；Critic §2 High(a)，公共流式入口的可选模式绕过发布边界。限定为调用方显式选择底层模式；当前 HTTP 路由使用 updates/custom，并非其默认路径必然泄漏。
- **location**: `agent/harness/orchestrator.py:860`、`:944`；`agent/skills/generate/skill.py:649`；REQ-AP-001/002，PII 与正文发布边界。
- **symptom**: 删除自定义 writer 并不足以阻断 LangGraph 的 messages 模式。inline fake streaming model 不调用任何 writer，after-hook 将最终消息改成 SAFE FINAL；公开 harness.astream(stream_mode=[messages, updates]) 仍先输出原始模型 chunk，随后 updates 才得到安全正文。
- **impact**: 公共 helper 的调用方仍可能消费未经 PII/grounding 检查的草稿；后续更新无法撤回。
- **root_cause**: 仅控制 Generate 的自定义事件，没有约束图框架自身的模型回调流。
- **recommendation**: 公共 stream/astream 仅支持 values/updates/custom，执行图之前拒绝 messages/debug/checkpoints/tasks 等内部模式；底层 graph 明确为内部接口。values/updates 是诊断状态形态，不承诺它们包含的所有工具/检索数据都是用户答案；面向用户正文只取最终发布结果。状态事件只转发固定允许类型。
- **verification**: fake 模型产生合成 PII；无 writer 的 messages/debug 请求也不得触发模型调用或暴露 chunk；允许模式下模型完成和 mandatory 检查前只有安全进度事件，最终 token 拼接=done=历史。另覆盖中断/空正文不发布草稿。
- **status**: open — v2 AP-D02/AP-D03 已接受设计替代；尚未实现验收。
- **evidence_level**: 真实 LangGraph 回调与 FakeListChatModel；日志 `/tmp/rag-ap-critic-probe.log`。

### AP-C03 — Optional hooks cannot be the authority for publication or persistence

- **id**: AP-C03
- **severity**: Critical — `issue (blocking, must-fix)`；Critic §2 Critical(a)/(c)，初版在安全组件注册失败时仍未闭合目标 PII/未检查回答发布；后移 token 的单一变动没有恢复检查。仅在故障分支触发，不声称正常注册必定绕过。
- **location**: `agent/harness/__init__.py:51`；`agent/harness/lifecycle.py:190`；`agent/harness/orchestrator.py:512`、`:554`；`agent/memory/lifecycle.py:15`；REQ-AP-001/002，持久化和 PII 不变量。
- **symptom**: GuardrailManager 构造失败被 factory 捕获，其他 hooks 继续注册。真实 factory+node+memory hook、fake 模型/store 的探针确认未经检查回答同时返回并进入 memory store。即使在全部 after-hooks 之后新增 receipt 检查，priority 80 memory 与 priority 90 escalation 已先读取/写入原回答。
- **impact**: 护栏故障时原始回答可能被发布或变成长时记忆/升级记录；在输出端最后替换正文不能撤销此前持久化。
- **root_cause**: 策略检查被当作可选观测 hook，并且检查完成的凭证没有成为副作用发生前的必要条件。
- **recommendation**: mandatory 输出处理→确认本次 result.state_updates.shared_state.answer_validation 或固定安全降级→普通 metrics/memory/escalation hooks→最终发布。Harness 默认持有无请求状态的 manager，factory 不重复注册；缺检查对象或 receipt 时在落盘前替换，不能以“所有 hooks 返回了”推断已检查。禁止从 caller/checkpoint 继承有效 receipt；空生成失败保持失败，不凭免责声明制造正文。
- **verification**: 使 manager 构造/check_output/mandatory 回调分别故障或缺 receipt，断言 token/updates/JSON/history/memory/escalation 全无草稿，保留 degraded，且不额外调用 judge；直接构造 Harness 与 factory 路径均覆盖。
- **status**: open — v4 AP-D05 已接受设计替代；尚未实现验收。
- **evidence_level**: 实际 factory、wrapper 与 memory hook，fake 存储写入接收器；日志 `/tmp/rag-ap-critic-persistence-identity.log`，未写生产库。

### AP-C04 — Escalation records need the current request identity

- **id**: AP-C04
- **severity**: High — `issue (blocking, must-fix)`；Critic §2 High(a)，新激活的人工复核通路存在会话关联/并发边界缺口。
- **location**: `agent/harness/orchestrator.py:481`、`:519`、`:601`、`:626`；`agent/feedback/lifecycle.py:31`；REQ-AP-003/007，agent §6 单例并发。
- **symptom**: 两个并发 ainvoke 分别传 session-A/session-B 的 thread_id，真实 wrapper 与 escalation hook 最终都把同一个 HarnessConfig.session_id 交给升级 store。默认值是构造时生成的单例 UUID，也不会自动等于实际 API session_id。
- **impact**: 待人工复核记录无法可靠关联触发它的会话；修复 ESCALATE 标志后会使这个原有隐藏边界进入正常升级路径。
- **root_cause**: SkillContext 从单例静态配置取身份，未消费本次 RunnableConfig。
- **recommendation**: node/conditional 的 sync/async 共用 request-context helper，从本次 configurable.thread_id 解析 session_id/thread_id，没有本次 ID 才回退静态配置；不修改共享 config。保留原 AIMessage id/additional_kwargs。
- **verification**: 两并发会话不同证据/消息 ID，升级记录分别落到各自 session；显式单例配置不得覆盖本次 ID，缺本次 ID 的兼容 fallback 单独测试。
- **status**: open — v3 AP-D06 已接受设计替代；尚未实现验收。
- **evidence_level**: 实际 wrapper/graph/escalation hook 与 fake store，日志 `/tmp/rag-ap-critic-persistence-identity.log`；Defender 亦独立复现。

### AP-C05 — Raw citation identifiers remain in logs and escalation reasons

- **id**: AP-C05
- **severity**: High — `issue (blocking, must-fix)`；Critic §2 High(a)，正文 PII 清理正确但旁路日志/metadata 未闭合；本发现限定本次输出护栏路径，不扩展为全仓日志重构。
- **location**: `agent/guardrails/output_guardrails.py:251`、`:257`、`:346`；`agent/guardrails/manager.py:146`、`:153`；REQ-AP-002/004，design Security 的无草稿/异常细节约束。
- **symptom**: 合成 email 置于不存在的引用来源，真实 output manager 已把 served answer 脱敏；日志 spy 仍捕获引用原标识符。原因是 mismatched_sources 被拼进 warning 和 reason，再被 manager 重复打印和复制到升级 metadata。
- **impact**: 回答已脱敏并不意味着检查旁路同样安全；日志与新增公开 metadata/升级持久化可能再次携带原标识符。不是外部模型攻击实测，而是确定性的本地数据流复现。
- **root_cause**: reason 和诊断元数据包含未经脱敏的模型引用内容，且被作为安全日志文本复用。
- **recommendation**: 来源不匹配 reason 使用固定 code/文案与数量，日志仅写 action/code/count；answer_validation 使用 primitive 白名单，不复制原始 reason/mismatched_sources。发布路径 hook 异常仅记录类型；不得将 exception 字符串或原引用写入公开状态/升级记录。
- **verification**: 合成 PII 同时覆盖正文、引用、检查异常文本；spy 日志与最终 metadata/升级记录，断言不含原标识符且 action 仍 ESCALATE，PII 处理不会丢失语义判定。
- **status**: open — v4 AP-D07 已核对落盘并接受设计替代；尚未实现验收。
- **evidence_level**: 实际 GuardrailManager/OutputGuardrail，本地 spy；日志 `/tmp/rag-ap-critic-log-probe.log` 只输出布尔证据。

## Invariant Review

| Invariant | Decision / required verification |
|---|---|
| Stateless skills / request isolation | receipt 与发布正文存在 SkillResult/SkillContext/局部变量；manager 可持有配置，不能存请求 verdict。并发回归覆盖不同 thread_id。 |
| Sync / async parity | Thinking 四入口与 Fast 三入口必须覆盖；固定失败语义与检查结果一致，不能只修 async SSE。 |
| Shared-state ownership | answer_validation 由 mandatory output guardrail 整键写 result.state_updates.shared_state；请求初始化清空并拒绝 caller 伪造；metadata 副本不能代替 reducer 写入。 |
| None and degraded | 部分/全部未知 effective faith=None；Fast 的 total/unknown/coverage=None、judged=0、reason=fast_mode 表示未运行，不冒充总声明数 0 或成功。 |
| Judge budget | Generate 既有 assessment 必须复用；Fast 的显式未评估 assessment 禁止进入 check_grounding。未知提示不能跳过已有来源规则检查。 |
| Terminal behavior | empty/weak/conflict/budget-empty 与 agent 固定 safe nudge 保持静态终态、零生成；空模型输出保持错误，不被 after-hook 改成成功正文。 |
| Action composition | PII SANITIZE 不覆盖 ESCALATE；人工复核提示先于升级写入，不因 store 故障消失；保留 message 属性。 |
| Persistence order | 安全处理与 receipt 门禁在 memory/escalation 之前；API history/capture 消费同一最终消息。 |
| Test seal | inline 仅合成文本/fake 模型和存储；无 Ollama/Milvus/Redis/生产 DB。永久红绿、golden、client E2E 与矩阵由实现阶段完成。 |

## STRIDE Review

| Category | Finding / control |
|---|---|
| Spoofing | caller 或旧 checkpoint 不能提供本次有效 receipt；构造请求时清空 producer key。AP-C04 按真实请求身份升级。 |
| Tampering | AP-C01 阻断后不得继续后继覆盖安全文案；AP-C02 不能从底层模型回调绕过发布结果。 |
| Repudiation | 保留 message ID、action/degraded 与请求 session；升级 store 失败时只声明需要人工复核，不谎称已记录成功。 |
| Information Disclosure | AP-C02/03/05 覆盖原始 chunk、护栏故障落盘、引用/异常日志；正文检查不能由事后错误撤回替代。 |
| Denial of Service | 不额外 judge；Fast 一次生成；复用原回答缓冲与既有有界重试。观测 hook 故障不阻断，typed block 是有意策略终态。 |
| Elevation of Privilege | 未新增工具或 Admin 权限；策略阻断是控制流而非普通观测失败，不可被后继节点绕过。 |

## Review Matrix

| Finding | REQ | Design resolution | Implementation / commit | Permanent regression | Status |
|---|---|---|---|---|---|
| AP-C01 | AP-006/007 | v2 AP-D01，接受 | pending | pending | open |
| AP-C02 | AP-001/002 | v2 AP-D02/03，接受 | pending | pending | open |
| AP-C03 | AP-001/002 | v4 AP-D05，接受 | pending | pending | open |
| AP-C04 | AP-003/007 | v3 AP-D06，接受 | pending | pending | open |
| AP-C05 | AP-002/004 | v4 AP-D07，接受 | pending | pending | open |

此表提供给主 Agent 合并到 tracking.md；不替代独立 Defender 裁决，不将设计接受写成 closed。

## Validation Record

三个有效 inline 探针日志为 `/tmp/rag-ap-critic-probe.log`、`/tmp/rag-ap-critic-persistence-identity.log`、`/tmp/rag-ap-critic-log-probe.log`。均通过 stdin 执行 `uv run --frozen --no-sync python -`，使用 offline/API embedding 环境，没有新增验证脚本。另一个中间探针 `/tmp/rag-ap-critic-failure-probe.log` 对默认 session_id 错误假设为空，末尾断言失败；已改为显式静态配置重建身份复现，上述有效日志才是最终证据。未执行全量测试，不声称这些设计探针是永久绿色回归。
