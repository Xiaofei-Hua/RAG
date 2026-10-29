# Local Validation

## Outcome

辅助模块与原Fast入口/实际HTTP集成均已通过。默认false；真实模型质量和性能尚未验收。两位独立实施评审确认当前无未缓解Critical/High，三项发现的永久回归已落盘。

## Red and Green

- 初始纯函数/缓存/golden红28失败，实施后相关102通过。
- 进程内E2E测试流分隔符书写错误7失败保留，修正fixture后10通过，覆盖sync/async/stream/JSON/SSE及off/on。
- 独立评审边界红5失败1正控；最终连同分号/换行/句点续列及完整复合单位共49通过（3.36s）。修订中的转义失败记录也保留。
- 临时真实模型探针E4红1失败2正控，接生产_prompt_values后18通过（2.15s），保持E3/E3T原actual wire。

## Matrix and Commands

所有命令在仓库根通过uv run --frozen --no-sync执行。

pytest tests/unit/ tests/e2e/ tests/perf/ -q：2418 passed、7 failed、6 skipped、3 warnings，356.15s。7个失败均为CI依赖测试子进程PATH中找不到uv，非产品断言失败。增加本次进程PATH后仅重跑pytest tests/unit/test_ci_dependency_routing.py -q：16 passed，7.41s；原矩阵其余通过结果保留，不为过滤重跑全量。合并覆盖2425个通过用例，6跳过。

pytest tests/unit/test_numeric_comparison.py tests/e2e/test_numeric_comparison_api.py -q：49 passed。
pytest tests/integration/test_qa_transport_probe.py -q：18 passed。
Ruff check及format --check覆盖新增helper、Fast、profile、control选项及两份永久测试，均通过。没有前端变更，Playwright不适用。

现存完整矩阵仍触发4次旧服务请求（其中一次HTTP500后重试）；单独保留日志，不计正式样本或预热。新增测试均使用MockTransport。完整失败/成功日志及临时probe快照见local-validation-v1.tar.gz。

## Cost Preparation

固定30输入中仅两条单位/工况比较适用，无按case ID白名单。热调用每题100次，最大P95=0.186ms；首次调用最大1.933ms略超1ms目标，保留不隐藏。全新进程单独导入及传递依赖1886.5ms，共用Fast模块本身冷导入1919.0ms；在Fast之后新增helper导入0.871ms。实际生成计时仍覆盖请求内首次辅助执行，最终收益由真实对照裁决。

新120首调用前冻结原30case/人工要求/适用结果及同运行时顺序，不授新留出或默认资格。
