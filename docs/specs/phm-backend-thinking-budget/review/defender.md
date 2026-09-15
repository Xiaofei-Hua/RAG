# Defender Report — phm-backend-thinking-budget

**Review date**: 2026-09-15  
**Review object**: 三段式设计、现有 `focused_eval.py` 与 profile/续轮测试；独立判断后读回 `review/critic.md`。  
**Scope**: 设计准入；仅静态阅读，没有运行测试、模型、服务、构建或下载。

## Decision

新增 Critical / High 为 **0 / 0**，可进入红→绿实现。P13 是已观察到的输出耗尽所对应的最小实验：从同后端 P7 派生，仅将每次 `num_predict` 从 4096 增至 8192。此结论不预判质量改善，也不提前通过实现、完整矩阵、实测或提交门禁。

## Independent Verification

- `scripts/model_capacity/focused_eval.py:61`、`:91` 分别构造有效 policy 与 options/Thinking；P7 使用 P5 的原始指导、T=.7、top_p=.8、top_k=20、请求 presence_penalty=1.5、Thinking=true。P12 同时含新引用和工具阶段指导，不能作为只改预算的替代。P13 应逐字段等同 P7，只有输出上限不同。
- `focused_eval.py:148` 的输入门禁固定 57344，已为 8192 输出预留空间。最终设计明确保留此值；不改输入截断边界，不用“机械调整输入预算”解释任何额外变化。
- `focused_eval.py:244`、`:268`、`:277`、`:350` 保留最多六次生成、派发前剩余时间、返回后整案 180 秒检查与不可用为 null。8192 是每次生成上限，含 thinking；增加它不能同时延长整案时间以救回失败。
- `focused_eval.py:230`、`:258`、`:333` 将有效 policy、固定 case seed 和原始 assistant/tool 消息送入请求。必须用永久续轮 E2E 验证 P13 的实际请求，而不能仅验证 profile 表；原 case、工具依赖、grader、真值不变。
- 设计冻结 seed1101 × 三个 body target × 五题型共 15 案、既有新后端 P7 比较目录与执行顺序。所有 case 字节、初始完整请求（除 `num_predict`）、policy 原文/SHA、tokenizer、代码、二进制、权重均须核对。未执行、超时、未知和失败保留在固定分母内。

## Critic Adjudication

critic 无新增正式 finding，故不虚构 ID 或关闭记录。对其准入条件按五步核验如下：

| Decision step | Evidence and decision |
| --- | --- |
| 1. Fact | 现有 profile 分支、固定 57344 门禁及 P7 的 4096 配置与设计相符；新后端 P7 结果中的 8 个 QA 耗尽是提出实验的事实依据。 |
| 2. Reachability | 多加 policy、误用 P12、只改表不改真实请求或扩大时间预算都会破坏单因素；现有测试扩展与冻结比较可直接覆盖这些路径。 |
| 3. Cost / impact | 加一个冷路径 profile 和复用既有回归成本小，足以回答本轮输出预算问题。 |
| 4. Scope | 原生模拟 PHM 工具、独立 0.34 后端；生产部署、真实 PHM 验收与旧数据修改均不在本次范围。 |
| 5. Alternative | 接受设计现有最小方案；不需要新增执行器、调整评分或扩大输入/整案预算。 |

## Implementation Acceptance

永久回归须覆盖 P13/P7 的 options 仅一处不同、policy/Thinking 相同、prepare 冻结与篡改拒绝、实际 Thinking 续轮请求和部署 CLI 拒绝。实测沿用当前 LoadGate 的 daemon/load 身份、N/N、65536、单序列、f16 与前后检查，保留 `CUDA_Host` 原标签和 `physical_gpu_fraction=null`，结束时只清理核验过的自有资源。

## Limits

15 案只有一个已暴露种子，是顺序探索。相同 seed 不保证 GPU 位级确定，也不能把变化全部归为预算的确定因果。应同时列救回和退化、严格答案与事实/引用、thinking 耗尽、实际 tokens、完整采样及耗时；推理文本中出现正确值不代替最终答案。此实验不验证共享 RAG 显存或新后端实际 PHM 链路，不改变后续 45 案原生与 9 案 PHM 留出条件。无新增范围外问题需转单。
