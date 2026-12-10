# Implementation Critic — Answer Publication Boundary

**Reviewer**: 独立 Critic，非本轮业务实现者。  
**Date**: 2026-10-03  
**Target**: design v4；相对 `/tmp/rag-fix-20261003-xjiustm7` 的本轮 guardrails/harness/generate/Fast/feedback/chat 改动。`publication-baseline.json` 为主 Agent 保存的原始 manifest。  
**Validation workspace**: `/tmp/rag-publication-20261003-sfai2v6d`。  
**Mode**: 完整 Critic + STRIDE；只读源码/测试、inline fake 探针，仅写本报告。

## Decision

第一轮实现复评独立发现 High 1（AP-IC01），另收到 Defender 独立发现 High 1（AP-ID01，构造失败降级）。两者均已补修。最终独立执行 publication 单元/harness/checkpoint/API 四文件，70 passed；另用实际 AgentSkill、StateGraph、MemorySaver 与严格工具消息协议的 fake provider 复验 AP-IC01，四个公开入口 × 两个拦截阶段共 8 个场景全部通过。未发现剩余 Critical/High 实现阻塞，可进入主 Agent 最终矩阵；正式 closed 仍等待修复 commit 与 tracking 四向记录，不以测试通过代替合并门禁。

## Findings

### AP-IC01 — Returning a blocked reply leaves an unfinished checkpoint

- **id**: AP-IC01
- **severity**: High — `issue (blocking, must-fix)`；Critic §2 High(a)，常规安全返回已正确，但持久化/下一轮边界未闭合；触及会话与生成热路径，不低于 High。
- **location**: 修订前 `agent/harness/orchestrator.py:879`、`:931`、`:986`、`:1025` 的 typed block catch；关联 AP-C01、REQ-AP-006/007、agent §6 单例会话状态。
- **symptom**: 真实 AgentSkill、wrapper、StateGraph 与 MemorySaver：第一轮 agent 已产生检索 tool_call，retrieve before-hook 抛 GuardrailBlockError；公开结果返回安全文案，但实际 checkpoint 仍以 retrieve 为 next，保留未配对 tool_call，并没有安全最终消息。解除 block、同 thread 再发下一轮，原未完成 tool_call 后出现 HumanMessage。遵守工具消息协议的 fake provider 拒绝该输入，实际 AgentSkill 返回处理失败。
- **impact**: 默认启用检查点的同一会话在合法策略拦截后无法正常继续；只检查当前 HTTP 安全文案会漏掉此故障。没有声称泄漏原始答案或调用了真实模型。
- **root_cause**: catch 仅构造返回值，未终结失败轮次的持久化图状态和 pending tasks。
- **recommendation**: 有 checkpointer 时，将被阻断轮次的未配对 tool_call 补齐固定 status=error/未执行 ToolMessage，追加安全最终 AIMessage、清 producer shared_state；以 generate 终点写入 checkpoint，确保 next/tasks 清空，不重复 HumanMessage，不丢弃原会话历史。恢复必须与同 thread 的运行隔离：同步在现有锁内完成，异步不得读取另一个并发轮次的 latest 后误终结它。写恢复失败需返回可见降级且阻止再次投喂已知悬空历史，不得宣称状态已恢复。
- **verification**: 永久 sync/async invoke/stream 含实际临时 checkpointer：先在 tools/retrieve/grade 等阶段 block，再同 thread 正常请求；断言工具配对、单个原 HumanMessage、next/tasks 为空、后续 provider 协议合法。补恢复写入故障及同 thread 交叠回归，跨 thread 仍可并发。
- **status**: verified-by-test-test_blocked_checkpoint_is_terminal_and_next_turn_is_valid — 最终实现与永久回归已独立验收；修复 commit pending，tracking 正式状态保持 open。
- **evidence_level**: 实际 MemorySaver/StateGraph/AgentSkill + fake provider 协议校验；`/tmp/rag-ap-critic-block-checkpoint.log`。

**Proposed repair verification**：按主 Agent 提议，以实际 snapshot 顺序找未配对 tool IDs，追加固定错误 ToolMessage 与安全 AIMessage 后，分别调用 `update_state` / `aupdate_state(..., as_node='generate')`。同步和异步均从 next=('retrieve',) 变为 next=()/tasks=()，原 HumanMessage 保持 1 条；同 thread 下一轮恢复正常且 fake provider 未拒绝。日志 `/tmp/rag-ap-critic-checkpoint-proposal.log`。这是 inline 验证 API 用法，不是最终业务实现已通过的声明。

## Related Independent Finding

AP-ID01 由 Defender 发现并独立复现：GuardrailManager 构造异常在 Harness 初始化和 Fast 三入口外抛，违反本轮安全降级契约；并无草稿发布，评级 High。位置为原 `orchestrator.py:250`、`core/fast_mode.py:52`。正式发现 schema、证据 `/tmp/rag-publication-defender-constructor.log` 与修复验收由 Defender 报告负责，本报告不重复编号或冒称该探针由本 reviewer 运行。

Defender 最终反馈：`/tmp/rag-publication-defender-constructor-green.log` 中 Thinking 四入口均固定安全、degraded、skill 调用 0；Fast 三入口均固定安全、degraded、generation 调用 1、judge 调用 0。`/tmp/rag-publication-defender-fast-green.log` 另确认 `reason=fast_mode` 及两个 Harness Fast helper 的 receipt。上述为独立 reviewer 交叉证据，本 reviewer 自己执行的最终永久回归也已通过。

## Positive Controls

| Area | Independent result |
|---|---|
| Mandatory receipt before side effects | `praise (non-blocking)`：_validate_generated_result 先删除 skill 自带 receipt，强制输出检查与必要固定降级，再运行普通 after-hooks。缺 receipt 不会先交给 memory/escalation。 |
| Stream bypass | messages/debug/混合非法 modes 在执行图前拒绝；Generate 仅发固定进度，最终 token 由 harness 在检查和 after-hooks 后发布。API status 使用固定文本。 |
| Action / metadata composition | SANITIZE 不覆盖 ESCALATE，复核提示先加；升级 store 失败不移除提示，原 message ID/additional_kwargs 保留。 |
| Unknown grounding / Fast budget | 显式 assessment 复用，Fast 只做本地检查；raw_score/coverage 保留 None；本轮 46 条测试覆盖零额外 judge 与 JSON/SSE/历史一致。 |
| State / identity | answer_validation 整键写入 state_updates，同时拒绝 caller 伪造；四类 wrappers 从本次 RunnableConfig 解析身份。新并发升级回归已独立通过。 |
| Citation privacy | 不存在来源日志与 metadata 改用固定原因及数量，receipt 仅保留选定 primitive grounding 字段；既有 AP-C05 合成 PII 回归通过。 |
| Empty draft | manager 对空消息不追加免责声明；异步 Generate 缓冲草稿、空正文失败、不发送草稿 token；Fast stream 空正文 error 无 done。实际 Generate+graph 的中断探针确认片段后异常保持 generation_failed、空正文、零最终 token。 |

## STRIDE Review

| Category | Result |
|---|---|
| Spoofing | 运行时会话身份优于单例默认值；receipt 由本次 mandatory 阶段重写。 |
| Tampering | 显式 block 能中止执行；AP-IC01 修复后同时终结持久化控制状态，独立实际 AgentSkill 探针确认下一轮不消费悬空工具调用。 |
| Repudiation | ESCALATE 动作/原消息属性保留；checkpoint 与公开阻断结果一致；恢复写入失败明确 degraded，并阻止新一轮模型调用。 |
| Information Disclosure | 原始生成 chunk 不再由 Generate 发出；新 PII/日志/失败回归通过。构造失败已固定安全降级，本 reviewer 执行永久回归通过；原始 AP-ID01 探针归 Defender。 |
| Denial of Service | Fast 无额外 judge；AP-IC01 修复后可继续原会话；按 thread 串行覆盖恢复操作，恢复失败不会继续投喂已知无效历史。 |
| Elevation of Privilege | 未新增工具/权限；before-hook typed block 从节点传到公共入口，不按观测失败吞掉。 |

## Validation Record

- 独立定向命令：`HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false /home/outsiderzz/.local/bin/uv run --frozen --no-sync pytest tests/unit/test_answer_publication.py tests/unit/test_answer_publication_harness.py tests/e2e/test_answer_publication_api.py -q`。
- 结果：46 passed in 3.66s；日志 `/tmp/rag-ap-implementation-critic-tests.log`。
- inline 探针只使用 fake provider、MemorySaver，不连接实际模型/Redis/Milvus 或生产存储；源码未修改。测试通过不能代替上面检查点故障探针。
- 额外独立正向控制 `/tmp/rag-ap-critic-interrupted-generation.log`：实际 GenerateSkill 与 graph，fake provider 先产生分片合成 PII 再抛异常；最终保持空失败、没有正文 token，也没有泄漏残片。
- 未重报主 Agent 已知的五项旧契约预期差异；未自行跑全量矩阵。
- 原设计 AP-C01..05 及本实现发现的永久回归已落盘并定向通过；正式状态仍等待修复 commit 与最终矩阵，本报告不编造 closed。

## Follow-Up Verification

### Final Implementation

- `agent/harness/orchestrator.py:204`：恢复 payload 保留 snapshot 已有 messages，再追加未配对调用的固定 error ToolMessage 和最终安全 AIMessage；以消息 ID reducer 去重。此处保留完整 snapshot 对 grade 条件边失败尤为必要：snapshot 可包含已完成 retrieve 的 pending-write ToolMessage，只追加增量会丢失该成功结果。
- `agent/harness/orchestrator.py:858`、`:874`：sync/async 使用 snapshot.config 与 `as_node="generate"` 终结实际检查点；写入失败记录异常类型并把 receipt 标为 degraded。
- `agent/harness/orchestrator.py:890`、`:903`：请求前检查 pending/unpaired 历史，恢复失败时固定阻断，不再次调用 provider；恢复可用后原会话可继续。
- `agent/harness/orchestrator.py:966`、`:1021`、`:1082`、`:1120`：同步现有锁与异步按 thread 的锁均覆盖整轮和恢复；跨 thread 仍由各自锁处理。已有永久测试覆盖同 thread 的 invoke/stream 交叠和不同 thread 的隔离。

### Independent Evidence

| Evidence | Result |
|---|---|
| `/tmp/rag-ap-critic-checkpoint-final.log` | 实际 AgentSkill + StateGraph + MemorySaver，严格工具消息协议 fake provider；`invoke/stream/ainvoke/astream` × `retrieve/grade` 共 8/8。stream 使用 `updates+custom`。 |
| Pending-write boundary | retrieve 阶段尚未执行的工具补 `status=error`；grade 阶段保留真实 `status=success` ToolMessage；安全最终 AIMessage 存在，next/tasks 均为空，HumanMessage 与消息 ID 均不重复。 |
| Next turn | 每个场景解除 block 后同 thread 正常完成第二轮；实际 AgentSkill 调用 provider 总计 2 次，provider 没有拒绝工具消息协议。 |
| `/tmp/rag-ap-implementation-critic-final-tests.log` | 最终四文件定向回归 **70 passed in 4.20s**，包含 SQLite/AsyncSqliteSaver、恢复故障、同 thread 并发与构造失败用例。 |

最终独立命令：`HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false /home/outsiderzz/.local/bin/uv run --frozen --no-sync pytest tests/unit/test_answer_publication.py tests/unit/test_answer_publication_harness.py tests/unit/test_answer_publication_checkpoint.py tests/e2e/test_answer_publication_api.py -q`。

验证时实际工作树与测试副本的 `orchestrator.py`、`core/fast_mode.py`、`guardrails/manager.py` 及 checkpoint 永久测试逐字节相同。`orchestrator.py` SHA-256：`6f017d9389502778a8ae19fe30077514d0c517efef8646022a92b34e3cac87b9`。此指纹仅标识已验证源码，不冒充 Git commit。后续全矩阵由主 Agent 执行，本 reviewer 未修改业务或测试文件。
