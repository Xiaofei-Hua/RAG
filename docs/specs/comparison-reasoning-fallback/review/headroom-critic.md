# Headroom Critic

## Decision

独立审阅 Runtime Headroom Followup、OpenAI转换源码和当前模型params。新增 Critical/High/Medium/Low 均0；**可冻结执行限定三H原生8k探针**。它检验新配置的绝对完整质量及窗口压力，不是旧T的同期性能对照，也不修改主服务/生产默认。未运行模型、测试或编译。

## Parameter and Scope Check

- `openai/openai.go:588–609` 的实际有效参数是temperature0、缺省top_p1；presence/frequency仅非nil才覆盖。模型params包含presence_penalty1.5、top_k20，故新文本仅显式temperature0/top_p1、其余继承的处理正确，没有将presence错误重置为0。
- 原OpenAI缺reasoning_effort进入默认Think=true，native显式think=true对齐；完整messages保留。两入口的_debug_render_only只读核对用于这个已知适配边界，确认模板/think前缀，而非新增通用哈希门禁。
- native保留num_predict=-1，**其运行时兜底上限随ctx从40960变为81920**（`llm/server.go:1620–1623`）；应如实解释，不能称实际所有上限完全相同。当前协议只判绝对质量/窗口且报告原生usage，没有将变化伪装成净性能归因，故不阻断该探针，也无需额外实验臂。
- 8192预载、全GPU驻留和无测量混行是既定资源条件；未满足则保留计划槽None，不调整主服务。原生prompt_eval_count/eval_count和完整流用于判断窗口是否仍被超过，缺失不补值；首content仍非受检正文。

三H全部按原完整事实/条件/引用及无伪对话义务审阅；更大窗口不是预先承诺的修复。失败不追加；成功后才讨论生产参数与真实API/多题资格。S的短上下文证据选择问题与H的长思考窗口约束分开解释，不因H结果撤销独立控制用途优化，也不推断未证实的EOS引擎缺陷。
