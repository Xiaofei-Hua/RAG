# Local Validation

## Scope and Results

新增纯来源身份核对、实际kept元数据传递、原声明计数及失败降级。P3提示恢复P1。真实质量资格仍待新协议，不默认开启。

| Stage | Result |
|---|---|
| New unit red | 22 failed |
| JSON/SSE red | 4 failed |
| Related final green | 206 passed, 18.14s |
| Stable unit + in-process E2E | 2453 passed, 6 skipped, 3 warnings, 343.18s |
| NLI observation red → green | 2 failed → 24 passed |
| Real QA positional call red → green | 1 failed TypeError → 1 passed through original preparation-failure branch |
| Protocol options red → green | 2 failed → 26 transport tests passed, 3.34s |
| Ruff check | passed |

完整矩阵保留既有Swig/jieba警告。测试未包含正式留出/模型质量调用；旧矩阵个别既有测试触及本机模型，与随后计时实验分开，正式前卸载其驻留。没有前端改动。

## Commands

在/home/outsiderzz/Projects/RAG执行；PATH含/home/outsiderzz/.local/bin，uv均使用--frozen --no-sync，未变锁文件。

```bash
uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ -q
uv run --frozen --no-sync pytest tests/unit/test_source_mapping.py tests/e2e/test_answer_publication_api.py tests/unit/test_judge_budget_policy.py tests/unit/*grounding*.py -q
uv run --frozen --no-sync pytest tests/integration/test_qa_transport_probe.py -q
uv run --frozen --no-sync /home/outsiderzz/.cache/uv/archive-v0/p0erjTH133Gu5WXk/bin/ruff check agent/guardrails/source_mapping.py agent/guardrails/grounding_guardrail.py agent/skills/generate/skill.py core/prompts/domain_profile.py scripts/control_call_options.py tests/unit/test_source_mapping.py tests/e2e/test_answer_publication_api.py tests/integration/run_judge_policy_probe.py tests/integration/run_thinking_qa_probe.py tests/integration/test_qa_transport_probe.py
```

定向206项执行组合以实际green日志为准。临时探针完整源文件和红绿日志归档local-validation.tar.gz；不会把一次性探针作为业务模块提交。QA观察器先前只测keyword调用，未覆盖原controller位置调用，新增真实位置调用复现并修复，旧绿不冒称已覆盖该契约。
