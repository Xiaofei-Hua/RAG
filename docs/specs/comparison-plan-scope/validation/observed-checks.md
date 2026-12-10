# Observed Targeted Checks
主线程实际执行记录摘要；本文件不是逐字pytest原始日志。
使用uv run --frozen --no-sync、EMBEDDING_PROVIDER=api，在无模型服务的rag-tests-20261106 namespace执行。
1. 新增4个unit回归、业务代码未变：pytest tests/unit/test_typed_comparison.py::test_ambiguous_or_higher_priority_routes_unchanged -q --tb=short → 4 failed,8 passed。差异为原facets被两对象facets替代，以及英文原query_type/预算被更改。四个真实失效形状均红。
2. 最小修复后：pytest tests/unit/test_typed_comparison.py tests/unit/test_comparison_supported_selection.py tests/unit/test_supported_comparison_control.py -q --tb=short →123 passed,1既有jieba warning。
3. API新夹具最初从Retriever子调用读取plan，错误地把已拆分facets=()的子计划等同完整计划，4 failed,15 passed；这是夹具错误，不计为产品红。
4. 夹具改为实际共享workflow调用的RecordingPlanner后：pytest tests/e2e/test_fast_record_answer.py::test_partial_comparison_keeps_original_request_plan -q --tb=short →4 passed。2语言×JSON/SSE，实际保留完整原计划、原用户问题、空证据终态和confidence=None。
完整矩阵与ruff输出另存日志；两份独立实现评审无新增阻断。
