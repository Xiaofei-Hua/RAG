# Critic Report — deep-generation-no-think

**Review scope**: `requirements.md`, `design.md`, `tasks.md`；原温度诊断的两份 Thinking 输入及本地运行时参数转换。
**Review mode**: 完整方法与不变量核对；本轮只扩展冷路径诊断，不修改生产生成策略。
**Review date**: 2026-10-29

## Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- **Decision**: 可进入临时探针的红绿实施。12 槽协议及实际 HTTP 单因素回归仍须按已写任务完成，再冻结执行；本裁决不代表诊断结果、生产策略或默认启用合格。

## Findings

无新增 finding。

## Evidence and Judgment

`praise (non-blocking)`：本轮直接检验最终生成占用单模型执行位的成本，没有同时修改提示、证据、温度或模型预算。原两个 `actual_payload` 均只有 `messages/model/max_completion_tokens/stream/temperature`，温度为 0；都不存在优先级更高的 `reasoning` 对象。静态构造候选后，唯一差异确为 `reasoning_effort`。

本地 `tests/integration/_ollama_runtime_build/ollama-0.24.0/openai/openai.go:625–653` 先读取 `reasoning`，否则读取 `reasoning_effort`，并把 `none` 转为 `Think=false`。因此该参数是本运行时实际消费的单因素，不是仅写入请求而无效的实验字段。保留原 `max_completion_tokens` 行为能避免把预算修复混入此次结果；本轮不借此认可该映射在其他场景的充分性。

原两题的完整消息、证据及人工判据从 `rag-decoding-root-cause/validation/protocol-v1.json` 复制，12 生成和 6 原预热、AB/BA/AB 顺序、独立场进程、共同 60 秒墙钟、一次物理请求及不重试的边界明确。新 `candidate_overrides` 需要先证明候选实际 HTTP 只差该字段，同时保留旧温度协议行为；没有理由为纯临时探针重复生产全矩阵。

质量先要求候选全部 6 槽正常完成、整题事实和明确结论完整、条件/否定/引用成立、所有额外文字有据且逐题不退步。隐藏推理或空 `stop` 不能充当正文，raw 模型首正文不能冒充受检应用正文。A 有缺失时全组分位为 `None`；同题 N 三轮完整对 A 至少一次未完成只授诊断完成率收益。双方全 6 可测时才使用线性 P50/P95 的 0.8/1.05 比值，不挑成功子集。

已曝光的两题只能证明该用途值得或不值得继续，不能证明复杂 Thinking 全部适合关闭思考。前轮温度诊断的失败也只约束已测参数与输入。当前设计把后续用途绑定、复杂题质量验证与真实排队收益留到通过之后，且与 ComparisonPlan 的零生成收益分开，范围合理。

## Invariant Check

- 不改生产 prompt、环境默认、shared_state、缓存或 judge 参数；无新增模型调用或自由解释步骤。
- 超时、失败、空正文及未执行槽保留，缺测不换算为零或成功；60 秒仅为此次共同诊断上限。
- 不改变既有取消、PII、提示注入、安全边界或热路径降级，因此不触发新的 STRIDE/FMEA 工作项。
- 本报告只读文档、冻结输入和运行时源码；未运行模型、测试或业务 helper。
