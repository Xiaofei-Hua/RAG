# Local Validation

## Red and Green
原业务代码上11项有效unit红（G2 golden三入口、已拒参数fallback成功/失败、长度fallback、普通错误、并发）＋2项有效API红（red-api.log）。最初API fixture误用unknown构造参数、最初取消测试没有建立RequestBudget，其失败均不作机制反证，原记录保留。前者改judged=0后得到有效API红；后者改真实RequestBudget到期，作为既有取消/期限契约的绿色保留性回归。没有为了测试修改业务降级规则。

定向10文件 **348 passed / 1既有jieba warning /25.05s**，含旧Fast各开关golden及实际HTTP、ComparisonPlan三入口、Deep完整G2 golden与API检查后发布、PII和未知核验。Ruff check/format全部通过。

## Required Matrix
带正确uv PATH执行 uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q --tb=short：**2542 passed,6 skipped,3 warnings in252.67s**。第三方jieba/SWIG警告及进程退出时SWIG提示保留，命令exit0。无前端改动，不增加Playwright范围。

完整日志见local-validation.tar.gz。独立实施critic/defender均0新findings；F-01实际400仅首个SDK带none，局部LC去none且各入口预算保持，普通/长度失败、未来正常链及到期请求均有永久回归。真实全链路质量与性能尚待协议执行；默认false。
