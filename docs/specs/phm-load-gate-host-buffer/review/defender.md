# Host Model Buffer — Defender Design Review

**Date**: 2026-09-15  
**Scope**: 本 feature 三段式、现有 `focused_backend.parse_load`、永久测试契约及 `backend-v034/execution-local-cache-v1` 的失败加载证据。  
**Method**: 独立静态阅读和原始日志/JSON/SHA 核验；未运行测试、模型或服务，未修改源码、测试及原始记录。

## Admission

**可进入限定的红→绿实现，剩余 Critical/High 设计阻断为 0。** 仅在主机 `model` 缓冲区存在性检查中增加精确设备名 `CUDA_Host`，是符合既有证据契约的最小修复。保留其 host 标签和数值，`physical_gpu_fraction` 继续为 null；不将全层 offload 等同于所有物理权重都在显存中。

此结论是设计准入，不能提前标记实现、回归矩阵、新加载或 30 案完成。

完成独立轮后已读本目录正式 `critic.md`。它没有新增需编号的 finding；所列同一误拒绝事实及四项实现条件与下述五步裁决一致，予以接受。双方没有用预热 READY 替代门禁，也没有提前确认修复后的结果。

## Independent Facts

`scripts/model_capacity/focused_backend.py:64–68` 要求主机 model 设备名以 `CPU` 开头；原测试 `CPU_Mapped` 可满足它。真实 `server.log:226–228` 则记录一次 `34/34` 全层 offload、`CUDA0 model=4717.38 MiB`、`CUDA_Host model=545.62 MiB`，没有 CPU 前缀的 model 缓冲区。故现有条件会拒绝这个实际已报告的 host model 缓冲区。

同一真实加载还记录单序列、65536 的 `n_ctx/n_ctx_seq`、flash attention enabled、CUDA0 KV 2048 MiB、f16 K/V、CUDA0 compute 608.06 MiB、CUDA_Host compute 320.07 MiB；后续还包含视觉部分的 CUDA0/CPU compute 行。设计中的 fixture 应保留本次完整加载相关原行，不只抽取有利的几行。完整原始日志 SHA 为 `1f4793d2059d4e0f5320263679453eba84e03fef8d0ee0a5fe49fd3729946398`。

`native-p5/warmup.json` 的实际响应为 READY、done/stop；`native-p5/completion.json` 的 completed 为空、not_executed 为 15 个冻结题，目录没有正式 case result。`fatal.json` 仍为 ValueError/score null。原自动 cleanup 保留 `unload_confirmed=false`；随后独立人工身份清理记录明确保留 `cpu_model_buffer_evidence_missing` 和已停止自有 daemon 的状态。这是一次门禁误拒及未执行的实验，不是模型正式题目得 0 分或已经跑完再重测。

## Five-step Decision

| Boundary | Decision | Basis |
| --- | --- | --- |
| CPU-only host model predicate rejects the observed CUDA_Host label | accepted | 源码第 65 行与真实第 228 行直接对应；修改单个存在性表达式即可保持原测量语义。 |

1. **事实**：加载日志存在 host model，但现条件不认识实际标签；并非缺失全部主机证据。
2. **触发**：同次预热已返回 READY，正式题派发前门禁拒绝，完成清单为 0/15；失效已实际发生。
3. **成本/影响**：它阻止冷路径评测但没有伪造成功或覆盖 null。精确扩展一处名称判断成本低，无需重构设备归类或放宽 GPU 条件。
4. **范围**：与 REQ-001/002 直接相关；不涉及模型回答、grader、共享状态、默认生产模型或协议更改。
5. **替代**：接受 `CPU*` 或精确 `CUDA_Host` 作为 **model 类别**的主机证据；保持原 buffers、物理比例 null、非 GPU KV 拒绝及所有进程/日志门禁。删除 host 检查、把 CUDA_Host 改成 CUDA0 或采用 `/api/ps` 的估算比例，都不是等价替代。

## Implementation Acceptance

- 先将此次真实加载原行及完整日志 SHA/行号放入永久 fixture，确认旧实现因预期的 host model 原因失败；修复后断言 `CUDA_Host/model/545.62` 原样保留、全层 34/34、窗口/f16 正确且 `physical_gpu_fraction is None`。已有 `CPU_Mapped` 正控继续通过。
- 缺少 host **model** 仍须拒绝，不能由已有 host compute/output 替代；精确名称匹配不能扩大为任意 `CUDA*`。既有 CPU KV、GPU model/KV/compute 缺失、部分 offload、错误上下文/KV、旧 PID/boot/argv、日志轮换/重载等负控继续有效。
- 本次不改 `LoadGate.check()` 的本轮日志起点、权重/子进程绑定，也不改 `focused_eval` 在预热、生成与清理前的检查。原 0.24 路径不受该表达式影响。
- 按 REQ-003 保留旧登记、预热/失败/自动清理与人工清理，另存修复 commit、fixture/源码 SHA 及恢复计划。新目录、新 owned daemon/load 重新建立证据；30 案原题、顺序、采样和预算不变，不能用旧失败预热作为新的有效 load proof。

## Limits

`all_layers_offloaded=true` 与观测到非零 host model 可以同时成立；该补丁不证明所有权重字节驻 GPU。正控加载可解析也不代表质量或共享 16GB 能力通过，仍需当前实例的完整身份、资源采样与后续冻结矩阵。对已有日志的解释修正足以准入，不必扩大为采样器、模型默认值或其他组件开发。
