# Local Validation

## Red and Green
先新增真实六输出golden、单元及JSON/SSE测试，再实现30行在线过滤。red.log记录22 failed /23 passed：17个单元行为失败＋4个API行为失败；另1项故障注入因新helper不存在失败，只作为新增接缝，不能当成旧行为复现。green.log中同一故障注入验证异常回旧拆分。
定向命令：uv run --frozen --no-sync pytest tests/unit/test_grounding_structural_headings.py tests/unit/test_grounding_guardrail.py tests/unit/test_batched_grounding.py tests/unit/test_grounding_source_context.py tests/unit/test_grounding_ab_controls.py tests/e2e/test_answer_publication_api.py -q --tb=short
结果166 passed /17.06s。

## Matrix
uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q --tb=short
2587 passed、6 skipped、3既有Swig/jieba warnings，270.07s，exit0。工具PATH正确；无真实模型计时与本矩阵并行。无前端改动，不跑Playwright。
Ruff check和format --check均通过，范围为本次四个Python源/测试文件。

## Limits and Golden Diff
六份actual D1生成正文逐字存入golden，原47声明仅去11纯标签，余36逐字/顺序不变。含事实/否定/条件/来源/未知标题仍核验；上限外事实unknown、仅标题None、故障回退与默认关闭均验证。
mock模型只验证输入/收据/发布契约，不授真实质量。真实QA v2冻结后独立对照；旧v1失败仍完整保留。所有新flags默认false，用户AGENTS.md未暂存。
