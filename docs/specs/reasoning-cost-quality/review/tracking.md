# Review Tracking

| Finding | Severity | Requirement | Decision | Design | Fix commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-RCQ-01 | High | REQ-002/004 | accepted | v2/v3 finite confidence + literal optional decision | 148b03d | red direct/schema/client → green54; full1971 | test_direct_retrieval_dispatch.py; test_intent_retrieval_decision.py; test_direct_retrieval_e2e.py | closed |
| F-RCQ-02 | Medium | REQ-005/006 | accepted | per-case known→unknown, default utility negatives | 148b03d (default OFF) + result archive | A/B/C/D/E/F retained; F introduces2 known→unknown vs A-CPU; independent per-case audit; 10 intent controls | canonical per-case reports and permanent intent controls | closed |
| F-RCQ-03 | High | REQ-003/004 | accepted | v4 ambiguous comma objects fall back | 9006e34 | red1 → green23; full1971 | test_natural_comparison_plans.py::test_ambiguous_comparison_preserves_original_plan | closed |
| F-RCQ-04 | High | REQ-007/004 | accepted | v5 scoped adequate witness retains original absolute floor | 2504ce3 | real sync/async RetrieveSkill red2 → green67; full1971 | test_facet_relative_filter.py; test_direct_retrieval_e2e.py | closed |
| F-RCQ-05 | High | REQ-008 | accepted | v6 bounded adjacent plaintext paragraphs | cbd51e5 | 5 missing-helper red + 1 title-only actual client red → green52; full1971 | test_plaintext_context.py; test_document_publication_api.py::test_plaintext_title_retrieves_its_fact_and_parent | closed |
| F-RCQ-06 | High | REQ-009 | accepted | v7 facet dedup retains best known scoring provenance | 8a283af | real sync/async + client red9 → targeted54; full1971 | test_facet_relative_filter.py; test_direct_retrieval_e2e.py | closed |

两名独立review均已读取实际代码与红绿证据，v7无新增未缓解Critical/High。完整矩阵见validation/v7-full-tests.log：1971 passed、6 skipped、3 warnings，137.46秒。真实收益结论与可选开关推广另走REQ-005/006，不以测试通过代替公开基准质量。


## Experimental promotion decisions

v7实现门禁已通过，commit8a283af与完整1971矩阵闭环。F真实Woolf恢复，但仍有新拒答/不可用/无据附带断言且P50仅改善0.94%，H1/H2不推广。v8/v8.1代码原型曾过测试，真实详细控制仍补入无据成因，critic/defender均拒绝；原型已撤回，G未启动。此为实验假设被否决，不把控制题generation-only问题冒充最终护栏漏放。

最终性能批评者只读核对 `results.md` 与 A-CPU/F 原始报告、配对分母、HTTP 尝试数及人工裁决，未发现需修正的事实问题；确认最终1971矩阵、开关OFF与整体目标未达成的结论，未追加模型或测试运行。
