# Critic review

2026-12-10，完整评审 [Design v1](../design.md)。按模板 §2，Critical 0，High 2，Medium 0，Low 0。编码前应将两项可比性约束写入设计。以下行号对应基线 `18e4e025`。

## Findings

### F-01 — Evidence loss before comparison

issue (blocking, must-fix)

- **id** F-01
- **severity** High，§2(a) 检索热路径的截断边界。
- **location** `agent/skills/retrieve/skill.py:389–401,262–303,496–552`，`core/retrieval/evidence.py:142–156,172–182`，REQ-001、REQ-003。
- **symptom** 工作流返回满额三段，技能按相对分裁到一段，表面看还有余量。另有两篇前 4,000 字相同而尾部不同的材料，第一遍封装标记降级，解封再封装可能失去该标记。
- **impact** 把证据变化或被截断的结果误判成停滞，放弃可能找回正确段落的补检。
- **root_cause** 最终保留数与首次返回数含义不同，二次封装无法还原先前丢失的信息。顶层 score 也可来自未标记已重排的原始值。
- **recommendation** 在 `_batch_steps` 的首次结果保留可比性判断，任一轮原始降级即跳过。核实工作流 `document_count` 与保留数相等且小于 final_k，逐段以 `core/retrieval/coverage.py:19–27` 的独立评分契约判未知。若已验证完整目标原件，可用等价的范围证明。
- **verification** 以满批被滤、首次长文截断及缺独立分为反例，断言仍重写且未知分不转零。增加后续确能找回的测试。
- **status** open

### F-02 — Mixed calls with no tool evidence

issue (blocking, must-fix)

- **id** F-02
- **severity** High，§2(a) 工具和检索混合失败路径。
- **location** `agent/skills/retrieve/skill.py:107–123,299–302`，`agent/skills/tools/skill.py:53–75`，`agent/mcp/tool_calls.py:121–137`，REQ-003。
- **symptom** 同批普通工具失败、检索成功时，`tool_evidence` 为空且 `tool_call_count` 仍为 1。
- **impact** 若据此判断为纯检索，早停可能吃掉补救工具任务的机会。
- **root_cause** 检索计数只包含检索调用，普通工具结果仅保留成功的非空正文。
- **recommendation** 在 `_batch_steps` 对两轮分别用 `current_tool_calls` 确认完整批次仅一个普通混合检索调用，记录上一轮资格。任一轮有其他调用则不比较。
- **verification** 首轮或本轮混入失败的普通工具，检索仍被接受，显式核验为否，应继续原路由。
- **status** open

## Invariants

praise (non-blocking) 复用请求内上一轮证据能避免在检查点再次保存原文。条件边只读，成功轮号由改写节点整键更新，请求入口重置。同步与异步共用策略，保留首次补检、预算和输出审核。空输入、未知评分和比较异常均应退出优化。跨请求、并发和回滚需在测试中验证。无 judge、索引写入、安全边界或领域诊断变更。重复召回本身不能证明第三次一定无益，固定材料的收益须与后续找回反例分别报告。
