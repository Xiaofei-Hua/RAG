# Implementation Defender Review — Answer Publication Boundary

**Date**: 2026-10-03。  
**Reviewer**: 独立 Defender，与实现者及 Critic 独立上下文。  
**Scope**: 只读业务代码与测试；对比旧快照 `/tmp/rag-fix-20261003-xjiustm7`，在当前隔离副本 `/tmp/rag-publication-20261003-sfai2v6d` 执行定向测试和 inline 探针；仅编辑本报告。

## Decision

初轮独立验证发现两项需补齐的 High：AP-ID01 护栏构造故障未降级，AP-IC01 被阻断图的持久化检查点未终结；最后补充 AP-ID02 Medium，非默认独立 wrapper 调用缺少图 runtime 时异常。三项修复均已独立复验通过，未发现剩余 Critical/High 实现阻塞。主定向测试为 66 passed、4 deselected，最后仅针对 AP-ID02 新增两项回归独立复跑并通过；额外探针覆盖构造故障七入口、检查点四入口及写失败恢复、同会话竞争和跨会话并发。

本结论为 `implemented / independently verified`；正式修复 commit 与全量交付矩阵由主 Agent 归档，finding 不在此伪标 `closed`。复验时 guardrail/harness/lifecycle/feedback/Fast/API 关键源文件与工作树逐字节一致。

## Findings

### AP-ID01 — Guard construction must also degrade safely

- **id**: AP-ID01。
- **severity**: High；热路径失效边界未闭合。故障时没有发布原始草稿，因此不夸大为已证实的 PII 泄漏。
- **location**: 初轮 `agent/harness/orchestrator.py:250`、`core/fast_mode.py:52`；REQ-AP-002/005，设计 AP-D05 与故障矩阵。
- **symptom**: patch 实际 InputGuardrail 构造抛出 ValueError，Harness 初始化直接失败；Fast sync/async/stream 各已生成一次，随后也外抛同类错误，没有安全回答及 degraded 凭证。
- **impact**: 本应安全降级的护栏初始化故障成为请求失败；Thinking 公共四入口甚至没有机会执行 typed-block 归一。
- **root_cause**: 构造 GuardrailManager 位于 `finalize_output` 的异常保护之外，Harness 初始化亦没有 unavailable 分支。
- **recommendation**: 提供不依赖初始化成功的静态安全 verdict；Fast 把构造纳入保护；Harness 以带 degraded 标志的 typed unavailable block 在模型/工具执行前返回安全终态。检查时已有 manager 不可用也必须使用相同安全替换。
- **verification**: 构造异常覆盖 Thinking 四入口与 Fast 三入口；无原异常文本/草稿，degraded=True，Fast 不重试生成或调用 judge。再验证普通政策拦截保持 degraded=False。
- **status**: implemented / independently verified；正式 commit closure pending。
- **evidence**: `/tmp/rag-publication-defender-constructor.log`。真实四条路径均观察到 ValueError；Fast 调用计数各为 1，没有外部模型或数据库。

**Repair verification**：`agent/guardrails/manager.py:122` 提供静态 unavailable verdict；`core/fast_mode.py:52` 将初始化纳入保护；`agent/harness/orchestrator.py:269` 的构造方法捕获初始化失败并注册带 degraded 标志的阻断钩子。独立扩展原探针至 Thinking 四入口和 Fast 三入口：前者均在技能执行前返回固定安全回答、degraded=True、技能调用 0；后者返回固定安全回答、degraded=True、grounding=None，各生成 1 次、judge 0 次。日志 `/tmp/rag-publication-defender-constructor-green.log`。永久构造失败回归也包含在最终 66 项绿色测试中。

### AP-ID02 — Optional writer outside the graph runtime

- **id**: AP-ID02。
- **severity**: Medium；非默认集成调用边界。该分支是在图之外复用私有 wrapper，不是标准 graph/API 生成热路径的故障，故不按热路径 High 下限扩大评级。
- **location**: `agent/harness/orchestrator.py:570` 的 `_publish_generated_result`。
- **symptom**: 独立执行 `harness._skill_to_node("generate", skill).invoke(state)` 时，RunnableConfig 存在但不含图 runtime，`get_stream_writer()` 抛出 `KeyError('__pregel_runtime')`；正文虽已检查，wrapper 未能返回。
- **impact**: 旧的独立 wrapper 求值方式发生兼容回归；默认图与 HTTP 路径不受影响。
- **root_cause**: 可选 writer 获取只捕获 RuntimeError，没有覆盖“存在 runnable config、缺少 graph runtime”的实际异常类型。
- **recommendation**: 仅在获取可选 writer 的 try 范围增加 KeyError；不包住 writer 执行或吞掉整节点异常。
- **verification**: 独立原探针复现 KeyError；实现者随后补 sync/async 永久红测并实施局部修复。Defender 独立运行这两个新回归，2 passed、21 deselected，均返回已检查正文与凭证。
- **status**: implemented / independently verified；正式 commit pending。
- **evidence**: `/tmp/rag-publication-defender-wrapper-green.log`；作者红绿证据为隔离副本中的 `publication-wrapper-red.log` / `publication-wrapper-green.log`，不冒称作者日志由 Defender 运行。

## Critic Adjudication

### AP-IC01 — Persisted blocked runs must be terminal

1. **Fact**：初轮公共 invoke/ainvoke/stream/astream 只在图外构造 `_blocked_result`，没有提交对应 checkpoint 更新。图在 agent 返回工具调用之后可能已持久化，retrieve before-hook 阻断会留下待执行任务。
2. **Trigger**：独立使用实际 AgentSkill、wrapper、StateGraph 和 MemorySaver，替身 provider 校验 AI tool_calls/ToolMessage 配对。首轮 retrieve 被阻断时公共回答安全，但 checkpoint.next 为 retrieve，且没有安全终态；同 thread 的第二轮触发未配对工具调用错误，实际 AgentSkill 返回失败。未接入生产持久化。
3. **Cost**：为本次阻断补齐“工具未执行”的协议消息和安全终态，再清 producer 状态，属于有限的终结处理；不能仅修改 HTTP 展示。
4. **Scope**：属于 REQ-AP-006/007 的完整停止和会话隔离。问题发生在本轮激活 typed block 后，不能视作无关历史缺陷。
5. **Alternative**：仅丢弃当次返回值不能修复下一轮协议；删除整个历史过宽。接受局部 checkpoint 终结，但必须在同请求/同会话的并发边界内进行。

**Decision**：accepted，High；修复后 implemented / independently verified，正式 commit pending。原始复现日志 `/tmp/rag-publication-defender-checkpoint.log`。

**Required boundaries**：

- sync 的终结处理应留在与图执行相同的临界区；async 不得读取另一同 thread 请求推进后的 latest 状态并将它误终结，跨 thread 并发仍保留。
- 只补取消 ToolMessage 和安全 AIMessage，或复用既有 HumanMessage ID；不得以新 ID 重复写入本次用户问题。
- 收尾落盘失败仍返回安全/degraded 结果，且后续请求不能继续把悬空工具调用传入模型。日志只保留异常类型。

**Repair verification**：`agent/harness/orchestrator.py:858`、`:874` 以 snapshot.config 终结本轮状态，保留 snapshot 消息和成功的 pending writes，只为未配对工具调用补错误消息；`:890`、`:903` 在下一轮调用模型之前检查/修复残留状态。同步收尾位于原锁内；`:1082`、`:1120` 的同 thread 异步弱引用锁覆盖执行与收尾。

Defender 独立执行四入口 × 正常收尾/写失败共 8 组：checkpoint.next 为空、工具协议配对、原 HumanMessage 未重复、下一轮合法；写失败期间继续安全返回 degraded，第二轮模型调用数不增加，恢复存储后下一轮正常。另使用 Event 将收尾暂停，分别验证 ainvoke/astream：同 thread 的后续请求等待收尾，另一 thread 在此期间仍完成，释放后两轮没有覆盖且协议合法。未使用 sleep。日志 `/tmp/rag-publication-defender-checkpoint-green.log`、`/tmp/rag-publication-defender-concurrency-green.log`。永久回归另覆盖 retrieve/grade，两类阶段均通过；临时 SQLite 的四项本 reviewer 未执行，留由主 Agent/Critic 记录。

## Additional Contract Corrections

Fast 的初轮真实探针已证实 None 与零 judge 行为正确，但设计 AP-D04 的 `reason=fast_mode` 没有进入 assessment；最终白名单也不保留该固定原因。另 `Harness.invoke_fast` 和 `ainvoke(mode="fast")` 转成字典时丢失 answer_validation，直接 core/API 路径则保留。实现者已补齐固定原因白名单和 helper 的 shared_state 凭证；这里没有将缺失字段误报为“缺失分数被转为 0”。

独立复验确认 `reason=fast_mode` 被保留、两个 helper 传递同一完整凭证，raw_score/total/unknown/coverage 仍为 None、judged=0、degraded=True、judge 调用为 0。日志 `/tmp/rag-publication-defender-fast-green.log`；最终定向回归再次覆盖 Fast 三入口。

## Validation Evidence

| Validation | Independent result | Evidence |
| --- | --- | --- |
| New unit / harness / in-process API tests | 初轮 46 passed；包括四入口阻断、PII 分片、JSON/SSE/history 一致、升级字段与异步不同会话归属 | `/tmp/rag-publication-defender-existing.log` |
| Fast sync / async / stream budget | 每入口恰好 1 次生成；sync/async grounding judge 均 0 次；三入口正文及 stream token/done 一致 | `/tmp/rag-publication-defender-fast.log` |
| Fast unknown coverage | raw_score/total/unknown/coverage 均为 None，judged=0、degraded=True；初轮 reason 与 helper 传播缺失已明确记录 | 同上 |
| Constructor failure | 初轮 Harness 初始化及 Fast 三入口均外抛，形成 AP-ID01 | `/tmp/rag-publication-defender-constructor.log` |
| Blocked persistent conversation | 首轮公共安全但 checkpoint 非终态，次轮 provider 拒绝未配对工具调用，独立接受 AP-IC01 | `/tmp/rag-publication-defender-checkpoint.log` |
| Constructor repair | Thinking 四入口安全阻断且技能 0 次；Fast 三入口安全降级，各生成 1 次、judge 0 次 | `/tmp/rag-publication-defender-constructor-green.log` |
| Metadata repair | Fast 固定原因、None 覆盖及两个公开 helper 凭证一致 | `/tmp/rag-publication-defender-fast-green.log` |
| Checkpoint repair | 四入口正常终结与四入口写失败/恢复，8 组全部通过 | `/tmp/rag-publication-defender-checkpoint-green.log` |
| Async overlap | ainvoke/astream 的 Event 交叠探针均通过；同会话串行收尾、跨会话继续并发 | `/tmp/rag-publication-defender-concurrency-green.log` |
| Ordinary after-hook failure | 实际 sync/async graph 中 after-hook 抛出含合成标识的异常，已检查正文仍返回，日志不含异常原文 | `/tmp/rag-publication-defender-hooks-green.log` |
| Final targeted regression | 66 passed、4 SQLite tests deselected；包含全部新 publication/构造/检查点/API 非 SQLite 回归 | `/tmp/rag-publication-defender-final-tests.log` |
| Standalone wrapper compatibility | AP-ID02 修复后单独复跑 sync/async 两条新永久回归，2 passed、21 deselected | `/tmp/rag-publication-defender-wrapper-green.log` |

命令通过 stdin 使用 `uv run --frozen --no-sync python -`；初轮定向测试为 `python -m pytest tests/unit/test_answer_publication.py tests/unit/test_answer_publication_harness.py tests/e2e/test_answer_publication_api.py -q`；主复验增加 `tests/unit/test_answer_publication_checkpoint.py` 并使用 `-k 'not sqlite'`。AP-ID02 最后仅执行 `python -m pytest tests/unit/test_answer_publication_harness.py -q -k without_graph_runtime`。首次启动该项验证时 WSL 服务报 0x8007274c，尚未进入 Python；服务恢复后重跑两条通过，该启动故障不计作测试失败。未运行全量测试、真实模型、外部网络或生产数据库，未打印 env。

## Compatibility and Limits

- 首正文延迟与禁止原始框架 stream modes 是已批准的兼容变化；HTTP 仍使用 updates/custom，FastModeResult 新字段有默认值，未发现需改变既有 API 调用参数的意外差异。
- 非默认调用边界：独立 wrapper 求值的 writer 兼容回归已按 AP-ID02 局部修复并验证；没有扩大到任意框架内部模式或吞掉整节点异常。
- mandatory 输出阶段在普通 memory/escalation hooks 之前；生成返回的 assessment 覆盖旧 context，避免重复判断。after-hook 的普通异常继续降级，显式 before-hook block 才结束整图。
- 升级处理保留消息 ID/additional_kwargs；真实并发回归确认记录使用本次 thread/session，静态单例配置未被修改。存储失败仍保留人工复核提示。
- 本报告验证确定性控制流、数据传播与模拟故障，不证明真实模型质量或生产检查点的延迟。恢复写失败与同 thread 并发已按上述探针验证；跨进程/多 worker 的同会话竞争未在此模拟，不将进程内锁称为分布式锁。
- 所有 finding 的实现验收与正式 commit 闭环分开；没有编造提交、issue 或完成状态。
