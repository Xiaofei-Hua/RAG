# Defender — Comparison Reasoning Fallback

## Decision

独立审阅三段式设计、既有模型任务绑定、本地 Ollama 0.24 兼容入口及作者模型卡。新增 findings 0，可冻结 T1/T2/T3 三次有限冷路径探针。它检验已有一次生成能力能否恢复用户质量，不承诺已有效，也不是新默认资格。未运行测试、模型或生产函数，未改代码。

## Executable Boundary

`models/llm_models.py:175–209` 在 Fast no-think 开关关闭、当前 token compatibility 不变时，不再绑定 `reasoning_effort=none`。本地 `tests/integration/_ollama_runtime_build/ollama-0.24.0/openai/openai.go:625–643` 将 none 映射为 Think=false；字段缺省则保留 nil。`server/routes.go:2353–2357` 对有 thinking 能力的模型将缺省 Think 设为true。删除这一个字段因此有明确实际控制边界，不是仅更改实验臂名称。

[Qwen3.5作者模型卡](https://huggingface.co/Qwen/Qwen3.5-9B#instruct-or-non-thinking-mode)说明模型默认思考，旧Qwen3软开关不受官方支持，非思考通过API参数控制。保留旧 `/no_think` 文本可以保持消息完全相同，不能仅因该文本存在就断言 T 无思考。实际是否产生 reasoning、何时开始正文仍以本轮原始 SSE 为证；若未观察到思考，不把参数名称当作“思考已发生”的证据，也不要求思考内容每句完美。

原 B 的三份完整证据、正确两方记录与无关第三对象、原问题、单位/条件/语言规则均保留；不用 M 的追加定位表，不删干扰源，不注入manual答案。原 `max_completion_tokens=4096` 字段及运行时间预算保持；沿用原兼容行为，不声称新增了一个已验证的硬 token 上限。单次生成内可能增加推理计算，调用数仍为1并不意味着成本不变。

## Quality and Interpretation

已复现的用户损失是额外无据身份/测量归属，恢复thinking值得用三次固定请求检验；没有理由继续把所有用途必须no-think作为既定要求。三轮仍按原全题义务核对：两属性、原值换算、双方85Pa、正确引用/语言，以及附加内容无据别名。主数值正确不能抵消身份错误；内部理由、措辞或任意置信数字不需要全面更优。

此次 T 是单臂绝对质量退路验证。先前 B 三次可作为已暴露诊断背景，但不是新的同期配对样本；不以历史延迟形成净收益门槛，也无需为了本阶段补跑 B。记录首模型内容/完成时间、思考及可得usage，缺测为None，不把首模型内容称受检首段。预定三槽全部保留，失败不追加轮次寻找通过。

T 3/3完整通过最多支持生产接入设计和多题真实 API 验证：既有 Fast/Deep 的提示、任务参数及检查链不能靠这个裸模型请求自动获得资格。复杂比较保留思考的具体范围、控制用途no-think、完整计划和自由生成的决策应分开；后续留出、混合负载与默认资格仍未建立。无需在本冷路径阶段扩自动难度判别、额外模型调用或全量测试。

## Critic Adjudication

已核对 `review/critic.md`，双方独立发现均0，无需逐项 finding 裁决。对本地参数开关、旧文本保留、历史B非同期对照、实际reasoning收据以及Fast/Deep后续接入不能自动等同的边界判断一致。当前没有未处置 Critical/High。
