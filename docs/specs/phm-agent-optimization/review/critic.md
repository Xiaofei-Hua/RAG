# Critic Report — phm-agent-optimization

**Review target**: `requirements.md` / `design.md` / `tasks.md` v2，含 2026-09-13 本轮审查修订。  
**Review mode**: 完整 critic；本轮对象为实验配置、证据适配与验收冷路径，不是部署中的维护诊断决策。  
**Review date**: 2026-09-13。  
**Review scope**: 独立读取仓库 `AGENTS.md`、critic 模板、研究报告，以及固定 Ollama/OpenCode/SDK 协议材料和现有 PHM runner、bridge、gate、语料源码；未读取 defender 未完成报告，未运行测试、模型、服务或安装依赖。仅写本报告。

## Summary

- 原设计发现：Critical 0，High 1，Medium 1，Low 0。
- 修订后仍阻止编码的 Critical/High：0。**可进入按红→绿顺序实施**；以下两项的设计修订已接受。
- Findings 保持 `open`，等待实现、永久回归、验证和 commit/tracking 闭环。本报告不代表新模型配置已通过质量、资源或完整系统验收。

## Findings

### F-01 — 留出验收失败后的重新选型与固定分母必须闭合

**issue (blocking, must-fix)** — 设计修订已接受；实现验证尚未完成。

- **id**: F-01
- **severity**: High。符合 critic §2 High(a)：首次正常验收之外，失败后继续调参、换模型、基础设施中断及未知样本的处理未形成闭合边界。影响是评测结论有效性；本冷路径不构成现场维护安全的 Critical 失效。
- **location**: `docs/specs/phm-agent-optimization/design.md:11`、`:13`、`:17`、`:31–37`；`requirements.md` REQ-004、REQ-006、REQ-007；根 `AGENTS.md` §0.3、§1.1、§12。
- **symptom**: 初版 v2 只指定首次原生与 live 留出 seeds。先查看这批失败并调整说明、采样或选择 Gemma，再在相同 seeds 通过，仍可能被报告成独立留出验收。另一反例是仅汇总已完成或非 null 结果，以较小分母通过 90% 门槛；完整性未知也可能被忽略。
- **impact**: 将调参后的重测误认为新样本泛化，将停止或缺测误认为可用；用户无法分辨优化收益与样本选择收益。原生 45 案是 15 个基础场景跨三个长度，live 12 案是三个基础场景跨四个长度，不能解释为相同数量的独立业务场景。
- **root_cause**: 初版缺少探索、选择、验收及验收失败回到探索的生命周期记录，也未把预定样本清单与通过条件绑定。
- **recommendation**: 按当前 `design.md:33`，在冻结 manifest 中记录 phase、selection 来源、配置与 seeds；使用过结果进行定位或选择后，将该批标为探索，后续确认必须用未参与调参的新 seeds 和新冻结版本，保留所有旧尝试。固定原生 45 案至少 41 个严格通过，live 12 案至少 11 个严格通过且完整链 12/12，末轮 36 个事实至少 33 个正确。结合 `design.md:35–37`，完整预定覆盖及必要资源/usage 可观测性属于可用验收前提；unknown/未执行维持 null，不能用条件分母或仅满足成功数绕过完整性门禁。
- **verification**: 永久负控覆盖已用于选择的 seeds 不能作为新独立留出、重复/重试不增加预定样本分母、40/45 与 41/45 边界、41 个成功加 4 个未知不能宣称完整可用；live 10/12 与 11/12、完整链缺一案、末轮 32/36 与 33/36；异常和缺测原分值保持 null。验收 manifest 与 raw 结果逐一回连，不用修复后的结果替换旧失败。此处为待实现的验证要求，本轮未执行。
- **status**: open

**Resolution**: 当前 v2 `design.md:31–37` 已明确 phase/selection/seeds、已暴露结果转探索、新留出、整数门槛、未知状态停止与 null 语义，设计层面的 High 已解除。保留上述完整性负控作为实现准入后的必要验证。

### F-02 — 系统阶段需隔离说明与摘要因素，并准确标记工作流辅助范围

**suggestion (blocking)** — 欠定义已补齐；实现验证尚未完成。

- **id**: F-02
- **severity**: Medium。符合 critic §2 Medium(a)：对照组及结果解释契约欠定义。没有证据表明原始统计摘要本身泄漏 oracle，不能把该缺口升级为虚构的模型作弊或热路径故障。
- **location**: `docs/specs/phm-agent-optimization/design.md:13–19`、`:25–27`；`scripts/phm_system_eval/runner.py:370–407`；`requirements.md` REQ-002、REQ-003、REQ-008。
- **symptom**: 初版系统阶段同时加入增强说明和 compact，如再与不同 Thinking/预算的历史 raw 结果相比，无法单独归因于摘要或说明。现有 runner 每轮明确要求 device/task、timeseries→algorithm、RAG→读写报告并限制工具权限；在这条路径通过，不能直接解释成自主规划能力改善。
- **impact**: 用户可能把组合配置收益误认为模型独立工具能力提升，或把选定工作流通过推广为所有 PHM 入口及算法都可用。
- **root_cause**: 原生阶段有 P0/P1/P2 因子定义，系统阶段没有同等明确的同模型对照和辅助程度标签。
- **recommendation**: 按修订 `design.md:15`，固定同一选定模型、输入、业务真值和预算，比较 raw、仅增强说明、增强说明加 compact；保留每个阶段的配置差异。将该真实链指标命名为工作流辅助完成率，原生工具选择结果单列。保持十字段 oracle 与必要工具调用门禁；仅允许真实数据的数值统计摘要，故障解释仍由模型结合 RAG 手册完成。按 `design.md:19` 单列 Pipeline、Responses、RAG 生成入口的实际覆盖。
- **verification**: 对照 manifest 只出现当前预定因素变化；相同业务数据、原始 HTTP、输入 hash、工具调用必要性和 oracle 跨对照不变。golden/负控证明摘要不读取 oracle、不预先执行模型应调用的工具、不直接产出故障判断；只提供伪造摘要而无 raw 证明不能通过完整链。报告区分工作流辅助、原生选择及入口覆盖，不以代码测试通过替代模型实测结果。
- **status**: open

**Resolution**: 当前 v2 `design.md:15` 已补齐三臂对照与工作流辅助标签，`:19`、`:25–27` 明确覆盖和证据边界，Medium 设计欠定义已解除。

## Confirmed Design Decisions

- **praise (non-blocking)**：P0→P1 只改采样，P0→P2 只改 Thinking，三者使用相同每次 4096 输出、180 秒和六次生成上限。新 P0 明确为同预算重测，未与历史 1024 输出数据混为相同实验；扩大预算另冻 P3，避免将预算收益归为 Thinking 的纯效果。
- **praise (non-blocking)**：Thinking 字段选择有固定原始源码支持。Ollama 0.24 的 OpenAI 兼容 Message 使用 `reasoning` 并回写 native `Thinking`；OpenCode `provider/transform.ts:322–350` 将指定 interleaved 字段放入 `openaiCompatible` metadata，固定 SDK 支持传出该 metadata。原生 `thinking` 与 OpenCode 的 `reasoning` 不能混作一个字段。修订要求录下实际请求/响应及工具后续轮，正确；配置成功不等于模型质量通过。
- **praise (non-blocking)**：compact 保存完整 raw 后再派生 min/max/mean 等统计，保留单位、完整有效行数、当前输入与算法来源；模型继续选择工具、关联证据并解释故障。数值工具计算属于允许的系统职责，但其收益不能被表述为模型自身算术能力提升。

## Invariants and Implementation Admission

| Check | Design verdict and required evidence |
|---|---|
| Skills/shared_state/生产 Graph | 不新增键或生产图变更；本轮设计不触及生产技能状态归属。 |
| 严格分数与诊断 | 沿用严格契约，引用容忍只作诊断；unknown 保持 null，资源失败不伪装模型 0 分。新增 live 主分/resource gate 负控必须先红后绿。 |
| raw 与 compact | `design.md:26` 补充私有 raw SHA、ID/tool/workspace/evidence_kind/context 和输入 hash 对照；缺 raw、篡改 raw、仅伪造 public 来源均须拒绝完整链。不能仅检查摘要携带了一个 hash 字符串。 |
| Thinking 与预算 | 验证 native assistant thinking 和 OpenCode reasoning 的工具轮往返原文；错误字段、丢字段与配置未生效负控。记录实际完整输入/输出，不能把 4K 历史正文当全部模型输入。 |
| 语料与评分 | 缩短长度只删无关填充，保持跨长度基础事实/DTO/问题与 oracle；live 4K 显式 opt-in，保留旧 GRADIENT 和默认矩阵。 |
| 归属与资源 | 固定模型 alias/digest、backend、boot/PID/start_ticks/cwd/argv 和容器 ID/image/label；独立后端、空闲/共享预热、实际正控和缺测停止按设计实施。资源/usage 未知时 null、full=false、safe=false。 |
| 回归与持久化 | 测试只进 tests，原始测评和失败记录不改写；新路径显式注入或模块级可重定向；最终冻结工作树后跑矩阵并核对运行库。 |
| 全系统范围 | 真实选定链不覆盖全部算法、GPU 业务、IoTDB 与外部来源；Pipeline/Responses/RAG 生成逐入口记录运行、失败或未覆盖。跨后端只能作系统配置比较。 |
| 安全与回滚 | 不扩宿主权限、外部组件只读、自有 loopback 服务、secret 不进原文证据；oracle 与模型可读区域隔离；默认 raw/non-thinking 及用户服务不变。 |

上述检查是设计承诺和实现验收要求。新短上下文、Thinking、compact 或替代模型能否达到预定门槛，仍必须以冻结后的完整实测回答；没有任何代码实现能预先保证模型通过。

## Stage A Static Implementation Review — 2026-09-13

**Scope**: 仅审 `scripts/model_capacity/focused_eval.py` 当前 diff，以及 `tests/unit/test_phm_optimization_profiles.py`、`tests/e2e/test_qwen35_focused_defender_e2e.py`。评审期间原生 GPU 探索正在运行，本 reviewer 未执行测试、模型、构建、下载或服务操作，未修改实现和测试。P3 及固定分母 helper 是明确在途项，不把尚未完成当作新 finding。

### F-03 — run 接受但静默忽略准备阶段的配置参数

**suggestion (blocking)** — 不阻断已按正确冻结 corpus 启动的探索；在交付该 CLI 前补齐契约。

- **id**: F-03
- **severity**: Medium。符合 critic §2 Medium(a)：公开 CLI 参数的生效范围未定义清楚。原始 manifest 仍如实记录实际 profile，没有证据支持升级为已经伪造模型结果的 High。
- **location**: `scripts/model_capacity/focused_eval.py:547–568`；`requirements.md` REQ-001、REQ-002；根 `AGENTS.md` §1.1、§12。
- **symptom**: 使用一个已准备的 P0 corpus，执行 `run --corpus <p0-corpus> --profile p2` 并提供必需路径；参数解析成功，但 run 分支未传入或核对 `args.profile`，实际仍按 corpus 中的 P0 发送 `think=false`。同样，`--phase holdout`、`--selection`、`--lengths`、`--seeds` 在 run 上都会被接收后忽略。此为调用路径静态推演，本轮未实际执行。
- **impact**: 执行命令声称的因素或验收阶段可能与实际运行不同；若按目录名或命令描述汇总，可能把 P0 误认为 P2，或把探索误认为留出。当前内部请求和 manifest 自身是一致的，应按其判断既有结果，不能据此宣布本轮探索无效。
- **root_cause**: 同一个 parser 对 prepare/run 暴露全部参数，但这些新增参数只在 prepare 分支使用。
- **recommendation**: 在 `main()` 明确拒绝 run 上显式给出的 prepare-only 参数，或逐项与冻结 corpus 核对、不一致即在创建 backend 之前失败；保留无这些参数的历史 run 命令。不得为了使 CLI 生效而覆盖冻结 corpus 的配置。
- **verification**: 增加不启动服务的 CLI 负控：P0 corpus 加 `run --profile p2`、探索 corpus 加 `--phase holdout`，以及显式 schedule/selection 参数均应按选定契约拒绝或严格核对，且未调用 backend；正常无附加参数的旧 run 路径仍使用冻结 profile。此测试尚未执行。
- **status**: open

### Static Conclusions

- **praise (non-blocking)**：legacy 的 OPTIONS、默认 lengths/seeds、Thinking=false 和请求采样保持原值；原默认三 seeds 的轮转次序也不变。新增 profile 字段扩展归档元数据，没有改变严格评分或原工具协议。
- **praise (non-blocking)**：P0/P1/P2 的差异与设计一致，options 使用副本；prepare 冻结 options/think/policy/tool SHA，run 根据冻结 profile 重新核对；selection 原文件改动会因内容 SHA/manifest 不一致被拒绝。
- **praise (non-blocking)**：`execute_case` 没有重建或剥除 assistant message，而是完整追加，因此 native `thinking` 会进入后续工具轮。新增 E2E 源码明确断言每轮 think、输出预算和全部先前 thinking；这仅是本次静态检查所得，测试执行证据须由后续实际日志提供。
- `selection_evidence` 验证的是显式提供的 exposed seeds 声明，不会自动发现研究者已查看过的历史结果；后续留出冻结仍须审计 selection 来源及完整暴露清单。固定分母、P3、OpenCode reasoning 与系统 compact 不在本批完成裁决范围。
- 本批新增 Critical/High 为 0，新增 Medium 为 1。F-01/F-02 仍等待相应实现及实测闭环；未把当前探索结果或静态检查称为模型验收通过。

## Stage B Static Implementation Review — 2026-09-13

**Scope**: 当前 `live_view.py`、`live_bridge.py`、`live_gate.py`、`runner.py`、`acceptance.py`、`corpus.py`、`bridge.py` 差异；指定 optimization/compact 测试及直接相关的 live bridge/gate 测试源码。只读源码，未运行测试、模型、构建或下载；下述反例是确定的调用路径推演，不能冒称已执行的红证据。仅追加本报告。

### F-04 — 私有证据核验失败后仍可能保留成功主分并继续派发

**issue (blocking, must-fix)**

- **id**: F-04
- **severity**: High。符合 critic §2 High(a)：正常证据路径正确，但新引入的私有 raw 缺失/失效分支没有传递到主分和安全停止。对象是冷路径实测归因，未构成生产热路径 Critical。
- **location**: `scripts/phm_system_eval/runner.py:534–553`；`scripts/phm_system_eval/live_gate.py:99–102`；REQ-003/004，根 `AGENTS.md` §0.3、§1.1。
- **symptom**: 取一个资源/usage 全已知、工具都返回成功、报告正确的 live 正控，只删除或更改其中一个 completed 业务工具的 `.raw.json`。private gate 捕获错误并将该工具视为未验证，`full_system_verified=false`；但 runner 已在调用 gate 前算出 `score=1`，随后只因 runtime 或 bridge quarantine 清分。此时 measurement gate 全通过，因此最终仍可为 `score=1, full_system_verified=false, safe_to_continue=true`，并继续下一案。现有 private tamper 单元测试只断言完整链为 false，没有覆盖这个 runner 后果。
- **impact**: 原始业务证据不可核验被保留为已知成功评分，未知状态未停止后续派发。只读主分的统计会把证据失效归为模型成功；不能通过另一个 false 字段消除该歧义。
- **root_cause**: `evaluate_live_chain` 将证据异常折叠成缺工具，runner 无法区分模型漏调用与已完成调用的私有证据损坏，且没有对后一类作降级。
- **recommendation**: 在 `live_gate.py` 返回独立的证据完整性失败清单；对已完成业务工具的 raw 缺失、SHA 不符、身份/public 不符或不可解析，`runner.py` 必须清主分为 null、full=false、safe=false，保留报告和模型回答的独立诊断。没有调用必要工具、已核验数据下答错等模型失败仍应为 0；不要把所有 `live_chain.verified=false` 一概变成基础设施失败。
- **verification**: 在实际 runner 进程内正控中分别注入 missing_raw、changed_raw、public/private 身份不一致；保持模型、资源、报告和其他工具证据不变，断言主分 null、停止下一案、业务诊断保留。相邻正控证明只漏工具或答错仍保留已知模型失败 0。永久测试须先实际红再绿；本轮没有执行。
- **status**: open

### F-05 — 模型可见摘要没有绑定到已核验的私有记录

**suggestion (blocking)**

- **id**: F-05
- **severity**: Medium。符合 critic §2 Medium(a)：新 public view 的完整性契约只覆盖来源元数据，未覆盖模型实际消费的数值视图。当前摘要计算源码未发现错算或读取 oracle，故不将这个欠缺描述成已发生的虚假模型成绩。
- **location**: `scripts/phm_system_eval/live_gate.py:17–45`；`scripts/phm_system_eval/live_bridge.py:187–211`；`scripts/phm_system_eval/live_view.py:19–85`；REQ-003、REQ-004。
- **symptom**: 对一个合法 compact 工具正控，保持私有 raw 及其 SHA 不变，只将 completed tool output 和对应 public `.json` 的 `summary.max` 改成另一数值，或往 summary 加入一个原数据不含的 `fault_code`。public 与 completed output 相等，context/arguments/proof 也一致；`private_tool_record` 不检查 summary，因而仍可通过完整链。raw 模式的 `raw_response` 及精简后的 identity 字段也没有完整的 public projection 对照。
- **impact**: 当前 gate 能证明私有执行来源，却不能证明模型看到的全部内容就是由这份来源产生的 public view。适配层错误或公有证据改动可能被误归因为模型自身能力问题。
- **root_cause**: private 文件在生成 compact view 之前写入，之后只核对 public 的若干元数据和 proof 子集，没有绑定最终可见数据视图。
- **recommendation**: 在私有记录中额外绑定实际 public projection（排除形成循环的 raw hash），核对 view、summary/raw_response 与精简身份字段；或从私有原始数据重新派生 compact 并作严格对照。继续保存原始完整 HTTP/proof，不能以只保存摘要的方式解决。验证失败交给 F-04 的证据不可用分支。
- **verification**: 保持 raw 原字节不动，分别改 summary 的数值/单位/字段、加入诊断答案、改 raw_response 或精简身份；同步改 public 文件及 completed output 后也必须被拒绝。原 raw 和 compact 正控通过，摘要仍由全部真实有效行计算且没有 oracle/预执行。此为待执行负控，不是现成红日志。
- **status**: open

### Stage B Conclusions and F-03 Follow-up

- 当前该批新增 Critical 0、High 1、Medium 1；F-04 必须在真实系统阶段交付前完成修复与永久回归，F-05 补齐 public view 完整性。两项已及时发送主 Agent；没有将尚未测得的模型质量当代码缺陷。
- **praise (non-blocking)**：compact 数值来自 normalize_series 与完整行 hash；额外列、少值、NaN、空数据均拒绝。算法摘要先验证完整 0-based 行集合及有限输出；task 绑定当前注册 task_id/workspace。摘要不读取 oracle/手册、不提供故障分类，原统计与模型解释分工保持。
- **praise (non-blocking)**：live 初始 GPU/RAM 门槛与后置 sampling/usage/window/placement/truncation 门禁已连接主分和 safe 标志；空样本、缺测、未知 usage 的新单元断言保持 null 与独立业务诊断。源码中这些资源分支成立，但不替代 F-04 的业务证据失效分支。
- **praise (non-blocking)**：`strict_acceptance` 要求预定唯一 ID 全覆盖、分数全部已知且 safe，再使用固定成功门槛；missing/null/duplicate/unsafe 都不能通过。它是严格通过率 helper，本身不代替 live 12/12 完整链和末轮 33/36 事实门禁，最终验收仍需组合这些条件。
- 4K 仅增加显式可选长度，原 GRADIENT 默认不变；跨 4K/8K 的测试源码核对 truth 和 CSV 字节一致。增强说明不包含样本 ID/答案，不预先替模型调用业务工具。
- **F-03 静态复核**：当前 `focused_eval.main()` 已把新增参数默认值置为 None，run 上出现任一个 prepare-only 参数即 parser.error；无附加参数的旧 run 保留。新增 `test_run_rejects_profile_override_instead_of_silently_ignoring_it` 覆盖输出目录不创建。实现方向已接受，本 reviewer 未复跑测试，F-03 不标 closed，等待执行日志及 commit。

## Stage B Fix Verification — 2026-09-13

**Method**: 按主 Agent 要求，只读复核当前修复源码、永久测试源码及持久日志；P3 实测期间未执行任何测试、模型、服务、构建或下载。以下测试数字来自既有日志，不是本 reviewer 独立重跑。

| Finding | Actual implementation verdict | Permanent evidence | Remaining closure |
|---|---|---|---|
| F-04 High | 接受修复。live gate 对声明成功却不可核验的 completed 业务工具记录 `unverified_tool_evidence`；runner 在落盘前调用 `enforce_measurement_gate`，对此清 `score=null`、full=false、safe=false，并保留 `report_correct`。缺少调用而无证据损坏仍保留模型 0 分；不能被一个后来正常的同名调用消除已有的证据错误标记。 | `test_corrupt_private_evidence_cannot_keep_a_perfect_public_score`、`test_model_omitting_a_tool_remains_a_quality_failure`；private raw 缺失/更改/来源篡改测试断言独立错误清单。相关组实际先红后绿，见下表。 | 修复与回归证据已核对；等待 commit/tracking 四列闭环，不标 closed。 |
| F-05 Medium | 接受修复。bridge 私有 raw 保存原完整 record、HTTP 以及 `projection_binding.task_id`；`public_evidence` 以深拷贝派生 raw/compact 公有视图。gate 使用私有数据与绑定重新派生整个公有对象并作完全相等比较，覆盖 summary/raw_response、额外字段和精简身份，排除仅匹配 hash 或部分元数据的旧路径。 | `test_model_visible_value_tamper_is_rejected_even_with_authentic_raw_hash[raw/compact]` 经实际 bridge 的密封 HTTP fixture，先保持原 raw/SHA，再改变公有数值；旧实现未拒绝，新实现拒绝。原 compact 完整 256 行及实际新 infer 正控保留。 | 修复与回归证据已核对；等待 commit/tracking，不标 closed。 |

| Persistent log | Observed result and limit |
|---|---|
| `data/phm_system_eval/optimization-v2/evidence-score-red.log` | 13 failed、33 passed，3.04 秒。包含 F-04 主分未清、F-05 raw/compact 篡改未拒绝；其余失败属于逐 prompt 资源门禁、private 错误分类和完整 live 验收新增契约，不能把全部 13 个称为这两个 finding 的独立缺陷。 |
| `data/phm_system_eval/optimization-v2/evidence-score-green.log` | 52 passed，3.17 秒；组内测试数量已有增加，不将其表述为与红日志逐条相同的 46 案。 |
| `data/phm_system_eval/optimization-v2/targeted-regression.log` | 285 passed、1 skipped，3.62 秒。是主 Agent 运行的定向回归，不能称为最终全矩阵。 |
| `data/phm_system_eval/optimization-v2/readiness-red.log` | 1 failed、1 passed，3.05 秒。失败是旧接口不接受 `probe_tools=False`，作为新增隔离接口的红证据；不是一次真实模型/算法缓存预热的运行复现。 |

**Related bounded checks**:

- live `_run_case` 现在显式使用 `readiness(..., probe_tools=False)`，只查询 bridge health 和 RAG 正控，不调用本案四种业务工具。密封 E2E 明确断言只出现 `/health`、`/api/retrieval`；模型仍需亲自完成必要业务工具。旧 replay 默认保留原 readiness 行为，历史结果不回写。
- `require_dispatch_resources` 在每次 probe/business prompt 前检查已采样序列；初始好样本之后出现 None 或余量不足会阻止下一 prompt。后置门禁仍保留完整样本及缺测语义。此修订没有扩大为对外部服务或任意用户会话的控制。
- `live_acceptance` 已在固定 12 案严格门槛上联合要求完整链 12/12、三项末轮事实全部可观测共 36 项且正确至少 33 项；unknown/missing fact 与缺完整链均失败。该 helper 不把未通过的模型结果变成基础设施成功，也不证明新配置已经实际通过。
- 当前有界复核范围内没有剩余 Critical/High 代码阻塞；F-04/F-05 的实现修复和对应证据已接受。此前设计 Findings 的完整实验、选型、留出及最终工程交付仍待后续实际完成，不能提前关闭整项任务。

## Bounded P4–P6 Design Admission — 2026-09-13

**Scope**: `design.md:11` 的追加探索，以及主 Agent 报告的 RAM 采样类型问题。只读设计、现有 policy/生成器、runner 与生产采样函数；未运行测试或模型，也未独立复算主 Agent 提供的探索成绩。只追加本报告。

**Decision**: P4/P5/P6 设计可进入独立冻结的探索，无新增设计 Critical/High。主 Agent 发现的真实 RAM 类型不匹配已独立静态确认，记录为 F-06；拟议最小修复可实施，但真实 live 派发仍须等该修复通过回归。

- **P4**：只与 P2 配对，将每次 `num_predict` 从 4096 提高为 8192；保持模型、采样、Thinking、64K 总窗口、每案 180 秒和六次生成不变。实际完整输入仍不得超过 57344 tokens，输出不能挤占输入预算。原 4096 耗尽结果保留；若在原时限内不能完成，记录实际终态，不能顺带延长时限再宣称只有输出预算改变。
- **P5/P6**：P5 与 P1 配对、P6 与 P2 配对，只改有效 policy。不得用 P5 与 P6 作纯 Thinking 因果比较，因为两者继承的采样参数也不同。增量包含来源编号边界及结束指令，应称为通用 policy 提示优化，不能把全部效果只归给括号修复。
- **Oracle boundary**：允许解释来源格式和按问题要求完整引用，但不读取 case/oracle、不插入任何具体样本来源 ID、不改变用户问题、材料、真值、工具依赖或严格 grader；保留原始 POLICY 字节。缺证据仍允许并要求原契约的 insufficient_evidence/null，结束指令不能要求凭空补答案。
- **Freeze and effective request**：`profile_policy(profile)` 应是独立于 case 的确定性函数；legacy/P0–P4 返回原 POLICY，P5/P6 返回相同的通用增量。prepare 保存有效 policy 的内容或可审计引用及 SHA，run 核对同一有效 SHA，实际 system message 使用该文本；每次 dispatch 的完整 messages/tools 预算计入增量。不得只记录新 SHA 却仍发送旧 POLICY，或发送新 policy 而预算仍按旧文本。
- **Required regression**：固定新 policy golden；旧 profiles 的 policy 字节不变；P5/P6 跨 seed/kind 的通用说明相同且不含具体 ID/canary；冻结后更改增量会在 backend 派发前失败；原生 E2E 对照实际 system message、采样/Thinking/输出字段与严格评分。仅在模型运行结束后的允许窗口执行测试。
- **Selection**：旧 seed 101 的追加结果属于探索，完整保留 P0–P6 各系列；挑选配置后的确认仍用未参与定位的新 seed。观察到输出限制仅支持探索更大预算，不预先证明更大预算或提示优化能够解决问题。

### F-06 — RAM 生产采样返回 float，但 live 门禁只接受 int

**issue (blocking, must-fix)** — 主 Agent 提出，critic 独立静态确认；最小修复设计已接受。

- **id**: F-06
- **severity**: High。符合 critic §2 High(a) 及必要回归缺口：生产采样与门禁契约不一致，所有正常采样的真实 live 案会在派发前被拒绝。当前逻辑仍安全停止并保持 null，未产生假成功或现场维护误判，因此不升 Critical。
- **location**: `scripts/model_capacity/backend.py:15–24`；`scripts/phm_system_eval/runner.py:29–38`；REQ-004、REQ-007；根 `AGENTS.md` §1.1、§0.3。
- **symptom**: 生产 `system_snapshot()` 用 `int(kB) / 1024` 得到 `available_mib`，即使结果数学上为整数，其 Python 类型也是 float。`initial_resources_known()` 要求该值 `type(...) is int`，例如足够的 `8192.0` 也返回 false；真实 live 随后为 resource_unavailable。已有资源正控使用人工整数 8000，未覆盖真实生产函数的契约。
- **impact**: 真实 live 测评无法开始，可能误报为机器 RAM 不足或资源不可用；与当前原生 P3/P4 探索的运行路径不同，不能因此否定原生结果。
- **root_cause**: 门禁对生产 RAM 的 MiB 小数形式采用了错误的严格整数约束，测试只覆盖手写 DTO。
- **recommendation**: 只将 RAM available_mib 的类型契约改为有限 int/float、显式拒绝 bool/NaN/±Inf；保持实际值 `>=3072`，不四舍五入或转 int 后放宽。GPU 生产字段仍按其真实整数契约处理。异常数值类型应返回不可核验，不向外抛出。无需修改生产采样函数或阈值。
- **verification**: 通过真实 `backend.system_snapshot()` 解析受控 meminfo 文本产生 float，再进入真实门禁，足量时通过；测 `3072.0`、略低于阈值、None/bool/NaN/±Inf 与不受支持类型。保留 live 缺 GPU/未知测量主分 null、安全停止的回归。极大整数导致有限性检查异常时同样应安全拒绝。测试应先红后绿；本轮未执行。
- **status**: open

F-06 是前次静态资源评审未覆盖的生产类型边界；前次定向测试通过不代表已经完成真实 live 资源验收。当前新增设计无阻塞，F-06 修复及验证仍是 live 运行前的必要事项。

## Policy and RAM Fix Verification — 2026-09-13

**Method**: 仅静态核对当前 `focused_eval.py`、bundle profile 限制、RAM 门禁、对应测试源码和主 Agent 提供的持久日志。GPU 测量期间没有运行任何测试、模型、构建或下载；只更新本报告。

- **F-06 implementation accepted**：RAM available_mib 接受生产函数返回的有限 int/float，明确排除 bool、NaN 和无限值，比较原始 MiB 值且保留 `>=3072` 门槛；GPU 整数字段约束未扩展。`test_real_system_snapshot_fractional_mib_is_a_known_measurement` 调用真实生产 `system_snapshot()` 解析受控 meminfo，得到 8000.25 后进入真实门禁，覆盖了原先全用手写整数的遗漏。非法值回归继续拒绝 None/bool/字符串/非有限值。当前实际生产 RAM 类型阻塞已解除；F-06 等待 commit/tracking，不标 closed。
- **Policy application accepted**：`profile_policy` 对 legacy/P0–P4 返回原 POLICY；P5/P6 使用相同固定增量，无 case/oracle 参数。execute 的实际 system message 使用该函数，`input_budget` 计入同一完整 messages/tools；prepare 冻结有效文本和 SHA，run 核对 SHA 以及存在的有效文本。旧 manifest 缺少新增文本字段时仍须通过原 SHA 校验，保留历史可读性。
- **Factor boundaries accepted**：P4 相对 P2 只增加每次输出预算；P5 相对 P1、P6 相对 P2 只增加 policy。实际 E2E 测试源码对 P2/P6 的每轮 system message、Thinking 往返、输出预算和 canary 隔离作断言；原语料、POLICY 常量及严格 grader 未因该修复改变。
- **Deployment scope accepted**：bundle 仅允许 P0–P4；函数与 CLI 都拒绝原生基准专用的 P5/P6，并有永久负控，避免命名相同却静默丢失提示。P5/P6 的结果仍只代表原生提示优化，不是 OpenCode/live 已实现同一提示。

**Observed logs**: `data/phm_system_eval/optimization-v2/policy-ram-red.log` 为 4 failed、62 passed（2.22 秒），失败涉及新 policy 接口、生产 RAM float 正控、P2/P6 请求断言；`policy-ram-green.log` 为 66 passed（1.98 秒）。这是已读取的主 Agent 执行证据，本 reviewer 未独立重跑，也不将这组数字表述为最终工程矩阵。

本轮有界修复复核未发现剩余 Critical/High；不再阻止已授权的新探索或后续真实 live 验证。模型质量、留出通过、Thinking 在 OpenCode 的真实往返及最终交付仍需各自实测证据，不能从这次静态准入推定。

## REQ-011 Hot-path Design Review — 2026-09-13

**Review mode**: 完整 critic，触及 `core/AGENTS.md` §3 的 generate LLM 调用及 SDK→LangChain→固定文案降级；同时核对 `agent/AGENTS.md` §2 的 sync/async 与请求状态不变量。对象是通用模型调用配置，不新增领域诊断规则、置信度公式或安全权限。仅静态阅读设计、工厂、GenerateSkill、harness/API 调用路径；未运行测试、模型或服务，未修改业务代码。

### F-07 — 同步 SDK 的自动恢复不能覆盖真实异步 HTTP 生成

**issue (blocking, must-fix)** — 已通过收窄目标的等价方案解决本阶段设计阻塞，未实施自动恢复。

- **id**: F-07
- **severity**: High。符合 critic §2 High(a) 及热路径不得低于 High 的要求：原提案只闭合同步 SDK 分支，却承诺已配置 RAG 的推理耗尽恢复，真实常用 HTTP 分支和双次空输出边界未闭合。
- **location**: 修订前 REQ-011 与 `design.md` Implementation 6；`agent/skills/generate/skill.py:581–599`、`:651–658`、`:724–746`、`:768–775`；`agent/harness/orchestrator.py:525`；`api/routers/chat.py` 的 harness.ainvoke/astream 入口；`core/AGENTS.md` §3、`agent/AGENTS.md` §2。
- **symptom**: 原提案仅将 `_invoke_with_reasoning` 的 length 条件扩大到空 content 并发送 reasoning_effort=none。真实 HTTP 通过 harness 异步节点调用 `aexecute`，后者直接使用带 StrOutputParser 的 `self.chain.astream`，不调用同步 SDK 方法；空公开输出仍按同一个 reasoning 配置重试，finish_reason 已不在字符串输出中。另同步两次均为空时，旧代码可返回空 content，外层 execute 将其包装为 SUCCESS；给第二次请求增加参数本身并未处理该终态。
- **impact**: 同步 mock 的恢复成功可能被错误推广为真实 HTTP 已恢复；启用配置后仍可能耗尽并无回答。若为补救而修改共享 chain/LLM 或在已输出字节后重新生成，还会分别产生跨会话影响或拼接第二答案。
- **root_cause**: 将请求参数贯通和生成生命周期恢复合成一个目标，未区分真正的 sync/async 调用入口及公开流边界。
- **recommendation**: 采用已接受的最小等价方案：本步只统一独立 reasoning_effort 配置并证明参数实际生效，删除自动耗尽恢复的实现和验收承诺；保持旧重试及流行为。若真实 HTTP 后续需要自动恢复，另行设计请求内至多一次 none 覆盖、无公开 token 前提、两次皆空的失败终态及既有 SDK/LC fallback，不改全局 LLM/chain/env，也不能以字符串过滤器推断已经取得 finish_reason。
- **verification**: 本阶段验证合法配置同时进入 ChatOpenAI 工厂和直接 SDK，unset 请求保持原样，非法值不发送且日志不含原值，SDK 失败保留既有降级；同步和真正异步 HTTP baseline/none/high 分别记录行为与原始参数。不得把同步 SDK 的测试当作 HTTP 恢复证明。自动重试的请求计数、空流/部分流、并发隔离测试属于将来获准的独立恢复设计，不纳入本步虚假通过。
- **status**: defended-with-alternative

### Accepted Alternative and Admission

已复核最终 `requirements.md:21` 与 `design.md:30`：两者现均只要求独立配置贯通及各入口实测，明确不承诺、不实施自动耗尽恢复；原同步/异步重试边界保持。接受 F-07 的等价方案，**本配置阶段剩余设计 Critical/High 阻塞为 0，可按红→绿实施**。这不表示原空输出恢复问题已修复，也不表示实现或模型质量已验收。

- `LLM_REASONING_EFFORT` 只接受 none/low/medium/high；unset 应完全不发该字段，非法输入警告不得包含原值。两种 ChatOpenAI 创建入口及直接 SDK 使用同一解析契约，不能把 UI fast/thinking 图路由当模型参数证据。
- bundle 的 `--rag-reasoning-effort` 应同时进入独立 manifest 与 RAG 实际启动环境，保持 OpenCode profile 独立；配置变化通过新 bundle/自有服务重新启动验证，不能默示既有缓存单例支持热更新。
- 单元与进程内 E2E 应覆盖默认请求不变、有效参数一致、非法配置省略、SDK 异常的原有降级、请求状态不串扰；不新增 shared_state 键，不改变检索与 grounding 的 None 语义，不扩张权限或数据访问。
- 先记录真实 RAG baseline，再用同题对照 none/high 的实际 HTTP 请求与响应；原生测试的推理耗尽不能代替 RAG 复现。测试和实测应安排在当前性能测量结束后，不能干扰本轮 GPU 运行。
- 归档时将 tasks 的“空输出预算重试”措辞同步为“既有空输出/重试行为实测”，避免重新引入已撤回的自动恢复承诺；这是文档对齐事项，不要求扩大实现。

## REQ-011 Configuration Implementation Review — 2026-09-13

**Scope and method**: 独立审查 `models/llm_models.py`、`utils/env_utils.py`、`agent/skills/generate/skill.py`、`scripts/configure_phm_component.py` 的本项配置改动，两个新增测试文件及持久 red/green 日志；只读解析三组已存在 HTTP/provider 证据并核对 SHA。没有运行 pytest、模型、服务、构建或下载，未把审查扩展为自动重试改造；只写本报告。

**Verdict**: 本项实现未发现新增 Critical/High，接受按 F-07 `defended-with-alternative` 的配置方案。等待最终 commit/tracking 与工程矩阵归档；没有宣称空 length 自动恢复已实现。

### Implementation Checks

- `llm_reasoning_kwargs` 是无请求状态的同一白名单 helper；unset 返回空 kwargs，none/low/medium/high 原样传递，非法值只发不含原值的告警并省略参数。`get_llm`、`create_custom_llm` 与直接 SDK 首次/既有重试调用均使用该 helper。没有新增共享状态键或修改共享 chain 来做请求级切换。
- `LLMConfig` 从部署环境取得默认值，两个 ChatOpenAI 工厂确实把有效参数交给真实 SDK 序列化；unset 不增加字段。进程启动配置与缓存单例的原生命周期保持，未承诺热更新。
- GenerateSkill 仅给现有直接 SDK 两个请求附加同一 reasoning 配置；length 判定、`/no_think` 文本、选择重试内容的旧逻辑、SDK→LangChain fallback 和 `aexecute` 流处理均保持。显式 high 的既有重试也仍为 high，不能把它称为明确关闭 Thinking 的自动恢复。
- bundle 的独立 manifest 字段与 `rag.env.json` 写入一致，`build_launch(..., service='rag')` 会载入该文件；OpenCode profile 不受 RAG effort 改动影响。非法 bundle effort 在输出目录创建前拒绝；未配置时两个新增记录字段均省略。

### Regression Evidence

| Evidence | Read-back result and scope |
|---|---|
| `data/phm_system_eval/optimization-v2/rag-reasoning-red.log` | 16 failed、4 passed，2.43 秒。涵盖两个真实 ChatOpenAI 工厂序列化缺字段/告警、直接 SDK 参数、独立 bundle 配置；不把接口尚未存在的 TypeError 包装为真实服务失败。 |
| `data/phm_system_eval/optimization-v2/rag-reasoning-e2e-red.log` | 2 failed、1 passed，2.33 秒。真实 `/api/chat` fast HTTP 路由和异步 ChatOpenAI，在受控检索及 HTTP transport 下，none/high 缺少 provider 字段；unset 正控通过。 |
| `data/phm_system_eval/optimization-v2/rag-reasoning-green.log` | 33 passed，4.64 秒，含相关旧测试；是主 Agent 已执行的定向结果，本 reviewer 没有重跑，不能称为完整工程矩阵。 |

测试源码分别覆盖两工厂的实际 HTTP 请求序列化、合法和非法配置、警告不泄漏值、直接 SDK 两次既有调用的一致参数、原 LangChain 降级，以及进程内 `/api/chat` fast 异步 provider 的字段与已接地答案。真实 thinking HTTP 的证据由下面的已有运行记录补充，而非把 fast E2E 或同步 SDK mock 冒称为该入口的测试。

### Existing RAG HTTP Observations

读取 `data/phm_system_eval/optimization-v2/{rag-baseline,rag-none,rag-high}/case-{1,2,3}.json`：三组各为 **3 次请求，涉及 2 个不同问题**。第 1 题以 fast 查询 WARMUP-OPT-V2；第 2 题分别以 fast 和 thinking 查询当前 PHM-SYN-0001 手册。三组问题和路由对应，九个 HTTP 响应均为 200，回答均给出对应的 17 天，或 11 天与 SYN-INSPECT-BALANCE，并引用当前资料。不能把这九次观察称为九个独立问题或新的留出验收集。

| Series | Provider records independently read | Effort in actual requests | Usage completeness |
|---|---|---|---|
| rag-baseline | 6；请求与响应 SHA 全匹配 | 6/6 省略字段 | 5 份可得；1 份 stream 为 null |
| rag-none | 6；请求与响应 SHA 全匹配 | 6/6 为 `none` | 5 份可得；1 份 stream 为 null |
| rag-high | 6；请求与响应 SHA 全匹配 | 6/6 为 `high` | 5 份可得；1 份 stream 为 null |

这些记录支持独立配置确实到达 provider、两种 RAG 路由在所测问题上可回答，以及本批未复现原生诊断中的空答案。三组 configuration 均明确 `background_download=true`、`timing_comparable=false`；加上部分流式 usage 缺失，不能据此计算完整 token 成本、推理速度、显存容量或哪组性能更好的结论。未知 usage 保持 null，不补 0，也不反推为已验证的性能证据。

## Gemma Candidate Design Addendum Review — 2026-09-13

**Scope and method**: 仅复核 `design.md` Implementation Boundaries 的 REQ-009 g0/g1 追加设计及既有冻结/资源/留出约束，并只读核对已冻结的 Google 12B 模型卡 `data/phm_research/20260913/google__gemma-4-12B-it.md:366`。本轮没有运行测试、模型、服务、构建或下载，也未修改实现。

**Verdict**: 新增 Critical/High 为 0，允许这一有界候选配置进入红→绿实现。该裁决不表示 Gemma 已能在共享 16 GiB 上运行、不表示实际 Thinking 协议已通过，也不表示模型质量或正式留出达标。

- g0/g1 的同一 64K 窗口、模型与量化、Ollama 0.34.0、f16 KV、单并发、采样和每次 4096 输出预算均固定，只改变 Thinking false/true；原 POLICY、工具契约和 grader 保持，不继承 P5/P6 的额外提示。跨 Qwen/Gemma 的结论按模型、量化、tokenizer 与服务配置的组合比较，不能称为纯权重或仅 Thinking 的因果效果。
- 模型卡明确给出 `temperature=1.0`、`top_p=0.95`、`top_k=64`，并描述开启/关闭 Thinking 及工具轮保留思考内容。`presence_penalty=0` 与输出 4096 是本次冻结实验选择，该节未将二者列为官方推荐；后续文档应区分来源，避免“所有参数均为官方默认”的表述。此为非阻断的来源精度要求。
- 实现负控应覆盖 g0/g1 的 options/think/policy 及原文/SHA 冻结一致、旧 profile/default 不变、显式 bundle 配置确实进入 Modelfile/OpenCode 请求，以及拒绝在 run 阶段静默更换协议。模型 tag 必须进一步绑定实际 digest、Gemma tokenizer 与模板版本，不能沿用 Qwen tokenizer 或仅从 g0/g1 名称推断模型已选对。
- 真实试运行前仍须验证实际 `context_length == 65536`、模型完整装载、BGE/RAG 的同一共享进程身份、资源样本和 usage；同时检查旧与新 daemon 的 GPU 驻留，不能把独立 daemon 的单并发视为全机仅一模型。保留 partial、unknown/null 与安全停止，不能用官方标称参数量代替实际容量证据。
- 同一探索 seed 的事实、问题和工具 DTO 应保持配对；Gemma tokenizer 导致的 padding/实际长度差异明确记录，不宣称长输入逐字相同。Thinking 的原生字段、OpenCode 实际工具往返分别取证；当前探索 seed 不进入新候选正式留出分母，正式选型后仍执行既定完整验收门槛。

后续实现和实测证据按上述已有约束补齐即可，无须为本 addendum 新建平台或扩大热路径。原 findings 的 commit/tracking 状态不因本次设计准入而提前关闭。

## REQ-008 Naming Addendum Design Review — 2026-09-13

**Scope and method**: 只读复核 `design.md:33`、原版 `PHM_entity/app/crud.py:34–45` 与 `scripts/configure_phm_component.py` 的工具生成、权限和 HTTP 检索适配。没有修改外部组件或实现，没有运行测试、模型或服务。此项是冷路径 bundle 的可选工具命名适配，不改变 RAG 热路径算法或 MCP 内部协议。

**Verdict**: 静态契约缺口成立：Entity 生成的 workspace 指引要求 `knowledge_retrieval`，当前 bundle 只生成并允许 `rag_search`。新增 Critical/High 为 0；接受 opt-in `--knowledge-retrieval-alias` 的最小方案，可进入红→绿。尚未声明真实 OpenCode 正控已完成。

- 默认关闭时必须同时没有别名文件、别名 permission 和新 manifest 键；开启时在原 `rag_search` 之外增加同字节 `knowledge_retrieval.ts` 与该工具的精确 allow，不移除原工具或放宽 `*`、外部目录、读写权限。目标 bundle 使用新目录，不修改已有冻结 holdout 或用户 workspace。
- 同字节生成可保持 query/top_k schema、固定 loopback HTTP 目的地、`execFile` 无 shell、超时/取消、返回上限、证据不可信说明和 `score=null` 降级一致。单元验证应直接比两个文件字节，并断言 opt-in 前后权限仅增加预定工具项、默认 manifest 不增加字段；无需为别名另写一套检索算法。
- 正控应使用新 bundle 与实际 OpenCode 有效 session 配置，归档模型发出的精确工具名、参数、工具完成状态和实际 HTTP 检索证据，不能以回答文字提到该名称或配置 JSON 存在该键代替工具执行。若 session 另行设置 deny-all 基线，测试应核对最终生效规则包含该别名。
- 强制调用此名称验证的是兼容契约；不能据此声称模型自主选对工具，也不能将外置 HTTP 检索别名描述成 MCP 内部完整 RAG 工作流、全部 PHM 入口已覆盖或旧 holdout 已受益。新增工具 schema 会改变新 bundle 的模型输入，相关观察必须另列。
- REQ-008 原“入口核验”已勾选不等于本新增实现与正控完成；tasks 应另留本命名适配的红绿和协议取证条目。保持原始结果与现有失败，待实际验证和最终 commit/tracking 再闭环。

以上为本项已有设计的实现验收要求，无剩余设计 C/H 阻断，不要求改外部源码或扩展工具语义。

## Final Bounded Implementation and Results Review — 2026-09-13

**Scope and method**: 独立静态复核 g0/g1 profile 与 bundle、可选检索别名、对应永久测试和本轮唯一追加的旧 fallback 测试修正；只读核对 `docs/research/phm-model-optimization.md`、持久日志、原生 result、真实 PHM result/probe、alias session 及派生文件 SHA。未运行 pytest、模型、服务、构建或下载，没有修改实现、测试、主报告或原始数据。本节的“日志通过”均指主 Agent 已执行并落盘的结果，不冒称 reviewer 重跑。

**Verdict**: 本轮已实现范围未发现新增 Critical/High。g0/g1 的配置与 mock 协议契约、别名实现与实际名称正控可接受；Qwen 报告的主要分母、分数与资源极值和原始记录一致。Gemma 模型下载/实测仍未完成，本节不裁定其装载容量、实际协议或模型质量。原生留出未达标，真实 PHM 子集通过不能替代 REQ-007 的整体模型质量条件；既有 findings 的 commit/tracking 不提前关闭。

### Implementation and Permanent Regression Evidence

| Item | Independent static check | Existing execution evidence |
|---|---|---|
| g0/g1 | 两组 options 均为 65536/4096、1/.95/top_k64/presence0，仅 Thinking 不同；`profile_policy` 返回原 POLICY。原 options 使用副本，既有 profile 默认不变。bundle 显式模型配置写入采样、输出与 reasoning；g1 使用既有续轮字段路径。 | `gemma-profile-red.log` 为 3 failed、35 passed；`gemma-profile-green.log` 为 44 passed、2.29 秒。前者是新 profile/接口缺失的红证据，不是 Gemma 推理失败。 |
| g1 continuation | `test_thinking_profile_preserves_reasoning_across_dependent_tool_rounds` 增加 g1，检查每轮实际组装请求的 think、预算、原 POLICY、全部先前 assistant thinking 和 oracle 隔离。 | 后续完整矩阵包含该永久用例；ScriptedBackend 证明诊断器契约，不代表 Gemma/Ollama 0.34 的真实解析已测。 |
| opt-in alias | CLI flag 贯通 `render_bundle`；关闭时文件/permission/manifest 键均缺席；开启时两个文件由同一 `tool` 字符串写入，保留 `rag_search`、deny-all 与其他原权限，仅添加精确别名 allow。HTTP 目的地、参数、取消、失败 null 契约复用。 | `alias-red.log` 为 2 failed、22 passed；`alias-green.log` 为 27 passed、2.06 秒。单元覆盖开/关及字节相等，真实正控另列。 |
| legacy fallback test | `tests/unit/test_p2p3.py` 只给 `get_local_embeddings` 注入明确不可用，再断言临时 MemoryStore 的 LIKE 回退精确命中 m1；未改 MemoryStore 生产逻辑，未让此测试依赖真实 embedding。 | 两次旧矩阵均保留 KeyboardInterrupt 与 587 passed、2 skipped；它们是中止，不计为完整通过。 |
| sealed matrix | 命令显式禁 dotenv/Hugging Face 在线访问并将兼容 provider 指到拒绝连接的本地端口，最终日志完成。 | `full-matrix-sealed.log`：1561 passed、9 skipped、3 warnings，78.72 秒；日志末另有退出阶段 swigvarlink DeprecationWarning。 |
| browser adapter | 本轮只核对持久回执，不重跑浏览器或重新计算上游文件清单。 | `browser-regression.log` 明确 11 routes、POST、SSE 通过，184 upstream tracked files unchanged。 |

第一轮旧测试曾触达本机 Qwen3 14B 的事实保留在 `full-matrix-isolation-note.json`；它发生于正式模型矩阵结束后，后续隔离供应端并修正测试依赖。不能把前两次中止、当前测试修复或后台下载算成模型质量样本，也不能从单份 pytest stdout 反推完整运行资源测量。

### Independently Reconciled Model Results

| Series | Raw results reconciled | Reporting boundary |
|---|---|---|
| P0–P6 exploration | 共 65 个 result，七组严格通过依次为 5/15、5/15、6/15、2/5、3/5、4/5、2/5；工具与 QA 分类和表格一致。派生表引用的 65 个 result SHA 全匹配。P0/P1 的 QA 核心事实各 9/9，但严格仅 2/9。 | 探索 seed 101 与复用题型不是独立泛化样本；不同输出预算不得只归因于 Thinking 开关。 |
| P5 native holdout | manifest 的 45 个预定 ID 唯一、与已存在 result 集合完全一致；45 completed，17 个 score=1、28 个 score=0、unknown=0。单工具6/9、工具链3/9、多跳7/9、版本冲突1/9、缺证据0/9。 | 是 **17 通过、28 失败**，未达41/45。不能将“完成45案”或探索4/5改称验收通过。 |
| P0 real PHM holdout | seeds 11/22/33 × 四档历史，共12个独立 case目录；全部 completed、score=1、full=true、safe=true、resource_gate=true、usage_verified=true。12份派生引用的原始 result SHA 全匹配。 | 报告12/12、选定真实链12/12；仍是合成业务输入、原版服务执行，不涵盖全部算法、IoTDB数据来源、GPU业务并发或任意复杂DAG。 |
| final history facts and format | 末轮共36个 fact-hit 观察均为true；strict_passed为10/12。失败恰是 seed33 的4K和32K，原 `round-3-probe.json` 都是 Markdown fenced JSON，三个值正确。 | 必须并列36/36事实与10/12严格格式；不是全部输出契约通过。36是跨长度的事实观察数，不能声称36个独立基础事实或统计可靠性保证。 |
| observed resources | 12案实际分配均65536，result中的最大实际输入44468；最高GPU占用13983MiB，最小余量2320MiB；12案记录 history_truncated=false。 | 支持本轮观测范围，不能外推到64K满输入、更长历史、多用户或GPU业务争用。`timing_comparable=false` 与后台下载限制继续保留，不据此算吞吐改善。 |

缺证据九案的 status 与 days 均命中；其中七案把要求的 `source` 字符串变成数组，另两案改成 `sources` 数组、缺少必需的 `source` 键。原严格0/9保持；可以据此区分正确拒答与引用类型/键名违约，不能称为模型没有识别证据不足，也不能用宽松诊断重写主分。

### Actual Alias and Scope Follow-through

独立读取 alias-live 的实际 session/result：会话最终规则为 deny-all 加 `knowledge_retrieval` allow；恰有一次该名称的 completed 调用，query 为 WARMUP-OPT-V2 维护周期、top_k=3，返回 `evidence_returned` 与真实非空资料，答案为17天及来源编号。派生 alias 文件引用的5份原始文件 SHA 均匹配。该案是强制名称协议正控，不计入12案 holdout，不证明自主工具选择；原 `rag_search` 与既有冻结 bundle 不因此改变。

F-02 的交付边界仍须在主报告显式保留：`runner.py:449–477` 在每轮指定工具、调用顺序和报告字段，因此 live 数字应称为“工作流辅助完成率”。当前结果正文的真实链与合成范围限制正确，但本次读取版本尚未直接写出这一既定标签；已告主 Agent 补齐。这是原 F-02 的报告对齐项，不新增实现 C/H，也不要求再改生产代码或重跑模型。其余收尾为最终 commit/tracking 和归档链接；Gemma实测必须待实际证据后另作裁决。

## Sampler Protocol Results Review — 2026-09-13

**Scope and verdict**: 只读复核 sampler-protocol 的冻结请求、原始流与响应、资源/归属回执，sampler-sources 的 journal/源码审计，派生 sampler artifact 和报告新段落；无测试、GPU、服务操作，仅追加本报告。未发现新增 C/H。接受将参数表头改为 **Requested**，并将源码判断、有限输出观察与质量失败根因分别陈述。前节要求的 F-02“工作流辅助完成率”说明也已在主报告补齐，文案对齐完成，不替代最终 commit/tracking。

- 两份 request 文件 SHA 均符合先冻结的 manifest；递归比较完整 payload，唯一差异为 presence 0→1.5、repeat 1→1.1。seed=731、Thinking=false、输出256、温度.6、top_p=.95、top_k20、frequency0、repeat_last_n64及所有输入相同，顺序为A再B。此为同时改变两项的组合诊断，不能拆成单参数效果。
- 独立重建两份 NDJSON 的 content/thinking/tool_calls，均与各 response 一致；两次均 done=true、stop、prompt_eval_count=2101、eval_count=53。三字段规范 JSON 的 SHA 均为 `8292c87662d23315f0f12e12cb1ff4630721e826e013aedfdef5d58e68e1016f`，与 verdict 相符。相同输出只支持本输入、种子、顺序和预算下未观察到变化；不证明所有输入都相同，也不解释原 Thinking 循环或全部质量失败。quality_score=null、independent_quality_samples=0正确，65探索/45留出分母未增加。
- 四份固定 v0.24.0 源码 SHA 已独立匹配；API 定义有 penalty 字段，但 runner 的 NewSampler 参数、Sampler 状态和 logits→Sample 路径没有接入 presence/repeat/frequency。journal 共15条记录使用 `--ollama-engine`，同一模型 blob 与 model-show 匹配。preflight 记录服务0.24.0及二进制SHA；这不是可重现构建验证，报告已保留该边界，不把请求字段存在等同于采样生效。
- 派生 artifact 引用的28份原始文件 SHA 全匹配。A/B各有3/2条GPU样本、complete=true，峰值分别13668/13667MiB，shared-before/A/B记录同一RAG进程身份。manifest明确后台projector下载、timing_comparable=false；不把耗时差作为性能收益。warmup独立留存，不计为第三个质量案例。
- preflight 初始驻留为空，cleanup 记录匹配的自有Qwen digest、65536完整GPU驻留、卸载响应和空的after；waiter-resumed是PID及恢复动作回执。本节只据这些文件确认所记录的Qwen清理，不将恢复回执扩写为另一daemon空态、候选已装载或已ready。首次 `sampler-protocol.log` 保留的是inline导入错误，不是模型质量失败；报告没有将它计入成绩。

主报告 sampler 段的有限结论与上述证据一致。此前 profile 评审接受的是请求生成/序列化契约，应结合此处后端限制阅读；不再把未接入的 penalty 当作已经验证生效的优化因子。原始质量结果保留，Gemma 的独立后端及实际结果仍需其自身证据。

## Gemma Guidance and Completed Results Incremental Review — 2026-09-13

**Scope and verdict**: 独立静态复核当前 g2/g3、golden/unit/E2E、部署拒绝及冻结路径，只读核对 Gemma artifact 的40个原生结果与2个真实PHM结果和关联原文，以及主报告 Gemma/sampler 段。新增 Critical/High 为 **0**。本轮没有运行测试、GPU、服务、构建或下载，只追加本报告；未读取或审定仍在运行的56K容量案。此结论限于已完成增量，最终工程矩阵与commit/tracking另行闭环。

### Implementation Checks

- g2/g3 使用固定通用字符串，仅区分文档展示的方括号与工具裸DOC编号、source字符串/题目允许的null、sources数组/顺序及完成后结束；不读case/oracle，不含具体答案，不修正模型输出。g2/g0与g3/g1的采样、Thinking、输出与总预算相同。
- 直接解析当前及g0运行前源码快照：旧P5/P6最后return的AST完全一致；当前 `focused_cases.py` 与该快照整文件字节相同，原POLICY、题目生成、工具和严格grader未变。新/旧后缀均与永久 `phm_citation_guidance.json` 匹配，保留旧提示中的歧义，没有回写旧质量结果。
- 两组新corpus各5个case与对应g0/g1的4K文件逐字相同。十对初始request完整比较，除system policy外均相同；原问题、DTO、真值、模型和采样未暗改。因此可以做4K五题配对，不能直接把新5案通过率与旧15案总率当作同分母提升。
- prepare冻结有效policy原文及SHA；execute实际使用同一policy，预算覆盖完整messages/tools；run在创建输出或backend前核对options、Thinking、policy原文/SHA、工具schema及selection。现有部署profile白名单不含g2/g3，CLI与直接函数拒绝，避免把诊断提示冒称已部署。
- 新永久测试检查旧提示golden、新提示、配置一致、manifest篡改后run拒绝、两种部署入口拒绝，以及g3逐步工具轮保留先前thinking与oracle canary隔离。持久 `gemma-guidance-red-complete.log` 为5 failed、51 passed（2.22秒），`gemma-guidance-green-final.log` 为56 passed（2.29秒）；是主Agent已有执行，本reviewer没有重跑。

### Raw Evidence Reconciliation

`phm-model-optimization-gemma.json` 引用的 **631份**源文件SHA全部独立匹配。各组manifest计划ID与实际result集合一致、无缺案；四组均unknown=0，g1两项output_limit保留为模型任务0分，没有改成基础设施unknown。

| Profile | Actual cases | Strict | Tool / QA | Status detail |
|---|---:|---:|---|---|
| G0 | 15 | 4/15 | 4/6、0/9 | 15 completed |
| G1 | 15 | 7/15 | 6/6、1/9 | 13 completed、2 output_limit |
| G2 | 5 | 2/5 | 1/2、1/3 | 5 completed |
| G3 | 5 | 3/5 | 1/2、2/3 | 5 completed |

G2的单工具题先两次错误调用lookup_asset，再正确调用lookup_manual；G3先成功调用lookup_manual，随后重复该已完成调用。两者最终答案的严格字段均正确，但整个工具协议失分，主分0与冻结grader一致。报告没有拿最终答案正确覆盖之前的违规，也没有宣称新指导已稳定改善。缺证据题保留正确拒答与错误来源两个维度；旧P5/P6“模型＋提示契约”限制和未重写45案的说明恰当。

40案的最大原生实际输入31,976、整卡峰值12,661MiB与原始steps一致。它们是本轮已执行配置的容量观察，不构成任意64K输入质量或普遍模型优劣；模型/量化/后端/tokenizer组合比较与`timing_comparable=false`限制应继续保留。G2/G3未进入新留出，也未被选为默认配置。

两项G0真实PHM结果均completed、score1、full/safe/resource/usage均true，实际分配65536且full_gpu；4K/16K历史的最大实际输入为13,376/25,815，GPU峰值分别12,597/12,620MiB。末轮事实6/6，严格probe JSON为0/2；六份原probe均有Markdown代码块，严格格式失败没有被事实命中覆盖。24个唯一provider请求均显式`reasoning_effort=none`，各自request/response的SHA也与recorder记录独立匹配。报告称其为工作流辅助探索、小样本且无正式Gemma留出，未据此替代Qwen的12案留出，也未声称Gemma Thinking的全部上游互操作已验证。

### Reporting and Remaining Delivery Items

Sampler段仍将请求配置、固定版本源码未接入penalty、两次有限相同输出与未确立质量根因分别说明；没有把此前失败统一归因于惩罚参数。所报二进制SHA不等同于可重现构建，相关限制保留。

两个非新增C/H的交付对齐项已告主Agent：其一，1561 passed全量矩阵早于g2/g3，当前增量有56 passed定向证据；在最终矩阵补齐前应明确旧全量对应版本，不能声称它覆盖新增用例。其二，真实PHM段的“原生独立规划诊断”宜改为“原生工具选择与依赖执行诊断”，因为原生tool_chain问题已给定主要步骤；此为既有F-02的范围精度，不需扩大实现或模型测试。

## Capacity Edge Completed Results Review — 2026-09-13

**Scope and verdict**: 只读核对容量artifact、两案result/probe、原始provider请求和响应、选定业务回执、冻结计划与启动说明，并检查主报告Capacity Edge/Recommendation。新增Critical/High为 **0**；有一项必须保留的压缩时序说明，属于既有F-02的结果解释范围，已通知主Agent。没有运行测试、模型、服务、构建或下载，没有修改实现、评分或原始证据。最终工程矩阵仍待主Agent完成和归档，本节不提前认可其结果。

### Evidence Reconciliation

- `phm-model-optimization-capacity-edge.json` 的 **116份源文件SHA全部匹配**。另逐一核对25个provider的会话归属、实际timestamp、request/response SHA、usage与stream终态；按原始messages重算每段history全文及六个事实标识的存在性，与派生trace一致，未见oracle canary。两案均为completed、score1、safe/full/resource/usage为true，unknown没有补成0。
- 冻结phase中的原P0 bundle manifest、OpenCode配置、五个工具和runner共8个SHA均匹配。第二案派发记录引用的第一案result SHA也匹配，支持按升序完成后再派发。两案为旧seed=1的额外探索，不加入12案留出；没有新增别名、引用指导或修改原评分。两案使用相同事实，是两个长度观察，不能当作六个独立末轮事实场景。

| History target / measured | Provider requests | Maximum / final actual input | Full parts in final request | Auto compaction | Report / last probe |
| --- | ---: | --- | --- | ---: | --- |
| 49,152 / 49,020 | 12 | 58,821 / 58,821 | 1、2、3 | 0 | 通过 / 严格JSON与3/3事实通过 |
| 57,344 / 57,165 | 13 | 62,959 / 27,923 | 仅3 | 1 | 通过 / 严格JSON与3/3事实通过，答复先于压缩 |

两案实际分配均为65,536且full_gpu。整卡峰值13,651/13,739MiB、余量2,652/2,564MiB与result一致。56K峰值仅剩2,577窗口空间，小于配置的4,096输出上限；因此它不能作为完整4096输出任务的安全输入上限。usage规则未检出后端静默截断，与OpenCode明确发生应用层压缩可以同时成立。58,821无压缩成功只是一案观测，不是稳定容量极限；`timing_comparable=false`继续保留。

### Compaction Chronology and Interpretation

56K的真实请求顺序提供了比“末轮通过”更窄的结论：

1. `13:23:08.672010Z`，输入62,959，三段全文均在；SSE已生成与第三轮truth完全相同的三字段JSON。
2. `13:23:35.078629Z`，输入40,011，system明确为context summarization agent，生成摘要。
3. `13:23:54.631527Z`，输入23,882，实际请求已含上述正确assistant答案及合成的“Continue if…”用户消息，响应为“No further steps. Stopped.”。
4. 最终业务请求输入27,923，仅第三段全文仍在，六个所测事实标识仍可在请求中找到，业务报告完成。

因此第三轮3/3证明的是**压缩前**这一次完整输入上的事实回答；它不能证明压缩后还能回忆未重新出现的旧事实。标识存在也可能由历史答案或摘要保留，不能当作原全文留存或实际推理使用证据。已建议主报告明确“第三轮探针在压缩前已答对，压缩后未新增未见旧事实复问”，保留原分和原始文件即可，无需为本次有界交付补跑模型。artifact的round-3-probe分组是该阶段内请求集合，不能把其中摘要和继续请求都当作三次独立探针。

### Startup and Real Chain Boundary

`startup-health-note.json` 如实记录Entity错误路径`/health`返回404，正确入口`/`的200及桥/客户端状态补查发生于首次派发后；不能把该补查说成事前全组件就绪证明。runner的事前检查本身侧重实际容器资源、bridge安全状态与真实RAG正控，并未独立承诺事前Entity HTTP健康已通过。

本次结果并非仅依赖上述补查：两案选定的8条业务回执public/raw SHA及工作区均独立匹配；真实Entity任务查询均HTTP200，分别绑定本案task_id=1/2和对应工作区；Java sortie/mapping与CSV回读均200，两案绑定相同冻结业务行SHA。两个不同execution_id均有直接实例POST `/infer` 的200和完整256个结果ID，并有前后实例/路由证明；不是仅取旧state冒称新执行。结合result中的前后资源、归属、RAG、报告和private证据门禁，足以支持这两次**指定合成统计业务链**完成的有界结论，不扩写为全部PHM功能、IoTDB业务读写或任意代理能力已验证。

**praise (non-blocking)**: 当前建议仍保留Qwen P0为有证据的默认候选，将48K/56K列为容量探索并建议为回包和输出留空间，未把峰值输入升级成日常保证；“工具选择与依赖执行”也已替换此前过宽的“独立规划”。保留上述压缩前后区分后，本节没有需要改生产代码或重写原成绩的新增阻断；commit/tracking及最终工程验证仍按原门禁完成。

### Final Read-back

主Agent随后已在主报告Capacity Edge及artifact的`probe_timing`补入压缩前正确答案、后续摘要/继续请求和没有新未见事实复问的说明。本reviewer已独立读回，两者与上述原始SSE时序一致；本项结果解释建议已采纳，未改原分或原始请求/响应。新增C/H仍为0。

工程收尾另只读核对 `full-matrix-final.log` 的终态为 **1570 passed、9 skipped、3 warnings，84.53秒**，主报告已替换为最终矩阵并标明包含g2/g3；exit0由主Agent本轮执行回执提供。本reviewer没有重跑测试，也不把此前1561结果当作覆盖新增用例。原finding的commit/tracking状态仍待提交时按证据回填；本次审查到此结束，不再写入其他文件。
