# Defender Report — Reasoning Cost and Quality

**Review date**: 2026-10-24  
**Review object**: `requirements.md`、`design.md`（v2 初审及下文 Revision v3）、`tasks.md`、既有 AgentSkill / retrieval graph / planner。  
**Scope**: 独立设计评审；只读源码与文档，未运行模型、测试、索引或服务。

## Independent Decision

**Design gate accepted；剩余 Critical 0、High 0。** 修订设计可以进入永久红测试与两项最小实现。此结论接受两个开关默认关闭的实验，不代表性能已改善、允许默认启用或实施 finding 已闭环。

本阶段有两项不同假设：在足够可信的 RAG 分类之后消除重复的工具选择决策；用两个明确的“实体＋关系”检索改善比较问题的证据覆盖。两者成本不同，A/B 与 B/C 应分别验证（`design.md:5`、`:7`、`:21`）。

## Evidence and Defensible Choices

1. **直接检索可以复用真实图。** AgentSkill 当前在 `agent/skills/agent/skill.py:277–300` 登记并调用 agent 模型，正常结果为 AI 工具调用。现有图把检索工具调用送入 tools → retrieve → grade → generate（`agent/harness/orchestrator.py:473–520`），生成正文发布前仍须输出检查（`:599–618`、`:662–675`、`:715–724`）。使用原问题构造标准工具调用，足以省去选择工作；不需要另一套执行器，也不绕过核验。确定性 helper 不应登记未实际发生的模型操作，检索和后续模型调用继续遵守原预算。

2. **首轮资格需要同时检查消息与历史。** 历史单独存于 `shared_state["conversation_history"]`（`agent/harness/orchestrator.py:160–161`、`:1123–1126`）；只有一个 HumanMessage 不能证明没有上下文。设计已要求无历史、零重写、明确且足够可信的 RAG intent、没有自定义 agent prompt 或额外工具（`design.md:5`）。按请求读取这些条件即可，不必新增会话状态或泛化路由框架。永久测试应直接覆盖该历史键，以及多消息情形。

3. **优先 hybrid 符合当前部署。** 默认 MCP client 先注册检索 server，再加载额外 server（`agent/harness/orchestrator.py:427–435`）；hybrid 工具只要求 query（`agent/mcp/retrieval_server.py:59–89`）。既有 RetrieveSkill 已执行过滤权限上界和 top-k 上限（`agent/skills/retrieve/skill.py:199–224`），无需在 dispatcher 重复实现。关键是不绕开这条路径直接访问数据库；额外工具或自定义提示继续交给模型选择。

4. **保守的二对象规则适合作为首个算法。** 当前 planner 能识别显式比较词，但许多英语自然比较仍是 SEMANTIC（`core/retrieval/planner.py:148–169`）；旧逗号回退还可能拆开实体名称（`:171–190`）。新规则只提升原 SEMANTIC、要求完整关系和两个无歧义对象、保留实体内逗号，可避免抢占已有路线（`design.md:7`）。新造实体、非比较和模糊句 fixture 能直接测试规则，无需增加基准实体特例或新的分解模型调用。

5. **两个方面有真实检索成本。** 现有 workflow 会分别执行每个 facet，再选择合并证据（`core/retrieval/workflow.py:378–405`、`:472–505`）；COMPARISON 还使用较大的 candidate/rerank 预算（`core/retrieval/planner.py:213–217`、`:240–250`），即使最终 top-k 和重试次数不变。现有覆盖判定要求方面支持，并保留未知 relevance 为 None（`core/retrieval/corrective.py:53–79`）。这套机制值得复用，但不能证明新查询表达了正确关系；是否划算，仍需 B/C 的证据、逐题原文核对、总调用成本与延迟判定。

## Experimental Acceptance Boundary

固定 24 题、同语料/范围、batch=1、并发 4、温度与时限，足以进行本轮小规模可回退实验（`design.md:19–25`）。A/B 验证 direct；同负载 B/C 验证 direct 开启时比较规则的增量。这不是完整独立的 2×2 因果分解，但与当前阶段要回答的问题相符。

门槛同时看共同可评分 F1/recall、逐题错误拒答/错误支持、known→unknown、核验分母、实际模型操作和重复同负载 P50/P95，是合理最小组合。较短答案可能合法地减少 judge 调用，但须用 reported/total/judged/unknown 说明声明数减少，而不是跳过核验。失败候选可以早停且保持关闭，不能用调用数减少替代质量与实际延迟收益。

## Cross-review

正式对象为 `review/critic.md:16–38`。以下保留设计评审状态，不把 design accepted 写作实施 verified 或 commit-backed closed。

| Finding | Severity | Decision | Evidence / revision |
| --- | --- | --- | --- |
| F-RCQ-01 | High | accepted；设计已吸收 | classifier:169–174、225–230 的未知置信强制 RAG 可达；design:5 保留有限数值及原 LOW_INTENT_THRESHOLD |
| F-RCQ-02 | Medium | accepted；设计已吸收 | critic:33 的固定 A/B/C 反例成立；v2 design:23、v3 design:31 增加逐题 known→unknown 不推广 |

### F-RCQ-01

1. **事实**：`core/intent/classifier.py:169–174`、`:225–230` 返回 rag_query、confidence=None、force_rag=True；`api/routers/chat.py:891–896`、`:928–932` 会保守送入 RAG 并传递这些值。critic 的链路陈述成立。
2. **触发**：如果只检查 intent 标签、单消息及标准工具，则未知分类也满足旧 eligibility。预算终态本身仍受后续 work 检查限制，因此不能夸称本问题直接绕过核验或必然新增模型调用；这是优化资格与既有语义的不一致。
3. **成本**：复用原阈值，在纯 helper 检查有限数值，修改小且可参数化验证。
4. **范围**：直接属于 REQ-002/004 的确定性派发边界。
5. **替代**：不需要额外分类模型或新阈值。采用修订条件即可；未知仍走原模型路径/原预算终态。设计接受，实施与永久回归仍待复核。

### F-RCQ-02

1. **事实**：当 A 从 known 变 unknown、B 从 unknown 变 known、C 不变，未知总数可保持，交集均值也可不变。反例只涉及既定评测集合，不依赖假设中的服务故障。
2. **触发**：原汇总推广规则确实允许这种交换，不代表正在运行的 baseline 已出现该情况。
3. **成本**：在已有固定 case 配对中记录转移即可，无需增加模型负载或新的评测平台。
4. **范围**：属于 REQ-005/006 的收益判定，冷路径 Medium 合理。
5. **替代**：明确任何新增 known→unknown 不默认推广，保留人工逐题原因核对；不把 unknown 补零，也不允许其他题恢复抵消。设计接受，真实结果与回归仍待。

## Honest Limits

- 本轮面向明确的二对象比较，不解决一般桥接实体发现或开放式多跳分解；bridge 结果须单列。
- 完整句式解析是有限检索启发式，不是逻辑蕴含证明；grade 和 grounding 仍必需。
- 小规模公开诊断题及已看过的 validation 题不构成新盲测、榜单成绩或统计显著性。
- 共享服务的计时会波动；同负载重复趋势支持本地启用决策，不能据此把全部节省归给某一内部组件。
- 本轮未增加防御性工作项；实施、真实效果及 commit 支持的闭环仍待后续评审。


## Revision v3 — Default Utility Tools

**独立结论：可实施；剩余 Critical 0、High 0。** 本节更新 v2 对实际默认工具集合的认识。此前只看到 MCP 加载额外 server，尚未确认其中默认包含 utilities；`agent/mcp/tools_registry.py:70–90` 确实会注册 UtilityToolsServer，`:110–125` 暴露 calculator/unit_convert。因此纯检索白名单对默认部署不会命中，不能把检索专用 fixture 的成功当真实默认收益。

v3 复用已有 intent 调用输出可选 retrieval_only，比删除默认工具、放行所有工具，或另加一次模型分类更合适。沿用高置信/首轮/无历史/无重写条件，仅在集合含默认 utilities 时要求额外字面 True；False/None 保留原决策。检索专用集合继续使用原条件。自定义工具与提示仍排除（`design.md:13–17`）。

实施核对限于本次直接涉及的契约：

- 现有 chain 将输出交给 Pydantic schema（`core/intent/classifier.py:99–102`）。应在字段进入 schema 时把非字面 bool 归 None，不能让字符串/数字经 bool 强制转换变成资格，也不能因这个可选字段异常使原 intent 失效。用字段局部预处理即可，无需改整条分类解析链。
- keyword、缺字段、非法字段输出 None；API JSON/SSE 传入 `shared.intent_retrieval_only`，harness 在每请求初始化 None 后接收调用方本次值，agent 只读。应在现有 shared_state 所有权说明中记录这个可选输入键；不需要新存储或 reducer。
- 开关关闭保留原 prompt；开启仅追加 DomainProfile 单源中的派发指令。真实默认工具集 E2E 必须确认直接路径实际命中、grade/grounding/output 仍运行，数学/转换/混合或未知保留模型选择。
- 模型输出负例的 mocked False 可以验证协议，但不能证明真实模型会正确识别混合需求；后续默认启用前，在 design:17 已要求的原路由核对内使用少量检索＋计算/换算负例即可，不新增评测框架或模型阶段。
- A/B 现在测量“意图与工具决策合并”的整体策略；prompt 变更可能改变意图路由和完成率，不能把全部延迟变化归因为一行代码省一次往返。原 matched-workload、逐题 known→unknown 和完整核验门槛继续适用。

文档同步已完成：复读最新 design:9 与 :37，已明确 v3 可选 shared 输入键和新增 intent prompt/schema golden。此项不是新的架构门禁。

交叉裁决：已读 critic.md:66–85，其默认工具集合证据、严格字段局部降级、每请求重置和启用前少量真实 utility 负例，与上述独立核验一致。接受其 v3 设计结论，不新增 finding 编号；F-RCQ-01/02 仍为设计已吸收、实施/验证/commit 待审。此次只写评审文件，未运行模型或测试。
