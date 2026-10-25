# Tracking

## Design Gate

2026-10-25：critic与defender在独立上下文并行审查v1；defender复现合法编号被当作来源名的问题，critic另行复现确认。v2加入最小编号处理，v3限定Fast与成对方括号，并明确prompt实际应用结果作为将来自动默认的前提。两方接受该设计；默认值在真实质量门槛前保持false。

| Finding | Severity | Requirements | Decision | Design | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 / D-01 合法编号在来源段被误报 | High | REQ-001/003/006 | accepted with Fast-only boundary | v3 Review Revision | `db47353` | citation-red 29 failed/4 passed → green-v3 53 passed；完整2077 passed | `tests/unit/test_fast_citation_prompt.py::test_numbered_citations_only_use_fast_evidence_sequence`、`test_out_of_range_index_cannot_match_a_filename`；`tests/e2e/test_control_policy_e2e.py` | closed |
| F-02 / D-02 同步入口请求scope随helper插入移位 | High | REQ-002/003/006 | accepted | implementation review | `db47353` | sync-scope-red-v2 1 failed/2 passed → green-v3 53 passed；完整矩阵旧1 failed→修复后2077 passed | `test_fast_citation_prompt.py::test_fast_citation_rules_reach_all_generation_entries`；`tests/unit/test_request_budget.py::test_fast_legacy_retrieval_denial_is_safe_on_all_entries` | closed |

两方独立实现复核已确认最小修正，未发现剩余实现阻断。修复后完整矩阵由主Agent执行并核对日志；详细红绿与未通过的中间快照见[test evidence](../validation/test-evidence.md)。真实模型推广门槛独立于代码正确性门槛，尚未得出默认启用结论。
