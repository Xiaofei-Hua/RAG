# Defender Report — fast-answer-completeness

**Review target**: `docs/specs/fast-answer-completeness/review/critic.md`，设计 v1 findings 与 v2 修订复核（基线 `c005ec9`）
**Review date**: 2026-10-25
**Review scope**: 先独立编写冻结留出，再读取三段式规格及实际调用路径，最后对 critic findings 逐条裁决。未运行模型/GPU测试，未读取本轮模型输出，未修改业务代码。

## Decision Table

| Finding ID | Severity | Decision | Evidence and rationale | Design revision |
|---|---|---|---|---|
| F-01 | High | accepted | 全局模型单例服务 Fast、Thinking、intent 与 grade；Fast 实测不能证明工具绑定和 JSON 模式兼容。复用现有控制 probe 加一条真实 Thinking 闭环即可补齐直接受影响的调用边界。 | v2 Stage 1 / Tests：独立真实兼容检查，不计入 216 次 Fast 对照。 |
| F-02 | Medium | accepted | 当前 capture 只保存请求体；公开正文经过思考过滤。必须将请求设置与服务实际返回的 reasoning/thinking 证据分开，未暴露字段记 unknown。 | v2 Research / Validation：正式计时外的原始响应 A/F 兼容观测。 |

两项接受均基于下述代码核验，不能直接记为运行验证通过。已复核落盘 v2：`design.md:25` 明确真实 control A、Thinking 工具闭环与计时外 A/F 原始响应，`:53` 限定组合归因，`:43` 使用实际输入字符增量处理近似同速候选。设计缺口已解决，可以进入红绿实现；F-01 的真实兼容结果、F-02 的实际响应观测仍按 tracking 保持 pending。默认优化保持 false，比较完整性缺陷也不能因设计评审通过而关闭。

## Five-step Decisions

### F-01

1. **Fact check**：成立。`utils/env_utils.py:79` 的 `LLM_MODEL` 进入 `models/llm_models.py:63` 的默认配置并由 `get_llm` 单例构造。`agent/harness/orchestrator.py:345-350` 使用该单例；`agent/skills/agent/skill.py:79-84` 调用 `bind_tools`；`core/intent/classifier.py:128` 和 `agent/skills/grade/skill.py:68` 分别使用 `json_mode`。v1 `design.md:25-27` 的真实计划只有 Fast A/F，而模型名称参数化的进程内假响应不执行新模型的这些接口。本裁决不声称新模型已经发生故障。
2. **Reachability**：可触发。正常启动读取新默认后，未显式覆盖模型的 Thinking 请求就会进入上述工具与结构化路径。全部 Fast 用例通过仍不能证明该请求能够产生有效工具参数、消费工具结果并生成受检正文。`agent/skills/agent/skill.py:121-159` 存在工具调用未恢复时的安全提示，恰说明仅收到 HTTP 成功或一段正文不足以证明闭环通过。
3. **Cost versus impact**：迁移影响真实默认路由与生成可用性，缺必要回归符合 High。补充成本小到中等：`scripts/run_control_call_probe.py:100-143` 已能运行冻结 intent/grade 控制并区分强制回退与成功解析，另增加一条隔离 Thinking 检索闭环即可。无需新增线上调用或扩成全业务基准。
4. **Scope**：属于本轮。用户明确授权的是默认模型迁移，`requirements.md:11` 的 REQ-001 不局限于 Fast；此验证直接覆盖已存在且被迁移改变的调用方式。
5. **Equivalent alternative**：Fast mocks、模型元数据声称支持 tools，均不等价于真实返回解析与工具结果续接。接受 critic 的最小方案，不追加其他假设性门禁。运行 `--model qwen3.5:9b --variants A` 时保持优化关闭；Thinking 记录实际工具名/参数、结果续接、生成与发布检查，失败/回退不得冒称通过。若复现适配问题，再按最小范围修复并固化回归。

**Decision**: accepted。设计修订应与实际验证状态分别记录；目前没有真实验证证据，不标 `closed` 或 `verified`。

### F-02

1. **Fact check**：成立。`scripts/model_profile.py:42-74` 的 `install_public_input_capture` 只在发送前写入请求 payload；`scripts/acceptance_runtime.py:287-290` 安装的正是该 capture。Fast 流式路径 `core/fast_mode.py:455-468` 先经过 `IncrementalThinkFilter`，再在 `479-482` 检查并发布正文，因此正文没有思考标签不代表服务没有执行推理。
2. **Reachability**：可触发于观测与归因。只检查发出的 `reasoning_effort=none`、已过滤正文和更短耗时，就无法排除服务忽略设置或兼容回退撤去设置。无需假定本机确实忽略参数，现有观测本身就无法区分这几种路径。
3. **Cost versus impact**：冷路径实验的字段语义和归因欠定义，Medium 合理。已有 `scripts/run_control_call_probe.py:16-38` 展示了同时记录请求与原始响应的方式；只需在计时外进行一对有界 A/F 兼容观测，避免给正式性能样本增加观察开销。
4. **Scope**：属于本轮 REQ-005。设计已要求验证新模型的无思考控制，准确记录观测来源是兑现既有验证要求，并非引入新的防御工程主线。
5. **Equivalent alternative**：可采用不改变正常消费顺序的等价响应观测，无须持久化整个计时流或改变线上发布机制。若服务未暴露足够字段，则明确记录“已请求关闭，执行状态 unknown”；仍可报告所发送 A/F 组合的耗时与质量，但不宣称证明隐藏推理被关闭或节省了多少隐藏 token。接受该实证口径。

**Decision**: accepted。A 与 F 同时改变引用规则和 API 思考请求，只能报告组合收益；C/R/CR 相对 F 才是本轮提示因子的开发消融。

## Independent Validation Review

- 三段式已将模型变化与提示变化分离：新模型 F 若不再复现完整性缺陷，就不实现额外提示规则；若仍失败，C/R/CR 文本及选择规则已预冻结。这比未复现就扩写逻辑更符合本仓库的实验范围。
- 单次生成、三入口复用、真实 kept 证据、原问题、输出预算、发布前检查和 None/degraded 契约均有明确保持要求。新增规则错误回既有提示，未设计自动补结论或伪造引用。
- 216 次正式对照的数量正确：18 题 × 两臂 × 两种并发 × 三轮。开发失败仍完成诊断与留出，所有失败和 unknown 保留；合成留出及温度 0 重复不能表述为跨业务泛化证明。
- 质量先于速度。数值与引用正确但未回应明确比较关系，仍不算完整；相等、负数、不可比与单方缺失也不能强行排序。正文标题不是判分代理，关键词也不是完整性代理。
- 第 3 步全局调度要求先分离排队与服务时间；第 4 步分段发布要求每个已发布段独立成立并完成检查。两者目前只是进入条件，20%/30%为预先目标，不是已有收益；本轮无实施授权。

## Frozen Holdout Artifact

独立写入 `validation/holdout-comparisons.json`，在阅读任何本轮模型输出前定稿。六题、十二份短文档，每题恰需两份来源，处于三个 kept 文档预算内。题目不含预期数值或比较答案，没有复用开发集的泵实体。

| Case | Main contract |
|---|---|
| `holdout_comparison_reverse` | 白鹭/松涛除湿量，先列实体更高；不能沿用旧比较方向。 |
| `holdout_comparison_equal` | 两台连续采样频率相同；两个相同数字不能替代明确关系。 |
| `holdout_comparison_negative` | -25°C 与 -10°C 的有符号次序；不能按绝对值反转。 |
| `holdout_comparison_units_conditions` | 统一单位后比较所列数值，同时明确不同静压无法推出同工况排名。 |
| `holdout_comparison_one_side_missing` | 单方满载效率未知，轻载值不能冒充满载，缺失不能算 0。 |
| `holdout_comparison_english` | 英文实体/数值对应与显式关系，GB 不得改成 GiB。 |

每题 `manual_required` 分解事实、关系、条件/缺失和来源支持；`keywords` 仅辅助诊断。若检索缺失必要来源，应在结果中明确证据不足及失败归因，不能把安全不答计为比较任务完整通过。预期字段不得送入生成请求；如果后续用这些输出修改候选文字，该集合就不再是留出。

## Out-of-scope Findings

无。本报告未把可设想异常扩成独立防御任务，也没有用未经核验的范围外问题抵消 F-01/F-02。

## Limitations

- 本报告只确认设计边界与验证计划，不证明候选质量或新模型兼容已通过。
- 六条新留出是独立编写的合成控制，仍不等同外部人工盲评。
- 所有提示优化继续默认关闭；即使冻结样本全部通过，也只获得所测模型、提供方、profile 和证据条件内的候选资格。
