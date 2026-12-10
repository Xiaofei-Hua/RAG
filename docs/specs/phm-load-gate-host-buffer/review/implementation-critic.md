# Critic Report — Host Buffer Implementation

**Review date**: 2026-09-15。
**Scope**: `focused_backend.py` 的单谓词修复、加载门禁永久回归及真实日志 fixture；只读代码和已有证据，没有运行解析器、模型、服务或测试。只写本报告。

## Decision

新增 Critical / High：**0 / 0**。实现符合已批准的最小边界，回归证据可接受；最终 commit/SHA 补充登记和新身份加载仍须在恢复正式 30 案前完成，本报告不把历史日志解析通过当作当前模型加载成功。

## Implementation Boundary

当前 [条件](</home/outsiderzz/Projects/PHM-integration/RAG/scripts/model_capacity/focused_backend.py:65>) 仅将主机 model 的设备判断从 `startswith("CPU")` 增加精确 `== "CUDA_Host"`，且仍受 `kind == model` 约束。`CUDA_Host compute/output` 不能替代 host model，也没有新增模糊 CUDA 设备匹配。

GPU model/KV/compute、非 GPU KV 拒绝、全层数、65536 单序列、f16、flash attention、当前进程及日志身份门禁均未改变。返回的 host 设备标签和大小保持原值，`physical_gpu_fraction` 仍为 null；没有将全层 offload 夸成所有物理权重驻 GPU。

## Fixture and Regression Evidence

独立逐字核对 [fixture](</home/outsiderzz/Projects/PHM-integration/RAG/tests/fixtures/model_capacity/qwen35-v034-load.log>) 与 [来源记录](</home/outsiderzz/Projects/PHM-integration/RAG/tests/fixtures/model_capacity/qwen35-v034-load.source.json>)：15 行均等于原 server.log 所列行号的原始字节，源 SHA 和 fixture SHA 均匹配。包括真实 `CUDA_Host model 545.62 MiB`，也保留 host compute/output 和 CPU compute，未伪造一个 CPU model 行使测试通过。

[新增参数化回归](</home/outsiderzz/Projects/PHM-integration/RAG/tests/unit/test_phm_backend_load_gate.py:99>) 通过实际 `LoadGate.check()`，使用临时文件和受控进程身份：完整 fixture 要求 34/34、原 host 大小与物理比例 null；删除唯一 host model 行后，即使 compute/output 仍存在，也必须报 `cpu_model_buffer_evidence_missing`。既有 CPU_Mapped 正控及部分 offload、错误上下文/KV、缺 GPU 缓冲区、旧进程/旧日志等负控保留。

只读核验的主 Agent 执行证据：

- [Red](</home/outsiderzz/Projects/PHM-integration/RAG/data/phm_system_eval/thinking-context-v1/backend-v034/host-buffer-red.log>)：**1 failed / 25 passed**。唯一失败是完整真实 host 正控，被旧 CPU 前缀条件拒绝；缺 host 负控当时已通过。
- [Green](</home/outsiderzz/Projects/PHM-integration/RAG/data/phm_system_eval/thinking-context-v1/backend-v034/host-buffer-green.log>)：**43 passed**，包括主任务执行的既有 E2E 边界验证。
- [Full matrix](</home/outsiderzz/Projects/PHM-integration/RAG/data/phm_system_eval/thinking-context-v1/backend-v034/host-buffer-full-matrix.log>)：**1657 passed / 9 skipped / 3 warnings，107.59 秒**。本 reviewer 未重跑矩阵，也未把跳过项称为已覆盖。

矩阵后仅整理布尔表达式换行；[format 记录](</home/outsiderzz/Projects/PHM-integration/RAG/data/phm_system_eval/thinking-context-v1/backend-v034/host-buffer-format.json>) 保存两文件 AST 不变和 Ruff check/format-check exit 0。当前两文件 SHA 与该记录匹配，当前源码语义与本次已审单谓词一致。

## Remaining Execution Boundary

[完整历史日志重放](</home/outsiderzz/Projects/PHM-integration/RAG/data/phm_system_eval/thinking-context-v1/backend-v034/host-buffer-parser-replay.json>) 如实标记 `historical_log_parser_replay_only`、`new_owned_load_verified=false`。它进一步支持解析兼容性，不能替代新的 daemon/load/boot/argv/log 归属检查。

原零正式案、fatal、自动清理未确认与后续手动清理记录保持各自含义。完成最终代码和 fixture SHA 登记后，从新加载继续既定题目和预算即可；没有发现需扩大修改范围或重评既有模型成绩的 C/H。
