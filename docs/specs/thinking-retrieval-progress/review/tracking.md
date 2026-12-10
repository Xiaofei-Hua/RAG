# Review tracking

基线为本地 `18e4e025`，对应发布文件树 `67f3e79f`。[Critic](critic.md) 与 [defender](defender.md) 独立评审后，两项均接受并写入 [Design v2](../design.md#review-changes)。评审报告保留发现时状态，以本表作为最终裁决。

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001, REQ-003 | accepted | v2 | 0ab75ec6 | 首次数量、首遍截断、独立分与晚到证据 | [单元](../../../../tests/unit/test_thinking_progress.py) `test_first_encoding_truncation_survives_round_trip`、`test_missing_measurement_on_both_rounds_cannot_stop` 和 [SSE](../../../../tests/e2e/test_thinking_progress_e2e.py) `saturated` | closed |
| F-02 | High | REQ-003 | accepted | v2 | 0ab75ec6 | 两轮分别混入没有可用结果的普通工具，继续原路由 | [单元](../../../../tests/unit/test_thinking_progress.py) `test_changed_or_incomplete_round_keeps_rewrite` 的两组 mixed 参数 | closed |

两项均随[后端矩阵](../validation.md#regression-matrix)运行。Critical 0，未关闭 High 0。
