# Main integration tracking

按 v2 接受全部设计发现。按下列用例逐项验收，编码前没有未决设计项。

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-002 | accepted | v2 | pending | A/A/B 多片编号及裁后引用 | test_bounded_local_rag_api | accepted |
| F-02 | High | REQ-003 | accepted | v2 | pending | 满队列不重试，过期不执行 | test_local_model_admission, test_local_model_queue | accepted |
| F-03 | High | REQ-004 | accepted | v2 | pending | 输出检查、done、历史和中断 | test_segmented_api, segmented.spec.ts | accepted |
| F-04 | High | REQ-002 | accepted | v2 | pending | 原始分、概率和缺失分 | test_procedure_generation | accepted |
| F-05 | Medium | REQ-005 | accepted | v2 | pending | 分层对照，首个正文单列 | validation.md | accepted |
| F-06 | High | REQ-002 | accepted | v3 | pending | 仅完整原文且单段时选择 | test_single_passage_selection | accepted |
| F-07 | High | REQ-004 | accepted | v3 | pending | 整句与缺项说明二选一，终检 | test_single_passage_selection | accepted |
| F-08 | Medium | REQ-005 | accepted | v3 | pending | 相同版本和双基线实测 | run_main_latency | accepted |
| F-09 | High | REQ-005 | accepted | v4 | pending | BGE 专用，读写失败仅编码一次 | test_mmr_batch_reuse | accepted |
| F-10 | Medium | REQ-005 | accepted | v4 | pending | 有序批次命中、无重复与重复对照 | validation.md | accepted |
