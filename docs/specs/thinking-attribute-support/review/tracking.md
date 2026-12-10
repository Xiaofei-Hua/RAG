# Review tracking

[Critic](critic.md) 与 [Defender](defender.md) 独立评审。[设计修订](../design.md#review-decisions)已纳入两项建议，v3 另补充实库中父段展开后的适用范围。[完整验证](../validation.md)已覆盖两项回归，未关闭的 Critical 和 High 均为 0。

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001, REQ-002 | accepted | v2、v3 | 57a87c03 | 真实索引、原分数、三句原文和后文限定 | [单元](../../../../tests/unit/test_thinking_attribute.py) `test_attribute_choice`、`test_retained_child_must_support_the_same_fact` 和 [普通及 SSE](../../../../tests/e2e/test_bounded_local_rag_api.py) | closed |
| F-02 | High | REQ-002, REQ-003 | accepted | v2 | 57a87c03 | 混合工具、历史、动作、模式和原问检查 | [上下文旁路](../../../../tests/unit/test_thinking_attribute.py) `test_only_original_unmixed_request` | closed |
