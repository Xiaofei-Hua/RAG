# Local Validation

完整日志及本轮临时观察器代码见 local-validation.tar.gz；临时脚本不进入业务模块或作为永久功能提交。

| Command | Result |
|---|---|
| uv run --frozen --no-sync pytest tests/unit/test_numeric_comparison.py tests/e2e/test_numeric_comparison_api.py -q | 原五入口请求断言有效红；初次 golden 期望误写，单独作废后修正 |
| uv run --frozen --no-sync pytest tests/unit/test_numeric_comparison.py::test_conversion_attribution_prompt_golden -q | 修正完整 golden 后对旧生产规则有效红，1 failed |
| uv run --frozen --no-sync pytest tests/unit/test_numeric_comparison.py tests/unit/test_fast_compact_evidence.py tests/e2e/test_numeric_comparison_api.py tests/e2e/test_fast_record_answer.py tests/integration/test_qa_transport_probe.py -q | 99 passed、1 warning、5.12s |
| uv run --frozen --no-sync pytest tests/integration/test_qa_transport_probe.py -k 'frozen_e5_original or qa_frozen_p1' -vv --tb=short | E5/E6 参数化与 P1 共 3 passed |
| uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ -q | 2483 passed、6 skipped、3 warnings、270.96s |
| cached ruff check / ruff format --check core/prompts/domain_profile.py tests/unit/test_numeric_comparison.py tests/e2e/test_numeric_comparison_api.py | 全部通过，3 files already formatted |

Warning 为已有第三方 jieba/pkg_resources 和 SWIG 弃用项；未掩盖新增失败。无前端改动，不需新增 Playwright。真实模型尚未调用 E8，不以本地回归代替效果验收。
