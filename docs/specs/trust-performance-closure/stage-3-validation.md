# Stage 3 Validation

## Evidence

执行位置 `/home/outsiderzz/Projects/RAG`，均为 `uv run --frozen --no-sync pytest ... -q`，完整输出保留在 `/tmp/`。后端测试使用隔离 fake，不代表真实模型性能。

| Log | Scope | Result |
|---|---|---|
| `rag-closure-stage3a-red.log` | request budget、scope、终态短路、新请求重置 | 9 failed |
| `rag-closure-stage3b-red.log` | 接入、缓存关闭、真实 rewrite 图 | 4 failed / 13 passed；其中 intent 用例构造参数随后修正 |
| `rag-closure-stage3-general-red.log` | 普通聊天 PII、费用、中途草稿 | 3 failed |
| `rag-closure-stage3-expanded.log` | budget/publication/harness/conversational/retrieval/judge/前两阶段 | 288 passed |
| `rag-closure-stage3-review-red.log` | intent 未知、Fast 旧路径与 receipt | 4 failed |
| `rag-closure-stage3-confidence-red.log` | 期限后旧草稿置信度 | 1 failed |
| `rag-closure-stage3-deadline-red.log` | worker 等待、最后发布、首正文计时 | 4 failed |
| `rag-closure-stage3-entry-red.log` | MCP 检索阻塞、锁取消边界 | 2 failed |
| `rag-closure-stage3-entry-green.log` | request_budget + answer_publication_api | 52 passed，无 warnings |
| `rag-closure-stage3-full-matrix.log` | `tests/unit/ tests/e2e/` | 1651 passed / 12 failed / 6 skipped / 3 第三方 warnings |
| `rag-closure-stage3-matrix-repair.log` | 完整矩阵失败文件复验 | 72 passed，无 warnings |

完整矩阵的 7 项依赖安装测试失败由 shell PATH 缺少 uv 引起；只在测试进程环境补 `/home/outsiderzz/.local/bin` 后恢复，没有修改依赖安装实现。其余失败定位为新成本字段的纯函数/输入别名污染和旧契约断言：无 scope 时不注入 None，返回成本用浅拷贝避免修改 graph 输入；原异步图测试新增成本检查，普通聊天去思考标签测试允许已启用的安全提示。最后一行复验命令为 `uv run --frozen --no-sync pytest tests/unit/test_ci_dependency_routing.py tests/unit/test_shared_state.py tests/unit/test_retrieval_optimization.py tests/e2e/test_frontend_contract_hardening.py -q`。

## Limits

完整矩阵首次失败不能记录成全绿；最终全量复跑与独立实现收尾评审归 Stage 6。当前阶段尚无修复 commit，不将 tracking 标为 closed。`server_ready` 计时不含网络，工作单位不包括 SDK 内部重试、embedding 批次或服务端队列；真实模型基线留在 Stage 6。
