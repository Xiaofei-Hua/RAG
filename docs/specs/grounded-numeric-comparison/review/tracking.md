# Review Tracking

| Finding | Severity | Requirement | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001/003 | defended-with-alternative | 758fd54 | 49 passed；整文歧义阻断，不用clean覆盖 | test_full_text_veto_cannot_be_overridden_by_clean_record; test_unowned_numeric_continuation_cannot_be_lost; explicit_second_subject正控 | closed |
| F-02 | High | REQ-002/003 | accepted | 758fd54 | 49 passed；Inexact trap及无normalize | test_inexact_multiplication_or_division_falls_back_without_rounding; exact_scalars正控 | closed |
| F-03 | High | REQ-001/003 | accepted | 758fd54 | 49 passed；完整单位定界，原golden保持 | test_target_unit_must_match_the_complete_unit | closed |

两位独立实施评审最终裁决见critic/defender末尾。矩阵与红绿证据见../validation/local-validation-v1.md。允许冻结120候选实验，真实质量、留出和正式性能未获资格，默认关闭。

## E5 Implementation

双独立critic-e5/defender-e5实施评审无新增阻断，4红→52绿、2红→19绿、全矩阵2428通过，Ruff通过。原E4实际wire固定；准许最终隔离backport上12生成＋6预热诊断，真实质量待证，默认关闭。
