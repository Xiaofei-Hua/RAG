# Validation Results

## Model Default — Red / Green

2026-10-25，设计与独立v2评审完成后编码。

- Red: uv run --frozen --no-sync python -m pytest tests/unit/test_model_config.py::test_unconfigured_model_defaults_to_qwen35 -q，1 failed（默认仍为14B的断言失败）。首次隔离环境缺native sparse关闭配置，已修正后重跑，仅后一次是有效红证据。
- Green: uv run --frozen --no-sync python -m pytest tests/unit/test_model_config.py tests/unit/test_control_call_policy.py tests/e2e/test_control_policy_e2e.py -q，62 passed / 9.19s。
- Ruff format：9文件检查，1格式化；完整检查在真实计时后。
- 本机.env只更改LLM_MODEL；服务尚未重启。历史技术报告已标明14B基线，不将其表格改成新9B成绩。
- 所有优化默认false。真实兼容与多轮对照待执行。
