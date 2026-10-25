# Review Tracking

## Pre-implementation Gate

critic与defender分别独立审阅设计；v2接受F-01/F-02，补充真实兼容与原始响应观察计划。设计问题的修订不冒充真实测试已通过，以下验证项在交付前保持门禁。无Critical。

| Finding | Severity | Requirement | Decision | Design | Commit | Validation | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001/005/008 | accepted | v2 Stage 1 | pending | 新9B control A + Thinking检索工具闭环，待执行 | tests/unit/test_model_config.py、test_control_call_policy.py；tests/e2e/test_control_policy_e2e.py，待扩展 | accepted-by-defender; validation pending |
| F-02 | Medium | REQ-005 | accepted | v2 Stage 1 / Validation | pending | 同题A/F原始响应、物理尝试数与执行状态分开，待执行 | 复用capture_hooks及现有请求捕获回归；冷路径观测不改变在线逻辑 | accepted-by-defender; validation pending |

## Scope

新模型迁移与Fast候选是两个独立因素。主试验216次，无论开发门槛通过与否均完成留出诊断；失败不推广，所有优化默认false。第3/4步本轮只定义继续条件。

## v3 Review

critic/defender在留出调用之前独立同意改为14A/9F的部署组合对照，补14F开发六题，保留9A有效失败，跳过C/R/CR。两位评审均人工复核9F六题完整且引用支持。完整裁决在计时结束后归档。

新增交付边界：9F通过不能批准9A默认运行态；当前请求4096不能冒称有效cap4096。主试验通过后才可进行精确默认配置启用的独立设计/回归，否则不部署已知失败组合。F-01/F-02的真实验证仍pending。

## v4 Setup Boundary

原主试验准备失败已保留，0实际模型问答；36条unmeasured占位不算模型0分。critic发现indexed发布早于finally close，因此串行状态轮询需加隔离runtime完整调用锁及最后identity屏障。defender认可准备调整与原记录分开，不改变题目/提示/问答并发。正式红绿与模型重启待执行。
