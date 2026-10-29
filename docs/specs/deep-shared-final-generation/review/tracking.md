# Tracking

| ID | Severity | Requirement | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-002/003 | defended-with-alternative: 沿既有SDK→LC一次降级，已拒none只影响当前局部chain，取消新SDK中间重试 | pending implementation | pending wire red/green | pending SDK400→LC成功/失败 | defended-with-alternative |

critic与defender已独立同意替代设计，不将未实现项提前closed。资格同时核实际endpoint与实际用到的builtin模板；构造失败连同none撤回。此处无Critical，实施后用真实请求序列和预算证据闭环High，不增加新模型调用门禁。
