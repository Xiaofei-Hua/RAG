# Review tracking

独立 [critic](critic.md) 和 [defender](defender.md) 复核 [design v2](../design.md#review-decisions)。下表按评审、实施和验证记录裁决。

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-002, REQ-003 | accepted | v2 | 0d6a124f | 具名全文两次检索，未取全或同名时第三轮取回 2 周 | `test_only_complete_named_repeat_stops`, `test_renewal_after_rewrite` | closed |
| F-02 | High | REQ-001 | accepted | v2 | 0d6a124f | 固定种子完整回答 12/12，6 道同义保留，非法依据和条件均被拦截 | `test_rewritten_answer`, `test_invalid_rewritten_draft_is_unavailable` | closed |
| F-03 | High | REQ-001, REQ-002 | accepted | v2 | 0d6a124f | 同步与异步覆盖关闭早停、两次改写、缺失工具名与错误配对 | `test_rewrite_bypass`, `test_renewal_after_rewrite` | closed |

[单元回归](../../../../tests/unit/test_rewrite_support.py) · [进程内回归](../../../../tests/e2e/test_rewrite_support_api.py) · [验证记录](../validation.md)
