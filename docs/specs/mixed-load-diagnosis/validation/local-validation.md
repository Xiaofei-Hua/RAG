# Local Validation

新工具尚不存在时，test_mixed_load_probe.py收集ModuleNotFoundError（红）。实现后5个工具契约用例与相关transport observer共16 passed, 20 deselected, 1.68s（绿）。Ruff check自动仅修1个import排序，format2文件；代码只在临时tests/integration，首调用前归档。

Command: `uv run --frozen --no-sync python -m pytest tests/integration/test_mixed_load_probe.py tests/integration/test_qa_transport_probe.py -q -k 'mixed_load or sync_stream or async_stream or json_body or concurrent_responses or native_warmup or qa_observer'`。在无模型监听的rag-tests-20261106 namespace、EMBEDDING_PROVIDER=api与临时目录运行。覆盖模式/独立到达、真实交叠时固定30秒计划、通知TTFT不当有效正文、环境失败不补跑、完整17语料和配置、HTTP收据配对与取消。

首次意外跑整个历史test_qa_transport_probe.py：28 passed, 6 failed, 1 warning, 4.55s。6项为test_comparison_mode_probe_preserves_actual_e3_wire[E3/E3T/E4/E5]、test_frozen_e5_original_actual_payloads_and_weak_cases[E5/E6]，旧实验冻结prompt期望与随后已合入的现行prompt不一致。这些旧实验runner未被新mixed工具调用，也未改写历史golden来制造通过。新工具3项当时已通过；后续只跑直接相关观察器范围，以上失败原样记录，不将初次结果称全部通过。不为冷工具更改重跑完整后端矩阵。

实现评审指出初始监听失败未留槽及固定到达从唤醒重计两处冷工具问题。新增定向回归先2 failed；最小修复后同一相关范围17 passed, 20 deselected, 1.69s，Ruff check通过。受控时钟从deep启动后已过3秒只再等27秒；ConnectError保留四场None且还原工具替换。
