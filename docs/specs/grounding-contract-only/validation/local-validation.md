# Local Validation

新启动器不存在时test_contract_only_probe收集ModuleNotFoundError（红）。实现后 `uv run --frozen --no-sync python -m pytest tests/integration/test_contract_only_probe.py tests/integration/test_grounding_batch_contract_probe.py -q`：5 passed, 3.91s（绿）。在无模型监听的rag-tests-20261106 namespace、api embedding与临时目录运行。

新两例通过真实LLMJudge+httpx.MockTransport检查K0/K1实际序列化：两臂都保留max_completion_tokens4096、没有reasoning_effort或max_tokens；K0完整payload与本次原真实收据逐字段相同，K1仅按原single因子加schema/指令；环境仅single旗标不同。另三例复用既有group_result完整声明/context无标签、None与超过16上限保持未知的直接契约。Ruff check/format通过，不为冷启动器重复生产全矩阵。
