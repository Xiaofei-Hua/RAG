# Defender Review — Answer Publication Boundary

**Target**: `requirements.md`、`design.md`（v1 → v4）、`tasks.md` 与 `review/critic.md`。  
**Date**: 2026-10-03。  
**Mode**: 独立 Defender；生成热路径、PII、会话隔离与副作用边界。  
**Scope**: 只读源码与隔离 inline 探针；仅新增本报告，不改业务代码或永久测试。

## Decision

接受 v4 设计，可进入红测试与实现。Critic 的 1 项 Critical、4 项 High 均经事实与可触发性复核；AP-D01..07 已给出范围内的最小修订，没有剩余设计阻塞。此处的 `accepted` 仅表示设计裁决，全部实现 finding 仍为 `open`；没有修复 commit、永久回归与完整矩阵证据时不得标记 `closed`。

整答案检查后再发布与现有 grounding 的粒度一致。保留 SSE 事件格式、增加首正文等待时间、Fast 不增加语义 judge，是有依据的取舍。无需替换框架、添加新存储或扩大 general-chat 策略。升级先保留复核提示、再尝试记录；存储失败不能宣称“已记录成功”。

## Decision Table

| Finding | Severity | Decision | Independent evidence | Design resolution |
| --- | --- | --- | --- | --- |
| AP-C01 / APD-01 | High | accepted | 真实 conditional wrapper 在 typed block 时同步/异步外抛；普通 node 的安全返回不等于终止后继边 | v2 AP-D01，四公共入口归一阻断 |
| AP-C02 | High | accepted | 实际 LangGraph + FakeListChatModel，无自定义 writer，公开 `stream(messages)` 仍收到原模型片段 | v2 AP-D02/03，限制公开模式与固定状态事件 |
| AP-C03 | Critical | accepted | 直接构造 Harness 的真实 wrapper + memory hook，未检查回答可进入 fake store；仅末端凭证检查无法撤销副作用 | v4 AP-D05，mandatory 输出检查与凭证门禁先于普通 hooks |
| AP-C04 / APD-02 | High | accepted | 两个 runtime thread_id 经真实 wrapper/escalation hook 后均使用同一个静态 session_id | v3 AP-D06，四 wrapper 共用请求身份 helper |
| AP-C05 | High | accepted | 真实 OutputGuardrail/GuardrailManager 的正文已脱敏，日志与升级 metadata 仍含合成引用标识 | v4 AP-D07，固定原因/数量、metadata 白名单、异常类型日志 |

## Finding Analysis

### AP-C01 — Whole-request policy termination

1. **Fact**：`agent/harness/lifecycle.py:177` 当前吞掉全部 before-hook 异常；初版改为传播后，`agent/harness/orchestrator.py:605`、`:629` 的条件边未捕获。普通 node 在 `:490`、`:525` 返回消息，但不改变图的后继边。
2. **Trigger**：Defender 在隔离快照将 before-hook 设为抛出 `GuardrailBlockError`，调用真实 sync/async wrapper；普通 node 返回安全文本，conditional 均向外抛，技能调用次数为 0。条件边不是不可达路径。Critic 另证实 retrieve 阻断后仍可走到 generate，和实际拓扑相符。
3. **Cost**：四公共入口做同一 typed-exception 归一、普通 node 重抛，成本有限；收益是阻断后不再生成或返回普通 500。
4. **Scope**：直接对应 REQ-AP-006/007，不能只用“当前技能未执行”代替整图终止。
5. **Alternative**：将 grade 改成普通节点再新增终止路由也可实现，但超出所需范围。接受 v2 图外归一，保留现有图拓扑。

**Required regression**：四入口覆盖；grade 与普通 node 的 block 均令后继调用数为 0；单模式和组合模式产生相应安全终态；清除本次 producer 状态；普通观测 hook 异常仍降级继续。

### AP-C02 — Public stream modes

1. **Fact**：`agent/harness/orchestrator.py:860`、`:947` 直接传递调用方的 `stream_mode`。移除 `agent/skills/generate/skill.py:657` 的自定义 token 不能关闭框架的模型回调。
2. **Trigger**：独立使用真实 StateGraph/FakeListChatModel，节点最终只返回 `SAFE FINAL`，却从公开 `harness.stream(..., stream_mode="messages")` 收到原始模型内容。测试没有网络、真实模型或自定义 writer。
3. **Cost**：公共入口对 mode 做小型白名单检查即可，早于执行图和调用模型；新增自定义分句核验框架没有必要。
4. **Scope**：属于 REQ-AP-001/002 的发布边界。评级 High 的前提是调用方显式选该模式；`api/routers/chat.py:1386` 当前为 `updates/custom`，不把该旁路描述成默认 HTTP 路径必然泄漏。
5. **Alternative**：保留任意框架模式但在下游过滤每类内部事件复杂且脆弱。接受 v2 只公开 `values/updates/custom`；底层 graph 留作内部诊断接口。

**Required regression**：非法 mode（包括组合列表中混入非法项）在模型调用前拒绝；允许模式的正文只来自最终处理结果；固定 status 不携带任意模型文本。`values/updates` 的检索/工具诊断字段不因此成为经过脱敏的用户正文。

### AP-C03 — Check before side effects

1. **Fact**：`agent/harness/__init__.py:51` 的护栏注册是可选 try/except；直接 `AgentHarness` 构造亦没有这些 factory hooks。`agent/harness/lifecycle.py:200` 吞掉 after-hook 异常。`agent/memory/lifecycle.py:21`、`:24`、`:27` 随后读取回答、提取并存储事实。
2. **Trigger**：Defender 用直接构造的真实 Harness、generate wrapper 与真实 memory hook，只替换技能输出、事实提取器和存储接收器；观察到无 `answer_validation` 的原回答进入提取器且 fake store 被调用。Critic 的 factory 构造失败探针是另一条同因路径，源码确认它不会停止后续注册。
3. **Cost**：将现有 manager 的调用提升为 generate 返回后的必经阶段，验证本次凭证，再调用普通 hooks，是局部调整；末端再替换文本不能回收先前持久化，影响达到 Critical。
4. **Scope**：REQ-AP-001/002 明确要求已发送和已持久化的回答都受检查约束；不是额外的记忆产品功能。
5. **Alternative**：在全部 hooks 后检查凭证不等价，予以拒绝。接受 v4 `mandatory output → receipt/fixed fallback → ordinary hooks → publish`，factory 移除重复注册。

**Required regression**：manager 构造失败、检查异常、mandatory 回调未写凭证分别覆盖；缺检查对象也必须安全降级，不能在构造阶段使请求外抛。caller/checkpoint 的旧凭证不得有效。正文、history、memory、escalation 均不含草稿。空失败仍为空失败；本次生成的 assessment 应优先取自 result 的 shared_state，避免重复 judge。

### AP-C04 — Request identity for escalation

1. **Fact**：`agent/harness/orchestrator.py:481`、`:519`、`:601`、`:626` 从单例静态配置构造 SkillContext；`agent/feedback/lifecycle.py:33` 将该 session_id 交给升级存储。runtime 的实际 thread_id 未被消费。
2. **Trigger**：独立通过真实 wrapper/escalation hook，给两次调用不同的 configurable.thread_id，fake manager 收到的 session_id 都是 `shared-config`。此问题在新增 ESCALATE 标志启用后成为常用升级通路中的错误归属，不需要攻击者或真实数据库。
3. **Cost**：四 wrapper 注入 RunnableConfig，通过共用 helper 解析身份，成本有限；禁止每请求修改单例 config，避免引入竞态。
4. **Scope**：REQ-AP-003/007 的升级与请求隔离明确包含该归属。这里修的是记录关联，未声称发现新的会话鉴权漏洞。
5. **Alternative**：只在 API 填一个消息字段会违反跨节点状态契约，也漏掉 CLI/direct harness 调用。接受 v3 runtime thread_id 优先、缺失时回退静态配置。

**Required regression**：并发不同会话/消息 ID 各自升级；静态配置不覆盖本次身份；没有 runtime ID 时保留旧兼容行为。升级追加提示时保留 AIMessage id/additional_kwargs；写入失败保留复核提示，不谎称记录成功。

### AP-C05 — Diagnostic data minimization

1. **Fact**：`agent/guardrails/output_guardrails.py:253`、`:257`、`:259` 把原引用置于日志、reason 和 metadata；`:346` 再次记录 reason。`agent/guardrails/manager.py:153`、`:162` 再将其记录和复制到升级 metadata；`agent/feedback/lifecycle.py:35` 将完整 metadata 交给升级器。
2. **Trigger**：独立使用实际 manager，对来源引用中含合成 email 的回答执行检查。断言正文已脱敏，同时日志与 `guardrail_escalation` 仍含该标识，全部成立。探针只输出布尔证据，没有打印引用原文。
3. **Cost**：来源不匹配保留固定原因和数量，公开/升级 metadata 只保留固定判定 schema，相关异常仅记录类型，成本小；无需全仓日志重构。
4. **Scope**：本设计新增公开 answer_validation 并激活升级通路，不能将原始引用带入这些新路径。属于 REQ-AP-002/004 及既定 Security 约束。
5. **Alternative**：只再次脱敏正文不能修复已写日志。接受已落盘的 v4 AP-D07；保留 action/grounding/覆盖信息，不通过删掉 ESCALATE 来消除敏感文本。

**Required regression**：合成 PII 分别出现在正文、引用和异常字符串；日志、最终 metadata、升级接收器均无原标识，ESCALATE 仍保持；grounding 不可用仍为 None。

## State and Compatibility Decisions

| Contract | Decision |
| --- | --- |
| `answer_validation` | 由 mandatory 输出检查整键写入 `result.state_updates.shared_state` 并提供 metadata 副本；不得只改 context。`agent/skills/base.py:122` 的序列化不携带 metadata，Defender 实测 context-only 写入不会进入节点 update。每请求清空该 producer key。 |
| None / degraded | Fast 未执行语义判断时 raw_score/total/unknown/coverage 为 None，judged=0、reason=fast_mode；0 仅表示已评估数量为零，不是质量分数或声明总数。部分未知也保留覆盖信息与 effective None。 |
| Fixed terminals | empty/weak/conflict/无上下文保持原终态，零生成；本地检查不能给空失败追加正文。无额外 judge 的承诺也需覆盖这些终态。 |
| Latency | 正文首 token 延后是有意安全取舍；进度保留。既有实现已经收集完整回答，不需要保存原始事件副本。未实测真实模型延迟，不承诺具体毫秒值。 |
| Stream compatibility | 仓库已有 HTTP 调用使用 `updates/custom`，默认 helper 使用 `values`，无需更改这些参数；外部若显式使用原始 modes，必须迁移。这属于明确的兼容变化，应与首正文延迟一并写入 CHANGELOG。 |
| Consistency | 一次请求的最终消息、token 拼接、done 和历史相同；sync/async 对相同 fake 生成结果执行相同处理。不要求两次独立随机模型调用生成逐字相同的答案。 |
| Escalation | 先处理正文并保留需要复核的提示，再尝试存储；仅存储成功可追加“已记录”。保留消息身份和判定属性。 |

## Validation Evidence

| Probe | Independent observation | Log |
| --- | --- | --- |
| Conditional block / reducer | sync/async conditional 均外抛 typed block；context-only metadata 不进入 state update | `/tmp/rag-review-answer-boundary-defender.log` |
| Request identity | 不同 runtime thread_id 均传入同一静态 session_id | `/tmp/rag-review-answer-boundary-session.log` |
| Native stream / memory ordering | 无 writer 仍出现模型原片段；未检查回答可进入真实 memory hook 的 fake store | `/tmp/rag-review-answer-boundary-defender-publisher.log` |
| Citation diagnostics | 正文脱敏，但日志和升级 metadata 仍含合成标识 | `/tmp/rag-review-answer-boundary-defender-log.log` |

探针通过 stdin 运行 `uv run --frozen --no-sync python -`，使用隔离快照 `/tmp/rag-fix-20261003-xjiustm7`。未调用真实 LLM/Ollama、外部网络或生产数据库，未打印 env。未新增业务模块旁脚本，未运行全量测试；这些是设计复现证据，不能替代实现后的永久红绿回归。

## Remaining Boundaries

- 正式实现仍需单元、真实 harness/client 进程内 E2E、golden、并发与既有 UI 事件兼容矩阵；本报告不宣称修复代码已通过。
- general-chat 策略、真实模型回答质量和完整框架迁移不是本次范围；未将独立研究结果当作本地性能证明。
- `values/updates` 与底层 graph 是诊断状态接口；本轮保证用户答案发布边界，不把工具/检索内部数据宣称为已脱敏正文。
- 本轮没有新增需另开 issue 的范围外 finding，没有编造 issue 或修复 commit。设计接受后，tracking 仍须保留 implementation/commit/regression 待验证状态。
