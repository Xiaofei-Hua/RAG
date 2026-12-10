# Review Tracking

| Finding | Severity | Requirement | Decision | Design | Fix commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | Medium | REQ-005 | accepted | Pre-call Clarifications：P1准入与P0报告分开 | 本阶段提交 | 独立原case/协议复核 | nli-protocol-v1.json candidate_gate | resolved |
| F-02 | Medium | REQ-003/005 | accepted | Pre-call Clarifications：严格原文格式独立 | 本阶段提交 | test_single_contract_probe_keeps_factors_and_raw_schema_separate | 临时probe快照归档local-validation-v1 | resolved |
| F-03 | Medium | REQ-003/005 | accepted | Implementation Review Clarification | 本阶段提交 | 观察分类2红→16绿 | test_single_contract_raw_format_tracks_missing_decode_and_schema_separately，归档probe | resolved |

生产转义占位符缺陷回归4红→20绿，永久保留tests/unit/test_judge_budget_policy.py；本阶段整个后端矩阵2376 passed / 6 skipped / 3 warnings。独立实施复核未发现Critical/High；真实162尚待执行，默认关闭。

## Validation

- 首轮实施红16 failed，修复后相关128 passed；trust兼容fixture修复后67 passed。
- 最新profile残留转义回归4 failed→20 passed。
- 观察字段2 failed→16 passed。
- PATH包含uv，uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q：2376 passed, 6 skipped, 3 warnings, 314.21s。
- 现有全矩阵运行时观察到pytest进程发出的3次旧Ollama调用；它们不属于本阶段真实对照或预热。新的single/http测试用MockTransport；162实验另行隔离执行并记录首调用时已加载状态，矩阵耗时不作为性能收益。
- Ruff check与format --check均通过。完整日志和临时探针/实际源码已归档validation/local-validation-v1.tar.gz。无前端变更。

## P3

原backport P1标签78/78、格式81/81，但3条理由残缺，未授QA。P3只追加完整理由一句，双独立设计/实施评审无新增阻断；4红→154绿，当前unit/e2e完整矩阵2424通过。允许冻结原162对照，不预授质量。P2保留未实现，默认关闭。
