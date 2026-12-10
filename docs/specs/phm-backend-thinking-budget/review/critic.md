# Critic Report — phm-backend-thinking-budget

**Review object**: `requirements.md`、`design.md`、`tasks.md` 与现有 `focused_eval.py` profile / 输入预算 / 冻结契约。  
**Review mode**: 轻量 critic，评测冷路径；无生产热路径、前端或外部组件变更。  
**Review date**: 2026-09-15

## Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- 结论：可进入红绿实现。此结论仅批准实验协议，不预判增加输出预算能改善模型质量。

## Findings

无新增可复现阻塞。`praise (non-blocking)`：设计明确 P13 的 policy、Thinking、采样与 P7 相同，只有每次生成的 `num_predict` 从 4096 改为 8192；没有拿含额外指导的 P12 充当预算单因素。现有输入门禁固定 57344，已为 8192 输出预留空间，设计没有扩大输入或整案时间门禁。

## Admission Conditions

1. 永久回归逐字段比较 P13/P7 的 options，仅允许 `num_predict` 不同；policy 原文及 SHA、Thinking 必须相同。沿用 Thinking 工具续轮 E2E 时，将 P13 纳入真实构造请求的断言，并保留部署生成器拒绝评测专用 profile 的负控。
2. 在任何 P13 模型结果前冻结 seed1101 × 4096/8192/16384 × 五题型全部 15 案，核对原 case 字节及顺序与新后端 P7 一致，冻结比较目录、代码、tokenizer、后端及权重身份。保持既有 run 防篡改，不另改 grader 或真值。
3. 保持每案 180 秒、最多六次生成及每次生成前后 LoadGate / 身份清理。未知 usage、资源或归属仍保留 null 并按原门禁停止；不得为 8192 输出临时延时或删除失败案。
4. 报告固定 15 案，分别列严格答案、工具、QA 事实/引用、输出耗尽、救回和退化，以及实际 tokens、整案耗时、GPU 采样。推理文本含真值不算答案成功；同一暴露 seed 的顺序探索不算新留出或真实 PHM 验收。

## Invariant Review

| Boundary | Assessment |
|---|---|
| 单因素与分母 | P7 同后端、同题配对；15 案预先固定，已覆盖 |
| 预算与降级 | 8192 为每次生成上限，180 秒 / 六次生成总约束不变；null 不归零 |
| 工具与真值 | 复用既有模拟工具及阶段依赖；不注入 oracle，不改评分 |
| 运行与资源归属 | 复用当前 daemon / load 身份、65536、f16、N/N 证据；保留 CUDA_Host 标签与 `physical_gpu_fraction=null` |
| 生产与安全边界 | 仅 RAG 冷路径、部署拒绝 P13，不改变共享状态或外部组件 |
| 验证状态 | 红绿、完整矩阵、真实 15 案、结果审查及提交证据待实施，不提前标 closed |

本轮仅阅读设计、现有代码及测试声明；未运行测试、推理、服务、构建或下载。
