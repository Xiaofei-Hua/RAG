# Tracking

| ID | Severity | Requirement | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-002/003 | defended-with-alternative: 沿既有SDK→LC一次降级，已拒none只影响当前局部chain，取消新SDK中间重试 | 5bd13f8 | 348定向＋2542完整矩阵通过，validation/local-validation.md | tests/unit/test_deep_shared_generation.py::test_rejected_sdk_option_is_not_reintroduced_by_fallback；test_length_retry_rejection_uses_the_same_local_fallback | closed |

critic与defender已独立同意替代设计，并完成实施复核；修复提交、实际请求验证与永久回归已齐，F-01闭环。资格同时核实际endpoint与实际用到的builtin模板；构造失败连同none撤回。此处无Critical，实施后用真实请求序列和预算证据闭环High，不增加新模型调用门禁。
