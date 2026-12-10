# Main integration tracking

2026-12-10 已按 v2、v3、v4 的评审决定逐项验收。合并提交保留来源分支，后续提交修复交叉问题。[验证记录与测量](../validation.md)列出完整回归和成本边界。

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-002 | accepted | v2 | 28cd153 | A/A/B 多片编号及裁后引用 | test_bounded_local_rag_api | closed |
| F-02 | High | REQ-003 | accepted | v2 | 28cd153 / 7286785 | 满队列不重试，过期不执行 | test_local_model_admission, test_local_model_queue | closed |
| F-03 | High | REQ-004 | accepted | v2 | 28cd153 | 输出检查、done、历史和中断 | test_segmented_api, segmented.spec.ts | closed |
| F-04 | High | REQ-002 | accepted | v2 | 6e8b6b9 | 原始分、概率和缺失分 | test_procedure_generation, test_retrieve_rerank_threshold | closed |
| F-05 | Medium | REQ-005 | accepted | v2 | 3e1adbe | 分层对照，首个正文单列 | validation.md | closed |
| F-06 | High | REQ-002 | accepted | v3 | 3e1adbe | 仅完整原文且单段时选择 | test_single_passage_selection, test_bounded_local_rag_api | closed |
| F-07 | High | REQ-004 | accepted | v3 | 3e1adbe | 整句与缺项说明二选一，终检 | test_single_passage_selection, test_bounded_local_rag_api | closed |
| F-08 | Medium | REQ-005 | accepted | v3 | 3e1adbe | 相同版本和双基线实测 | run_main_latency | closed |
| F-09 | High | REQ-005 | accepted | v4 | fdcd70c | BGE 专用，读写失败仅编码一次 | test_mmr_batch_reuse | closed |
| F-10 | Medium | REQ-005 | accepted | v4 | fdcd70c | 有序批次命中、无重复与重复对照 | validation.md | closed |
