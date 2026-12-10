# Host Model Buffer — Defender Implementation Review

**Date**: 2026-09-15  
**Method**: 独立只读 diff、原始日志/fixture 字节、测试日志和格式化前后 AST；未运行解析器、测试、模型、服务或下载。完整矩阵结束后才写本报告。

## Decision

本次限定实现可接受，新增 Critical/High 为 **0**。原设计中 CPU 标签误拒绝已由最小表达式修复；永久正负控和既有矩阵有相符的红绿记录。提交与新加载/30 案结果仍由后续证据完成，不能将历史日志重放当成当前实例证明。

## Independent Verification

- `focused_backend.py:65` 的唯一语义增量是：在 `kind == model` 内，原 `device.startswith("CPU")` 加上精确的 `device == "CUDA_Host"`。不是接受任意 CUDA 前缀或任意 host buffer。GPU model/KV/compute、全层 offload、上下文、f16、非 GPU KV 拒绝及 LoadGate 身份/日志检查均未修改；`physical_gpu_fraction` 仍为 None，buffers 保留原设备标签和大小。
- `qwen35-v034-load.source.json` 的 15 个行号逐一回到完整原日志，按原顺序拼接后与 fixture **字节完全相同**。完整日志 SHA `1f4793d2059d4e0f5320263679453eba84e03fef8d0ee0a5fe49fd3729946398`、fixture SHA `16c10eaa41566447d02238289c871677cb2ff90f8b1153d3ad22ac8fa2b678c3` 均独立复算一致；后续 CUDA0/CPU compute 行也保留。
- 新测试经现有 `gate_rig` 的 `LoadGate.check()` 验证真实指标，正控要求 34/34、`CUDA_Host/model/545.62` 原样存在及物理比例 None。负控只删除 host model 行，同时保留 host compute/output，要求精确的 `cpu_model_buffer_evidence_missing`；因此不会将其他主机缓冲区误作主机模型。原 CPU_Mapped 正控和其余负控未改。

## Recorded Validation

以下为独立读取主任务已执行日志，非本 reviewer 重跑：

| Evidence | Result | Interpretation |
| --- | --- | --- |
| `host-buffer-red.log` | 1 failed, 25 passed；2.63s | 唯一失败为真实 host model 正控，经旧谓词抛出预期异常；删除 host model 的负控原本已通过。 |
| `host-buffer-green.log` | 43 passed；2.35s | 主任务报告的定向单元与现有 E2E 组合通过，修复后的正负控同时保留。 |
| `host-buffer-full-matrix.log` | 1657 passed, 9 skipped, 3 warnings；107.59s | 已读完整结束摘要；主任务确认 exit 0，不将跳过项或既有 warning 隐去。 |
| `host-buffer-format.json` | ruff check / format-check 均 exit 0 | 矩阵后仅合并布尔表达式排版。 |

格式化前源码 SHA 为 `d99bdb99bcbdb22f409332d2445fe53b7dae85dc29c05a42c16cea12be470b55`，后为 `514f71b70d9623e17a85a1a886042cf4052c5b3acf7cbafcad79230974b3afe1`。我在矩阵期间保存、格式化后重新计算的 AST 摘要均为 `8e3232460c423785be94f89118e1c5db6246af4ed7c0982fe7d6bfdbcb60f5e0`；测试文件字节 SHA 也保持 `3a094fe6b99c0c6d6d7d91df409d7ebbadb025c489018580cdd3c7be415ea885`。不把矩阵称作格式化后重新运行。

完整矩阵日志 SHA 为 `52b96f63ae617224097018142e97ff5cd400ed1dbd96fcec1bf0898cae1a46ae`。`host-buffer-parser-replay.json` 明确 `historical_log_parser_replay_only` 与 `new_owned_load_verified=false`，新解析结果保留 host model；这是适当的证据边界。

## Adjudication and Remaining Gate

沿已接受设计的五步裁决：① 原 CPU-only 拒绝事实由源码/红日志证实；② 真实加载已触发；③ 一处表达式修复成本低且永久反例直接覆盖；④ 在 REQ-001/002 范围内；⑤ 采用精确接受 host model 标签的最小等价实现，同时保留其余门禁。裁决 **accepted，implemented-and-verified**；不提前填写修复 commit 或关闭后续运行验收。

独立轮完成后已读正式 `implementation-critic.md`。其无新增编号 finding，关于同一谓词、真实正负控、格式化及历史重放边界的事实均与本次独立证据相符，接受其限定实现结论；双方新增 C/H 为 0。

REQ-003 仍要求保留首次正式 0/15、fatal/null、自动 cleanup 未确认与独立人工清理的原字节；新源码/fixture/commit SHA 补充登记后，在新身份、新日志起点下建立当前加载证明，再执行原冻结 30 案。全层 offload 不代表所有物理字节都在 GPU，这一修复也不改变模型评分或生产默认值。
