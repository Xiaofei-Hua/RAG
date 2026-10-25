# Review Tracking

v2经独立critic/defender复审允许编码，实施与真实门槛pending，不批准默认启用。

| ID | Severity | Decision | Design | Implementation | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|
| F-01 | High | accepted | 冻结实例策略/预算，缓存含实际cap，与工厂同源 | pending | 8→4096→4096 HTTP/HTTP/cache | sync/async策略预算回归 | design resolved |
| F-02 | Medium | accepted | A→T兼容独立于T/TJ；Fast若启预算另验 | pending | frozen NLI/QA manifests | 真实控制与QA | design resolved |
| D-01 | Medium | accepted | 固定长计数/length+usage与QA协议 | docs | exact protocol | 预算正负控、36QA | design resolved |
| D-02 | Medium | accepted | LLMJudge实例作用范围与在线资格分开 | pending | 离线默认false | 不宣称未测任务通过 | design resolved |
