# Independent Tools Implementation Review

## Scope and Method

独立检查主 Agent 实现的 REQ-001/005/006/022：HTTP 工具、ordinary tool dispatch、graph 接线、多检索调用、Generate 的 kept-set/终态、父段 child fallback 与 MCP metadata。审阅 design v2、编排层规范及实现，用受控 fake 和真实技能/graph 验证边界。探针在隔离工作目录执行，仅从仓库读取当前源文件，未编辑业务代码、测试或真实数据；未调用真实 HTTP、模型或数据库。

本报告不重复把主 Agent 已声明正在补齐的 grade 全证据、预算为空提示、API/并发测试列为缺陷。下面均为实际可触发问题。严重性按项目热路径与安全基线评定；修复的独立探针通过表示 `implemented / verified`，没有 commit/永久回归四列记录时不伪标 `closed`。

## Findings

### TIR-01 — Built-in tool failures were published as successful evidence

- **id**: TIR-01
- **severity**: High
- **location**: `agent/skills/tools/skill.py` 的 `_call` / `_result`；`UtilityToolsServer.calculate` 的返回协议
- **symptom**: 实际调用 `calculator(expression="1/0")` 得到 `ToolMessage(status="success", content="计算错误：除数为零")`，同时发布非空 `tool_evidence`，`degraded=False`。
- **impact**: 纯工具失败被当作成功证据送入 Generate；偏离 v2 的“失败只产生配对 error、无伪造证据、纯失败安全终止”。`unit_convert` 的“换算错误”存在同类返回协议。
- **root_cause**: 旧 `_result` 只按通用“错误/请求失败”前缀过滤，未识别内建工具实际错误格式，也未转换 ToolMessage status。
- **recommendation**: 在明确的内建工具协议边界转换错误状态；自定义工具只认结构化 status，避免把合法“错误处理文档”误丢为失败。
- **verification**: 修复前真实 UtilityToolsServer → LangChain StructuredTool → ToolsSkill 探针复现。主 Agent 修改后独立复跑得到 `status=error`、`tool_evidence=[]`。
- **status**: implemented / independently verified；永久回归与 commit 由主跟踪表记录

### TIR-02 — Duplicate call dictionaries bypassed the retrieval budget

- **id**: TIR-02
- **severity**: High
- **location**: `agent/skills/retrieve/skill.py` 的 `execute/aexecute/_call_context`
- **symptom**: 输入 10 个完全相同、包含重复 tool_call_id 的 `rag_retrieve` 调用，实际执行 10 次 workflow，返回 success；MAX_TOOL_CALLS 为 8。
- **impact**: 模型输出的重复调用突破有限检索预算，并制造不可区分的响应身份；可放大热路径成本。
- **root_cause**: 用 `list.index(call)` 获取当前位置；相等字典始终返回第一项的位置。
- **recommendation**: 在原 batch `enumerate`，传递绝对 position；同时拒绝重复 ID，ordinary/retrieval 两类遵守同一 batch 身份与预算约束。
- **verification**: 修复前只用 10 次 fake 检索确定性复现。主 Agent 改成 enumerate + Counter 后独立复跑得到 backend calls=0、10 条 error；没有进行资源耗尽压测。
- **status**: implemented / independently verified；永久回归与 commit 由主跟踪表记录

### TIR-03 — Unsupported filtered tools could regain evidence through memory

- **id**: TIR-03
- **severity**: High
- **location**: `agent/skills/retrieve/skill.py` 的 `_special_retrieval` / `_call_context` / `_inject_memories`
- **symptom**: `rag_search_dense` 配合 request filter `source == "allowed.md"` 时，专用路径返回 `[]` 后继续注入 relevant_memories；最终 success、diagnostics=None，唯一 evidence 的 source 为 agent_memory。
- **impact**: “专用工具无法执行过滤，必须 fail closed”的拒绝被转回可生成证据；不是已证明跨用户数据泄露，而是请求范围拒绝不再保持终态。sparse 使用同一分支。
- **root_cause**: 用普通空检索结果代替 capability rejection，后续统一后处理允许记忆补回。
- **recommendation**: 在执行专用检索前直接生成配对 error 和 `should_generate=False` 终态，跳过普通证据补充链路。
- **verification**: 修复前用真实 RetrieveSkill、一个带 memory 的 SkillContext 复现。主 Agent 在 `_call_context` 提前拒绝后独立复跑 evidence=0、should_generate=False。
- **status**: implemented / independently verified；永久回归与 commit 由主跟踪表记录

### TIR-04 — Previous retrieval diagnostics survive into a new specialized request

- **id**: TIR-04
- **severity**: High
- **location**: `agent/harness/orchestrator.py::_build_request_shared_state`；`RetrieveSkill._retrieval_shared_updates`；Generate `_workflow_terminal_result`
- **symptom**: 用真实 AgentHarness + MemorySaver 在同一 thread 连续两轮：第一轮 rag_retrieve 返回 weak；第二轮 rag_search_dense 返回高分有效文档（规范化 relevance=0.9933）。第二轮仍保留第一轮 weak/should_generate=False，生成模型调用数为 0，继续拒答。
- **impact**: 新命中被上一轮状态错误拒绝；已修复的专用工具在正常会话连续使用时仍不可用。
- **root_cause**: request reset 缺 retrieval_diagnostics；没有 workflow diagnostics 的专用/legacy 结果也不覆盖旧键。shared_state reducer 浅合并保留先前值。
- **recommendation**: 把 retrieval_diagnostics 列为 producer-owned 请求级状态并在新请求清空；每次 Retrieve 输出本轮完整键值，缺诊断明确写 None/空，而非不写。保护显式安全终态。
- **verification**: 修复前真实 graph + MemorySaver 双轮复现。主 Agent 补 request reset 和 Retrieve 显式覆盖后，独立重跑同 thread 弱证据 → 专用强证据，sync/async 均为第二轮 diagnostics=None、生成模型恰调用一次且包含本轮证据。见 `tools-implementation-recheck.log`。
- **status**: implemented / independently verified；永久回归与 commit 由主跟踪表记录

### TIR-05 — Cross-call version conflict is absent from the merged terminal decision

- **id**: TIR-05
- **severity**: High
- **location**: `agent/skills/retrieve/skill.py::_merge_call_results`
- **symptom**: 两个 rag_retrieve 调用分别返回一份相同 document_family、status=active、authority=official、不同 revision 的资料；每个单独 workflow 都 accept。合并后 `structured_version_conflict(documents)=True`，但输出 diagnostics 仍 accept/should_generate=True。
- **impact**: 多工具新路径绕过原有结构化冲突拒答，可能把互相冲突的适用版本送入正常生成。
- **root_cause**: 合并只选择单次 diagnostics，没有对实际联合证据重新执行跨文档不变量。
- **recommendation**: 对最终聚合的真实文档检查结构化版本冲突，冲突时输出 conflict/should_generate=False，且 ordinary 工具成功不能覆盖这个结论。
- **verification**: 修复前真实 RetrieveSkill 多调用已复现。主 Agent 在聚合后增加冲突检查；独立复验真实 graph 的两次单文档 accept 加一次成功 calculator，sync/async 均为 conflict/should_generate=False、tool_evidence 保留正确的 4、生成调用数为 0。见 `tools-implementation-recheck.log`。
- **status**: implemented / independently verified；永久回归与 commit 由主跟踪表记录

### TIR-06 — MCP whitelist drops the version fields actually used by conflict detection

- **id**: TIR-06
- **severity**: High
- **location**: `core/retrieval/evidence.py::_MCP_METADATA_KEYS`；MCP `_format_documents` / Retrieve `_raw_to_documents`；`core/retrieval/authority.py`
- **symptom**: TIR-05 的冲突文档在 MCP 格式化及还原后，`structured_version_conflict` 从 True 变为 False。往返 metadata 仅保留 source、authority、rerank 等，document_family/status/revision/applicability 被删除。
- **impact**: 即使补联合证据冲突检查，MCP 路径仍缺少执行检查所需的 provenance，sync/direct 与 MCP 行为继续分歧。
- **root_cause**: 白名单写了 version/document_version 等别名，却没有纳入 authority/corrective 实际消费的字段。
- **recommendation**: 对照真实消费者加入明确 primitive 白名单（document_family、status、revision、applicability），继续拒绝任意 metadata 和向量；同时核对既有 channel/relevance 字段名而不扩大为任意透传。
- **verification**: 修复前真实 Document → MCP `_format_documents` → Retrieve `_raw_to_documents` 内存往返已复现。主 Agent 补白名单后独立复验：往返前后 conflict 均为 True，document_family/status/revision/applicability/rerank_probability 五个字段值完整保留。见 `tools-implementation-recheck.log`。
- **status**: implemented / independently verified；永久回归与 commit 由主跟踪表记录

## Positive Boundaries

- HTTP 显式 connect 后、发送请求前验证 peer；unknown peer fail closed，HTTP/1.0 响应关闭不会再跳过校验。标准 HTTPSConnection 保留 TLS hostname 校验，响应读取设定 1 MiB + 1，redirect 不跟随。此次检查未发现该修复重新开放原 SSRF 窗口。
- 父段的 child fallback 经 evidence 规范化及同一预算选择，保留可溯源 chunk；Generate 的 contexts/sources/grounding 使用最终 kept-set。原审计的“一条小 child 被大 parent 展开吞掉”修复边界已闭合。
- MCP 保留原 AUD-22 直接复现所需的 chunk_id、rerank_score、rerank_applied，未知分数保持 None；补充的版本 provenance 组合边界也已独立验证。
- ordinary tool 结果进入既有不可信证据渲染与 Generate/grounding/output hook 路径；没有直接把任意工具文本作为最终 AI 答案跳过生成保护。

## Remaining Gate

六项实际 findings 均已修复并独立复验；本次范围没有剩余 Critical/High 实现缺陷。TIR-04/05/06 复验日志：`/tmp/rag-fix-20261003-xjiustm7/tools-implementation-recheck.log`，为独立探针直接读取最新工作树源文件；没有修改主 Agent 业务代码或测试。主 Agent 的永久回归红绿日志为 `repair-tool-crosscall-red.log`（6 failed）与 `repair-tool-green.log`（30 passed），主跟踪表负责汇总。这里没有把未运行的真实模型、远端服务、最终全矩阵或 commit 状态写为通过。
