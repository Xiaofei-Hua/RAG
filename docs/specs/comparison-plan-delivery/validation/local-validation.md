# Local Validation

- 有效红：新功能19单元 + 5入口候选断言失败；5入口原路径通过。24 failed, 5 passed；实现前日志red.log。
- 首绿29 passed；补PII/取消/并发/request_cost和0次get_llm验证后，相关比较/提示/五入口全部197 passed (5.23s)，1既有jieba warning。
- 全后端矩阵：uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q --tb=short。结果7 failed, 2511 passed, 6 skipped, 3既有第三方warnings (346.25s)。7失败全部是test_ci_dependency_routing子进程找不到uv；主命令虽绝对路径，启动器遗漏子进程PATH。
- 只修正验证启动PATH=/home/outsiderzz/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin，未改业务/测试，定向重跑受影响整个test_ci_dependency_routing.py：16 passed (7.32s)。这是全矩阵加受影响项重验闭环，不冒称原单次全绿，不为换报告重复其余已通过2511项。
- Ruff check/format --check五个改动Python文件均通过。无前端改变，无Playwright需求。
- F01实际loaded general正控和custom prompt负控通过；F02真实_prepare_documents 4000截断负控、丢块/重排回退通过；同步/异步/流/SSE/JSON零模型、保留引用/换算/检查/None、持久化一致均通过。
- golden新增完整中英有据比较正文，既有numeric golden/prompt无改动。全部env默认false，用户AGENTS.md未暂存。真实模型与未揭示留出尚未运行，不提前授默认或3/4资格。

完整原始红/首绿/定向绿/矩阵失败/PATH重验/Ruff均在local-validation.tar.gz。
