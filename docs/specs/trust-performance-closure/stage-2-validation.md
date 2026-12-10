# Stage 2 Validation

## Delivery Units

按可独立审阅边界分为 2a（scope + facet 身份、支持记录、选择与父段）与 2b（过滤、kept-set、Fast/Thinking/MCP、请求键重置）。保留已有工作区改动，尚未把本阶段或其他任务改动混合提交。

## Executed Tests

工具前缀均为 `/home/outsiderzz/.local/bin/uv run --frozen --no-sync`。

| Step | Command after prefix | Result | Log |
|---|---|---|---|
| Red | `python -m pytest tests/unit/test_facet_support.py -q --tb=short` | 11 failed | `/tmp/rag-closure-stage2-red.log` |
| Boundary Red | `python -m pytest tests/e2e/test_answer_publication_api.py -k missing_facet -q --tb=short` | 2 failed (Fast), 2 passed (Thinking) | `/tmp/rag-closure-stage2-e2e-red.log` |
| Review Red | `python -m pytest tests/unit/test_facet_support.py -q --tb=short` | 5 failed, 14 passed | `/tmp/rag-closure-stage2-review-red.log` |
| Expanded Green | `python -m pytest tests/unit/test_facet_support.py tests/unit/test_retrieval_frontier_selector.py tests/unit/test_retrieval_frontier_workflow.py tests/unit/test_audit_parent_lifecycle.py tests/unit/test_audit_tool_evidence_repairs.py tests/unit/test_generate_ab_shunt.py tests/unit/test_retrieve_rerank_threshold.py tests/unit/test_parent_store_write.py tests/unit/test_correction_evidence.py tests/unit/test_answer_publication.py tests/unit/test_trust_semantics.py tests/e2e/test_answer_publication_api.py tests/e2e/test_retrieval_workflow_e2e.py -q --tb=short` | 237 passed, 3 warnings in 8.74s | `/tmp/rag-closure-stage2-expanded.log` |
| MCP Carrier | `python -m pytest tests/unit/test_facet_support.py -q --tb=short` | 23 passed in 2.34s | `/tmp/rag-closure-stage2-carrier.log` |

3 条警告来自现有 SWIG/jieba 依赖导入，不是无警告矩阵。没有运行真实模型或对生产语料进行写入。

## Contracts Verified

强 A + 弱/未知 B 不通过；同一 child 的多方面支持合并；不同 filter scope 不共享支持；多工具要求取并集；父段只有实际包含 witness 才支持；父段预算回退为 child 后重新判断；畸形/空 wire 不绕到 legacy 生成；facet_count 与身份数量严格一致；已覆盖方面不重复占用名额；公开诊断仅身份且用户提示不显示哈希。MCP 格式化/解析实际往返保留支持记录，裁掉一方面后转弱。

HTTP JSON/SSE 的 Thinking/Fast 四种路径在上下文预算丢失方面时都不调用生成或 judge，历史与响应安全正文一致。新请求 generation_coverage 重置的组合回归并入 Stage 3 请求隔离矩阵。

## Integration Repair

扩大矩阵复现 Stage 1 的 unknown SANITIZE 会使旧安全免责声明被跳过。新增 `test_safety_text_composes_with_grounding_and_pii` 先得到 2 failed（`/tmp/rag-closure-stage1-safety-red.log`），再最小修复 safety 文本叠加；保留 ESCALATE/SANITIZE action、unknown 提示和 PII 脱敏。上述 Expanded Green 已包含该修复与旧 calculator 同步/异步回归。没有扩大未复现的 structure 分支。
