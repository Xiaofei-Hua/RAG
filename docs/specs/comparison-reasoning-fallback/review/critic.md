# Critic — Comparison Reasoning Fallback

## Decision

独立审阅三段式设计、现有调用策略与本地 Ollama0.24.0 源码。新增 Critical/High/Medium/Low 均0；**可冻结执行既定 T1/T2/T3 三次冷路径探针**。本次不运行模型/测试，不确认生产接入、自动复杂度路由或默认资格。

## Feasibility Evidence

`praise (non-blocking)`：停止追加来源提示，恢复同一模型已有的生成能力，是与六次失败证据相称的最小方向；不必将复杂生成关闭思考与已经独立验证的 intent/grade 控制优化绑定。

- 本地 `tests/integration/_ollama_runtime_build/ollama-0.24.0/openai/openai.go:625–653` 将 reasoning_effort=none 转为 Think=false；删除字段后 Think保持nil。`server/routes.go:2353–2358` 对支持思考的模型将nil设为true。因此只删除该字段确实改变本地API的思考控制，不必同时改消息。
- [Qwen3.5作者模型卡](https://huggingface.co/Qwen/Qwen3.5-9B#instruct-or-non-thinking-mode)说明默认思考及API参数控制，并不正式支持旧文本软开关。因此保留原 `/no_think` 文本以控制消息变量是可行探针；不提前假定其语言层面绝对无作用，是否实际产生思考以本次收据为准。
- `models/llm_models.py:175–197` 的 Fast关闭该实验flag时不再绑定none；当前共享Deep生成另有强制none，不能只改mode名称就称已恢复思考。生产适用边界仍需后续设计，本次不接入。

## Experiment and Decision Boundary

T仅从原B删除reasoning_effort，保持完整三源/原messages、温度、原4096字段和60s读取/180s工作预算，不同时添加定位表、压缩依据或删第三源。三次串行、无问题预热/重试；实际reasoning存在性、完整正文、finish/缺测和耗时均保留。字段4096不另冒称新验证过的推理总上限，usage缺失仍None。

历史B三轮只作为已暴露诊断背景；T不能与其历史耗时组成新的同期净收益门槛。若收据未显示思考，只能报告该参数退路的实际结果，不能仅凭删字段宣称思考机制已经得到验证。

三次须按完整原义务及额外身份/事实检查，正确主数值不能抵消无据别名。失败不追加轮；成功仅准入接入设计及真实API/多题验证。单题三次不证明总体不退步，允许质量合格的一次生成比无思考更慢；确定性比较计划、控制用途优化与自由生成应继续分别决策。无新增门禁或扩大测试矩阵建议。
