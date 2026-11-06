# Local Validation

## Red and Green
新增19条定向契约检查：实现前9 failed/10 passed；实现后首次89 passed/1 golden失败（换行转义），修正后judge budget+batch共90 passed。
新增进程内JSON/SSE四项：组合矩阵174 passed/4夹具失败（测试分隔符字面换行）；修正后四项全部通过，4 passed/84 deselected。
旧batch prompt与修复前源码表达式逐字golden对照；新schema/ID/理由/局部绑定、坏profile/HTTP/绑定/解析None、单条尾批及旧取消/16上限分母覆盖。

## Backend Matrix
命令：uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q --tb=short --show-capture=no
无模型listener的rag-tests-20261106执行，EMBEDDING_PROVIDER=api；日志matrix-initial.log。
初次2717 passed / 2 failed / 6 skipped / 3已有warnings，143.46s。
两fail均test_control_call_policy隐含CONTROL=false，却继承已授权本机true默认；只在这两关闭场景显式monkeypatch false，业务代码不变。外部CONTROL=true下复验完整文件43 passed，2.17s。原失败保留，未把初次全量说成全绿；原矩阵通过项与该43项复验共同覆盖全部矩阵，独立双方接受无需重复全量。
命令：CONTROL_LLM_NO_THINK_ENABLED=true uv run --frozen --no-sync pytest tests/unit/test_control_call_policy.py -q --tb=short --show-capture=no

## Cold Tool
tests/integration/test_grounding_batch_contract_probe.py：3 passed，1.55s。模拟20条完整数据转发及54正常调用计数，无标签入模；超16与不可用None保持。
Ruff检查和格式化通过。无前端改动，无Playwright需求。独立实施critic/defender均0代码findings。

## Release Boundary
代码默认false，不授任何真实质量/延迟资格。冷协议与工具冻结后单独真实对照；不改变本机CONTROL或其他开关。

## Original Workspace Integration
原工作区合入至8cb29f5后，外层CONTROL=true条件下定向核验新契约及两项隔离回归：25 passed, 187 deselected, 5.16s。用户原未提交改动保留；这不是重跑全量矩阵。
