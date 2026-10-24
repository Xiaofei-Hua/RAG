# Implementation Defender — Stage B/C

**Review date**: 2026-10-15
**Scope**: corrections adapter、workflow/evidence、RetrieveSkill、Grade/Generate、Fast、memory、MCP provenance、CorrectionForm/Manager 与 ChatView 接线。
**Excluded**: API/Store 的三项 High 由 `implementation-critic.md` 独立跟踪，本报告不代替其闭环。

## Result

本轮发现的三项问题均已由父 Agent 修正；复核当前代码没有发现新的 Stage B/C Critical/High 阻塞项。两项后端修复已有密封的永久回归并由本 Agent 独立运行通过。UI 编辑 CAS 修复已静态复核，专门的浏览器并发编辑回归仍建议固化，不把静态复核写成浏览器测试通过。

独立执行命令：

```bash
cd /home/outsiderzz/Projects/RAG
/home/outsiderzz/.local/bin/uv run --frozen pytest tests/unit/test_correction_evidence.py tests/e2e/test_correction_generation.py -q
```

最终结果：`20 passed in 3.06s`。较早在 special 回归加入前独立执行同两文件为 `16 passed in 3.54s`；最终执行覆盖新增 special 的四个 sync/async × dense/sparse 用例。

## Findings and Disposition

### D-I-01 — Filtered accept could become unsupported similar-only generation

- **severity**: High；新增人工证据的生成安全边界未闭合。
- **location**: 修复前 `core/retrieval/corrections.py:49-71`、`core/retrieval/evidence.py:302-310`；当前修复为 `corrections.py:40-42` 与 `evidence.py:309-314`。
- **symptom**: 原 workflow 为 accept；Thinking 后续 rerank 过滤清空文档；adapter 将 documents=[]、state=accept 当作可添加 similar 的分支，并重新保留 should_generate=true。similar 的 correction_standalone=False，但预算层在没有 ordinary 时仍保留，形成单独人工近似证据。
- **impact**: 近似纠错可在全部文档已被淘汰后独立生成，违反 REQ-005/007 和设计保守边界。
- **root_cause**: 仅在 original state=empty 时限制 exact，没有处理 accept 后原始文档被删除的路径；消费者未兜底检查 standalone 标记。
- **recommendation**: documents=[] 且原 state=accept 时降级为 weak/should_generate=false；预算层单独使用纠错必须有 correction_standalone=true。
- **verification**: 修复前通过 inline 在模型/存储边界 mock 下独立复现 `filtered_originals 0 should_generate True kept_sources ['correction:example@1'] standalone_metadata [False]`。当前 `test_filtered_accept_cannot_be_replaced_by_similar_example` 永久检查 adapter 与预算双层边界；独立 pytest 已绿。
- **status**: code-fixed-and-verified；未提交工作区不填写虚构修复 commit，最终 tracking 按仓库交付纪律记录。

### D-I-02 — Refreshing the list could authorize a stale editor with a newer revision

- **severity**: Medium；管理冷路径的并发更新丢失。
- **location**: `web/src/components/CorrectionManager.vue:55-78`。
- **symptom**: 管理员打开 revision=1 的编辑草稿；另一管理员改为 revision=2；当前管理员刷新列表后，旧 editing 仍在，而 save(row) 原先使用新列表 row.revision=2 提交旧草稿，CAS 因此成功覆盖他人修改。
- **impact**: 服务端 CAS 正确但 UI 配错 expected_revision，造成可避免的人工答案覆盖。
- **root_cause**: 乐观并发版本来自刷新后的列表行而非实际开始编辑的快照。
- **recommendation**: 保存使用 editing.revision，或刷新时作废草稿并要求重新编辑。
- **verification**: 已独立读取当前 `save`，确认使用 `{ ...row, revision: editing.value.revision }` 调用 update。既有 409 用户提示保留。建议 Playwright 固化“打开编辑→外部 PATCH→刷新→保存”得到 409、保留他人答案；本 Agent 未把现有三条普通 UI 用例当成该竞争回归。
- **status**: code-fixed；静态复核通过，专门浏览器竞争回归待最终验证记录。

### D-I-03 — Thinking dense/sparse tools skipped the correction selector

- **severity**: High；默认开启时可达的 Thinking 入口一致性边界。
- **location**: `agent/mcp/retrieval_server.py:90-140`、修复前 `agent/skills/retrieve/skill.py:147-149`；当前 `skill.py:152-167`。
- **symptom**: 模型可以选择公开的 rag_search_dense/rag_search_sparse。特殊检索分支原先没有 workflow diagnostics，最终合并后适配器直接返回，同一已审核原问题在这些工具下无法参考纠错，选择 rag_retrieve 才有效。
- **impact**: 已发布答案能否影响 Thinking 回答取决于模型选择哪一个检索工具，违背统一选择契约。
- **root_cause**: final-once 适配以 workflow diagnostics 存在为前提，但两种特殊工具默认不生成该字段。
- **recommendation**: 默认 workflow 开启时，对纯 dense/sparse 最终合并的证据通过现有 planner/evaluate_evidence 构造安全诊断，再用原问题选择一次；保留 legacy 全局回滚语义、weak/conflict 与过滤边界。
- **verification**: 当前 `skill.py:152-167` 已采用上述策略。永久回归 `test_special_thinking_tools_still_use_original_question` 的四组参数验证原问题匹配、standalone 和 None 评分；独立 pytest 已绿。
- **status**: code-fixed-and-verified；未提交工作区不虚构 commit。

## Independent Contract Checks

| Contract | Evidence and conclusion |
|----------|-------------------------|
| 原问题的所有权 | `agent/harness/orchestrator.py:98-158` 把 correction_original_question 设为 producer-owned，拒绝 caller 预填，每请求重置并脱敏；RetrieveSkill 最终合并用该值，避免 rewrite/tool query 改变匹配身份 |
| 单次选择和范围 | 内部 workflow/MCP 显式 include_corrections=false，最终合并选择；工具 filter 缩窄/不一致则跳过，未退回无过滤 |
| 不可用≠0/1 | 纠错在 per-doc/rerank 之后加入；mean relevance 显式排除 correction_id；来源概率维持 None。sync/async/stream 的真实 graph/HTTP/workflow 五条生成回归通过 |
| 有界完整内容 | adapter 按完整渲染进行4000字符和1200 token检查，超限整条跳过；MCP allowlist 包含 correction_id/revision/match/standalone |
| 冲突提示 | Generate sync/async 与 Fast finalize 都使用最终 kept evidence 加固定提示后进入输出检查；提示不依赖模型自觉遵从 |
| 记忆隔离 | legacy MemoryType.CORRECTION 从 enrichment 与注入排除；after_generate 检查最终 generation_evidence，使用人工内容时跳过 FACT 抽取 |
| UI 权限与内容 | CorrectionForm 提交完整 question/match_question/answer/context 关联；发布为独立 require_admin 端点；key 仅组件内存与请求头，成功清空；显示文本使用 Vue 插值 |
| UI 纠错入口 | 点赞/点踩一次性反馈锁之外仍有纠错入口；新来源按 correction: 显示人工身份并可展开内容 |

## Isolation Incident and Review Limits

一次 special 工具的临时 inline 核验只 mock 了 RetrieveSkill 实例方法，批处理却创建子实例，导致尝试访问本地 Milvus；连接因已打开/指纹不符而失败，没有文档写入。随后 class 级 mock 的另一次 inline 未同时 mock correction getter，可能初始化了真实 `data/agent_memory.db` 的纠错空表；没有调用 create/update，没有新增纠错记录。该两次尝试已停止，不作为密封测试通过的证据。后续核验只使用 pytest autouse 路径隔离，最终20条测试在此隔离下运行。

本报告没有再次读取真实运行数据，没有改业务代码、测试代码或清理用户数据。浏览器三条通过来自父 Agent 的执行记录，本 Agent 未独立重跑整个 Playwright 矩阵。API/Store 的 High 问题、全量矩阵和提交证据仍由主 tracking 汇总，不能用本报告的局部结论替代。
