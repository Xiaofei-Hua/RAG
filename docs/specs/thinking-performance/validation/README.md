# Validation Evidence

## Final Artifacts

- `public-baseline-dev.json`：48 题开发基线，原始响应/receipt 离线统一按最终评分口径重算。
- `public-holdout.json`：保留 B1 后的 16 题留出结果，仍是英文边界修复前路由。
- `baseline-operation-summary.json`：开发基线的阶段条件墙钟汇总，不能相加或替代总体耗时。
- `baseline-provider-snapshot.json`：基线期间的 GPU / 模型驻留快照，不是全时段资源统计。
- `native-replay.json`：24 次代表性原生调用，与线上四并发分开解释。
- `grounding-ab.json`：B1/B2/B4 各 16 次测量、32 唯一控制声明重复两次；完整质量与速度门槛。
- `final-python.log` / `final-lint.log`：本轮最后一次完整离线矩阵与本轮 Python 文件 lint。

## Red and Green

| Change | Initial evidence | Passing evidence |
|---|---|---|
| Public bundle / metrics | `public-qa-red.log` (missing module) | `public-qa-green.log` |
| Runtime scope / receipts | `public-runtime-red.log` | `public-runtime-green-v2.log` |
| Numeric CMRC gold | `public-numeric-red.log` | `public-numeric-green.log` |
| Refusal / scope scoring | `public-scoring-red.log` | `public-scoring-green.log` |
| Planned strata denominator | `public-report-red.log` | `public-report-green.log` |
| Missing grounding denominator | `public-coverage-red.log` (missing function) | `public-coverage-green.log` (9 passed) |
| Multilingual supplemental inclusion | `public-inclusion-red.log` (reproduced missed answer) | `public-inclusion-green.log` (12 passed, including scope E2E) |
| Request profiling | `profile-red.log` | `profile-green.log`, `profile-http-green.log` |
| Native timing conversion | `native-profile-red.log` | `native-profile-green.log` |
| Batch protocol / budgets | `batch-red.log` | `batch-regression-green.log` (63 passed), `batch-e2e-green.log` (4 passed) |
| Control position / order | `batch-controls-red-replay.log` | `batch-controls-green-v2.log` (2 passed) |

`public-runtime-green.log` 与 `batch-controls-green.log` 是保留的中间失败日志，名称不代表通过。初始缺模块/函数的红测试是契约尚未实现的证据，不冒称为现有业务缺陷复现。英文词内误判的行为红绿日志位于 `../../english-intent-boundaries/validation/`。

`public-baseline-dev.log` 为数字 gold 修复前、尚未测量即终止的摄入尝试；真正开发基线为 `public-baseline-dev-v2.log`。未重新调用模型修正评分，只从保存的响应与 receipt 重算。`delivery-python.log` 属于此前 1842 项组合基线，不替代本轮最终矩阵。

首次完整矩阵 `final-python-env-failure.log` 为 1878 passed / 7 failed：七项均因测试子进程 PATH 缺少 uv 而 FileNotFoundError。补入 `/home/outsiderzz/.local/bin` 后重跑同一矩阵，`final-python-pre-inclusion.log` 为 1885 passed / 6 skipped / 3 warnings，147.37 秒。六项跳过均要求显式真实 Ollama opt-in；三条依赖弃用警告与此前组合基线一致，另有解释器退出时 SWIG 弃用提示。没有修改测试绕过这七项。

包含率修复后的首次完整补跑 `final-python-inclusion-interrupted.log` 在执行会话中断后停于 57%，没有完成结果，不能计为通过。重新完成相同矩阵后，最终 `final-python.log` 为 **1886 passed / 6 skipped / 3 warnings，147.42 秒**，`final-python-exit.txt` 为 0；最终结果包含新增中英混合包含率回归。

归档文本日志仅整理了行尾空白以符合仓库格式；退出状态、断言、计数与诊断内容保持原样。原始模型响应 JSON 不作该整理。
