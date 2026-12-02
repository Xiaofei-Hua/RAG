# Review tracking

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001/002 | defended-with-alternative | Review decisions 1 | 14cf9bc、9827239、603261e | JSON/SSE 前缀与历史回放 | test_audit_stage1_sse.py、test_answer_publication_api.py | closed |
| F-02 | High | REQ-002 | defended-with-alternative | Review decisions 2 | c881475、35ea407 | 运行同步 stream 和异步同会话取消/恢复 | test_answer_publication_checkpoint.py、test_async_lifecycle_ownership.py | closed |
| F-03 | High | REQ-003 | accepted | Review decisions 3 | d36c6ce、e3485b9、14d1d99 | 原件不足/成功工具/失败工具/不同语言变体 | test_audit_tool_api.py、test_answer_publication_api.py | closed |
| F-04 | Medium | REQ-002/004 | accepted | Quality、Verification | 729200f、9dccc57 | 在线与离线 judge 的缓存、预算与调用数 | test_judge_budget_policy.py、test_batched_grounding.py | closed |

上述四项的永久回归在固定离线配置下合并执行 223 passed，原始结果见 `retrieval-candidate/review-regressions-offline.log`。36 槽 75c0ad0 独立评审另核验本轮工具 ID、checkpoint 操作数和发布来源。

| ID | Severity | Requirement | Decision | Required evidence | Status |
|---|---|---|---|---|---|
| F-05 | High | REQ-002/003 | accepted | 条件边不能提交 reducer 更新；需用实际写节点的图回放验证改写与终态之间的来源。 | open |
| F-06 | Medium | REQ-003 | accepted | 点名文件精确归属、近名文档反例、多义及新一轮撤回。 | open |
