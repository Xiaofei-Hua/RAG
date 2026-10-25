# Validation Results

## Model Default — Red / Green

2026-10-25，设计与独立v2评审完成后编码。

- Red: uv run --frozen --no-sync python -m pytest tests/unit/test_model_config.py::test_unconfigured_model_defaults_to_qwen35 -q，1 failed（默认仍为14B的断言失败）。首次隔离环境缺native sparse关闭配置，已修正后重跑，仅后一次是有效红证据。
- Green: uv run --frozen --no-sync python -m pytest tests/unit/test_model_config.py tests/unit/test_control_call_policy.py tests/e2e/test_control_policy_e2e.py -q，62 passed / 9.19s。
- Ruff format：9文件检查，1格式化；完整检查在真实计时后。
- 本机.env只更改LLM_MODEL；服务尚未重启。历史技术报告已标明14B基线，不将其表格改成新9B成绩。
- 所有优化默认false。真实兼容与多轮对照待执行。

## Compatibility and Setup

开发四格共24次：14A完整6/6；14F完整5/6（比较缺关系）；9A四题有有效答案、一题180秒预算终态、一题HTTP200流内sse_error；9F完整6/6、正文引用6/6。9A保留为有效迁移失败，9F不授权9A默认运行态。

独立兼容：intent7/8，grade6/6；intent/details的HTTP200为stop但content空，应用confidence=None/force_rag=true，未计成功。Thinking单题受检正文和来源正确，160.289秒；7次物理HTTP，judge两项操作并行从39.78秒至58.53/160.28秒（后一项失败），最终judged1/unknown1/coverage0.5/degraded。原始同题9A/F重放各1次，均200/stop/正文正确；A有5024字符reasoning，F无reasoning字段，观察符合本机关闭思考，不能推断隐藏计算为零。

首次main-p1-A14的c1/c4均在并发入库准备失败，无预热、无正式模型问答；36条unmeasured占位保留，与正式216次分开。v4只串行化隔离runtime的入库及清理，每份等待existing identity屏障，正式问答仍c1/c4。

Red: uv run --frozen --no-sync python -m pytest tests/unit/test_acceptance_contracts.py -q -k 'fixture_ingestion_waits or setup_lock_includes' → 4 failed（旧实现过早第二次上传、缺完整调用锁）。
Green: uv run --frozen --no-sync python -m pytest tests/unit/test_acceptance_contracts.py tests/unit/test_control_call_policy.py tests/unit/test_control_experiment.py tests/e2e/test_control_policy_e2e.py -q → 100 passed / 9.72s。新增200空content+reasoning的sync/async永久回归均保留None/保守RAG。
