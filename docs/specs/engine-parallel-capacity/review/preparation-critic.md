# Preparation Critic — Engine Parallel Capacity

**Date**: 2026-11-06  
**Mode**: 独立冷路径准备修正复核；未运行模型、GPU 或测试，仅写本报告。

## Decision

Critical 0 / High 0 / Medium 0 / Low 0。无新增阻断；认可按最小修正另冻 v2，在新目录执行原定 8 个 API。原准备失败必须原样保留，不计为问答质量失败、成功样本或性能观测。

## Evidence

- 原 v1 首场服务日志明确 `mkdir .../models-ro/manifests-v2: read-only file system`，随后 tags 与预热 chat 均为 500；acceptance 为 preparation RuntimeError、两槽 unmeasured，外层已 stopped，后三场 result=None。没有已完成 QA 答案可供选择；另冻是修复准备条件，不是替换不利答案。
- **praise (non-blocking)**：可写部分限定为隔离 runtime/models 的索引与 manifest；实际读取确认只复制 qwen3.5:9b manifest，709 字节内容与原 manifest 相同，blobs 为指向 runtime/models-ro/blobs 的链接。mountinfo 确认原挂载为 ro，未把共享权重或主 registry 改成可写。
- 服务脚本两臂统一使用 `OLLAMA_MODELS=runtime/models` 并设置 `OLLAMA_NOPRUNE=1`；原 RO blob 边界保留，避免新版尝试清理共享 blob。单独可写索引直接对应已复现的 manifests-v2 创建失败，未更换权重、扩大模型集合或改变并行因子。
- 两臂仍须遵循原协议的同权重/实际槽数/4096 每请求窗口及完整 GPU 观测；此次修正不改变 8 槽、完整输入、标签、ABBA、30 秒到达或 CONTROL-only 配置。没有新增产品代码、问答重试或晋级门槛。

此修正只说明准备路径合理；不提前声称模型已成功加载、N2 容量可用、有效正文提速或具备默认资格。
