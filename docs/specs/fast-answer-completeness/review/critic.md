# Critic Report — fast-answer-completeness

**Review target**: `docs/specs/fast-answer-completeness/design.md` v1, baseline `c005ec9`
**Review mode**: 完整 critic（生成热路径及模型默认迁移）；实验工具按冷路径评审
**Review date**: 2026-10-25

## Summary

- Critical: 0
- High: 1
- Medium: 1
- Low: 0
- Conclusion: 补充全局模型迁移的最小真实兼容验证与无思考观测口径后，可进入编码；无需改变冻结提示、扩大线上调用数或降低质量门槛。本报告未执行模型/GPU测试，未修改业务代码。

本评审读取根、core、agent、tests规范及critic模板，核对当前Fast提示、任务参数绑定、acceptance采样、结构输出和工具绑定入口，以及上轮失败记录。独立新增六条比较留出已读取，未读取任何本轮模型输出。

## Findings

### F-01 — 全局默认模型迁移的真实验证遗漏非Fast接口

**Label**: issue (blocking, must-fix)

- **id**: F-01
- **severity**: High。依据critic §2“缺必要回归测试 / 边界路径未覆盖”：本轮明确改变所有默认LLM消费者，当前真实验证却仅覆盖文本生成；这是已存在并被本轮改变的调用边界，不能由模型名称参数化的mock响应证明兼容。涉及生成与评估热路径，故不降为Medium。本项不声称Qwen3.5已发生解析故障，也不以“LLM不保证”否定实验。
- **location**: `docs/specs/fast-answer-completeness/design.md:23-27,69`；`models/llm_models.py:63,101-133`、`core/intent/classifier.py:128,297`、`agent/skills/agent/skill.py:79-84`、`agent/skills/grade/skill.py:68-71`。对应根AGENTS §1.1/§1.2、core §3生成/评估降级与agent §3 Thinking图契约。
- **symptom**: 按现计划完成全部Fast A/F及216次对照、并把HTTP mock中的model从14B参数化为9B后，仍没有任何本地9B请求验证 `response_format=json_object`、工具调用返回及工具结果续接。随后重启应用时，默认Thinking请求会立即使用这些未验证的新模型接口。Fast样本全部通过也不能排除“工具返回无法解析 → 走降级/无法闭环”这一迁移结果。
- **impact**: 用户要求的是全局默认迁移；若只验证Fast，真实Thinking或结构控制发生兼容退步时仍可能被交付为“模型适配已验证”。受影响的是路由、检索工具选择与后续生成可用性，而非仅离线分数。
- **root_cause**: 把“Fast提示优化的完整性实验”同时当成“全局模型默认迁移的接口兼容验证”，遗漏两者的范围差异。
- **recommendation**: 在design.md:25及69增加有界的迁移兼容步骤：复用 `scripts/run_control_call_probe.py`，显式 `--model qwen3.5:9b --variants A` 验证既有intent/grade冻结控制；另在隔离runtime中运行至少一条真正经过Thinking检索工具调用、工具结果续接、生成及发布检查的请求。保持所有优化false，记录真实请求/响应、解析结果、工具闭环和降级原因。这些检查单独运行，不计入216次Fast性能对照，不要求扩展为全业务质量基准；若发现实际不兼容，只修已复现的适配问题并补对应回归。
- **verification**: 真实控制报告中intent与grade均有可解析结构结果及对应冻结断言；Thinking报告包含实际检索工具名/参数/返回结果和受检正文，能够证明成功经过图路径而非Fast替代或错误文案兜底。已规划的模型默认/显式覆盖红绿与JSON/SSE mock测试继续保留；若真实接口触发故障，则新增最小永久测试验证该故障的正确解析或安全降级，unknown仍为None/degraded。
- **status**: accepted-by-defender

### F-02 — “实际响应验证无思考”的观测来源尚未定义

**Label**: suggestion (blocking)

- **id**: F-02
- **severity**: Medium。依据critic §2“契约字段语义欠定义”。本项仅涉及冷路径实验观测与结论边界，不要求修改线上生成或发布逻辑，故不适用热路径最低High。设计已要求实证核验，但当前复用工具不足以直接给出该结论。
- **location**: `docs/specs/fast-answer-completeness/design.md:17,25,53`；`scripts/model_profile.py:42-73`；`scripts/acceptance_runtime.py:287-290`。对应根AGENTS §0.1收益验证及本轮REQ-005。
- **symptom**: acceptance当前的 `model-inputs.jsonl` 只记录HTTP请求体，公开结果则是已处理正文。观察到 `reasoning_effort=none` 及更短耗时，仅证明发送了参数，不能证明Ollama 0.24.0对本地Qwen3.5实际关闭了推理；若返回端忽略参数或兼容重试撤掉参数，该观测仍可能被误写为“无思考已生效”。
- **impact**: A/F因果归因失真，并可能把普通模型变化、提示长度变化或重试路径解释成关闭思考的收益。性能测量本身仍可保留为所发送配置的观测。
- **root_cause**: 设计没有说明“reasoning”记录指请求设置还是原始响应证据，也未指定如何从现有只抓请求的工具获得后者。
- **recommendation**: 在design.md:17或53明确一项轻量兼容观测：在正式计时之外，用隔离A/F请求捕获实际原始响应中服务暴露的reasoning/thinking字段、结束原因及物理尝试数；或采用等价、不改变正常消费顺序的响应观测。请求配置与响应观察分别报告；字段缺失或无法证明时标unknown，不从正文无思考标签或延迟反推隐藏token/关闭成功。A→F只可归因为“引用v2+API无思考请求”的组合，不能称为citation单因子贡献。
- **verification**: 归档至少一对相同新模型/输入配置的原始A/F兼容结果及实际尝试数，说明服务实际暴露了什么；如观察不充分，结果明确写“已请求关闭，未证明执行状态”，仍可完成诊断216次但不宣称已验证的无思考机制收益。不得为此增加线上模型调用。
- **status**: accepted-by-defender

## Invariant Review

| Item | Assessment |
|---|---|
| 先迁移模型再决定是否加提示 | 通过。新F已通过时跳过C/R/CR实现，避免在不再复现的缺陷上增加逻辑。 |
| 单次生成与三入口 | 设计通过。没有修复/评分/规划新调用；sync/async/stream共用提示，输出预算和实际kept证据保持。实现后需按任务清单验证。 |
| 状态、共享键与单例 | 通过。未增加shared_state键、请求级模块状态或持久化；现有重启后配置生效的限制已声明。 |
| 降级与unknown | 通过。模板缺失/非法回原提示，None/degraded与未执行judge语义保留；不以合法引用补语义分数。 |
| 输出检查与安全边界 | 通过。完整检查后发布、PII与既有预算/取消均保留；没有新增CORS、Admin、外部调用或数据写入边界，不扩展STRIDE工作项。 |
| 提示单源与golden | 通过。DomainProfile为单源，候选仅条件实现并有golden、非法模板和独立开关测试计划。 |
| 开发/留出与候选选择 | 通过。选择只用6条开发数据，C/R/CR文字预冻结，失败也做诊断留出；216=18题×2臂×2并发×3轮。 |
| 质量判据 | 通过。语义、数值、单位、条件、比较关系、部分可答、引用分别审；关键词仅诊断，unknown不算通过。 |
| 推广边界 | 通过。所有优化默认false；默认模型迁移独立授权；即使小样本通过也不自动全局开启。 |
| 最小兼容验证 | F-01待补。全局模型变更应覆盖现有真实结构输出与工具接口。 |
| 实际无思考状态观测 | F-02待补。请求参数和服务执行状态需分开记录。 |

## Holdout Review

新 `validation/holdout-comparisons.json` 的六题分别覆盖反向排序、相同值、负温度、单位换算与不同静压、单方满载效率缺失、英文容量比较；每题只需两份短来源，未要求增加检索预算。所给manual_required能判定实体/数值对应、显式关系、适用条件和正文证据；没有要求照抄固定标题或唯一措辞。单位换算题分别判断“已列记录数值较大”和“相同静压下不能判断”，不会把不可比一概等同拒答。未发现阻断项。

所有预期字段继续仅用于评估，不进入模型请求；若真实检索丢失必要来源，应记为检索/证据不足造成的unknown或失败，不能将未回答比较算作提示成功。

## Evidence and Scope

**praise (non-blocking)**: 分离旧14B A、新9B A与新9B候选，固定采样参数并保留旧失败，避免把换模型或减少回答内容当成提示优化收益。单次输入重读是可验证假设，论文未覆盖当前本地模型的限制已准确说明。

**praise (non-blocking)**: 第3步要求先区分排队与服务时间，可独立于无思考候选开展；第4步承认改变发布不变量，要求可独立成立的受检段。20%/30%等应作为预先提出的投入收益目标，而非已有实验结论；当前c4退化只能作为进一步profile线索。当前设计没有把3/4纳入实施授权，范围适当。

核对的外部原始资料：
- [Qwen3.5-9B官方模型卡](https://huggingface.co/Qwen/Qwen3.5-9B)：文档说明默认思考、软开关不正式支持，非思考需API配置；这支持按实际服务验证，不能证明本机兼容已通过。
- [Ollama OpenAI兼容文档](https://docs.ollama.com/api/openai-compatibility)：当前文档描述reasoning参数与none映射；本机版本仍需实测。
- [Re-Reading Improves Reasoning in Large Language Models](https://aclanthology.org/2024.emnlp-main.871/)：输入重复不同于新增输出推理链；本轮只把其作为实验依据，未把论文结果外推为本机保证。
