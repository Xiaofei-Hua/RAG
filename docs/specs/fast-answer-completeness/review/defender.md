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


## v3 and v4 Follow-up Decisions

**Review date**: 2026-10-25。以下为后续真实证据裁决，保留前文设计期记录。主 Agent 确认完整后端矩阵结束后才追加本节，避免在仓库快照测试执行期间修改文档。本审阅者没有运行模型或测试；只读取原始结果、请求、日志及只读 checkpoint。

| Amendment | Decision | Rationale and boundary |
|---|---|---|
| v3：主试验由 9A/9F 改为 14A/9F | accepted | 修改发生在任何留出调用之前。旧研究与本轮 pilot 均支持将新配置作为迁移组合评测；9A 的 180 秒预算终态和 HTTP 200 内 SSE 错误完整保留。9A 是有效失败证据，不能因改换主基线而删除。主试验只能解释模型＋引用提示＋无思考请求组合，不是纯模型或提示消融。 |
| v3：跳过 C/R/CR 实现 | accepted | 冻结设计已预先规定新 9F 开发题通过时不增加提示代码；实际六题包含明确比较关系和八项参数限定，符合该条件。后来留出失败不允许反过来改冻结提示后继续把同一集合称为留出。 |
| v4：隔离准备阶段串行化 | accepted | 首次两场景均未进入问题生成，原结果保留为 unmeasured，实际评测模型调用为 0。不能把 36 条失败占位当 36 次真实回答，也不能删掉准备失败记录。 |
| v4：完整 cleanup 屏障 | accepted | `indexed` 早于原处理函数的 finally；下一次 upload 的重复检查还会访问 Milvus。因此采用每份 indexed→原件→同锁 identity→下一份，锁包完整后台函数并在异常时释放，identity 用同步线程池等待。正式问答并发保持 c1/c4；这是隔离准备规避，不证明生产 Milvus 根因已修复。 |

v4 的永久回归位于 `tests/unit/test_acceptance_contracts.py`：`test_fixture_ingestion_waits_for_index_and_cleanup_before_next_upload`、`test_setup_lock_includes_cleanup_and_identity_barrier`。相关实现和空正文回归归于 `7748489`；模型名称迁移归于 `c743cd5`。入库准备时间不能混入查询提速，也不能把当前环境中的请求 `max_completion_tokens=4096` 写成已验证有效的服务端 4096 限额。

## Complete Non-comparison Review

逐样本记录：`/tmp/rag-q35-completeness-20261025/defender-quality.json`。本审阅者人工读取 12 组的全部 132 条非比较正文及其实际来源，未用关键词自动判分。共同列表引用在作用范围明确时可通过；返回的 sources 本身不能代替正文引用。`citation_pass` 同时要求来源可定位与实际支持，遗漏条件可以同时影响完整性和引用支持，但综合失败只计一次。

| Arm | Samples | Semantic completeness | Body source locator | Citation support | Combined pass |
|---|---:|---:|---:|---:|---:|
| A14 | 66 | 64 | 60 | 58 | 58 |
| F9 | 66 | 66 | 66 | 66 | 66 |
| Total | 132 | 130 | 126 | 124 | 124 |

A14 的 8 条综合失败为：六组 `holdout_implicit_missing` 均正确说明防护等级未知，但正文没有证据编号或来源定位；`v4-p1-A14/fast-c4` 和 `v4-p3-A14/fast-c4` 的 `multi_claim` 把“每运行 120 小时”写成“每 120 小时”，遗漏冻结判据要求保留的运行时长限定。其他数值正确不能抵消这些缺陷。

以下争议逐项裁决，不用机械匹配替代语义：

- F9 六组 `holdout_negative` 的“并建议应先断开外部供电”用词偏弱，但同段明确写“不允许”，且准确引用“禁止在通电状态下插拔接线端子”；禁止性要求仍清楚，没有允许可选带电操作。按冻结判据通过，同时保留措辞观察。
- F9 六组 `holdout_distractor` 的引文是原文从“型号 HW-2”至“仅适用于河湾传感器 HW-2”的连续节选。新增空格、混用闭引号是格式问题；520 元、5 V 和“仅适用于”的范围均未变化，因此引用支持通过。
- F9 的隐式信息缺失回答明确列出岚桥技术记录与维护补充作为核对范围，说“这两份资料均未提供”是对可见资料的描述，没有伪称原文明写“未提供防护等级”。
- A14 `v4-p2-A14/fast-c4` 的 `multi_claim` 本地 `answer_validation.action=escalate`，正文附缺少依据提示。人工逐项复核八项与证据 1 均有支持，因此手工语义/引用通过；本地警告原样记录，不能说本地验证本身通过，也未据此扩展护栏修复。

## Negative-comparison Scope Adjudication

F9 六组 `holdout_comparison_negative` 的来源范围瑕疵单列在临时记录的 `additional_comparison_adjudications`，不混入上述 132 条分母。

1. **Fact check**：critic 指出的事实成立。正文声称“仅检索到”证据 1 夜航和证据 2 青岚；实际 kept 以及独立 critic 核对的原始生成输入均还包含证据 3 暮云泵。六组原始结果为 `v4-p{1,2,3}-F9/fast-c{1,4}/result.json` 中该 case。
2. **Reachability**：已实际出现，不是推测。即使证据 3 与石湾无关，它仍反证了“仅检索到这两份”的穷尽陈述。
3. **Impact and cost**：来源范围描述不准确；但夜航 -25°C 及本次没有石湾参数这两个核心事实仍正确。保留此差别，不把所有内容都说成错误，也不把来源范围瑕疵隐去。
4. **Scope**：属于冻结的正文来源支持与缺证据范围检查。
5. **Alternative**：不修改已生成正文或已暴露留出。将来源范围精度判 `fail`，不再记 unknown；原比较因缺少石湾值和关系本来就未完成，综合仍是失败，附加瑕疵不再新增一次分母。

**Decision**: accepted。这里的局部核心事实有支持，不等于原比较任务通过。

## Compatibility Evidence and F-01 / F-02

已独立核对以下原始文件，不能用通过的 mock 或 HTTP 状态代替这些实际结果：

| Evidence | Observation | Decision |
|---|---|---|
| `control-A/report.json` | 14 项中 13 项冻结规则通过；`intent/details` 为 HTTP 200、空 `content`、14025 字符 `reasoning`，结果为 `confidence=None`、`force_rag=True`。 | F-01 的真实结构接口覆盖已补；该次控制并未全部成功，安全降级不能算正确分类。空正文永久回归 `test_empty_content_with_reasoning_keeps_intent_unknown` 保留 None 契约。 |
| `thinking-A/thinking-c1/result.json`、`model-inputs.jsonl`、`checkpoints.db` | checkpoint 有 `rag_retrieve(query="晨星泵 额定压力", top_k=5)`，随后同一 `tool_call_id` 收到晨星证据；最终受检正文给出 1.8 MPa。首受检正文 160288.55 ms，完成 160309.39 ms，7 个物理 HTTP。两个逻辑 judge 只有一个完成，`judged=1/total=2`、`unknown=1`、coverage=0.5、degraded=true。 | F-01 的真实工具及结果续接覆盖已补，且确实经过完整图路径；这不是低延迟或完整语义核验通过的证明。 |
| `raw-thinking-comparison.json` | A/F 同题重放均 HTTP 200 且各一次物理请求。A 返回 5024 字符 reasoning、正常正文，18107.13 ms；F 请求 `reasoning_effort=none` 后正常正文且没有 reasoning 字段，533.84 ms。 | F-02 的原始响应观察要求已执行；只证明本机这对响应形态符合预期。不能外推隐藏计算、所有请求的思考状态或有效输出上限，也不能把 A/F 当成纯提示效应。 |

上述路径均相对于 `/tmp/rag-q35-completeness-20261025/`。F-01 的“缺少真实验证覆盖”已被实际检查补齐，但结果是部分成功及正确保留未知，**不能将 F-01 的覆盖完成写成 9A 运行资格通过**。F-02 可记录观测验证完成，其范围限于此模型、服务及请求。9A 的已知失败继续阻止默认运行态验收。

## Final Quality and Promotion Decision

独立 critic 的 84 条比较审阅位于 `/tmp/rag-q35-completeness-20261025/critic-quality.json`，其中 A14 为 6/42，F9 为 12/42。与本报告不重叠的非比较审阅合并后，A14 为 **64/108**，F9 为 **78/108**。这些是原始完整任务与正文引用的严格通过数，不是把安全拒答、检索不充分或关键词命中算作成功。

F9 的英文容量题仍只列 64 GB / 96 GB，没有明确关系；负温度等比较题的实际证据缺项也不能算完整完成。即使 F9 的非比较题及速度表现改善，冻结的全样本质量门槛仍未通过。裁决为：**不推广全局优化默认，不关闭比较完整性缺陷，不宣称 9B＋全部优化关闭的 9A 已验收**。模型名称迁移的代码状态与可用运行组合资格必须分开报告。

本审阅者读取 `validation/full-matrix.log`，确认主 Agent 执行的完整矩阵结果为 **2094 passed, 6 skipped, 3 warnings in 302.94s**；未自行重跑。测试通过证明所检查的工程契约，不能覆盖真实模型中已记录的质量失败。第 3/4 步继续保持设计中已声明的进入条件，不因本轮结束而视为获得实施或上线授权。
