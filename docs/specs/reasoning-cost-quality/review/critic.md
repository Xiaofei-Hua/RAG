# Critic Report — reasoning-cost-quality

**Review target**: `requirements.md`, `design.md`, `tasks.md`；2026-10-24 设计修订版（尚未实现）  
**Review mode**: 完整 critic；AgentSkill 决策与检索规划热路径  
**Review date**: 2026-10-24

## Decision

- Critical: 0；High: 1；Medium: 1；Low: 0。
- 两项发现已吸收进 `design.md:5,23`。设计可进入红测试与最小实现；当前结论不代表实现、效果或默认启用已通过。
- H1 保留 grade、完整 grounding 与最终输出检查；H2 沿现有方面证据选择、scope 与最终覆盖路径实现。默认关闭、分因素对照与失败不推广是本阶段必要边界。
- 只读检查了 AgentSkill、意图分类/API 传递、planner/workflow 与工程规范。未运行测试、模型或计时负载；未使用正在运行的 baseline 结果作结论。

## Findings

### F-RCQ-01 — 保守路由到 RAG 不等于已经确定 RAG 意图

- **id**: F-RCQ-01
- **severity**: High；`issue (blocking, must-fix)`，阻塞条件已由设计修订吸收。按 `docs/specs/prompts/critic.md:29,34`，属于热路径失效边界与 REQ-002 的正确性条件；并非安全检查被绕过。
- **location**: `docs/specs/reasoning-cost-quality/design.md:5`；`core/intent/classifier.py:169-175,225-231`；`api/routers/chat.py:891-896,928-931,1411-1416,1512-1515`；待修改入口 `agent/skills/agent/skill.py:91-107` 及对应 async 路径。涉及根规范 §0.3、§0.5 与 REQ-002/004。
- **symptom**: 初版仅要求 `shared.intent == "rag_query"`。现有分类器在意图操作预算不可用时返回 `rag_query, confidence=None, force_rag=True`；API 因 force_rag 进入 RAG，并把该 intent/None 原样传给 harness。单 HumanMessage、未改写、标准工具时，这个尚未确定意图的请求也满足初版直接派发条件。普通分类失败的低置信 fallback 也不能仅凭 intent 名称变成优化资格。
- **impact**: 将安全保守路由当作已完成的模型决策，违反“不确定意图保留原路径”，使优化的适用范围和收益归因不准确。后续检索、grade、grounding 仍存在，因此本发现不声称会直接发布未核验答案。
- **root_cause**: 初版只检查路由标签，没有区分标签的保守 fallback 来源与确定分类。
- **recommendation**: 在 AgentSkill 的 sync/async 共用 eligibility helper 中，同时要求 `intent_confidence` 为有限数值且达到既有 `utils.env_utils.LOW_INTENT_THRESHOLD`；不另造阈值。None、非有限或低置信值沿既有模型决策/预算终态。保留首轮、无历史、rewrite_count=0、标准工具、自定义 prompt 排除条件，并继续让原 retrieve 路径接收 scope。
- **verification**: 参数化同步/异步用例覆盖高置信命中与 None/NaN/低置信回退；增加真实分类预算 fallback 的传递用例，断言不能生成确定性 tool call。实际预算已终止时仍返回既有安全终态，不新增模型执行。高置信直接路径则断言 agent 模型调用减少、原 query/tool ID 正确，并由进程内 E2E 证明 grade 与输出核验必经。
- **status**: open。设计已在 `design.md:5` 采纳，允许进入红测试；实现、回归证据及修复提交待补。

### F-RCQ-02 — 质量门槛应逐题约束新增未知，不能只比较总量和可评分交集

- **id**: F-RCQ-02
- **severity**: Medium；`suggestion (blocking)`，欠定义条件已补齐。按 `docs/specs/prompts/critic.md:30`，属于实验推广规则欠定义；仅影响冷路径评测与推广判断，不修改线上评估器或热路径，因此不适用热路径最低 High。
- **location**: `docs/specs/reasoning-cost-quality/design.md:21-25`；`requirements.md:13-14`；`tasks.md:7-8`。涉及根规范 §0.1 收益验证与 REQ-005/006。
- **symptom**: 初版“可评分交集 F1 不降、未知总数不增”允许未知样本交换：A 在 baseline 有效而候选未知，B 在 baseline 未知而候选有效，其余 C 保持相同。未知总数相同，交集仅包含 C，仍可满足两项条件，却掩盖 A 的确定退化。这是门槛逻辑反例，不声称真实 baseline 已发生。
- **impact**: 小样本候选可能因移除较难题的评分资格而被判为无质量代价，不能支持用户要求的“减少成本但不降低质量”。
- **root_cause**: 原规则未约束相同 case 在可评分与未知之间的迁移。
- **recommendation**: 固定 case 身份并列出 baseline-known→candidate-unknown；任何新增退化默认不推广，逐题核对原因，不能用其他题恢复抵消。继续分别报告所有计划样本、共同可评分集合与未知数，未知不补 0；不要求新增独立评测平台。
- **verification**: runner/report 回归使用上述 A/B/C 小型固定数据，断言相同未知总数仍阻止推广；全部原 known 保持且质量/性能门槛均满足时才具备推广资格。真实 A/B/C 报告保留逐题转移和 bridge/comparison 分组，不能只展示均值。
- **status**: open。设计已在 `design.md:23` 采纳，允许进入实现；后续需要 runner 回归、真实结果与提交证据。

## Algorithm and performance assessment

**praise (non-blocking)**: H1 删除的是已有意图判定之后的首轮工具选择调用，原问题仍经 tools→retrieve→grade→generate→输出核验。适用条件可以由请求状态确定，不需要为优化再调用一个 LLM；这与减少多轮模型成本的目标直接相关。

**praise (non-blocking)**: H2 只在原分类为 SEMANTIC 时尝试四类完整匹配；其余专门路线保持优先级。两个对象各自携带共同关系进入现有 facets，可直接检验一侧证据漏失是否改善；缺失一侧仍由原 coverage 拒答，不通过降低 witness 阈值换召回。

编码与验证应保持以下有限边界，无须扩展为通用语义解析器：

- 四类语法各有新造实体的正例；空关系、单对象、三个对象、对象中剩余 and/or、未完整匹配均回退。实体逗号应作为实体内容保留，不能再次按逗号切成第三方面。
- 对 visual/global/exact 等原非 SEMANTIC 分类，打开 H2 也不改变路线；完整两侧证据和缺一侧证据分别验证 accept/weak，scope 与最终裁剪覆盖检查保持原契约。
- 当前 workflow 对每个 facet 单独检索（sync `workflow.py:378-405`，async `:472-507`）。H2 每轮会由一次检索增加为最多两次，已有一次纠正重试仍可能再次执行两侧；应披露 retrieval operations 与最终延迟，不能仅以 agent operations 减少宣称整体加速。
- A/B 与 B/C 使用相同负载进行因素消融，保留原预算、核验标准和声明分母；小规模公开诊断集只支持限定结论。通过同题质量门槛且 P50/P95 重复趋势符合设计后，再决定开关默认值。

## Invariant review

| Boundary | Design disposition | Remaining evidence |
| --- | --- | --- |
| Skill 无请求级可变实例状态、sync/async 对称 | 共用请求级 helper，工具发现失败回原路径 | 并发 query/ID 隔离与同步/异步回归 |
| shared_state 所有权 | 仅读取已有 intent/confidence/history，无新键 | 实现 diff 复核 |
| unavailable 不作为 0/通过 | 置信度 eligibility、现有 grade/grounding、逐题 unknown 门槛 | 失效与输出核验 E2E |
| scope、证据方面与最终 kept-set | 原 filter 继续传给 retrieve，沿既有 witness/coverage | scoped 两对象与裁剪缺侧用例 |
| 模型/检索成本与质量 | 默认关闭、A/B/C 消融、质量和延迟双门槛 | 固定数据实测与重复结果 |
| 安全基线 | 没有新增权限、网络目的地、凭据或原件操作；沿既有工具和输出护栏 | 本次入口流程回归即可，不新增泛化防御工作 |

本次可进入编码；F-RCQ-01/02 保持 open 待实现验证，不把设计修订视为测试通过或已关闭。

## Revision v3 review — default utility tools

**Review date**: 2026-10-24。复核 `design.md:11-17` 与更新后的 REQ-001/002；读取当前 v2 实现与新 E2E，未运行任何测试或模型。

**Decision**: v3 可进入红测试与实现，新增未缓解 Critical/High 为 0。不新增 finding 编号；本节是已发现默认入口不命中的有限设计修订，不改变 F-RCQ-01/02 的实施待验状态。

默认工具集确实不是纯检索：`agent/mcp/tools_registry.py:70-90` 自动注册 UtilityToolsServer，`agent/harness/orchestrator.py:428-434` 将它与检索服务聚合；当前 `agent/skills/agent/skill.py:309-318` 的纯集合条件因而不会命中。`tests/e2e/test_direct_retrieval_e2e.py:49-71` 使用真实默认 harness 并检查 agent 模型未调用，是直接覆盖此入口的适当回归。此处源码核对支持主代理报告的红测试原因，不另声称亲自执行了该测试。

**praise (non-blocking)**: 将 retrieval_only 合并到已有 intent 请求，能修正默认入口又不增加一次独立派发模型调用。v3 明确保留原 grade/grounding、scope、预算及自定义工具路径，并承认 H1 已同时改变意图提示和工具派发，避免把全部测量收益归因于删除一段代码。

以下已写入 v3 的条件足以支持编码门禁，实施复核应逐项落实：

- 只有字面布尔 True 才允许绕过默认 calculator/unit_convert。缺失、keyword shortcut、malformed 均为 None；False 与 None 保留原模型工具选择。该字段不合规只能局部降为 None，不能让原本有效的 intent/confidence 解析整体失败并消耗重试。
- 在真实 IntentResult/结构化解析路径验证 true/false/null、字符串 `"false"`/`"true"`、数字与缺字段，不仅检查人工构造的 shared_state。保持原高置信资格，额外自定义工具、历史与 rewrite 继续回原路。
- JSON/SSE 都传递 `intent_retrieval_only`；每次 harness 请求重置为 None，再接受当前输入，避免上一轮 True 留给下一轮。新输入键应在现有 shared_state 所有权说明中记录，agent 只读。
- 使用默认工具集的 E2E 分别证明 True 时省首轮 agent 调用、False/None 时仍可选择 utility，并证明检索路径仍经过 grade、生成与完整输出核验。

在默认启用前，现有路由核查应包含少量纯计算、换算及“先检索再计算/换算”的真实意图样本。mock False 能证明回退协议，prompt golden 能证明指令稳定，二者不能证明模型在这些样本上的工具需求判断；这属于 v3 已声明的路由/完成率验证，不扩展为新的通用评测项目。固定 A/B/C 主集合和原质量门槛不变，补充负例单列。

文档同步提示：v3 已新增 shared_state 输入和 intent prompt 变体，初版 `design.md:9` 的“没有新 shared_state 键”与 `:37` 的“既有 golden 不变”应限定为旧版描述或同步更新；不要求新增签名/哈希门禁。

## Implementation review — 148b03d, dd306fc, 9006e34

**Review date**: 2026-10-24。只读核对三个提交、当前业务/测试与已落盘日志；本评审未执行测试、模型或性能负载。两个实验开关仍默认关闭。

**Decision**: H1 与修复后的 H2 实现接受；本轮发现 F-RCQ-03 已在 `9006e34f14606bd34c46c0ae8c12277eaf04fd60` 修复并有永久回归。当前新增未解决 Critical/High 为 0。该结论允许受控候选实验，不意味着质量/性能门槛通过或可默认启用。

### F-RCQ-03 — 逗号枚举会把三对象误当作两个方面

- **id**: F-RCQ-03
- **severity**: High；`issue (blocking, must-fix)`，本轮已修。按 `docs/specs/prompts/critic.md:29,34`，属于检索规划热路径中已定义的三对象回退边界，影响算法适用范围。
- **location**: 修复前 `core/retrieval/comparison.py:9,19-24`（`dd306fc434e967186d3e79954b8a17bbacbbe10e`）；`docs/specs/reasoning-cost-quality/design.md:7`；REQ-003/004。
- **symptom**: `Who was born first, Ada Vale, Ben Rowe, or Cal Dane?` 将 a 捕获为 `Ada Vale, Ben Rowe,`，b 捕获为 `Cal Dane`；`Who was born earlier, Ada, Ben or Cal?` 也将前两个对象合成一个 a。实现只排除 a/b 中残留 and/or，两类逗号枚举都会进入两个方面检索，未回原 SEMANTIC。Oxford 样例已由主代理永久测试复现为失败，日志见下表。
- **impact**: 两个 required facet 不能表达三个独立对象，可能因合并查询遗漏一侧证据或产生额外弱拒答；同时增加检索计算。原 grade/grounding 尚在，不能据此声称已经发生未核验发布。
- **root_cause**: 用显式 and/or 判断对象个数，未处理自然语言中用逗号枚举的等价形式；浅层语法又无法可靠区分列表逗号与地名内部逗号。
- **recommendation**: 在捕获 a/b 后，只要任一对象含逗号就返回空 facets，保留原 SEMANTIC；保留没有逗号的两对象支持。同步收窄 design/golden，不引入实体白名单或通用 NER。仅排除尾逗号不足以覆盖无 Oxford 列表。
- **verification**: `tests/unit/test_natural_comparison_plans.py::test_ambiguous_comparison_preserves_original_plan` 永久包含 Oxford、无 Oxford 与 `Cedar County, Oregon` 歧义三例；逐例比较 flag 开关前后的完整 plan 相等。保留无逗号两对象 golden 及 scoped unknown facet workflow 测试。`reasoning-cost-oxford-red.log` 为 1 failed/5 passed，修复后 `reasoning-cost-comparison-green.log` 为 23 passed/3 warnings。
- **status**: fixed-in-commit-9006e34f14606bd34c46c0ae8c12277eaf04fd60。独立核对 `comparison.py:20-24` 现统一拒绝对象内逗号，设计 v4 与回归一致；本 finding 的实现与有限验证接受。

### Accepted implementation boundaries

**praise (non-blocking)**: `148b03d` 的直接派发 helper 保持严格有限数值 confidence、首轮单 HumanMessage、无历史/改写/自定义 prompt 条件；默认 utilities 只有 `intent_retrieval_only is True` 才纳入允许工具集合。工具发现异常回旧模型路径，没有请求内容缓存到技能实例。`IntentResult` 的 before-validator 用 `type(value) is bool` 保留字面布尔，字符串/数字/对象局部变 None，旧 intent/confidence 不被连带丢弃。

JSON/SSE 两入口都传递可选决策，harness 默认请求状态清 None，agent/AGENTS 已登记所有权。`test_direct_route_keeps_grade_grounding_and_output_receipt` 使用真实默认工具聚合、graph 和 HTTP 接口，四种 supported/unknown × JSON/SSE 情形均断言 agent→tools→retrieve→grade→generate、两条声明 judge 次数及 raw_score None/degraded。外部模型/检索是受控替身，因此它证明核验路径未被代码跳过，不证明真实模型判断能力。

`dd306fc` 只在原 SEMANTIC 分类且开关开启时解析，沿现有 COMPARISON plan、一次 retry_budget 与相同 final_k；`9006e34` 对逗号歧义采取保守回退。方面分数未知仍保持 None 并不生成，已有作用域过滤原样进入每个 facet 查询。内部地名逗号不再是本优化支持的正例，这一适用范围缩小已经明确写入设计。

### Read-only verification evidence

以下日志均位于 `data/performance-runs/`，已读取实际末尾，不依据文件名推断成功：

| Artifact | Observed result | Scope |
| --- | --- | --- |
| `reasoning-cost-red.log` | 6 failed, 33 passed | 初版 direct 与自然比较正向红测试 |
| `reasoning-cost-green.log` | 2 failed, 39 passed | 该文件实际仍失败；默认 utility 导致 direct E2E 不命中，不计为绿 |
| `reasoning-cost-v3-red.log` | 3 failed, 37 passed | 可选字段/请求重置缺失及默认 utility 派发失败 |
| `reasoning-cost-v3-green.log` | 54 passed, 3.12s | direct、intent 三态、自然比较及 JSON/SSE 核验定向集 |
| `reasoning-cost-full-tests.log` | 1940 passed, 6 skipped, 3 warnings, 149.93s | 逗号修复前的完整矩阵；六跳过均显式真实 Ollama opt-in；另有退出 SWIG warning |
| `reasoning-cost-oxford-red.log` | 1 failed, 5 passed | F-RCQ-03 Oxford 枚举回归 |
| `reasoning-cost-comparison-green.log` | 23 passed, 3 warnings, 4.94s | `9006e34` 后 parser 与 workflow E2E；另有退出 SWIG warning |

F-RCQ-01 的实现由 `148b03d`、strict confidence/tri-state 回归与上述矩阵支持接受，tracking 可补对应修复提交；F-RCQ-02 的推广门槛仍待真实逐 case 对照。此时 baseline 完成和候选启动仅是实验进度；不把省调用的代码路径或 54 个测试通过表述为真实加速，不读取正在运行的候选片段作最终质量结论。

## Revision v5 design review — supported facets after retrieval

**Review date**: 2026-10-24。复核新增 REQ-007、`design.md:44-50`、对应 tasks 与 RetrieveSkill/coverage 当前实现。未运行模型、测试或读取运行中的 C 样本作最终实验裁决。

**Decision**: v5 设计接受，可进入红测试及最小实现。保留已经通过既有绝对门槛和当前方面 witness 检查的证据，是修正跨查询相对筛选造成的信息损失；无需降低 grade、grounding、最终覆盖检查或原绝对相关性门槛。F-RCQ-04 为此次需要闭合的 High 缺陷，设计已有充分缓解，实施与效果待验。

### F-RCQ-04 — 合并方面后再次全局 min-max 会删除高相关的一侧证据

- **id**: F-RCQ-04
- **severity**: High；`issue (blocking, must-fix)`。按 `docs/specs/prompts/critic.md:29,34`，是检索热路径中各步骤正确但组合后丢失方面覆盖的算法边界，不是可据此宣称 grounding 已绕过的安全故障。
- **location**: `agent/skills/retrieve/skill.py:386-393,524-529,654-702`；`core/retrieval/coverage.py:66-80`；`docs/specs/reasoning-cost-quality/design.md:46-50`，REQ-003/004/007。
- **symptom**: workflow 已将两个方面的文档合并并选择后，RetrieveSkill 再对全体文档的 raw rerank logits 计算同一 min/max。仅有两篇文档、raw 分别为 4 与 3 时，sigmoid 约为 0.982/0.953，均超过既有绝对门槛，但相对值变成 1/0，第二篇被 0.3 的相对门槛删除。若它是第二方面唯一 witness，最终 coverage 必然缺侧。源码能直接推导该控制反例；主代理报告的真实比较题 facet_gap 是调查线索，本评审不把该反例当作已经记录了真实运行每一步 logits 的证据。
- **impact**: 已取得的高相关证据被二次筛选丢弃，造成多方面问题错误拒答或纠正重试成本；新自然比较会更常触发既有组合缺陷。最终覆盖拒答仍有效，因此影响是可用性、证据召回和成本，不是“应该放宽核验才能回答”。
- **root_cause**: 不同 facet 查询的结果被当作同一个可相对归一化的候选批次；较低者必然接近 0，与其绝对相关性无关。
- **recommendation**: 私有 filter 增加可选当前 workflow diagnostics，sync/async 分别传实际 workflow result 或已有 carrier diagnostics。先执行原 sigmoid absolute floor；只有通过这一门槛的文档，且 `coverage([document], current_facet_ids, threshold=max(prob_floor, 0.35))` 存在 supported 当前方面时，才免除后续 relative min-max。coverage 已检查合法概率、正文实际包含 witness 与当前 required ID；不以旧 matched_facets 名称、其他 scope ID 或仅存在 metadata 作为资格。不得用 `原筛选通过 OR facet_supported` 绕过绝对 floor。非方面、未知/弱支持、witness 丢失均沿旧筛选。
- **verification**: 先以 raw=4/3、两个当前 scoped ID 和真实正文 witness 固化红测试，断言修复后两篇都在。加入 raw 未过原绝对 floor 但 metadata support 很高、低于 max(prob_floor,0.35)、None、其他 scope、正文裁掉 witness、缺少当前 diagnostics 的反例；旧非 facet 仍维持原 min-max 结果。同步/异步实际 RetrieveSkill 路径及默认 harness E2E 证明当前 diagnostics 传递、强两侧进入生成并完整核验、弱/未知一侧仍安全拒答。
- **status**: open。REQ-007 与 v5 已定义最小方案，编码门禁接受；等待红绿、实现复核与修复提交。

**praise (non-blocking)**: 方案复用现有 coverage 证据语义与原阈值，不另加模型判断，也不增加每请求 facet 数或候选预算。它将“是否足够相关”与“在混合批次中是否相对较高”分开处理，直接针对已定位的证据损失机制。

效果仍须以 C/D 同题对照验证：保留更多有效证据可能增加生成声明和 judge 工作量，应披露实际调用、声明分母、拒答与答案质量。B 的质量退化不因总完成率或 P50 改善而被抵消；本节不改变 F-RCQ-02 的逐题质量门槛，也不提前宣称 H3 可以修复所有已观察到的错误。

## Revision v5 implementation review

**Review date**: 2026-10-24；评审当前未提交的 `agent/skills/retrieve/skill.py`、`test_facet_relative_filter.py` 与扩展 HTTP E2E。只读源码和已落盘日志，未执行测试或模型。

**Decision**: F-RCQ-04 的最小实现与定向验证接受，当前无新增未缓解 Critical/High。完整矩阵在本次读取时仍运行，修复提交尚未创建，因此 finding 暂不 closed；C/D 实际效果与推广门槛另行判断。

- `skill.py:695-701` 先执行原 sigmoid absolute floor，并在不满足时返回 False；`:702-708` 仅在 relative min-max 不通过时检查当前 required IDs 的 coverage。没有用 `原筛选 OR 高support` 绕过绝对门槛。`max(prob_floor, 0.35)`、实际正文 witness、合法非 None 概率由原 coverage 语义处理。
- 同步调用 `:390-392` 传当前 workflow diagnostics；异步 `:529` 传本次 workflow_diagnostics，涵盖本地 workflow、MCP carrier 与 MCP 失败后的本地回退。没有增加共享状态键、模型操作、facet 数量或候选预算。
- `test_two_strong_facets_survive_post_workflow_filter` 走真实 sync/async RetrieveSkill→workflow，两方面 4/3 logits 的正例在修复前都只保留 ada.txt；修复后断言两来源、should_generate=True、最终 missing=[]。
- `test_relative_exception_never_replaces_absolute_or_witness_checks` 检查 raw=-8 但历史 support≈0.953、未知、弱 support、其他 scope、裁掉 witness 和无当前 plan 的六种反例，均不能靠此次豁免保留第二篇。旧非 facet 行为由 no_plan 反例约束。
- HTTP E2E 扩为 comparison × JSON/SSE × judge True/None；比较分支在 Generate 的实际 payload 中断言两份出生资料均存在，再断言完整 agent/tools/retrieve/grade/generate 顺序、两次 judge、total=2，以及未知 raw_score=None/degraded。该测试验证端到端传递与核验流程，不将 mock judge 结果当真实质量评分。

实际读取 `data/performance-runs/reasoning-cost-facet-filter-red.log` 为 2 failed/2.01s（sync 与 async 都丢第二来源），`reasoning-cost-v5-targeted.log` 为 67 passed/4.16s。`reasoning-cost-v5-full-tests.log` 当时仍只有运行进度，未记作通过。主代理报告 C 有大量 intent/grade 超时，本轮未重算该实验；不能把 C 的全部 unknown 或耗时归因于 facets，也不能由受控修复通过推断 D 已恢复真实质量。

### v5 deterministic completion

收到完成通知后，已独立读取全矩阵末尾：`reasoning-cost-v5-full-tests.log` 为 **1955 passed, 6 skipped, 3 warnings / 159.58s**，另有退出 SWIG warning；六个跳过仍为显式真实 Ollama opt-in。`reasoning-cost-v5-test-exit.json` 为 0。已核对修复提交 `2504ce350ce90337e59f66dc60e5e3012433faf9` 包含上述 RetrieveSkill、永久反例和扩展 E2E。

F-RCQ-04 更新为 **fixed-in-commit-2504ce350ce90337e59f66dc60e5e3012433faf9**，源码修复、红绿验证、回归测试与全矩阵四项证据齐备，可在 tracking 关闭该具体筛选缺陷。D 真实候选结果和 F-RCQ-02 的质量/性能推广门槛继续 pending；确定性验收不替代同题实测。

## Revision v6 design review — coherent plaintext evidence

**Review date**: 2026-10-24。仅复核新增 v6/REQ-008、TXT 摄入/splitter/parent 路径与可选评测设备参数，不重开已关闭发现。未执行模型或测试。

**Decision**: v6 最小设计接受，可进入红测试与实现。新增 F-RCQ-05 是已定位的标题/正文分离问题，设计缓解足够；无新增未缓解 Critical/High。按 `design.md:55` 的“小文整篇”限定理解 REQ-008：归一化后整篇不超过 3840 字符可同包；长文仅保证每个打包块内连贯，不能承诺任意包边界上的标题和后段总在一起。

### F-RCQ-05 — TXT 的独立标题 parent 无法恢复相邻事实正文

- **id**: F-RCQ-05
- **severity**: High；`issue (blocking, must-fix)`。按 `docs/specs/prompts/critic.md:29,34`，是摄入与 parent 检索组合后无法提供所需证据的正确性边界，影响最终检索/生成内容；不是文件级来源命中就能证明已解决的问题。
- **location**: `api/routers/documents.py:758-767`、`:143-154,164-185`；`scripts/run_public_qa.py:27-32`；`design.md:53-61`、REQ-008。
- **symptom**: runner 上传 `title + 两换行 + text`，TXT 分支把每个非空段落分别建 Document。小于 3840 的每段原样保留，parent_store 又只保存该段自身，因此标题单独命中后展开仍只有标题。主代理报告 B/D generation 输入已观察到裸标题；独立源码核对确认此路径。只读开发 bundle 得到 Amon Göth、Emma Bull、Virginia Woolf 的标题加正文总长分别为 305、471、423 字符，当前各有标题/正文两个非空段落；均属于方案可完整打包的小文范围。
- **impact**: 文件级 source recall 可以显示命中，生成却没有出生时间等真正事实；会造成错误拒答、错误回答或额外改写成本。现有 grade/grounding 无法凭空补回未进入上下文的文字，降低核验门槛不能修复此问题。
- **root_cause**: TXT 空行被直接当作独立 parent 边界，小段落永不再合并；标题与正文的相邻关系在入库前已丢失。
- **recommendation**: 仅在 TXT 单文件分支、调用原 `_split_documents` 之前，对原序非空 trim 段落贪心打包，计入段间两个换行，普通包不超过原 3840 字符阈值。超过阈值的单段独立原样传给旧 splitter；它前后先 flush，保留打包器的内容顺序。每个输出沿用本文件 source，不识别标题、不删除短事实、不跨文件或更改其他格式解析器。历史库不自动重写，本轮仅新摄入隔离库。
- **verification**: 虚构标题与事实正文先复现两个孤立 parent；修复后同包且 parent 包含事实。单测覆盖计入分隔符的恰好 3840/超过 3840、空段、多段、超长单段前后 flush、source 和内容守恒。守恒应在打包器输出上比较规范化段落拼接，不要求旧 splitter 最终输出保持原始字节顺序或去重（旧实现先 small 后 large，递归 fallback 还可能 overlap）。真实 client 上传→混合检索→parent 展开应断言事实原文可见，而非只检查 source/document count。之后固定故障题和代表题核对实际 generation 输入与答案，保留完整 grade/grounding/预算。
- **status**: open。v6 设计已给出最小缓解，待红绿、实现复核与修复提交；此次不提前保证最终排序和答案质量。

**praise (non-blocking)**: H4 恢复的是已存在于原文件的邻接事实，字符预算直接复用旧 small-document 阈值；不增加标题分类模型或实体特判。上述三份实际短文件均适用，因此方案与已观察缺口直接相关。

### Device experiment boundary

显式 `--reranker-device` 作为实验 runner 参数可接受：省略时不覆盖原隔离子环境的设备选择，显式值才写入 `RERANKER_DEVICE` 与 settings，不改变部署默认值。CPU 试验保持同一 reranker、候选预算与核验标准；如果要称相同 float32，应以实际加载精度为据，未核实时仅称未修改精度配置。

显存接近上限与客户端断连不能单独证明争用因果。原生 timing 可以分开已报告的 load/prompt/eval 时间，剩余时间应标为尚未归因，不能直接全称“排队”。设备试验必须对 baseline/candidate 使用相同设备、负载和原题，避免将 CPU/GPU 路径变化归为 H1/H2/H4 收益。A/B/C/D 的失败与未知分母保留，文件级 recall 继续不能替代事实进入上下文的核查。

## Revision v6 implementation review

**Review date**: 2026-10-24。只读本轮未提交 diff、永久测试与落盘日志；未重跑模型或测试。

**Decision**: F-RCQ-05 的代码与定向测试接受，无新增未缓解 Critical/High。完整矩阵在本次读取时仍运行，提交尚未核验，暂不 closed；实际答案质量与设备归因仍待独立实验。

`api/routers/documents.py` 新 `_pack_plaintext_documents` 只在原 TXT 分支调用；与旧 splitter 共用 `_SMALL_DOCUMENT_CHAR_LIMIT=3840`。原段落 trim/空段行为不变，预算计算包含两个换行，超过预算先输出当前块再接收新段。单个超长段没有截断，下一段前或输入结束时按原序输出，再整体传给旧 `_split_documents`。新 Document 的 metadata 只使用当前文件 source，不涉及跨文件合并、其他格式解析或历史索引自动迁移。

`test_plaintext_context.py` 覆盖小文标题+两事实完整同包、3836+分隔符+2/3 字符的精确阈值、超长段前后块顺序与文本不丢失、空段/空白与来源。超长单段测试验证的是打包器保持原文；是否调用旧 splitter 由摄入接线直接确认，不将其描述成已经在该单测运行真实语义模型切片。

`test_plaintext_title_retrieves_its_fact_and_parent` 恢复真实 `_split_documents`，经 client 上传、实际 HybridRetriever/BM25 与 parent store 回读，断言召回正文含出生事实且 parent 与整篇短文相同。Dense/embedding 是替身，reranker 在该存储链测试中关闭，因此这是上下文保存/读取证据，不是真实排序质量证据。既有 publication fixture 将首段加长，是为了在 splitter 被替身化的原测试里继续提供两个块、保留部分写入/删除语义；没有取消原生命周期断言。

已读取 `data/performance-runs/reasoning-cost-v6-red.log`：6 failed/2 warnings/4.26s，其中五项是新 helper 尚未实现的 ImportError，一项 E2E 真正返回了仅 `Elena Vale` 而没有出生事实。`reasoning-cost-v6-targeted.log` 为 **52 passed, 2 warnings / 12.10s**，另有退出 SWIG warning。完整矩阵当时只有运行进度，未作完成结论。

runner 的 `--reranker-device` 仅接受显式 cpu/cuda，默认 None；只有非 None 才覆盖隔离子进程 `RERANKER_DEVICE`，settings 通过原 `vars(args)` 保存该选择。未改变部署默认设备、模型、候选预算或核验。原生轻负载回放较快不能排除其他负载因素，也不能确认显存争用；本轮接受的是可复现设备选择接线，不是 CPU 优化收益。

## Revision v7 design review — scoring provenance after facet deduplication

**Review date**: 2026-10-24。仅复核新增 REQ-009、`design.md:64-70` 与 selector→workflow→RetrieveSkill 的相邻数据流；不重开已关闭项，不执行测试或模型。

**Decision**: v7 设计接受。源码确认这是可触发的评分元数据来源错误，最小方案保留绝对门槛与逐方面独立支持，无新增未缓解 Critical/High。新增 F-RCQ-06 待先红后绿验证；真实比较题改善不能仅由受控例推定。

### F-RCQ-06 — 去重保留首次低分，导致同正文的强命中仍被绝对门槛删除

- **id**: F-RCQ-06
- **severity**: High；`issue (blocking, must-fix)`。按 `docs/specs/prompts/critic.md:29,34`，属于方面检索去重后的热路径评分一致性边界，会丢失有效证据；方案已经提供必要设计缓解。
- **location**: `core/retrieval/selector.py:27-45`；`core/retrieval/workflow.py:378-405,472-507`；`agent/skills/retrieve/skill.py:695-708`；REQ-009。
- **symptom**: 两个 facet 均返回相同 A/B 文档。A 查询的分数 A=4、B=-4，B 查询为 A=-4、B=3；workflow 按 facet 顺序拼接。selector 对同 child/text 只合并 facet_support/matched_facets，B 的自身方面支持可达到 sigmoid(3)≈0.953，但文档 rerank_score 仍是首次查询的 -4。RetrieveSkill 正确执行绝对门槛时，读取 sigmoid(-4)≈0.018 而删掉 B，随后最终 coverage 缺侧。这是源码控制流反例，本评审未亲自运行；真实 E 的 facet_gap 是调查动机，不等于已经证明其唯一原因。
- **impact**: 结果受 facet 到达/拼接顺序影响；明明已取得足够相关的另一侧文档，生成仍可能缺少事实、拒答或重试。F-RCQ-04 保留的 absolute floor 应继续存在，此次修复其使用的评分元数据来源。
- **root_cause**: 去重只合并逐方面支持，却把文档级评分固定为第一次命中的查询，丢掉后续更相关命中的完整评分来源。
- **recommendation**: 只改现有同 child 且相同正文的合并分支。先构造合并 support/matched 局部值；用现有 `evidence_relevance` 比较两个命中的已知相关性，新值已知且更高或旧值未知时，将已复制输出 Document 的 metadata 完整替换为新命中的字典副本，再写回合并的独立支持记录。不要用 update 遗留旧评分字段；未知不覆盖已知、相等保留原先。输入 Document 不变，不把最佳文档级分数复制给其他 facet 的 score，不修改任何阈值或最终核验。
- **verification**: 真实 Workflow→RetrieveSkill sync/async 用上述重叠回包先固化失败，交换初始顺序后都保留两个自身方面的强支持来源；断言 B 文档 raw/prob 来自自身强命中，同时 A/B 每个 facet 的弱分仍独立保留。用实际 relevance helper 覆盖已知→未知、未知→已知、相等、弱+未知，以及输入未污染；不能以 helper 可从 raw 回算的样例冒充未知。client harness 使用重叠 facet 回包，检查两份事实进入生成、grade/完整 grounding/unknown 语义仍执行。原 absolute floor 反例继续通过。
- **status**: open。v7 设计与 REQ-009 已定义上述处理，编码门禁接受，待红绿、实现复核与修复提交。

**praise (non-blocking)**: 使用最佳已知命中的一整份元数据能保留评分字段之间的来源一致性；另行合并逐方面支持则维持“这份证据支持哪个方面”的独立约束。该修复无新模型调用、无阈值调整，也不要求新增排序算法。

后续 F 与 A-CPU 的设备、语料、并发及核验条件保持一致；同题 generation 输入和答案用于判断真实改善。E 的失败与未知仍完整保留，不因为受控测试闭合就提前认定推广门槛满足。

## Revision v7 implementation review

**Review date**: 2026-10-24。只读当前未提交 selector diff、永久回归与已落盘日志，未执行任何测试或模型。

**Decision**: F-RCQ-06 的最小实现与定向验证接受，无新增未缓解 Critical/High。完整矩阵在本次读取时仍运行，修复提交尚未核验，暂不 closed；F 的真实质量/性能结论继续 pending。

`core/retrieval/selector.py` 在现有同 child/text 分支先计算新的 support/matched 值，再用 `evidence_relevance` 比较。新值已知且更高或旧值未知时，`previous.metadata = dict(document.metadata)` 完整替换输出副本；随后写回两份独立支持。其他情况维持原元数据。未知不覆盖已知，相同分值不切换来源，输入 Document 的元数据没有被原地改写；没有新增阈值或模型调用。

`test_overlapping_facets_keep_their_best_scoring_provenance` 经实际 Workflow→RetrieveSkill，覆盖 sync/async × 两种对象顺序，断言两个来源均保留、should_generate=True、missing=[]。`test_merge_keeps_known_score_and_separate_support_without_mutation` 用真实 relevance helper 覆盖未知→已知、已知→未知、相等、弱+未知和全未知，逐条支持分值与输入记录保持一致，并比较输入 model_dump 不变。`test_best_hit_replaces_stale_scoring_fields_as_one_record` 进一步断言旧 grade_score 不残留，合并后的文档级 relevance 等于新强命中，而原低分 facet 仍为 0.1。

HTTP E2E 的比较回包现为每个 facet 都返回同两文档、自己方面强而另一方面 -4。沿既有 JSON/SSE × judge True/None 四个比较场景，Generate 仍必须收到两份出生事实，随后保持完整节点顺序、两次 judge 及未知 raw_score=None/degraded。这证明去重修复后证据进入原核验流程，不等于真实 LLM 质量通过。

已亲读 `data/performance-runs/reasoning-cost-v7-red.log`：**9 failed, 16 passed / 3.98s**；失败为四个 sync/async/顺序场景、未知→已知元数据用例及四个 HTTP 比较场景。`reasoning-cost-v7-targeted.log` 为 **54 passed / 4.55s**。`reasoning-cost-v7-full-tests.log` 当时尚有运行进度，未当作全绿。受控修复说明首到低分机制已闭合；真实 Woolf/其他题是否改善仍以 F 同条件结果为准，A-CPU 的完成率不能提前替代这一步。

## Revision v8 design review — focused generation experiment

**Review date**: 2026-10-24。仅评审新增 REQ-010、`design.md:73-79`、profile 加载和生成 prompt 接线。未运行测试或模型，不读取进行中的 F 片段作结论。

**Decision**: v8 设计接受，可进入 prompt golden/client 红绿与受控实验。新增未缓解 Critical/High 为 0，本次不新增 finding ID；这是有待验证的成本/质量假设，并非已经证明的优化收益。

**praise (non-blocking)**: 设计减少的是用户未要求且不支持结论的额外声明，每条实际生成声明仍走原核验。它明确保留比较的两侧事实、桥接中间关系、全部子问题与详细/完整列表要求，不用词数硬限或更低 max_claims/token/time budget 迫使答案变短。默认 general 不变、可选 profile 失败不推广，适合先小规模验证。

实施与验证边界如下，均属于原设计所述“仅 generate_system 改变、必要信息保留”，不扩展新功能：

- 保留上下文限定、信息不足说明、来源标注，以及会改变结论的条件、例外和不确定性；这些属于必要答案内容，不能作为“未问背景”删去。人工逐题检查不仅看最终实体/数字，还要核对这些限定、多跳中间关系与已要求列表是否齐全。
- `DomainProfile.from_dict` 在 `core/prompts/domain_profile.py:228-241` 使用内置 defaults 合并，不自动继承 `general.yaml` 的所有覆盖项。因此应比较加载后的有效配置，确保除 generate_system 和必要实验标签外，intent/agent/rewrite/grade、关键词、拒答及其他行为配置与 general 一致。保留加载器自动附加的原人工纠错约束，不另改 judge 或安全策略。
- `GenerateSkillConfig.system_prompt` 在模块 import 时取值，生成链又缓存配置。隔离 runner 必须在子进程导入应用前设置 DOMAIN_PROFILE；client 测试要在真实生成链的模型边界观察实际 system 消息，或显式用新 profile 构造该配置，不能只 setenv 后复用旧链、也不能用整条 `_chain` 替身绕过 prompt 接线。
- golden 检查完整渲染指令与必要信息/详细请求例外；client 两证据场景继续验证 grade、逐声明 judge、None/degraded receipt。真实详细请求控制单列，检查两侧事实、关系和全部子项，且不与计时 QA 重叠；mock 链路通过不替代真实遵循能力。

`design.md:77` 已将 G/A-CPU 明确写成组合候选对照，因 G 同时包含此前确定性修复，可用于判断整体候选是否值得继续，不能把全部差异归于 focused prompt。若后续声称 prompt 独立收益，应在相同修复代码、两个开关均关闭、相同设备/语料/并发下只切换 general/general_focused 作配对；无需在尚未有信号时新增大规模实验。

报告需分开 HTTP/模型操作次数、实际发表及核验声明分母、unknown、主答案正确性、长度和请求延迟。少生成无关声明可以降低总核验成本，但不能表述为单条 judge 更快或核验覆盖提高；短答案 F1 上升也不能替代人工确认必要信息完整。原逐 case known→unknown 与质量/延迟推广门槛保持不变。

## Revision v8 implementation review

**Review date**: 2026-10-24。只读新增 YAML、golden、unit/client E2E、runner diff 与红绿/矩阵日志，未执行测试或模型。

**Decision**: v8 的配置与代码接线、确定性验证接受，无新增未缓解 Critical/High。提交尚未核验；真实详细请求控制及 G 同题质量/性能结果未在本次审计中验收，默认 general 继续保留。

`general_focused.yaml:57-66` 保留原上下文/信息不足/来源约束，新增指令明确保留比较两侧事实、桥接中间关系、全部问题、会改变结论的条件/例外/不确定性，以及详细解释/完整列表要求。没有词数硬限或 claim/token/time 预算修改。`test_focused_profile.py:14-28` 通过实际加载的 asdict 比较，除 name/display_name/profile_label 与 generate_system 外全部有效字段相同；完整 system golden 同时保留加载器附加的原人工纠错规则，避免只复制内置 defaults 造成其他 general.yaml 策略漂移。

`test_focused_generation_e2e.py:69-72` 明确给新 GenerateSkill 配置 profile prompt，再在真实 prompt→LLM→StrOutputParser 链的 RunnableLambda 模型边界捕获消息，不替换整个生成链。JSON/SSE × judge True/None 四组断言新 system 前缀、两份原文事实均进入 human context、两次声明检查、total=2、未知 raw_score=None/degraded；有效覆盖了 import 时 prompt 缓存的测试陷阱。这里的模型答案为 fixture，证明接线和核验标准保持，不证明真实模型会自动减少无关声明。

runner 的 `--domain-profile` 默认 general，在子进程启动前覆盖隔离环境 DOMAIN_PROFILE，并由原 settings 的 vars(args) 保存。没有改变其他运行参数或部署默认 profile。

已亲读 `data/performance-runs/reasoning-cost-v8-red.log` 为 **5 failed / 2.91s**：一个新 profile 尚不存在而回退 general 的名称断言，四个真实生成模型边界仍收到旧 system 的前缀断言；不是把 intent fixture 接线错误记作业务红。`reasoning-cost-v8-targeted.log` 为 **41 passed / 13.74s**。本次读取时完整矩阵已完成：`reasoning-cost-v8-full-tests.log` 为 **1976 passed, 6 skipped, 3 warnings / 162.55s**，另有退出 SWIG warning；六跳过均显式真实 Ollama opt-in，`reasoning-cost-v8-test-exit.json` 的 exit_code 为 0。

真实详细控制的延迟不作为 QA 性能数据；后续 G 仍需逐题确认主答案、必要链与已要求细节，并保留全部 unknown。F 的某一比较题恢复证据不等于整体质量已通过，也不能提前替代 G 的组合候选与可能的单 profile 消融判断。

## Revision v8.1 review — detailed control failed; stop the candidate

**Review date**: 2026-10-24。只读 `design.md:82-84`、修订后的 profile/fixture，以及 `validation/focused-controls-v1.json` 和 `data/performance-runs/reasoning-cost-focused-controls-v2.json` 的原始 prompt、context、answer；未启动测试或模型。

**Design decision**: v8.1 修订仍是原“仅依据资料”要求的细化。它明确详细要求不授权猜测原因，将来源放在事实后并减少重复，没有硬长度限制、预算或核验改变，允许一次既定控制复测。

**Experiment decision**: **复测比较控制不通过；停止 focused 候选，不启动 G，不再调第三版到通过。** 默认 general 保持不变，按 `design.md:84` 与 REQ-006 保留失败证据。此前确定性实现接受只证明 profile 接线和原核验流程，不代表真实生成质量已通过。

- v1 的 general 比较答案保留六项事实和可由其得出的比较；focused v8.0 虽也包含六项事实，却添加敏感性、运行复杂度、材料、降温及效率等原因，并声称没有额外假设。原 context 没有这些原因，独立审查认可该候选失败。
- v2 已有两条完整输出。比较答案保留维护周期、校准条件、停机时间六项事实，但末段仍称差异“具体由各自对应的环境参数（温度/湿度）及设备设计要求决定（证据1、证据2）”。资料仅给各项要求及触发阈值，没有解释它们由什么设计因素造成，也没有说温湿度决定维护周期和停机时间差异。这是新增因果判断，附来源标记不能使它获得支持。
- v2 bridge 答案保留 Orion sensor→Alder Instruments→Harborview 两条关系，均能在原 context 找到。少量重复不作为独立拒绝原因；整个候选失败来自比较控制仍有无据成因，不能用另一条通过或六个 marker 全出现抵消。

两份文件明确是 generation-only 控制，尚未经过完整发布护栏；本结论不声称最终系统已发布未经核验的内容。控制运行时间也不是同负载 QA 性能证据。没有必要为失败的提示候选再启动完整计时、扩大试题或调低核验门槛；保留这些反例供之后明确授权的新假设使用即可。
