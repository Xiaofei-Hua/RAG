# Tracking

## Finding

| ID | Severity | Location | Symptom | Root cause | Fix | Verification | Permanent regression | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HB-01 | Medium | focused_backend.parse_load host model predicate | 真实34/34加载预热成功后误拒，正式0/15 | CPU前缀不能识别CUDA_Host主机模型 | 本提交精确允许CUDA_Host且限定kind=model | 红1 failed/25 passed；绿43 passed；完整1657 passed/9 skipped/3 warnings，exit0 | test_real_cuda_host_model_is_host_memory的完整日志正控及删除host model负控 | closed；新加载及30案验证完成 |

## Evidence

日志位于`data/phm_system_eval/thinking-context-v1/backend-v034/`：`host-buffer-red.log`、`host-buffer-green.log`、`host-buffer-full-matrix.log`。定向命令为`uv run --frozen --no-sync pytest tests/unit/test_phm_backend_load_gate.py tests/e2e/test_qwen35_focused_defender_e2e.py -q`；完整命令为`uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q`，共同使用禁dotenv、离线模型及loopback无服务的环境。

完整矩阵耗时107.59秒。随后ruff 0.16.4只合并布尔表达式为一行；`host-buffer-format.json`确认两文件AST不变及check/format-check通过。完整原日志parser重放保存于`host-buffer-parser-replay.json`，明确不构成当前新实例的加载证明。永久fixture的15行字节与完整原文SHA/行号单独保存。

设计和实现分别由独立critic/defender审查；剩余新增C/H为0。原失败0/15、fatal null及自动cleanup false保持，人工身份清理独立归档。补充登记后新加载与30案已完成，上层F-03由真实证据闭合；模型质量验收仍未通过。原冻结任务/本表版本的SHA和字节保留于host-buffer-amendment-snapshot。结果双独立审查见phm-thinking-context/review/backend-results-{critic,defender}.md。
