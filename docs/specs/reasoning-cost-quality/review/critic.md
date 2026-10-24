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
