# Review tracking

[Critic](critic.md) 与 [defender](defender.md) 独立评审后，三项均已纳入 [design v2](../design.md#review-decisions)。

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001, REQ-002 | accepted | v2 | `146a6d0a` | 10 项由红转绿，正式集每批 1 → 0 次无效核验拒绝 | [同步异步](../../../../tests/unit/test_grade_round_budget.py) 与 [JSON/SSE](../../../../tests/e2e/test_rewrite_support_api.py) | closed |
| F-02 | High | REQ-002, REQ-003 | accepted | v2 | `bd56899c` | 4 道原始缺项、4 道跨领域缺项现场通过，真实被拒仍未知 | [来源与技术故障](../../../../tests/unit/test_acceptance_evidence.py) | closed |
| F-03 | High | REQ-003 | accepted | v2 | `bd56899c` | 准确引语通过，虚构引语及跨来源拼接失败 | [引语与编号](../../../../tests/unit/test_acceptance_evidence.py) | closed |
