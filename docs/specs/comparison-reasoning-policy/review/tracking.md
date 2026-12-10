# Tracking

| Finding | Decision | Change | Verification | Regression | Status |
|---|---|---|---|---|---|
| F-01 Medium E3 message target | accepted | pilot.actual_e3_payloads from actual v3 r1 E3 | mock full wire equal, both arms | test_comparison_mode_probe_preserves_actual_e3_wire | verified |
| F-02 Medium incomplete denominator | accepted | each case requires 3 valid checked bodies in each arm before ratio | frozen design/protocol + missing-slot test | test_mode_cost_requires_complete_same_run_observations | verified |

双独立评审无Critical/High；临时probe两臂完整HTTP对照与已有观察器13 passed。初次mock暴露同进程旧E2失败测试污染profile，已隔离该测试的profile字典后13绿；真实各臂仍独立进程。尚未调用真实模型，不授予质量或默认资格。

最终临时测量测试14 passed/2.05s，新增完整三对/缺失值/严格>2边界回归。真实仍未执行。
