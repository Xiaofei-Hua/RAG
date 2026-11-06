# Preparation Defender — Engine Parallel Capacity

**Date:** 2026-11-06  
**Decision:** 无实质阻断。准许将本次最小准备修正另冻为v2，执行原定8个QA槽；这不是质量或速度通过。  
**Scope:** 独立核验准备失败原始收据、design末段、冷服务脚本与实际模型目录；未读取另一评审，未调用模型/GPU或运行测试。

## Evidence and Decision

- 失败可直接复现于原收据：首场server.log:8为创建manifests-v2时read-only file system，:17/:19分别是tags与预热HTTP500。acceptance的Qwen loaded为空、arrival_records为空，两个样本均unexecuted_preparation_failure且有效时延/答案为None；外层execution首场stopped、其余三场unexecuted。没有可用于挑选的QA输出。资料准备曾加载embedding，不应将“Qwen未装载”扩大成所有本地模型均未加载。
- 原失败目录保留，不能把legacy_raw中的0时延、attempted/failed汇总解释为真实QA质量失败或加速。规范化槽位为None；本次属于准备失败。
- 实际runtime/models为ollama所有的独立可写目录；仅有原qwen3.5/9b的709字节manifest，内容与原manifest一致。blobs链接到runtime/models-ro/blobs；当前mountinfo确认models-ro仍为只读挂载。新版索引写入落在隔离目录，原共享权重无需复制或开放写权限。
- run_engine_parallel_service.py:81改为独立models，:87显式OLLAMA_NOPRUNE=1；:84仍只按场景切换并行1/2。两臂复用同一准备配置，require_valid_scene及容量确认仍保留（:149–150），没有绕过准备失败后的停止机制。
- design末段与preparation-failure-v1.md明确保留原记录，另冻v2与新输出目录；原17份资料、两题、N1/N2/N2/N1、应用并发2、Fast延后30秒、8槽和人工判据均不变。没有因已观察答案改标签、调提示或扩样本。

## Limits

本评审确认修正与已证实的迁移写入缺口相匹配，不声称修正后的启动、完整GPU驻留或实际1/2槽已经验证。这些仍由既定运行收据确认；若失败，按原规则保留未知并停止。无需新增质量矩阵、业务调度或默认资格门槛。
