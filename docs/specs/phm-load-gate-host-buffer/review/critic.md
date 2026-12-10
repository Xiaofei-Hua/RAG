# Critic Report — Host Model Buffer Label

**Review target**: 本目录 `requirements.md`、`design.md`、`tasks.md`；当前 `focused_backend.parse_load`、既有加载门禁测试及首次真实 0.34 加载记录。
**Review date**: 2026-09-15。
**Review mode**: 冷路径测量门禁的有界设计审查。
**Method**: 只读源码、设计和原始日志，没有运行解析器、测试、模型、服务或下载；只写本报告。

## Summary

- 新增 Critical / High：**0 / 0**。
- **允许进入红绿实现**。将主机 model 判断精确增加 `CUDA_Host` 是已定位误拒绝的最小修复；不需要通用设备归类或其他判定扩展。
- 本结论是设计准入，未提前确认实现、回归通过、新加载或正式 30 案结果。

## Evidence and Scope

当前 [parse_load](</home/outsiderzz/Projects/PHM-integration/RAG/scripts/model_capacity/focused_backend.py:64>) 的主机 model 条件只接受设备名前缀 `CPU`。实际 [server.log](</home/outsiderzz/Projects/PHM-integration/RAG/data/phm_system_eval/thinking-context-v1/backend-v034/execution-local-cache-v1/server.log:226>) 报告：

- `offloaded 34/34 layers to GPU`。
- `CUDA0 model` 为 4717.38 MiB，`CUDA_Host model` 为 545.62 MiB。
- 单序列、`n_ctx=n_ctx_seq=65536`、flash attention enabled。
- `CUDA0 KV` 为 2048 MiB，K/V 均 f16；`CUDA0 compute` 为 608.06 MiB，`CUDA_Host compute` 为 320.07 MiB。

完整日志 SHA 为 `1f4793d2059d4e0f5320263679453eba84e03fef8d0ee0a5fe49fd3729946398`。从这些原始字段与现有条件可直接确认：主机模型缓冲区实际存在，但 CPU 前缀判定不识别该标签。预热 READY 不能绕过这个门禁；也不能把这次拒绝解释成模型正式题失败。

**praise (non-blocking)**: 修订仅在 `kind == model` 内接受精确 `device == CUDA_Host`，保留实际标签和大小、`physical_gpu_fraction=None`。它没有把主机缓冲区改名为 CUDA0，也没有将层数全 offload 等同于全部物理权重驻 GPU。

GPU model/KV/compute、全层数、上下文、KV 类型、非 GPU KV 拒绝、当前 daemon/load 身份及日志归属均保持原契约。该设计不改变业务热路径、shared_state、模型请求、语料或 grader，不引入新的 C/H 边界。

## Implementation Admission Conditions

1. 永久 fixture 从这份已保存真实日志抽取原始加载行，保留来源 SHA 和行号；先证明旧判定拒绝真实 `CUDA_Host model`，再让最小修复通过。既有 `CPU_Mapped model` 正控仍须通过，返回证据保留真实设备名称、545.62 MiB 和物理比例 null。
2. 删除唯一 host model 行后必须拒绝，即使 `CUDA_Host compute`、`CUDA_Host output` 和全部 GPU 指标仍在；不能通过放宽为任意 host buffer 使负例转绿。
3. 既有身份、旧日志、缺 GPU model/KV/compute、部分 offload、错误上下文/KV 及进程内 E2E 继续通过。该项是原要求中的回归门禁，不要求扩大修改边界。
4. 原 `fatal.json`、0/15 completed、15 项 not_executed、`unload_confirmed=false` 和 `daemon stopped=false` 都保持原字节；手动清理成功回执独立保存。修复后的补充登记记录代码/fixture/commit SHA，再从新身份与新加载日志验证，保持原 30 案题目、顺序、采样和预算。

已读原始 completion 与清理记录，设计上述保留方式与现状一致。失败预热没有正式题答案，不应重复计入正式质量分母，也不能在修后覆盖成原门禁当时通过。

## Decision

设计可实施，新增 C/H 为 0。完成上述红绿和原有门禁验证后，按新登记恢复真实加载；本报告不替代实现复核，也不把尚未执行的正式题标为成功。
