# Tracking

双独立设计评审无Critical/High发现；归因、同版Deep可用性退步、实际槽数/每请求context与完整offload边界已纳入设计。

| Requirement | Evidence | State |
|---|---|---|
| REQ-001/003 | 同版本协议；实际capacity与原observer9项冷测试通过 | 双独立实现复核通过 |
| REQ-002 | 原ScenarioDispatch/effective_body_ms及原完整API复用 | 既有回归通过 |
| REQ-004 | 8API固定、两轮20%局部推进门槛、人工完整质量、None保留 | 待真实执行 |

| Finding | Severity | Resolution | Verification | State |
|---|---|---|---|---|
| F-EPC-01 | Medium | 精确控制器SIGTERM协作取消，原finally回收独立API组，45s宽限 | test_sigterm_cancels_controller_and_runs_owned_runtime_cleanup | verified-by-test，归档冻结待提交 |
| F-EPC-02 | Medium | 单场scenarios.error向外层传播，停止后续场景 | test_scene_failure_stops_next_engine_but_budget_notice_remains_an_observation | verified-by-test，归档冻结待提交 |

两条仅冷路径试验工具，无业务源码/默认变更；归档runner内包含修复与回归。无Critical/High待处理。真实API调用尚待冻结后执行。
