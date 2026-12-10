# Defender Design Review — PHM Agent Optimization

**Date**: 2026-09-13。  
**Review basis**: v2 requirements/design/tasks、根 AGENTS.md、defender 模板及实际 RAG/固定 OpenCode 源码。第一阶段在未读 critic 时独立归档 D 编号意见；随后读取正式 `review/critic.md`，对照修订完成下方裁决。仅写本文件，没有运行测试、模型或服务，没有安装依赖。

## Current Admission

**修订后的 v2 可进入红→绿实施，剩余 Critical/High 设计阻断为 0。** D-01/D-02/D-03 与正式 F-01/F-02 均有明确且可实施的设计解决方式。所有发现只在设计层接受修订，状态仍为 open，等待实际实现、永久回归、验证及 commit/tracking；这不是新模型能力、资源或真实 PHM 验收通过证明。

## Initial Independent Verdict (Historical)

分阶段方案可实施，最小范围合理：先在现有 native runner 中参数化冻结 profile，再通过 RAG 的外置配置与可选工具视图验证真实链。无需修改生产 Graph、数据库 schema 或外部组件源码。**现有 focused_eval 可复用；live_gate/系统 runner 不能完全原样复用来满足 v2 的原始证据和缺测停止承诺。两个 High 准入项需要在设计中明确最小补充，之后可进入红→绿实现。** 本文没有提前把任何实施或实际能力门槛标为通过。

## Independent Decisions

| ID | Severity | Decision | Evidence and required boundary |
|---|---|---|---|
| D-01 | High | accepted | `live_gate.py:57–68` 只比对模型输出与公共 `.json`，没有读取私有 `.raw.json` 或验证 raw_evidence_sha256。compact 的原始证据 gate 必须显式补充，不能仅沿用公共视图自证。 |
| D-02 | High | accepted | `runner.py:298–305,462–500,551` 中 GPU 缺测只产生 resource_gate=null，仍可保留主分 1、full=true 并派发下一案；新运行路径需要资源/证据缺测的主分与停止门禁。 |
| D-03 | Medium | accepted | `corpus.py:12,59,274` 当前拒绝 4096。增加可选 4K 允许值时应保持 CLI 的旧默认梯度，不直接扩大默认 GRADIENT。 |

### D-01 — Private Evidence Gate

1. **Fact**：`live_bridge.py:183–200` 已先保存完整 tool_record/http_evidence，再计算私有文件 SHA 并裁剪公共 proof。`live_gate.py:67` 仅检查公共 trace 与模型 tool output 相等，`:74–85` 也只读公共 proof，尚未实现 v2 所述“使用原始证据”。
2. **Trigger**：私有 raw 文件缺失、字节被改或错接另一 workspace 时，只要公共文件仍与会话输出相等，当前 gate 看不到该失配。compact 增加投影层后，单凭匹配的公共摘要更不能证明原始回执一致。
3. **Cost / impact**：沿已验证的 32 位 evidence_id 打开同名 raw、计算 SHA 并核对身份与输入 hash，是局部低成本改动；影响为错误的全链证据归属。
4. **Scope**：属于 REQ-003/004/006 与 Implementation Boundaries 4。无需重写十字段评分或复跑旧系列；只增强新回执验收及永久负控。
5. **Alternative / decision**：接受最小扩展：先保留当前 actual completed/public equality，再要求私有 raw SHA、tool/workspace/evidence kind、series/algorithm input hash 与公共视图对应，从完整 raw proof 验证新执行。缺 raw、改 raw、错 workspace、错输入 hash 都不得 full=true。历史原始文件与旧成绩保持原字节。

### D-02 — Unknown Resources Must Stop

1. **Fact**：`focused_eval.py:122–129,163,230–244` 已将资源失败和共享后置失败归为 null 并停止。系统 `runner.py:298` 虽采集 gpu_before，但随后只验证 RAM；`:470–471` 将缺 GPU 样本设为 resource_gate=null，`:482–487` 计算主分却不消费该 gate。`live_gate.py:18–34` 未要求 resource_gate；`:551` 只在 safe_to_continue=false 时停止。
2. **Trigger**：业务正常完成且一次 GPU 采样返回 None，系统仍可写 score=1/full=true 并继续。GPU 初始缺测但后续有样本也没有入口阻断。这与 v2 REQ-004/Measurement Integrity 的明确承诺不同；并非声称旧已测数据出现过这些缺测。
3. **Cost / impact**：在新优化运行的入口、结果落盘前和下一次派发前集中校验资源、usage 与截断状态，保留业务诊断，成本中等；避免未知被计为可用条件已满足。
4. **Scope**：属于本次复用适配。原始十字段 report_correct 可以保留为诊断，但主分、full 与 safe_to_continue 不可绕过运行资格门槛；旧系列不重评分。
5. **Alternative / decision**：接受最小门禁，缺测或资源不满足时主分 null、full=false、safe_to_continue=false，并归档原因；已确认模型漏调用/错误答案/输出限制仍为模型失败。永久负控覆盖 initial GPU None、样本中一条 None、资源不足、usage/truncation 未知以及完成业务后失联，不要求把无关业务实现一并重构。

## Reuse and Protocol Evidence

`focused_eval.py:50–63` 已按完整 messages/tools 预算派发，`:137–156` 构造原生请求，`:215–225` 原样回填 assistant message 和真实工具结果；`backend.py:104,125–151` 已校验并累积原生 `thinking`。因此可通过可选 profile 贯穿 prepare/run/warmup/manifest 实现 P0/P1/P2，而不重写后端或评分。`:293–308` 的冻结核验与独占目录必须保留，新增 options/think/seed/length 不应成为绕过冻结的 CLI 覆盖项。

固定 OpenCode commit `3104c1428ec91f809e5ab86631300de41eb6952e` 的 `provider/provider.ts:1021–1030` 允许 interleaved.field=reasoning；`provider/transform.ts:322–345` 把 reasoning part 放入 `providerOptions.openaiCompatible[field]`，包含空串。`session/llm/request.ts:124–127` 表明 temperature 必须同时启用模型 capability 才会消费 agent.temperature，topP 则取 agent 参数。v2 将 Ollama 对应字段改为 reasoning 与研究结论一致；实际 SDK→Ollama 的工具轮往返仍必须用原始响应及下一次请求核对，不能仅凭源码推断已经生效。原生 /api/chat 的 thinking 与 OpenAI 兼容消息的 reasoning 是两个契约。

P0/P1 固定其他预算可比较采样，P0/P2 固定采样可比较 Thinking；都固定每次 4096、最多六次及 180 秒。该 P0 不等于旧 1024 输出预算历史基线。不同原生实际输入、总生成次数、reasoning tokens/完整性和延迟应分别记录。替代模型/后端只能作系统配置比较，不能归因成单一模型效应。

## Compact View and Acceptance Boundaries

原十字段位于 `corpus.py:215–225`。真实时序最大值可来自 `live_contracts.normalize_series` 已验证的完整一列 mm/s 数据；其余所需设备/架次、源码版本、data/algorithm source 应从原 context/proof 保留。故障码、处置、周期、manual_source 仍需模型调用真实 RAG 选择 current 手册。`live_contracts.py:113–130` 已校验新算法完整 0-based ID 覆盖和有限输出，compact 应在该检查后汇总，不能因统计方便静默丢坏行或把统计分数改成故障码。task 筛选必须同时对应注册 task_id、目标设备/实例与本 workspace，保留省略数量，不能把空筛选结果称成功。

D-03 的最小实现可采用独立 allowed lengths 或可选参数，将 4096 加入显式允许范围而不改变旧默认；native create_case 已允许 >=4096（`focused_cases.py:61–63`）。live_prepare 和文档上传当前用 8K 案作为同 seed 的业务基准，验收目录仍含 8K，可复用，但必须核对四长度的业务数据与 oracle 一致，不能把 4K 路径硬替换为其他题目。

原生 45 案是 15 基础场景×三长度，90% 对应至少 41/45；真实十二案是三个基础场景×四长度，严格门槛为 11/12，末轮三事实合计 36 项的 90% 对应至少 33/36。未完成/unknown 保留在冻结分母中并单列。各档、各类结果必须另列；汇总门槛不是每个档位的可靠性保证。验收后若据失败调参，该 seed 集即不再是未见留出集，新验收须另取新 seed 并保留旧轮。新增 4K 不得删除困难证据、手册冲突或历史事实。

Pipeline/Responses/RAG 自身生成入口是独立覆盖台账；现有 recorder/session 的 usage 解析面向 Chat（`recorder.py:51–66`），不能拿 Chat 的完成门槛直接证明 Responses 事件、结构化输出或持久会话语义已兼容。允许对未能闭合的原版入口报告具体限制，无须为得到全绿而修改外部源码。

## Adversarial Adjudication

正式对象为 `review/critic.md` F-01/F-02；审查时 `design.md:15,26,33,37` 已包含本轮修订。

| Finding | Severity | Decision | Design resolution | Remaining evidence |
|---|---|---|---|---|
| F-01 | High | accepted | `design.md:31–37`：phase/selection/seeds、看过结果后转探索、重新冻结新 seed、固定 45/12/36 分母、完整可观测前提。 | seed 生命周期和重复/缺失/未知负控，原始 manifest→结果逐案关联；实现/commit 待补。 |
| F-02 | Medium | accepted | `design.md:15,19,25–27`：同模型 raw→仅说明→说明加 compact；工作流辅助指标与原生工具选择、其他入口分别报告。 | 单因素配置 diff、基础业务/真值一致、摘要不代做判断、真实工具调用与原始证据负控；实测待补。 |
| D-01 | High | accepted | `design.md:26` 已明确私有 raw SHA、ID/tool/workspace/kind/context 与输入 proof gate。 | 缺 raw/改 raw/假 public 来源永久红→绿，不再原封复用 public-only gate。 |
| D-02 | High | accepted | `design.md:37` 已明确起始资源、样本、usage、分配与截断资格门禁，主分 null/full=false/safe=false。 | GPU None/无样本/未知 usage 等进程内负控，实际资源与停止证据。 |
| D-03 | Medium | accepted | `design.md:15` 明确 live 4K opt-in，原 GRADIENT 与默认矩阵不变。 | 4K 显式入口、旧默认不变及跨长度业务契约回归。 |

### F-01 — Five-Step Decision

1. **Fact**：critic 对初版“首次留出之后的生命周期欠定义”成立。`focused_eval.py:269–299` 的现有 manifest 只冻结语料/选项/Thinking/工具，并不记录 phase 或 selection 来源；`analyze.py:177–195` 虽分列 unknown/missing，也不会替评测者保证重新调参后仍是未见样本。
2. **Reachability**：查看 1101/2202/3303 或 11/22/33 的失败后修改采样/说明或选 Gemma，再复用这些 seeds，会使验证参与选型；只看 41 个成功而忽略另外四个 unknown，也可误称完整可用。两者均是正常后续流程可发生的边界，不需要恶意输入。
3. **Cost / impact**：在冻结 manifest 记录阶段与选择谱系，并由验收汇总按预定清单判定完整性，成本低于另造评测框架；影响为推荐结论是否可信，High 合理。
4. **Scope**：属于 REQ-004/006/007/009，不要求扩大模型清单、改答案标准或把 45/12 案伪称独立业务样本。
5. **Alternative / decision**：接受当前最小修订。整数成功数是必要条件，不能替代完整可观测前提；41 成功加 4 unknown 不得宣称整体可用。unknown 仍为 null；每档/每类与完整 45/12/36 分母一起报告。后续调参必须新 seed、新冻结清单，并保留旧轮。设计层解决，实施与实际通过尚未取得。

### F-02 — Five-Step Decision

1. **Fact**：`runner.py:373–405` 明确指定每轮工具及参数/来源使用约定，且通过权限白名单限制工具；现有链确实包含工作流帮助。摘要和说明同时变化无法独立归因，与 critic 陈述一致。
2. **Reachability**：以 Thinking 加 compact 的新系统结果直接对比旧 non-thinking/raw，或把逐轮指定调用成功解释为自主规划改善，都可在不改评分代码时发生。
3. **Cost / impact**：同一选定模型做三臂对照并准确命名即可切断误解；属于实验解释的 Medium，不构成真实数据造假，也没有证据支持将正常 min/max 统计说成 oracle 泄漏。
4. **Scope**：属于 REQ-002/003/008。工具提供确定性数据统计是合理系统职责；最终故障/手册/来源仍由模型完成，原十字段与必要工具门禁不变。
5. **Alternative / decision**：接受 `design.md:15` 的最小替代实验安排：固定模型、预算和业务，依次 raw、仅说明、说明加 compact；保留原生工具选择测试，给真实链明确工作流辅助标签。无须为测完全自主规划重写既有 runner，也不能用此链代替 Pipeline/Responses/RAG 生成的独立覆盖台账。

## Honest Limits

本次解决的是可实施的设计与验收契约。原生 thinking / OpenCode reasoning 的实际往返、可选 compact 的 raw 完整性、资源未知停止、4K 输入及新 seeds 的模型成绩，仍须按冻结协议验证。无法承诺 Thinking、较短输入或 Gemma 一定达到门槛；方案允许在保留失败后继续有依据地优化或明确剩余边界。无新增范围外问题需要转单，未取得或声称任何新增 GPU、服务、代码测试结果。

## Stage B Independent Static Implementation Review

**Date / scope**: 2026-09-13。独立读取当前 `configure_phm_component.py`、`phm_system_eval/{live_view,live_bridge,live_gate,runner,acceptance,bridge,corpus}.py` 及对应新增/修改测试；本轮未读取 critic 的新增实施结论。只做源码路径核对，没有运行测试、模型、构建、下载或服务。原生 45 案的完成情况由主任务报告，本侧未将其作为系统阶段通过证据。

**Current implementation verdict**: 默认兼容、主 agent 配置、compact 数据来源与私有 raw 关联在静态路径上成立。仍有两处既有 High 的实施边界需要闭合：F-01 的系统联合验收、D-02 的案内后续派发。它们不否定前述设计准入，也不能在修复/验证前把整个阶段 B 或真实十二案验收标为通过。

### Configuration and Default Compatibility

`configure_phm_component.py:134–179` 对显式 profile 增加 build.temperature/top_p、model.temperature capability、reasoningEffort、输出 limit 和 thinking 时的 interleaved.field=reasoning。固定 OpenCode 的 `agent/agent.ts:285–286` 将配置 top_p 映射为 topP；`session/llm/request.ts:91,124–130` 合并模型 options 并读取 agent 参数，`provider/transform.ts:1468–1469` 消费模型输出限制。因此该实现有实际配置消费路径，不是只向 manifest 写值。

Modelfile 包含对应 num_ctx/num_predict/temperature/top_p/top_k/presence_penalty，profile alias 与默认 alias 分离。profile=None 时不增加 agent/capability/interleaved，仍为 reasoningEffort=none、output=8192 及原 Modelfile num_ctx；`render_tools(enhanced=False)` 和 live bridge view=raw 仍保留旧工具输出分支。`corpus.py` 仅在显式允许值加入 4096，CLI 默认仍为旧 GRADIENT。

这只确认静态配置路径。实际 pinned SDK→Ollama 的 reasoning/采样/输出上限及工具后续轮必须由 recorder 原始报文证明；新增 `test_phm_component.py` 只断言生成配置，没有执行该 SDK 路径。另固定 OpenCode 的 title agent 自带 temperature=0.5（agent.ts:234–240），本次仅设置 build 参数，不能宣称所有辅助请求一律采用 build 的采样；辅助请求应按实际 agent/报文归档。未据此新增能力结论或扩大修改范围。

### Raw, Compact and Identity

`live_bridge.py:187–202` 先保存完整私有 raw，再派生 compact 并移除公共 raw_response；失败只变 available=false/score=null，原始回包仍在。`live_view.py:21–41` 将 raw 时序重新规范化，与全部已验证 rows 及 input hash 对照，再计算统计；`43–56` 使用既有完整 ID/有限数值验证后汇总算法输出。task 同时匹配注册 task_id、work_dir、设备和实例（`:58–74`），device 按目标设备保留真实实体。代码不读取 oracle 或手册，也不产出故障决定。

`live_gate.py:17–44` 已新增公共输出匹配、私有 raw SHA、ID/tool/workspace/available/status/kind/context/arguments 对照，并验证公共 proof 是私有 proof 的一致投影；完整链最终从私有 proof 关联数据库输入与新算法执行（`:105–115`）。原 D-01 的 public-only 路径已被切断。新增 gate 测试覆盖缺 raw、改 raw、假来源、假 proof；compact E2E 覆盖真实结构的 256 行时序/新算法及 raw hash。本侧只阅读这些断言，不将它们记为亲自执行通过。

### F-01 Remaining Boundary — System Acceptance

- **Fact**：新增 `acceptance.py:6–32` 的 strict_acceptance 正确要求预定 ID 唯一、数量完整、score 为已知 0/1、safe=true，再检查成功数；但函数不读取 full_system_verified、末轮事实、usage 或资源。现有新增 acceptance 测试均是 45 案严格分母，没有系统 12/36 联合边界；系统 runner 未调用该函数。
- **Reachability**：传入十二个唯一 ID、十一分 1/一分 0、全部 safe=true，即使所有 full_system_verified=false 或末轮事实全错，该函数仍返回 passed=true。这是函数的现有通用严格分契约，不能被当成 REQ-007 的完整系统验收。
- **Cost / scope**：沿 F-01 补一个明确的系统验收入口，或在最终固定审计流程中组合严格分、12/12 完整链、36 项全部已观测且至少 33 正确，并绑定阶段/selection/预定清单，成本低；不需要改变原始 report_correct 或十字段评分。
- **Decision**：F-01 在系统验收层仍 open。正式宣称阶段 B 达标前需永久负控：11/12 严格成功但缺一条完整链、33 正确加三条未知、32/36 与 33/36、重复/未执行/已曝光 seed；不得仅使用当前 strict_acceptance.passed。该结论是静态推演，未声称运行了反例。

### D-02 Remaining Boundary — Stop Within a Case

- **Fact**：`runner.py:337–346` 已在创建模型会话前拒绝初始缺测，`:479–482,514–553` 保存完整样本并于结果落盘前执行 enforce_measurement_gate，能使后置缺测主分 null/full=false/safe=false。新增单元和 E2E分别覆盖函数字段负控及 initial GPU=None 不建立会话。
- **Reachability**：采样线程在第一个 probe/业务轮中追加 None 或低余量后，`:403` 和 `:453` 的后续 run_prompt 之前没有检查 samples；当前三轮循环只按 prompt 状态停止，资源 gate 在三轮结束后才运行。于是已观察到缺测仍会继续本案后续 prompt，不满足 design.md:35 的“出现未知状态停止后续派发”。
- **Cost / scope**：在本案每次新 run_prompt 前检查已采样状态、资源余量及必要就绪条件；异常保存现有原始证据并停止，最终沿用现有 null 门禁。无需扩大成生产 RAG 全局锁，也无需修改外部 OpenCode。
- **Decision**：D-02 的初始及结果落盘边界已有实现，案内后续派发仍 open。建议用密封 E2E 令首个完成 prompt 后采样变 None/不足，并断言第二次调用未发生；无需真实 GPU。当前未执行该负控，不把后置函数单测等同于案内停止验证。

以上两项已及时告知主任务。下一步仅需对既有范围补齐实现与永久验证，并取得真实 SDK/模型证据；本 reviewer 未改动业务代码、测试或旧结果。

## Stage B Fix Verification and Final Adjudication

**Review date**: 2026-09-13。先独立读取修复源码与测试，再核对正式 critic F-04/F-05 及持久化日志；当前 P3 实测期间没有运行测试、模型、服务、构建或下载。以下结论更新前节的初次静态裁决，保留原失效事实。

**有界实施复核结论：既有失效路径已切断，当前剩余 Critical/High 代码阻断为 0。** F-01 的系统联合验收、D-02 案内派发，以及正式 F-04/F-05 均有对应实现和测试证据；仍不提前 closed，提交/tracking、实际 OpenCode reasoning 往返与完整真实验收待主任务按实际结果闭环。本侧只读核验测试源码和他方执行日志，未独立重跑。

### Independent Findings Follow-up

`acceptance.py:36–58` 新增 live_acceptance：预定十二个唯一 case ID，至少十一项严格成功，十二条 full_system_verified，三轮最后一轮恰好包含三个指定历史字段，36 项均为已知 bool 且正确数至少 33。它组合 strict_acceptance 的完整分母与 safe 条件，缺一条链或一项未知事实不能通过。`test_live_holdout_requires_the_joint_chain_and_history_gate` 包含完整正控及 chain/unknown_fact/missing_fact/32 正确负控。最终运行结果仍需由主任务用冻结清单调用该联合入口，不能回退到仅使用 strict_acceptance。

`runner.py:76–78` 的 require_dispatch_resources 检查全部已保存样本；两个实际 run_prompt 调用点前均有该检查（`:428–430,480–482`）。一条 None 或低余量会在下一次 prompt 派发前抛出并进入既有归档/后置 null 门禁。对应两条永久负控验证“先正常、后缺测/不足”；初始 GPU=None 的进程内 E2E仍保留。这确认的是后续 prompt 不继续派发，不声称能中断已经发给 OpenCode 的单个请求内部所有生成步骤。

live readiness 调用现在传 `probe_tools=False`（`runner.py:348–354`），路径只做 bridge health 与真实 RAG 正控，不再遍历调用本案四个业务工具；旧 replay 的默认探测不变。新增 E2E明确断言请求只有 `/health` 和 `/api/retrieval`，避免预热时填充本案时序依赖缓存或提前执行算法。`readiness-red.log` 的失败来自当时还不支持 probe_tools 关键字，不能把该日志说成已经实际观察到预执行缓存；原旧源码的无条件工具循环是另一项静态证据。

### F-04 — Five-Step Decision

1. **Fact**：初版 private gate 可使 full=false，而 score 已在此前算为 1；旧后置门禁只处理资源/运行身份，critic 的事实成立。
2. **Reachability**：成功工具回执对应的 raw 缺失、SHA 或身份不符，属于实际归档失效路径；不同于模型未调用工具。正式红日志包含清分断言失败与四种私有回执负控。
3. **Cost / impact**：返回独立 `unverified_tool_evidence` 并让结果门禁消费该字段，是低成本的局部修复；错误保留成功主分与继续派发的影响支持 High。
4. **Scope**：属于 REQ-003/004 与原 D-01/D-02 证据边界，不要求重评分旧结果。
5. **Decision**：accepted，修复已落在 `live_gate.py:83–120` 与 `runner.py:42–50`：任何声称成功但无法验证的业务回执都进入独立清单，主分 null/full=false/safe=false，报告诊断保留。坏回执之后再有好回执也不清除该失效标记；仅漏工具/答错的模型失败仍可为 0。对应源码与红→绿日志已核对，commit/tracking 待补。

### F-05 — Five-Step Decision

1. **Fact**：初版只核对 public 元数据和 proof 子集，没有核对模型实际看到的 summary/raw_response；critic 陈述成立。
2. **Reachability**：同时修改 completed output 与 public 文件里的数值，保留真实 raw 和 SHA，旧路径仍认可。正式红日志的 raw/compact 两项正是该反例，并非已经发生过的模型实测篡改。
3. **Cost / impact**：用同一纯函数重建 public view 低于另造签名/证据协议的成本；当前没有发现统计错算或 oracle 读取，维持 Medium 合理。
4. **Scope**：属于可选 compact 与默认 raw 的模型可见证据契约；不扩展业务功能。
5. **Decision**：accepted。`live_view.public_evidence:11–34` 使用完整私有记录和投影绑定重建 raw/compact、hash、proof 与精简身份；`live_gate.py:47–54` 逐项比较完整结果。任何增加诊断字段或改变数值、单位、raw_response、精简身份都会破坏相等关系并交给 F-04 降级。`live_bridge.py` 在私有 raw 中保存最小 task_id 投影绑定后调用同一函数，不丢原始 HTTP。raw 和 compact 的改值负控均进入绿日志，其他字段拒绝由完整相等检查提供静态依据。

### Execution Evidence Read by This Reviewer

日志均在 `data/phm_system_eval/optimization-v2/`。这些是主任务执行结果，本 reviewer 没有重复执行或据此宣称实际模型达到门槛。

| Log | Recorded result | SHA256 |
|---|---|---|
| evidence-score-red.log | 13 failed / 33 passed，3.04s；含评分、派发、私有证明、联合分母及两种 public 改值负控 | 9767b31d856dcfd9df2231fcd8ab84377183afbf0646abeb9f0159acfb76bf9c |
| evidence-score-green.log | 52 passed，3.17s | 5ccc05cc2e6b8fecca15862df957a35447a5d8f9b79301a08c585708ddfbe802 |
| readiness-red.log | 1 failed / 1 passed，3.05s；新增 probe_tools 接口当时未支持 | 48513cf15e835f21e6423665fa2a168d4dd3661181049805e099b8efcbfc205a |
| targeted-regression.log | 285 passed / 1 skipped，3.62s | fdf8212f555fd4dbd3d53d6301ace721bfdfb88cd1c84aab25293d4a527797c4 |

本次核对源码 SHA：acceptance=`971580199ee5445cdee7e0e0f0e67dc402d83973d0fdf3a254f54204477f5390`；live_gate=`147a2fef39f39846648462fd1d3702727941e02275c47958bc9857693f629076`；live_view=`c6095ca0bd1b7a6171fb829b812e0e8f84773ced20611c70ee18902ea23b5e70`；runner=`7fe113f2b6728a83938b466401dba96e61f684fb783e9e05abcd47b8241abc40`。后续改动须按实际版本另行归档，不能将当前日志自动算到未来源码上。

## Bounded Exploration Addendum

**Review date**: 2026-09-13。仅静态核对 design A 节追加探索与实际 RAM 类型契约；未运行测试、模型、服务或修改实现。P2/P3 的耗尽次数来自主任务状态，本次没有逐案重新审计。

**Design admission**：P4/P5/P6 可进入有界实现，剩余设计 Critical/High 为 0。P4 对照 P2 仅提高每次输出至 8192，六次生成和全案 180 秒不变；P5/P6 分别对照 P1/P2，追加同一固定通用说明。设计明确不读取 oracle、不写具体 ID/答案、保留原 POLICY/语料/真值/grader，并将结果标为提示优化探索，足以避免改题或改分造成的虚假提升。

实现验收需贯通有效 policy 的三处消费：`focused_eval.py:166` 实际 system message、`:352` prepare 冻结 SHA、`:370` run 核对；当前仍引用原 POLICY，不能只新增 manifest 标签而未改实际请求。`focused_cases.py:157` 原初始预算也基于旧 POLICY；追加说明后须另外核对有效完整 messages/tools 的输入预算，不把旧估计当成新请求长度，也不为适配说明改动配对语料。P4 的 57344 输入上限加 8192 输出恰为 65536，继续执行每次派发预算、usage/截断和实际耗时门禁，不能因为扩大输出而放宽输入或 180 秒。旧 seed 101 属探索；配置选择后的留出生命周期和完整分母不变。

### D-02 Follow-up — Production RAM Type

1. **Fact**：`scripts/model_capacity/backend.py:19–22` 用 `/1024` 产生浮点 available_mib；`scripts/phm_system_eval/runner.py:36` 要求精确 int，存在真实类型失配。此前静态复核未把生产采样类型与该门禁连通，前节“无剩余 High”不覆盖这次新发现。
2. **Reachability**：正常 `/proc/meminfo` 读取得到的浮点值，即便余量充足，也会使 initial_resources_known=false；派发前检查拒绝新 live prompt，后置门禁亦清为 null。原生 focused_eval 的独立资源判断不使用此函数。
3. **Cost / impact**：影响全部正常 live 准入，支持 High；局部类型修正与一组生产采样连接回归成本低，接受修复。
4. **Scope**：属于既有 D-02，不扩展模型、资源阈值或业务功能，不重写旧结果。
5. **Decision**：accepted，当前实现仍待修复验证。仅 RAM 接受有限 int/float，拒绝 bool、NaN、正负 Inf，保留 3072 MiB 门槛和小数精度；GPU 维持实际 int 契约。回归应调用真实 system_snapshot 函数、只替换合成 meminfo 读取，再送入 runner 门禁，并覆盖 3072.0 与略低于门槛等边界；不要把生产采样截断为整数来迎合旧假数据。须在新的 live 测量前完成红→绿，当前无测试执行或关闭证据。

## Bounded Policy and RAM Fix Verification

**Review date**: 2026-09-13。仅静态复核上述追加范围和已有日志，未运行测试、模型或服务。**本范围剩余 Critical/High 为 0**；D-02 RAM 失配已修复并有永久回归及他方红→绿证据，仍待提交/tracking，不提前 closed，也不提前认可模型质量或新 live 完整验收。

- `focused_eval.py:41–67` 的 P5/P6 使用同一静态通用增量，没有 case/oracle 参数或具体来源 ID；P5/P6 options 分别与 P1/P2 相同，P4 相对 P2 仅提高 num_predict。原 `focused_cases.py`（含 POLICY、场景生成和 grader）相对当前 HEAD 无差异。
- `execute_case:179–182` 实际 system message 使用 profile_policy，`:209` 对包含该消息的完整 payload 计预算；`prepare:368–369` 保存有效文本与 SHA，`run:387–394` 在后端建立前核对有效 SHA 和原文。旧 manifest 缺原文字段时仍必须通过有效 SHA 核对，保留旧运行兼容。case 的 initial_input_estimate 仍是原 POLICY 的校准值；新增说明的请求预算由各步 budget 文件记录，不应在报告中将旧 case 估计冒充有效输入。
- `configure_phm_component.py:19,61–65,412` 在 API/CLI 均只接受 p0–p4；API 在创建 bundle 目录前拒绝 P5/P6，避免只应用采样却丢失原生专用说明。相关永久测试有明确拒绝断言。
- `runner.py:30–40` 仅放宽 RAM 为精确 int/float 并调用 isfinite，bool、NaN、正负 Inf 被拒，GPU 类型与 3072 MiB 门槛保持。`test_real_system_snapshot_fractional_mib_is_a_known_measurement` 调用实际 backend.system_snapshot，仅用合成 meminfo 替代读取，得到 8000.25 后接入真实门禁；相邻参数化用例覆盖 NaN、正 Inf、bool、字符串、None。负 Inf 和精确门槛的拒绝/接受在本轮属于静态依据，不虚称已有对应参数化实测。

P2/P6 的进程内工具回归检查每次实际请求的有效 policy、oracle canary 不出现、Thinking 及此前 assistant reasoning 保留；这证明 mock 执行路径，不能替代真实 Ollama/OpenCode 协议证据。P5/P6 的每条提示同时改变引用与结束推理的说明，只可归因为这份完整提示增量，不拆称某一句的独立效果。

### Evidence Read

以下日志由主任务执行，本 reviewer 只读核对。红日志中的 RAM 用例真实断言 8000.25 被拒；其余三红是 P5/P6 profile 或 profile_policy API 尚不存在，其中 P2 的失败不是 reasoning 已被丢失。绿日志只有两行汇总，不能据此额外声称独立重跑或全矩阵成功。

| Log under data/phm_system_eval/optimization-v2 | Recorded result | SHA256 |
|---|---|---|
| policy-ram-red.log | 4 failed / 62 passed，2.22s | 88fdd9b966f6efec28866d44304a1f5c4211667d6bd5305342ef5f4762df8ffc |
| policy-ram-green.log | 66 passed，1.98s | ba2a3e2a0184cff37185e60ef1f6922994e407af4cceac28e374609a45d037ea |

本次静态源码 SHA256：focused_eval=`5e20eabdcab6be7c65d70001f6b1374a6d026f601d87ce9e7b990de6c461459c`；focused_cases=`5f51e494a1fc993fc024ed95a19a04371e454cf30c1d8a7e12a7711701d30206`；runner=`0582ba69cdd9be00c7548a2e1a378bc68fa4707fbccdebb0f365669de8988771`；configure_phm_component=`a47e54265a120ab57eb92c91cf5f151b4c70d06146d6dce766a39d24b0b18eeb`。

## REQ-011 Independent Design Review

**Review date**: 2026-09-13。评审新增 REQ-011 与 Implementation Boundaries 6，仅阅读现有源码、锁定 SDK 与测试；未运行测试、模型、构建或服务。当前尚无本项真实 RAG 复现和红→绿结论。

统一可选 helper 的方案可实施：`models/llm_models.py:125,212` 两个 ChatOpenAI 工厂及 `agent/skills/generate/skill.py:706,731` 两次直接 SDK 调用目前均未提供 reasoning_effort。锁定 langchain-openai 1.1.13 的 ChatOpenAI 字段与默认请求构建支持 reasoning_effort；OpenAI 2.32.0 的 Chat Completions 参数支持 none/low/medium/high。采用显式 kwargs、unset 不发字段，可保持原请求；不需要扩展 Graph、shared_state 或外部模型全局参数。

### D-04 — Retry Scope at the HTTP Boundary

1. **Fact**：REQ-011 当前将一次关闭 Thinking 重试表述为“已配置的生成”，设计所改却是直接 SDK 路径。`GenerateSkill._invoke_with_reasoning:725` 确实只在 length 且非空 content 时文本重试；但 `aexecute:581` 使用 self.chain.astream，不进入该方法。HTTP 非 SSE 的 thinking 请求也调用 `harness.ainvoke`（`api/routers/chat.py:811`），SSE 调用 harness.astream（`:1384`），异步节点经 `_timed_aexecute`（`orchestrator.py:623`）。
2. **Reachability**：HTTP 模型若只有推理、耗尽预算，工厂新增字段会生效，但仅修改直接 SDK 的 length 分支不会令 aexecute 的下一次请求自动改为 none。现有流式重试重用 chain，并禁止已公开 token 后追加另一答案（`skill.py:653–657`）。因此不能用同步 SDK 回归声称所有 HTTP 生成均已恢复。
3. **Cost / impact**：若维持全部 HTTP 重试的承诺，当前设计存在 High 契约缺口；明确本次重试仅覆盖直接 SDK 是低成本的等价范围澄清，无须为未经真实复现的流式失效立即扩大实现。
4. **Scope**：请求参数贯通属于本项；完整流式耗尽恢复需要另有无公开 token、finish reason 留存和一次重试边界，不能通过共用全局 LLM 实例临时改参数。
5. **Decision**：accepted，待 requirements/design 明确范围。推荐本项保证所有现有工厂路径消费同一显式配置，直接 SDK 额外支持 length 空输出的一次 none 重试；HTTP 先按独立 none 配置取得原始请求与同题实测，不宣称新增该自动重试。若真实 HTTP 复现要求自动恢复，再对 aexecute 提供独立设计与回归。范围澄清落盘前不将此契约项记为关闭。

### Bounded Verification Suggestions

- helper 与两个工厂分别覆盖四种有效值、unset/空值和非法合成 sentinel；检查实际 Chat Completions payload 字段，而不只断言配置对象。非法值不进入日志正文或请求，且不可因环境变量存在就触发“已配置”重试。工厂已有单例与链缓存：配置以新进程启动生效，勿宣称修改环境可热更新现有实例。
- 直接 SDK golden 覆盖 length+空 content 首次按有效配置、第二次明确 none 且至多新增一次；stop+空、unset+length+空保持旧路径；unset+length+非空保持原文本重试；首个或重试 SDK 异常仍进入既有 LangChain/固定失败契约。检查失败不冒充成功内容或伪造分数；语义补生成与 SDK 原有传输重试分开计数。
- bundle 将新值仅写入 rag.env.json 与独立 manifest 字段，实际 build_launch 能消费；OpenCode profile、Modelfile、默认未配置 bundle 保持原意。用同一 bundle 同时设置 OpenCode Thinking 与 RAG none 的正控，避免把两个选项耦合。
- 进程内 HTTP 验证必须走真实所选异步生成/工厂路径，只模拟模型 transport 和检索；默认 fake harness 若遮住路径，不能证明参数已进入 HTTP 上游请求。真实验证分别标注 HTTP 参数生效与同步 SDK 重试，记录各自 token 上限和请求数，不以界面 fast/thinking 标签代替模型 Thinking 证据。

**Current admission**：参数贯通与直接 SDK 最小修复方向成立；Critical 为 0，需先澄清 D-04 的一个 High 范围契约。未发现必须扩大到新 Graph、评分或外部组件实现的理由。

### REQ-011 Final Design Adjudication

主任务已据 D-04（本轮 tracking 对应 F-07）修订 `requirements.md:21` 与 `design.md:30`：本项现在仅提供和验证独立 reasoning_effort 配置，**不新增直接 SDK 或异步 HTTP 的自动空输出恢复**，原流式/重试边界保持。先真实 RAG baseline，再比较同题 none/high 的实际请求；未来若需恢复，另设计未公开 token 边界。前节针对新增空 length 重试的实施/回归建议不再属于当前方案，不能从旧评审段落恢复已撤下的编码工作。

| Finding | Severity | Decision | Basis |
|---|---|---|---|
| D-04 / F-07 | High | defended-with-alternative | 配置贯通满足本次可控 Thinking 的目标；撤下未覆盖 HTTP 的自动恢复承诺，保留 `aexecute` 的安全流式边界。替代已在 requirements/design 落盘，实施与真实验证仍待执行。 |

五步终裁：事实与真实可达路径仍按前节核对成立；影响需要处理，但无需为此展开新的流式状态机；本项范围以最终明确需求为准；独立配置及分入口证据能回答当前能力问题，成本更低且不错误声称已解决所有耗尽路径。因此接受上述等价替代，**剩余设计 Critical/High 为 0，可开始本项红→绿实现**，不提前 closed。

最终测试边界是 helper/两个工厂/直接 SDK 初始与既有重试请求的一致参数、非法值脱敏、unset 请求保持，以及 bundle 的独立 RAG 配置实际消费。有效配置下也不偷偷把既有 SDK 重试降为 none；真实 HTTP 参数证明须覆盖异步路径。完整模型质量和自动恢复不属于本项准入结论。本 reviewer 未运行任何测试、模型、服务或构建。

独立轮完成后已读取正式 critic F-07，五步裁决与上表一致。其指出的同步双空终态在原提案扩大重试条件后可达：`skill.py:742–745,767` 仍可返回空字符串，再经 `execute:267` 返回 SUCCESS；当前旧条件下首次 content 为空则直接返回，并不发生该第二次请求。两种情况均未由纯配置方案新增恢复处理，不能写成空输出问题已经修好。`tasks.md` 现也已对齐为“参数贯通，分入口观察当前空输出/重试行为”，不存在重新要求新增自动恢复的执行项。

## REQ-011 Bounded Implementation Review

**Review date**: 2026-09-13。独立静态核对四个实现文件、两份新测试、持久红绿日志与三组 HTTP 原始附件；仅运行标准库的只读 JSON/SHA 核对，没有执行测试、模型或服务。**本项实现范围无剩余 Critical/High**。F-07 的 defended-with-alternative 继续成立：参数配置已实现，自动空输出恢复仍未实现或承诺；提交/tracking 与最终工程矩阵按实际结果另行补齐。

### Implementation and Regression Substance

`env_utils.py:81` 从进程环境取得原值；`llm_models.py:104–111` 是唯一允许值解析，unset 返回空 kwargs，四个允许值原样传递，非法配置使用不含原值的固定告警。两个工厂分别在 `:146,233` 消费 helper；`GenerateSkill` 的首次和既有重试 SDK 调用也均传同一配置（`skill.py:715,741`），没有自动降为 none。diff 确认原 length+非空条件、结果取舍、SDK→LangChain 异常分支与 aexecute 流式控制均未重构，亦无新增请求状态或共享状态键。配置仍以进程启动时读取为准，不支持对已有缓存实例热更新。

`configure_phm_component.py:48–49,86,109,418` 分别校验参数、记录独立 manifest 字段、写 RAG 环境及暴露 CLI；非法值在创建目录前拒绝。实际 `build_launch:262–263` 读取相应 env JSON，OpenCode profile 不由此选项改变。旧 bundle 缺该字段时仍可启动，未配置时不产生该请求字段。

新单元测试中两个工厂使用真实 ChatOpenAI 与 HTTP MockTransport 捕获序列化请求，覆盖 unset、四种有效值和非法 sentinel；不是只核对 kwargs。直接 SDK 测试验证两次调用的配置一致、原 6144 上限及 `/no_think` 文本保留，其 SDK 对象本身被 mock。失败回归注入 SDK 构造异常并验证原 LangChain 分支，没有把它夸大为所有异常位置的逐项注入。

新进程内 E2E 恢复真实 fast_generate_async/get_llm，仅模拟检索与上游 transport，实际经过 `/api/chat` fast 路由、异步 ChatOpenAI 序列化，并核对回答及来源；因此避免了默认 fake harness 遮蔽参数的错误。它不是 thinking 图或 SSE 路由的永久回归，后者本次由已有实现不变及下面真实 HTTP 附件提供有限证据。没有证据证明或宣称自动耗尽恢复。

### Evidence Read

日志在 `data/phm_system_eval/optimization-v2/`，均为主任务执行记录，本 reviewer 未重复运行。红日志部分失败来自新 bundle 参数当时不存在，不能全部称为真实服务失效。

| Log | Recorded result | SHA256 |
|---|---|---|
| rag-reasoning-red.log | 16 failed / 4 passed，2.43s | cb9876de0767587ed551524327fbc7b9d51ff8882a10eab533a75f58d6b49e3c |
| rag-reasoning-e2e-red.log | 2 failed / 1 passed，2.33s；none/high 未进入 HTTP 上游请求 | 352b142cf6b7674ce94f28119a03d66ab2cb90a444ccb9fa9713e87b47433a6e |
| rag-reasoning-green.log | 33 passed，4.64s；含关联旧回归 | 87a83f74bb5cc5d91d6cf007ab2929bad20a494a2540e073921a5059c0b15d69 |

逐项读取 rag-baseline/rag-none/rag-high：每组 3 个 HTTP 用例，实际是 2 个不同问题，其中第二题分别经 fast/thinking 路由；每组 6 条 provider 记录，共 18 条。baseline 请求全部省略 reasoning_effort，none/high 请求分别全部使用指定值。全部请求的紧凑 JSON 重序列化 SHA 与 record.request_sha256 匹配，全部原始 response.body SHA 与记录相符；全部上游响应完成且 HTTP 200。三组各一个真实流式 provider 响应由 thinking 图使用，其余为非流式请求。none 的全部响应没有 reasoning 文本，baseline/high 保留该字段内容，支持模型参数实际生效。

9 个 HTTP 用例均为 200，已核对最终答案的目标事实与当前来源：WARMUP-OPT-V2 的 17 天，以及 PHM-SYN-0001 当前手册的 11 天和 SYN-INSPECT-BALANCE，未将 superseded 版本作为答案依据。这是同题参数验证，不是 9 道独立问题、完整 PHM 留出矩阵或新自动恢复证明。每组流式响应的 input/output usage 仍为 null；所有 configuration 均明确 background_download=true、timing_comparable=false，不能由这组延迟算严格性能提升或完整 token 容量指标。

本次源码 SHA256：models/llm_models=`8a2101997bbe8f62ed53c6632c3f7c37dcf2e59b3cefa53c5db218b1d38f1a5a`；utils/env_utils=`1900cb126fb224478679d08cb1756b44c4ccc5bd8714089bc219cb2133afd81c`；generate/skill=`b77eb4c568a32657a59d51a50fe06fa69d9beda9865c70e428731610880492bf`；configure_phm_component=`4b647e4cf615d450ed180104f29f7b40cf1511a5511c2c3f45d405781a461cac`。两份新增测试 SHA256：unit=`0793a55e4de42b31cd63a77ada2da60f785e9f48d921daf88ba9fc96091e8c7d`；E2E=`9073faffa8bba29174d17ab18fd558c61dd105e7713e5c9eda4525e9ec337db1`。

## Gemma Candidate Bounded Design Admission

**Review date**: 2026-09-13。独立读取 REQ-009 的 Gemma candidate addendum、可复用执行器与冻结 Google 12B 卡后，再读取本轮 critic 结论。只做设计评审，没有运行测试、模型、服务、构建或下载。**新增设计 Critical/High 为 0，可以进入 g0/g1 的红→绿实现**；这不代表已通过共享 16 GiB 容量、工具协议或模型质量验收。

固定模型/量化、Ollama 0.34.0、f16 KV、64K、单并发、每次 4096 输出及原 180 秒/六次生成，仅在 g0/g1 间切换 Thinking，范围足够小。`focused_eval.profile_options` 可复用显式配置，原 POLICY/TOOLS/grader 及默认 profile 无需改变。已有 prepare/run 的有效 policy、options、tokenizer 和语料 SHA 校验、完整请求预算、模型 digest/驻留以及共享 RAG 正控可沿用；不需要新增业务编排或修改其他组件。

冻结 Google 模型卡 revision 为 `707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7`，本地 markdown SHA256 已核对为 `04a06469e3d83b941eaa776a3647b8690b5a7cc5c833af2381e5345bb1bb45c0`。卡片 `:366–372` 支持 temperature=1、top_p=.95、top_k=64；presence=0 与 output=4096 是本次实验约束，不能合称官方完整默认。卡片 `:389` 对历史思考的例外是工具调用轮；现有原生执行器只在后续工具轮保留 assistant thinking，符合此范围。生成 g1 bundle 并不自动证明 OpenCode 的新用户轮历史处理和实际模板已验证，仍需独立协议证据。

实现验收保持以下边界：

- g0/g1 的完整 options 相同，仅 think 不同；禁止由 OPTIONS 默默继承 Qwen 的 top_k=20 或 presence=1.5。旧 profile/default 逐项保持，g0/g1 的 policy 返回原始字节，P5/P6 增量不进入候选。
- 显式 Gemma tag 与独立 backend URL 绑定实际 digest、模板和 Gemma tokenizer；不能仅从 profile 名推断模型身份。bundle 中 Modelfile、OpenCode capability/effort 和有效请求一致，已有 RAG 独立 effort 不与之隐式耦合。
- 同 seed/kind 的问题、事实、工具 DTO 及 base_scenario 保持配对；Gemma tokenizer 可改变填充字节和实际长度，必须分别记录完整输入，不宣称跨模型的长正文逐字相同。正式留出不得复用用于探索和选择的 seed。
- 装载前核验旧 0.24 与新 0.34 两个 daemon 的实际驻留，再按已有规则只管理自有模型/进程；单个 `/api/ps` 为空不代表整卡无其他模型。共享 RAG 仍以相同 boot/PID/start_ticks、设备和正控证据为准。context_length=65536、完整 GPU 装载、768 MiB 余量、3 GiB RAM 与 usage/样本未知门禁不放宽，失败保留 null/0 区别。

纯配置及密封协议回归通过后才能进入真实候选运行。Qwen 0.24 与 Gemma 0.34 的结果属于模型、量化、tokenizer 和服务配置的组合对照；只有同一候选 g0/g1 配对才可讨论本轮 Thinking 单因子。独立 critic 同样未提出新增 C/H，现有 findings 的提交/tracking 状态不因本设计准入提前关闭。

## REQ-008 Naming Addendum Design Admission

**Review date**: 2026-09-13。独立核对新增设计、原版 Entity 与固定 OpenCode 工具注册，再读取本轮 critic 报告；仅静态评审，没有运行测试、模型或服务，也未复核主任务同步报告的新 PHM 矩阵。**新增设计 Critical/High 为 0，允许 opt-in 别名进入红→绿实现**。

命名缺口真实：`PHM_entity/app/crud.py:43` 写入 workspace 指引的名字是 knowledge_retrieval，而当前生成器只写 rag_search.ts 并允许 rag_search（`configure_phm_component.py:196,236`）。固定 OpenCode `src/tool/registry.ts:185–195` 按文件 basename 注册默认导出，因此增加 knowledge_retrieval.ts、复用相同 TS 字节即可形成期望 ID；无须修改 Entity 指引、RAG 内部 MCP 或重写检索实现。

同字节适配保持 query/top_k、缺省 top_k=4、固定 loopback HTTP、execFile 无 shell、超时/取消和返回上限；原 `normalize_retrieval` 的 empty_or_unavailable 与 score=null 语义也不变。别名只新增一个工具名及精确 allow，默认 `*` 和其他权限保持，原 rag_search 仍存在。关闭选项时文件、权限及 manifest 新键均不出现，目标使用新 bundle，不触碰已冻结 holdout。

永久回归应直接比较两份 TS 字节，核对开关前后的权限差集仅为 knowledge_retrieval，默认 manifest/文件保持；CLI 开关必须传到 render。实际 OpenCode 正控要保存最终 session 权限、精确 knowledge_retrieval 调用名和参数、completed 状态与实际非空 HTTP 证据。若 session 有自己的 deny-all/白名单，必须验证最终规则，而不能只凭 bundle JSON 的 allow 判可用。

现有 holdout runner 仍明确要求 rag_search（`runner.py:232,249,280`），本项不需要放宽该 grader 或改写历史成绩。两个工具同时可见会改变新 bundle 的工具 schema，因此新正控独立归档；强制名称成功不代表自主选择成功，也不代表内部 MCP 工作流或全部 PHM 入口已验证。critic 同轮结论与独立核验一致，没有需额外修复的设计 C/H；实现、真实正控及提交/tracking 仍待完成。

## Final Bounded Implementation and Results Audit

**Review date**: 2026-09-13。独立静态核对 g0/g1、可选检索别名、相关永久测试与 fallback 测试的最小修订，再读取本轮正式 critic 结论。以标准库只读解析本轮日志、45 个原生留出 result、12 个 live 留出 result/probe、实际别名 session/result 和浏览器回执；未运行测试、模型、服务、构建或下载，未改实现、测试及原始数据。以下测试结果均来自主任务已执行的持久日志，不能称为 reviewer 重跑。

**Verdict**：本次已实现范围没有剩余或新增 Critical/High。Gemma 配置与模拟协议回归可以接受，**Gemma 真实模型质量、实际协议及共享容量仍待实测**。原生 P5 留出没有通过；真实 PHM 子集的工作流辅助完成率不能替代通用代理质量门槛。现有 F-07 的 defended-with-alternative 保持，commit/tracking 不提前 closed。

### Implementation Scope

- `focused_eval.py:38–68` 的 g0/g1 都使用 65536 窗口、4096 输出、temperature=1、top_p=.95、top_k=64、presence=0，仅 Thinking 不同；`profile_policy` 返回原 POLICY，旧 profiles 使用 OPTIONS 副本。`configure_phm_component.py:19,65` 接受显式 g0/g1，继续拒绝 P5/P6，避免丢失其额外提示。单元回归比较完整 options、policy 和 bundle；`test_qwen35_focused_defender_e2e.py:133` 将 g1 加入实际 execute_case 请求组装/Thinking 续轮保留回归，但 backend 是受控替身，不能据此声称 Gemma/Ollama 0.34 的真实输出已测。
- `configure_phm_component.py:45,88,199,236–243,424` 的别名开关默认关闭；默认没有新增文件、permission 或 manifest 键。开启时同一 `tool` 字符串生成两个 TS 文件，仅添加精确 `knowledge_retrieval` allow，保留原 rag_search 和其他权限。本次独立比较推荐 bundle 的两份文件字节相等。未扩展检索语义或修改现有 holdout grader。
- `tests/unit/test_p2p3.py:123` 明确让 `get_local_embeddings` 失败，再断言临时 MemoryStore 的 LIKE 回退仅命中 m1；生产 `MemoryStore.retrieve_semantic` 本来就在依赖异常时返回 None 并选择 LIKE。工作树 diff 中该修订仅涉及测试，`agent/memory/store.py` 没有变更。这比原先允许真实 embedding 加载的用例更能证明既定降级；两次先前中止矩阵不能改记为通过。

### Reconciled Results and Limits

| Evidence | Independent read-back | Decision and boundary |
|---|---|---|
| native-p5-holdout | 冻结 schedule 的 45 个 ID 与 45 个 result 完全对应；17 个 score=1、28 个 score=0、unknown=0。单工具 6/9、工具链 3/9、多跳 7/9、版本冲突 1/9、缺证据 0/9。 | acceptance.complete=true、passed=false 正确。是 **17 通过、28 失败**，未达 41/45；不由探索 4/5 或全部完成推导稳定泛化。 |
| live-p0-holdout | seeds 11/22/33 × 4K/8K/16K/32K 的 12 个 result 全部 completed、score=1、full=true、safe=true；末轮 fact_hits 共 36/36。 | 12/12 业务报告与选定真实链满足冻结门槛；属于明确工具和顺序的工作流辅助完成率。原始结果中的 full 不代表所有算法、全 PHM 入口或无辅助自主规划。 |
| final probe format | strict_passed 为 10/12；seed33 的 4K 与 32K 原 `round-3-probe.json` 都使用 Markdown fenced JSON，三个事实值正确。 | 原 strict 失败保留。事实 36/36 不等于所有输出契约通过，36 是跨长度的事实观察数，不是 36 个独立基础事实。 |
| live observed resources | 从 12 个 result 重算最大实际输入 44468、GPU 峰值 13983 MiB、最小余量 2320 MiB。 | 主报告数字一致；配置窗口 65536 不代表已经测满 64K，更不能外推多用户/GPU 业务算法争用。此处核对 result 汇总，没有重跑采样或重新执行每条私有 HTTP 证据验证。 |
| actual alias | alias-live/session 最终权限为 deny-all 加精确别名 allow；result 恰有一次 knowledge_retrieval completed 调用，参数为 WARMUP-OPT-V2 维护周期、top_k=3，返回 evidence_returned 和真实非空资料，最终回答 17 天及 WARMUP-OPT-V2。 | 是实际名称协议正控，不是回答提到工具名。检索输出 score 保持 null、证据标为不可信；此案独立归档，不加入 12 案，也不证明自主选工具或内部 MCP 全工作流。 |

### Persistent Verification Logs

日志均位于 `data/phm_system_eval/optimization-v2/`；以下 SHA256 已在本轮只读核对。

| Log | Recorded result | SHA256 |
|---|---|---|
| gemma-profile-red.log | 3 failed / 35 passed；新 profile/接口缺失的红，非真实 Gemma 推理失败 | fa6d606085e3406bf0717418e08eefe3c8f6f8983353abe27ecf8903880ff09f |
| gemma-profile-green.log | 44 passed，2.29s | cd10611e7f3a91886527f831ffa586278b39d86d0e3120aa194fea4b542c8a4e |
| alias-red.log | 2 failed / 22 passed；新参数缺失 | 7bfd29068c0ec5f88f8abb0fb71554123e98c0ea717aa0306850b01e3f3ee229 |
| alias-green.log | 27 passed，2.06s | 26dc29f35b17249e421dbef4725e96308166f3b1fb3de69b724740a1c7158023 |
| full-matrix-sealed.log | 1561 passed / 9 skipped / 3 warnings，78.72s | fd47127890acf5a966b2c76741bc8d95a296e9ecd57f3b1e50f9b42065408744 |
| browser-regression.log | 11 routes、POST、SSE；184 upstream tracked files unchanged | bcb5580e5cbf502edc7ee3333e273c0829661379c685dbbc64f3e7b984e11ad8 |

完整 pytest 日志摘要后的解释器退出阶段另有 swigvarlink DeprecationWarning，不能称为无警告。浏览器测试源码确实启动真实 Vite/浏览器、比较 git 跟踪文件的运行前后 SHA；HTTP 业务上游是测试替身，因此证明路由适配与文件未改，不代表所有真实业务界面交互。持久 proof 记录 184 和 unchanged=true，没有保存完整逐文件前后映射，本 reviewer 未重新计算上游工作树快照。

主报告对原生失败、12/12 与 10/12、后台下载导致 timing_comparable=false、RAG 两题九次请求及流式 usage null、固定业务范围均有对应限制。五步复核 F-02 的报告约束：`runner.py:449–477` 明确指定工具顺序和字段，事实与可达性成立；省略辅助标签会扩大读者对自主能力的理解，补一句成本低且属于本报告；沿原 accepted 决策要求显式写“工作流辅助完成率”，不需要改实现或重跑模型。收尾只读复核已确认主报告新增该标签与逐轮辅助解释，F-02 本项报告对齐满足；Gemma 质量待测的明确措辞也已反馈主任务，不新增 finding。其余既有五步裁决保持；只剩实际收尾 commit/tracking 与尚未完成的候选实测按授权继续，不能把暂时未测记为永久阻断。

## Sampler Protocol Bounded Results Review

**Review date**: 2026-09-13。按已准入的双请求诊断，只读核对 sampler-protocol、sampler-sources、派生 sampler JSON 及主报告更新；没有运行测试、模型或服务。本节仅追加评审，没有改动生产代码、profile、既有语料或成绩。**新增 Critical/High 为 0，接受当前有限结论**。

源码四份 SHA 与 manifest 一致。`runner-ollamarunner-runner.go:766–767,897–910` 直接将 logits 交给 sampler，构造仅接 Temperature/TopK/TopP/MinP/Seed/grammar；`sample-samplers.go:19–26,83–170` 无 presence/repeat/frequency penalty 字段或变换。原始 journal 的 15 条 runner 记录均为 `--ollama-engine`，模型 blob 与本次 model-show 的 FROM 一致，journal SHA 匹配 audit。preflight 记录服务版本 0.24.0；本 reviewer 对 `/usr/local/bin/ollama` 只读计算的 SHA 与记录 `b2e45ade9cb754a079f74645e1183d613f582d98f7354b05f4f9a5bd81f8e0c9` 相符。这是版本、引擎和文件身份的对应证据，未做可重现构建，不能推广到其他引擎或 Gemma 0.34。

| Check | Independent result |
|---|---|
| Input and request freeze | source_request SHA 对应旧 `native-p3-short-exploration/cases/multi_hop-s101-t4096/request-0.json`，两份诊断 messages 与其逐项相同。两请求文件 SHA 与 manifest 一致；递归比较仅 presence_penalty 0→1.5、repeat_penalty 1→1.1 不同。 |
| Fixed request settings | 同模型、seed=731、think=false、num_ctx=65536、num_predict=256、temperature=.6、top_p=.95、top_k=20、frequency_penalty=0、repeat_last_n=64；固定 A 后 B。未换题或读取新 holdout 答案。 |
| Actual output | 两原始流均有一个 done=true/stop 终态，prompt_eval_count 均2101、eval_count 均53。逐块重组 content/thinking/tool_calls 与 response.json 相符，生成字段完全相同；无工具调用。 |
| Generated-message hash | 去掉 role，仅序列化 content/thinking/tool_calls，使用 ensure_ascii=False 和 JSON 默认分隔符，独立复现两份 `8292c87662d23315f0f12e12cb1ff4630721e826e013aedfdef5d58e68e1016f`。不是把含时间/性能字段的整个 response 判为相同。 |
| Raw and derived evidence | 派生 `phm-model-optimization-sampler.json` 引用的28份附件全部存在且SHA相符，source_audit/protocol 与原 audit/verdict 完全一致；派生文件本轮SHA为 `2408353e97122f796d534b27edbebebec5868f6b0ba71f82e0a5ccc8abeb43c0`。 |
| Resource observation | A/B 分别保留3/2个 GPU 样本，complete=true、无null；峰值13668/13667 MiB。shared-before/a/b 记录同一 RAG PID/start_ticks、CUDA embedding、CPU reranker 和健康状态。样本只用于本次诊断留痕，不构成新的容量或速度比较。 |

manifest 明确 independent_quality_samples=0、timing_comparable=false，后台仍下载 projector；verdict 的 quality_score=null。另有单独预热记录（输出2 tokens），所以“两个请求”指 A/B 诊断，不是声称整个装载过程仅有两条推理请求。首次 inline 启动的 ImportError 保留在 sampler-protocol.log（SHA `9f699105404bad6745aaf2714de82a01567153131b3d2936b6980eca9576b7cb`），没有将该启动失败或预热混入质量分母；未因修正导入而重跑旧质量实验。

清理记录包含初始0.24驻留为空、加载本次digest、只对自有alias执行unload、响应done_reason=unload及后置models=[]，可支持Qwen清空。`waiter-resumed.json` 的PID与既有 candidate-waiter-owner 的boot/start_ticks/cwd/argv记录相对应，但恢复回执本身仅有pid/resumed；本轮指定附件没有保存恢复前的0.34空驻留及fresh进程身份比对。因此只确认已归档的Qwen卸载和恢复记录，未独立证明“当时两个daemon均为空且重新比对身份后恢复”的完整时序；已反馈主任务，不能用事后快照补写历史。此证据精度边界不改变A/B输出观察，也不要求额外服务操作。

主报告已把表头改为 Requested，明确请求配置值与采样消费不同，并将源码限制、固定输入/seed/顺序/预算的相同输出分开陈述。前文关于采样配置一致的评审同样只指请求参数贯通。一次双参数组合诊断不证明普遍参数无效，不分别识别presence与repeat的因果作用，更没有实证旧Thinking失败的全部根因；原65探索、45留出及真实业务成绩不改。当前报告保留这些限制，未把有限协议观察包装为新的质量通过。

## Gemma Guidance Incremental Implementation and Results Review

**Review date**: 2026-09-13。独立静态审查当前未提交的 g2/g3、golden、单元与 E2E 修订，并以标准库只读解析40案原生、2案真实PHM及相关附件。仅追加本文件，没有运行测试、GPU、模型或服务，也没有检查尚在运行的56K容量结果。**本增量无新增或剩余 Critical/High；实现可接受，当前证据不足以推荐 Gemma 替换已完成12案留出的 Qwen 配置。**

### Implementation and Test Substance

`focused_eval.py:38–79` 的 diff 仅增加两个 profile、新提示分支及对应 options/Thinking 映射。g2/g0、g3/g1 的完整 options 和 Thinking 分别一致；新提示是静态文字，无 case、seed 或 oracle 输入，准确区分展示行 DOC 编号、工具返回裸编号、单数 source 与复数 sources，并只在题目明确允许时使用 null。没有输出修正器、评分放宽或预算增加。静态 AST 与 HEAD 比较确认 P5/P6 原后缀逐字不变，golden 同时保存旧后缀和独立的新后缀；本增量不是逐字迁移 P5/P6。

单元回归直接比较 options 与两份 golden，调用真实 prepare 验证有效 policy 原文/SHA，篡改原文后要求 run 在创建结果目录和供应端请求前拒绝。`test_phm_component.py:151–154` 覆盖直接 render 拒绝，新增 CLI 回归覆盖 argparse 拒绝；生成器的部署 allowlist 未加入 g2/g3。`test_qwen35_focused_defender_e2e.py:133` 增加 g3，通过真实 execute_case 与受控 backend 检查实际请求的 policy、输出预算、thinking 续轮和 oracle canary 隔离。它是密封协议回归，不能称为全部 OpenCode/Gemma Thinking 入口的实测。

以下是主任务已执行、reviewer只读核对的日志，红失败来自新 profile 尚未支持，不冒称实际模型故障：

| Log under optimization-v2 | Result | SHA256 |
|---|---|---|
| gemma-guidance-red-complete.log | 5 failed / 51 passed，2.22s | 6c9e0c7c0ea3cfa4c8a4e9a0a92c705e0800b85e6c40f4f57ad7f243f79ccd8a |
| gemma-guidance-green-final.log | 56 passed，2.29s | b10bd7671f6515b3ffb55efe1b209d1794eceddff6477751b2377ce8ee562d38 |

此前1561 passed的全量日志属于新增g2/g3前的版本，不能自动算作本次补丁的完整矩阵；最终全量及commit/tracking仍按实际执行结果另行闭环。已将这项交付措辞反馈主任务。

### Frozen Protocol and Native Results

四组 manifest 的 schedule 与实际 result ID 集合完全对应；g0/g1各15案，g2/g3各5案。g0→g2、g1→g3 的同题4K case SHA全部相同，g2/g3的五案彼此也逐字相同；tokenizer、工具schema和采样固定，唯一新增实验因素是policy后缀。policy原文SHA与manifest相符，g2/g3同为 `a8835579f5fa6d0849d6db72dede9718f445c9704eb9dd865fbd96a5e11a5c30`。

独立读取77份原生实际请求：全部 system policy、Thinking、options与各自冻结manifest相符，均未出现对应case的oracle canary；新提示本身没有具体业务ID、来源答案或真值。g2/g3各自五个源码快照均与当前文件一致，含focused_cases/工具执行及grader，未因新增提示改旧评分。当前focused_eval SHA为 `d8118e75bb446b591fe399f5075223940206c9bd27572b29eeedb088fcb21cb1`；golden SHA为 `73c8d284f68e68a8b66adeaaf053382ac6bbab388ffb88cb0a7f33c530317c49`。

| Profile | Strict | Tool cases | QA cases | Matched 4K strict |
|---|---|---|---|---|
| g0 | 4/15 | 4/6 | 0/9 | 1/5 |
| g1 | 7/15 | 6/6 | 1/9 | 3/5 |
| g2 | 2/5 | 1/2 | 1/3 | 2/5 |
| g3 | 3/5 | 1/2 | 2/3 | 3/5 |

40案均取得终态、unknown=0；其中g1有两案status=output_limit，而非全部status=completed。独立核对这两案为 missing_evidence/16K 与 version_conflict/4K，均 eval_count=4096、done_reason=length，按质量失败0保留。g2/g3单工具题虽然最终答案严格正确，但g2先两次调用错误的lookup_asset，g3重复调用已完成的lookup_manual，原tool_protocol_correct=false与总体0正确，不能用最终答案反向抹去过程错误。各组实际输入极值与step记录一致，全组最大31976，GPU峰值12661 MiB；这是所测输入范围内的共享装载观察，不是任意64K能力证明。

### Real PHM and Reporting Boundaries

两案g0真实PHM均为completed、score=1、full=true、safe=true，资源与usage门禁通过；末轮事实6/6，但严格probe JSON为0/2。六轮原始probe文本均有Markdown代码围栏，不能把事实正确改记为严格格式通过。实际输入分别13376/25815，GPU最高12620 MiB；记录无compaction或pruning。

独立核对24份实际provider请求：均属于这两个session、使用同一 `phm-gemma4-12b-it-qat-g0:ctx65536`、reasoning_effort=none，记录completed且usage可用。实际completed工具回执引用的8份私有raw文件SHA全部匹配；这支持所选原版链及静态门禁证据，没有重新执行服务或以此声明所有PHM算法已经验收。

`phm-model-optimization-gemma.json` 的631份引用附件（约10 MiB）SHA全部匹配；40个原生和2个live派生case字段与原result逐项一致。本轮派生文件SHA为 `b690ad5647a346dca4db9a142568c82291c9d7bf8008f58d04114823b46b5c2c`。主报告的4K配对、原生分母、两案真实链、6/6事实与0/2严格格式均受原始记录支持，明确是旧seed探索及工作流辅助小样本，没有正式Gemma留出，也没有把g2/g3提示效果归给未消费它的OpenCode配置。

此前 sampler 派生文件SHA仍为 `2408353e97122f796d534b27edbebebec5868f6b0ba71f82e0a5ccc8abeb43c0`，Requested表头、0.24引擎范围、非可重现构建与非质量失败根因的限制保持。P5/P6失败须归于当时模型和有歧义的提示组合，旧分数继续保留。Gemma与Qwen存在模型、量化、tokenizer和后端差异；不能归因为纯权重，也不能由较低观测显存推出质量更好。继续保留Qwen作为已测业务范围的暂定配置有依据，但原生留出未过与整体能力限制仍有效。本轮没有评审未完成的容量边缘探索或给其填入通过结论。

独立轮完成后读取critic同轮结论，未发现裁决分歧。沿F-02五步核验其术语精度建议：`focused_cases.py:138` 的题目直接给出设备→时序→手册顺序，称为完整“独立规划”会扩大实际任务范围；此风险真实、文案修正成本低且属于报告，接受“工具选择与依赖执行诊断”的准确表述，无需改变评分或实现。收尾读回已确认主报告采用该措辞并注明原生题也有步骤约束；当前无待修代码C/H，完整工程矩阵与commit/tracking仍不得提前视为完成。

## Completed Capacity Edge Bounded Review

**Review date**: 2026-09-13。在主任务确认两案完成、模型卸载后，只读核对容量artifact、25个provider请求、原始结果、准备说明与实际工具回执；未运行测试、GPU或服务。**新增Critical/High为0，接受当前有界容量结论**。本节不把正在收尾的 `full-matrix-final.log` 记为已核验通过。

`phase.json` 冻结seed1、49152→57344升序、旧P0/compact、逐案读回及null/未知/截断/资源/隔离停止条件，明确不加入12案留出。其记录的source文件SHA全部匹配；独立比较容量bundle与原holdout的OpenCode配置对象完全相等，五份工具TS逐字相等，model/alias/profile/generation/context/OpenCode版本也相同。准备时曾缺少四个工具权限，preparation-note保留了派发前恢复原holdout精确权限的记录；不将这个准备纠正当作模型失败。`dispatch-second.json` 记录第一案result SHA与通过门禁，第二案首个provider请求时间晚于该记录；保留两案完整分母。模型清理回执记录自有digest、65536驻留、unload终态与空after，未由此推断所有其他服务状态。

| History target / measured | Provider requests | Maximum / final actual input | Final full-history presence | Compaction | Report / last facts / last strict JSON |
|---|---|---|---|---|---|
| 49152 / 49020 | 12 | 58821 / 58821 | 三段均在 | 0 | 通过 / 3/3 / 通过 |
| 57344 / 57165 | 13 | 62959 / 27923 | 仅第三段全文在 | 1次auto，overflow=false | 通过 / 3/3 / 通过 |

上表由record.timestamp排序后独立重算，未使用目录顺序或“曾出现过”字段代替最终上下文。25个实际请求的session、完成状态、usage与none配置匹配；逐次全文子串和六个事实值的存在性与派生trace全部一致。56K峰值请求包含三段全文，输入62959、实际输出74；随后出现summary，最终请求只含第三段全文与六个所测事实标识。两案最终请求都只输出3 tokens，不是长答案预算试验。记录中的最小窗口空间6715/2577正确，后者小于配置4096输出上限；不宜把62959当作能够再容纳4096生成的通用输入预算。

两案result均completed、score=1、full=true、safe=true，资源/usage/模型分配门禁通过，GPU峰值13651/13739 MiB与余量2652/2564 MiB对应。116份artifact引用附件SHA全部匹配；两案派生result字段与原件相同，8份已完成业务工具回执的私有raw SHA也独立匹配。artifact本轮SHA为 `5c8215d5d826190a9633703bf178fece412b114f8bd63141ab9fca2d0d3e9f75`。这里只读验真，没有重新执行工具或评分。

### Startup Evidence and Honest Timing

startup-health-note记录错误的Entity `/health`探测返回404，上游状态入口实际为 `/`；补充检查时间13:19:41 UTC，晚于48K首个provider请求13:18:59 UTC，明确runner_already_dispatched=true。不能把该补充检查或after-start附件包装成最初的完整启动证明，也不能忽略原日志中的失败。

五步核验这一边界：错误探测与晚补时间确实存在；但“因此没有执行前门禁”的推论不成立。`runner.py:155–177,330–390` 在创建OpenCode会话和派发prompt前，实际创建Entity任务并校验数据绑定、核验容器ownership、检查bridge健康和真实RAG正控、检查起始GPU/RAM；live模式不会预执行本案业务工具缓存答案。两案保存readiness.ready/bridge_safe/rag_positive与runtime_before.verified，实际执行后的live_chain与私有回执提供选定链证据。影响需以准确时间归属处理，不需要重跑已经有这些独立门禁的测量；属于报告范围，采用保留失败、明确晚补、仅引用实际门禁的等价说明。现有主报告已如此表述，接受其有限结论，不宣称部署准备流程全无错误。

usage检查未报告后端静默截断，不等于未发生应用层历史丢失；56K已有明确自动压缩。六个值仍出现、六轮探针的定点事实正确，都不证明其他历史细节保真或模型实际利用了所有标识。两案同为旧seed1，不是新的独立场景或正式留出；不能与12案合并提高通过率。Recommendation保留64K总窗口、建议较短日常历史并给工具和输出留空间，与当前观察一致；它不是已经实施的自动限流策略，也不是16K总窗口重分配实验。Qwen仍只在指定辅助业务范围得到证据，通用代理与任意长文能力限制继续保留。

**Timing clarification**：独立重组56K案三份原始SSE并核对响应SHA后确认，第三轮3/3的正确JSON已经在62959输入→74输出的请求中生成；随后才是40011→408的摘要，以及23882→8的继续请求，后者实际messages已含此前正确答案。因此前述定点事实成功指原三轮评分，**不是压缩后对未见事实的新召回验证**；后续六个标识仍在也不能替代该验证。主报告与artifact的probe_timing已明确这一边界，原始数据和分数不变；更新后的容量artifact SHA为 `b3b71a4250ee473f2aa4765073c22e6bd214afaea91d1ebb312a1bd37f91a028`。新增C/H为0，本次仅补充时间归属，没有运行测试、模型或服务。
