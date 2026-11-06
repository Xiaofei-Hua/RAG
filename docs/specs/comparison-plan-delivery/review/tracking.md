# Tracking

| ID | Severity | Requirement | Decision | Design | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-003 | defended-with-alternative | v2生成约束资格 | 1edbf40 | 197定向通过；完整矩阵+PATH受影响16重验，见validation/local-validation.md | tests/unit/test_comparison_plan.py::test_loaded_general_and_custom_profile | closed |
| F-02 | High | REQ-003/004 | defended-with-alternative | v2原/kept正文完整资格 | 1edbf40 | 同上，真实_prepare_documents链回退通过 | tests/unit/test_comparison_plan.py::test_preparation_cannot_hide_condition_tail | closed |

两方独立设计评审已归档，无Critical及未处置High，可进入红绿；实现/永久回归已闭环；不授默认或真实质量资格。

## Full Fallback Revision

两份独立full-fallback评审均无Critical/High/Medium。F-03（Low，继承baseline标签）已修正为E6 full，保留历史compact84失败；静态复读可闭环，不新增测试。下一84槽只撤回compact，生产代码不变，原质量及新留出/正式性能门槛保持。

## Manual-only Adapter Review — 2026-11-06
[REQ-006] 两位独立Agent并行审查，critic新增finding=0，defender独立核对同意，无Critical/High阻断。实现前通过，仅冷路径缺keywords返回None；不扩展未知字段，不改封存问题/在线行为。红绿与定向单元/E2E/Ruff在实施后记录。

REQ-006实现复核两方0 finding；真实红KeyError→定向90 passed与Ruff通过，记录validation/manual-labels-validation.md。独立留出题仍封存，未因此授予质量通过。
