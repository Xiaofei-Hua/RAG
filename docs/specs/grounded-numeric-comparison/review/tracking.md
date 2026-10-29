# Review Tracking

| Finding | Severity | Requirement | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001/003 | defended-with-alternative | 本阶段实现提交（提交后填hash） | 49 passed；整文歧义阻断，不用clean覆盖 | test_full_text_veto_cannot_be_overridden_by_clean_record; test_unowned_numeric_continuation_cannot_be_lost; explicit_second_subject正控 | verified, commit pending |
| F-02 | High | REQ-002/003 | accepted | 本阶段实现提交（提交后填hash） | 49 passed；Inexact trap及无normalize | test_inexact_multiplication_or_division_falls_back_without_rounding; exact_scalars正控 | verified, commit pending |
| F-03 | High | REQ-001/003 | accepted | 本阶段实现提交（提交后填hash） | 49 passed；完整单位定界，原golden保持 | test_target_unit_must_match_the_complete_unit | verified, commit pending |

两位独立实施评审最终裁决见critic/defender末尾。矩阵与红绿证据见../validation/local-validation-v1.md。允许冻结120候选实验，真实质量、留出和正式性能未获资格，默认关闭。
