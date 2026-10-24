# Tracking

## Design Gate

2026-10-25：critic和defender独立并行评审v1/v2后均允许进入编码；v1的结构化绑定、参数归因、Fast范围测量问题已由v2设计处置。下表状态仅为设计接受，尚不冒称实现闭环。

| Finding | Severity | Requirements | Decision | Design | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 Structured binding | High | REQ-003/004/008 | accepted | v2 Review revisions | pending | pending | pending | design-accepted |
| F-02 Token limit attribution | High | REQ-005/007 | accepted | v2 Stage B / Review revisions | pending | pending | pending | design-accepted |
| F-03 Fast measurement scope | High | REQ-007/008 | accepted | v2 Validation / Review revisions | pending | pending | pending | design-accepted |

critic/defender正式报告已落盘，三项均accepted、v2可进入编码。所有默认实验关闭；不提前声明质量或性能收益。
