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


## Implementation Re-review — v3 Dispatch and v4 Comparison

**Review date**: 2026-10-24。复核提交 `148b03db2d791b2f03385f8d5eda9912a123e2ae`、`dd306fc434e967186d3e79954b8a17bbacbbe10e` 及修复 `9006e34f14606bd34c46c0ae8c12277eaf04fd60`。**限定实现接受；当前未缓解 Critical 0、High 0。** 候选实测尚待完成，两个开关仍默认关闭，不能据此宣称提速或多跳质量改善。

### Direct Dispatch

- `AgentSkill._direct_retrieval`（`agent/skills/agent/skill.py:287`）由 sync/async 共用；逐请求检查有限且足够的 confidence、原问题、历史、改写与自定义 prompt。默认 utilities 只有在 `intent_retrieval_only is True` 时加入允许集合，缺失或非法值继续模型选择。UUID 与 query 均在当前调用内生成，没有请求状态写入单例。
- `IntentResult.literal_retrieval_decision` 使用 before validator，只保留 type(value) is bool，其余变 None；原 intent/confidence 不被字段局部异常丢弃。新增 prompt 只在开关开启时追加，仍复用同一 intent 请求。API 两入口均传递可选字段，harness 初始状态清 None，所有权已记录到 `agent/AGENTS.md`。
- 代码没有跳过原 tools/retrieve/grade/generate/输出检查，也没有为确定性派发登记不存在的模型调用。`tests/e2e/test_direct_retrieval_e2e.py:62–106` 使用真实默认工具集合与 graph，JSON/SSE 均断言必经阶段；两条声明都接受支持核验或保留未知（raw_score=None、degraded=true）。并发 query/ID、None/NaN/Inf/低置信、history、rewrite、额外工具、prompt、工具发现异常等有永久回归。
- 此处仍只验证执行协议。默认启用前的真实计算/换算/检索混合负例及 A/B 原路由变化仍按 v3 设计核查；未把 mocked 分类 True/False 当作真实模型准确率。

### F-RCQ-03 — Comma-separated Objects

| Finding | Severity | Decision | Fix / verification |
| --- | --- | --- | --- |
| F-RCQ-03 | High | accepted；v4 最小修复实施接受 | `9006e34f14606bd34c46c0ae8c12277eaf04fd60`；永久模糊句回归与下列 red→green 证据 |

1. **事实**：旧 `comparison.py:9` 的实体捕获允许逗号，旧 :20–22 仅排除 and/or。我用只含 re 的真实函数 AST 做纯字符串 probe，确认 `Who was born earlier, Ada, Ben or Cal?` 产生“Ada, Ben …”与“Cal …”两个方面；Oxford comma 版本同样。此 probe 不导入模型、不修改数据，亦未运行 pytest。
2. **触发**：这些普通三对象比较原本为 SEMANTIC；开关开启后会被升为两个方面，Ben 不再拥有独立所需方面。后续 coverage 只能检查错误生成的两侧，不能补救最初的对象边界。影响是错误拆分与额外检索，不声称已观察到真实模型错误回答。
3. **成本**：每个捕获对象增加逗号检查，成本小，不增加模型、NER 或实体词表。
4. **范围**：直接属于设计要求的二对象算法与三对象回退，按热路径最低等级 High 合理。
5. **替代与决策**：仅拒绝实体末尾逗号不能解决无 Oxford comma 的版本。v4 采用任何对象内逗号均回旧语义检索（当前 `core/retrieval/comparison.py:20–24`），并同步设计和 fixture。我接受此较保守方案：合法地名含逗号也不再获得新优化，但保留原检索，不猜测实体边界。此项更新取代前文 v2“保留实体逗号并拆分”的提议。

### Verification Read-back and Remaining Gate

亲自读回已有日志，未重跑测试或产生模型负载：

- `data/performance-runs/reasoning-cost-v3-green.log`：54 passed，3.12s。
- `reasoning-cost-oxford-red.log`：1 failed、5 passed；失败是三对象计划与原计划不相等的业务断言。
- `reasoning-cost-comparison-green.log`：修复后 planner/workflow 23 passed、3 warnings，4.94s，另有退出时 SWIG deprecation。永久回归覆盖 Oxford、无 Oxford 及逗号地名三种回退。
- `reasoning-cost-full-tests.log`：逗号修复前的完整矩阵 1940 passed、6 skipped、3 warnings，149.93s；6 项均为显式真实 Ollama opt-in，另有退出时 SWIG deprecation。`reasoning-cost-test-exit.json` 为 0。未将该日志称为 9006e34 之后重新运行的全矩阵。

F-RCQ-01 的资格修复及永久测试已在 148b03d 落地；F-RCQ-03 的源码、回归与修复提交一致。F-RCQ-02 的逐题推广规则仍须由最终固定 A/B/C 报告落实；它不要求在默认关闭的候选实验之前另造评测平台。真实收益、核验声明分母、known→unknown 和实际 utility 路由的最终裁决尚未作出。


**Formal cross-adjudication**：已读 critic.md:87–127，F-RCQ-03 的触发、影响范围、保守替代与实现状态均有独立证据，接受其 fixed-in-commit 结论。额外读回早期日志：reasoning-cost-red.log 为 6 failed/33 passed，reasoning-cost-green.log 实际为 2 failed/39 passed（默认 utilities 入口未命中），reasoning-cost-v3-red.log 为 3 failed/37 passed；未把文件名含 green 当作通过。当前实现 gate 接受，不等于候选效果已通过。


## Revision v5 — Preserve Adequately Supported Facets

**Review date**: 2026-10-24。独立复核 REQ-007、design:44–50、RetrieveSkill 的 sync/async 顺序与既有 coverage 语义，再交叉核对 critic.md:129–149。**设计 gate accepted；未缓解 Critical 0、High 0。** F-RCQ-04 的设计缓解接受，实施/红绿/效果仍待；不根据运行中的 C 片段作最终实验裁决。

| Finding | Severity | Decision | Revision |
| --- | --- | --- | --- |
| F-RCQ-04 | High | accepted；可进入最小修复 | v5/REQ-007：绝对门槛之后，仅豁免当前方面有效 witness 的跨方面 relative min-max |

### F-RCQ-04 Five-step Adjudication

1. **事实**：`agent/skills/retrieve/skill.py:386–393`、`:524–529` 确实在 workflow 选择、parent 展开之后运行二次筛选；`:684–699` 把全部 raw logits 放入同一 min/max。我对提交 9006e34 的真实方法及 scoring 纯函数做隔离 AST probe：输入 raw 4、3，原 sigmoid 分值为 0.9820137900、0.9525741268，原 filter 只留下 4。未调用模型、检索服务或 pytest。
2. **触发**：两篇分别为两个当前方面的唯一有效 witness 时，删除第二篇后 `_retrieval_shared_updates` 的 coverage 重检（`:596–604`）会发现缺侧。终止仍安全，但已取回的有用证据被丢掉，导致拒答或额外纠正工作。真实 Woolf 题最后只有一侧来源是调查线索，不能仅凭终态断定该次每一步都因上述 raw=4/3 机制而损失。
3. **成本**：filter 增加可选当前 diagnostics，并复用 `core/retrieval/coverage.py:66–79`，无需新模型、facet、候选预算或共享状态。当前 facet_id 本已含 scope（`:12–14`），coverage 本已检查合法分值、当前 required ID 及正文 witness；这些既有约束适合直接复用。
4. **范围**：属于 REQ-007 的算法组合错误，新增自然比较使已有二次筛选更容易丢侧；修复同时适用既有中文 facets 是同一机制的自然范围，不是泛化扩大。热路径 High 合理。
5. **替代与决策**：仅对当前 plan 中有足够支持的文档取消相对筛选，比全部关闭 rerank 筛选更小。先通过原 raw sigmoid absolute floor，再检查 `coverage([doc], facet_ids, max(prob_floor, 0.35))` 是否支持当前方面；不能写成“旧过滤通过 OR supported”，否则 metadata 支持可能绕过原绝对门槛。None/弱支持/其他 scope/正文不含 witness/非方面计划保持旧规则，既有 `should_generate=False` 不得主动升级。接受设计，无需另造阈值或相关性框架。

### User Requirement and Minimal Evidence

保留已满足原绝对门槛及方面 witness 的证据，是撤销不适用的跨查询相对淘汰，符合“不降低核验”。它不把支持记录当最终答案正确性，也不免除 grade、逐条 grounding 或最终 kept-set 覆盖。parent 只有仍包含 child witness 才可用；async MCP carrier 与直接 workflow 都必须传本轮实际 diagnostics。

永久红绿应覆盖强两侧保留、raw 绝对门槛失败但 support 很高、support 未到 max 门槛、None、错 scope、witness 被裁及无 diagnostics；进程内真实 harness 验证强两侧进入生成并完整核验，弱/未知侧仍终止。以上是该局部算法的正反例，无需扩展防御框架。

C/D 必须在原同题同负载下比较。恢复更多证据可能增加答案声明与 judge 工作，须同时报告调用、声明分母、拒答、F1/证据 recall；不能把更多完成或更少超时抵消 B 已观察到的质量退化。此处尚未接受任何新的启用结论。


## Revision v5 Implementation Re-review

**Review date**: 2026-10-24。只读核对当前 v5 diff、永久测试与已完成日志；未重跑测试、模型或检索服务。**F-RCQ-04 实现接受；本轮无新增 Critical/High，实现阻断为 0。** 全矩阵完成状态、修复提交归属与 C/D 效果仍另行归档，不把实现接受写成默认启用许可。

实现与设计一致：

- 同步路径把本轮 `workflow_result.diagnostics` 传给 filter（`agent/skills/retrieve/skill.py:390–392`）。异步路径从 MCP carrier 或 direct workflow 取得 diagnostics（`:489–508`），统一在 `:529` 使用；没有改用跨请求状态。
- `_passes` 先在 `:696–701` 执行旧 raw sigmoid 绝对门槛，失败直接返回 False。只有相对 min-max 原本会拒绝时，才在 `:702–708` 用当前 required facet IDs、`max(prob_floor, 0.35)` 及既有 coverage 检查资格。因此不具备“高 metadata support 绕过低 raw absolute”的 OR 漏洞。
- 原 parent 展开顺序、per-document scoring、最终 coverage/should_generate、grade 和 grounding 路径未修改。无当前计划或未知/弱/其他 scope/失效正文 witness 不获新豁免；原非方面筛选仍保留。更高自定义 prob_floor 的处理也使用 max，未以固定 0.35 取代原配置。

永久回归覆盖了直接触发机制。`tests/unit/test_facet_relative_filter.py:12–46` 让真实 workflow 分别取两侧 raw=4/3，经 sync/async RetrieveSkill 后都保留两来源且无 missing；`:49–78` 分别拒绝 raw=-8 但 support 仍高、unknown、weak、其他 scope、裁剪正文、无 plan。测试没有用降低阈值换取保留。

扩展的 `tests/e2e/test_direct_retrieval_e2e.py:9–13` 覆盖 comparison × JSON/SSE × judge True/None。生成替身先断言上下文确有两侧（`:70–73`），随后真实 graph/guardrail 仍经历 grade→generate、两条声明的两次 judge，并在 judge 未知时保留 raw_score=None、judged=0、degraded=true（`:115–129`）。这证明核验没有被代码跳过，不证明真实模型对答案判断正确。

亲自读回：

| Artifact | Observed result | Interpretation |
| --- | --- | --- |
| `data/performance-runs/reasoning-cost-facet-filter-red.log` | 2 failed，2.01s | sync/async 均因仅剩 ada.txt、缺 ben.txt 的业务断言失败 |
| `data/performance-runs/reasoning-cost-v5-targeted.log` | 67 passed，4.16s | v5 定向回归通过；日志未列 warning |
| `reasoning-cost-v5-full-tests.log` | 本轮未将运行中文件作最终结果 | 等待主代理完成并归档，不提前声称全矩阵通过 |

主代理已报告 C 的未知主要涉及 intent/grade 超时；本轮不把这些失败归因于单一 facet 筛选。D 尚须证明实际证据/答案改善并披露保留更多文档带来的生成与核验成本，F-RCQ-02 的逐题质量门槛保持不变。


### v5 Deterministic Completion and Cross-adjudication

随后收到 critic 完成通知，已独立读回 `reasoning-cost-v5-full-tests.log`：**1955 passed、6 skipped、3 warnings，159.58s**，另有退出时 SWIG deprecation；六个 skip 均为显式真实 Ollama opt-in。`reasoning-cost-v5-test-exit.json` 为 0。修复提交 `2504ce350ce90337e59f66dc60e5e3012433faf9` 包含已评审的 RetrieveSkill 修改、永久正反例及扩展 HTTP E2E。

已交叉核对 critic.md:151–169，接受 F-RCQ-04 的 `fixed-in-commit-2504ce350ce90337e59f66dc60e5e3012433faf9` 状态：源码修复、提交、红绿与永久回归/完整矩阵证据齐备，可关闭这个具体筛选缺陷。此处更新前文“矩阵/提交待完成”的当时状态，不改变 D 效果及 F-RCQ-02 推广门槛仍 pending 的边界。未重跑任何测试或模型。


## Revision v6 — Coherent Plaintext Context and Device Diagnosis

**Review date**: 2026-10-24。独立审查 REQ-008、design:53–61、TXT 摄入 / parent 切片与既有设备配置和原生计时实现。**设计可进入红测试与最小实现；本轮无新增未缓解 Critical/High。** 未运行模型、全矩阵、摄入或索引操作；未把主代理提供的 B/D 进度当完整效果验收。

### Independent Algorithm Assessment

`api/routers/documents.py:759–767` 对每个非空段落分别创建 Document；`_split_documents:151–154` 将不超过 3840 字符的段落归入 small，再在 `:174–185` 把它自身存为 parent。由此可直接确认：标题若单独成段，即使检索到并执行 small-to-big，也无法通过这个 parent 找回后续说明。主代理报告的真实裸标题现象与机制相符；仅有文件级 evidence recall 不足以证明生成上下文包含回答所需事实。

选择在现有 splitter 前进行同文件、同顺序、有界贪心打包，是合理最小方案。它不需要标题识别、NER、新模型或跨文档关联；短事实保留，两个换行计入 3840 边界。单段本已超长时先 flush 前包、原段完整交给旧 splitter，再处理后文，避免为满足包大小截断内容。来源仍取本次上传 filename；parent/发布版本/引用流程继续用既有处理。

收益范围须保持有限：整篇规范化文本不超过 3840 时，可完整保留标题与正文；长文件只保证同一打包块内的相邻上下文，不保证跨包标题与后文总能配对。现有 splitter 将 small 放在 large 之前（`:179–188`、`:228–252`），v6 已将最终索引顺序交给原 splitter；无需在本轮顺便改变所有格式的排序。内容守恒指前置规范化文本，不把旧 splitter 的 overlap 重复字符误当作新内容损失或新增事实。

这一变化可能减少索引片段数，却增加每个命中片段的文本长度、rerank 工作及上下文占用。因此不能预先称其提速；E 阶段应核对实际事实进入 generation、答案与证据质量，以及原预算下的延迟/核验成本。grade、grounding、max claims、coverage 阈值保持不变，仍是“不降低核验”的前提。

### Minimal Verification and Migration Boundary

设计列出的 3840 边界、空段、超长段前后 flush、短事实、内容守恒及同来源测试足够。上传→检索 client E2E 应读取本次上传形成的正文/parent，而非用固定文档替身证明一个未经过摄入的命中；外部 embedding/Milvus 可密封替代。无需为了这个 TXT 缺陷扩大到 PDF/DOCX/Markdown 解析改造。

只影响新摄入，历史库不自动迁移，本轮评测使用隔离库。新增字符打包是解析策略改动，A/B/C/D 原产物应保留，后续同题对照要按各自版本重新摄入；文件级来源相同不能替代实际上下文核查。

### Device Diagnosis Boundary

`core/retrieval/reranker.py:152–155` 已把配置 device 传给 CrossEncoder；`utils/env_utils.py:228` 默认通过 auto 解析。runner 的新参数可默认 None，未显式指定时不覆盖原设备解析；显式值写入该次 settings 和子进程环境即可，不必增加调度器或改变部署默认值。若把 reranker 移到 CPU，算法基线也要同设备复跑；否则只能报告“整个设备配置策略”差异，不能归因于 H1/H2/H4 单项算法。

设计 :59 的表述应继续收窄：既有 `scripts/ollama_profile.py:67–83` 提供 total/load/prompt_eval/eval 及 residual，且 `:110–112` 明确 residual 不是精确排队时间。因此报告只能分开披露原生阶段计时与未归因残差，不能先宣称已经测得排队占比。显存占用和客户端断连也不能单独证明显存竞争是超时原因。未实际核对 dtype 前，将“同为 float32”写作“保持既有精度配置”更准确；这不要求新签名/校验门禁，只要求结果陈述与证据一致。

当前接受最小修复和设备诊断设计，启用仍服从原逐题质量/未知与 matched-workload 性能门槛。


### v6 Cross-adjudication — F-RCQ-05

已读 critic.md:171–195。**F-RCQ-05（High）：accepted，设计缓解足够，实施/红绿/提交仍 open。** 无另开重复 finding。

1. **事实**：runner 明确上传 `title + "\n\n" + text`（`scripts/run_public_qa.py:27–32`）；TXT 摄入再按空行各建 Document，small parent=self 的源码链已独立核验。另只读 bundle 中这三份开发文档的长度统计：Amon Göth 305、Emma Bull 471、Virginia Woolf 423 字符，均恰有标题/正文两个非空段；未读题文/答案标签。
2. **触发**：三份文件都属于 3840 以内的小文，旧 parent 若命中标题只能返回标题；无需假设长文或另一解析格式即可触发。文件级 source 命中不能证明人物事实已经提供给生成。
3. **成本**：按同文件原序有界拼接即可恢复这批小文的既有事实，不需模型分类、语义重建或实体特判。
4. **范围**：这是新证据已定位的 TXT 摄入与检索组合问题，符合 REQ-008 和性能/算法主线；不要求联动修改其他格式或历史库。
5. **替代与决策**：接受贪心打包及长段回旧 splitter。它比标题猜测更小、更可验证；代价是长文跨包不保证标题关联，以及较长命中文本可能增加 rerank/生成成本。设计已承认这一边界，后续用事实进入 generation 与原质量门槛检验，不能降低核验来补数据缺口。

critic 的设备实验限定与本独立判断一致：显式 runner 参数、缺省不覆盖、同设备 baseline/candidate；原生残差和显存快照不是精确队列或争用因果证据。此处仅要求报告准确，不引入新的泛化校验工作。


## Revision v6 Implementation Re-review

**Review date**: 2026-10-24。独立核对本轮 diff、永久测试、已完成红绿日志，再交叉核对 critic.md:197–211。**F-RCQ-05 的实现与定向验证接受；无新增 Critical/High，实现阻断为 0。** 全矩阵完成与修复提交尚待通知，暂不把 finding 写成 closed，也未验收实际答案或 CPU 设备收益。

- `api/routers/documents.py:123` 的打包器保持原 split/trim/忽略空段语义；`:131` 把两个换行计入长度，超过 3840 时先输出当前块。单段若本已超长，保持原文，在后段到来前或结束时输出，不截断、不丢短事实。每个 Document 只取当前 source，TXT 分支在 `:781` 接回旧 splitter。
- 打包器与 `_split_documents` 共用 `:120` 的原 3840 常量；原长段 semantic/recursive fallback、parent 发布链路、其他格式解析、grade 与 grounding 均未改。长段测试证明前置打包未丢文本，不能把它称为运行过真实 embedding 语义切片。
- `tests/unit/test_plaintext_context.py:12–40` 覆盖标题＋两个事实同包、计入分隔符的精确边界、超长段前后 flush、规范化内容与来源。client 新例 `tests/e2e/test_document_publication_api.py:323` 恢复真实 splitter，上传后经实际 HybridRetriever/BM25 读取，再回读 ParentStore，验证事实正文可见且 parent 等于短文。Dense 替身返回本次入库的 Document，非固定答案；reranker 在此测试关闭，因此它证明保存/检索链路，不证明真实排序质量。
- 旧 publication fixture 将第一段改为超过 3840（`:126`），在原 splitter 替身下仍产生两个块，以维持部分摄入、恢复、删除的既有测试意图。这个调整与新打包语义相容，未删除生命周期断言。
- runner 在 `scripts/run_public_qa.py:187–188` 仅在参数非 None 时写入子进程设备环境；`:362` 的 cpu/cuda 参数默认 None，`:202` 的既有 settings 序列化保存选择。该实现没有覆盖省略参数时的 auto 行为，也未修改部署默认、模型精度配置或候选预算。design:59 已同步“未归因 residual”和“既有精度配置”的准确措辞。

已亲自读回 `data/performance-runs/reasoning-cost-v6-red.log`：**6 failed、2 warnings，4.26s**；其中五项是 helper 尚不存在的 ImportError，一项是真实上传检索 E2E 仅返回 `Elena Vale`、出生事实缺失的业务断言。未把六项都描述为同一种已复现语义错误。

`reasoning-cost-v6-targeted.log`：**52 passed、2 warnings，12.10s**，另有退出时 SWIG deprecation。没有重跑测试、模型或矩阵。当前只接受局部上下文修复及设备参数接线；轻负载原生探针正常不证明共享负载下无排队，也不证明显存竞争因果，同设备基线/候选质量对照仍须完成。


## Revision v7 — Scoring Provenance During Facet Deduplication

**Review date**: 2026-10-24。先独立核对 REQ-009、design:64–70、selector→workflow→RetrieveSkill，再读 critic.md:213–233。**设计 gate accepted；无新增未缓解 Critical/High。** F-RCQ-06（High）设计已充分缓解，实施、红绿与提交仍 open。本轮未运行模型、测试或纯函数 probe，未对运行中的 A-CPU 增加实验负载。

| Finding | Severity | Decision | Revision |
| --- | --- | --- | --- |
| F-RCQ-06 | High | accepted；可以先红后绿实现 | v7/REQ-009：独立合并方面记录，文档级评分采用最佳已知命中的完整 metadata 副本 |

### Five-step Adjudication

1. **事实**：`core/retrieval/selector.py:27–45` 以 evidence key＋相同正文识别重复，现分支只合并 facet_support/matched_facets，其他 metadata 仍来自最早副本。`workflow.py:378–405` 按方面拼接，异步 `:472–507` 也按 plan.facets 与 gathered 对齐合并。因此反例 A-query 返回 A4/B−4、B-query 返回 A−4/B3 时，B 可以拥有自身方面约 0.953 的 support，却保留 −4 的文档 raw score。
2. **触发**：`agent/skills/retrieve/skill.py:695–708` 先按文档 raw score 执行绝对门槛，B 因 −4 被删除，无法抵达 v5 的相对豁免；最终缺侧仍安全拒答。该机制由源码可推导，真实 E 中 Woolf 缺侧只是定位线索，尚不声称已经独立确认那次失败的唯一原因。
3. **成本**：只在已有同 child/正文合并分支比较两次 `evidence_relevance`，替换一个输出副本的 metadata，再写回现有合并支持；没有新增检索、模型、facet 或排序阶段，成本与该局部缺陷相称。
4. **范围**：直接对应 REQ-009 的证据合并来源错误。它修复原绝对门槛使用的数据，不要求降低阈值、重做 reranker 或扩大为通用数据校验。
5. **替代与决策**：采用既有 `coverage.evidence_relevance:17–25` 的有限已知分值，只有新来源已知且较高/旧来源未知才完整替换 metadata，不能用 update 留下获胜来源本无的旧 raw/applied/grade 字段。先保存独立合并的 support/matched，再把它们写回；未知不盖已知、相等保原，输入 Document 不修改。此方案比仅改一个 raw 字段或直接跳过绝对门槛更准确，接受。

### Threshold and Verification Boundary

为一份文档保留它在至少一个方面的有效命中，和把一个方面的高分赋给所有方面，是两件不同的事。v7 只选择已有命中的整套评分来源；各 facet 的 score/witness 继续独立。A 上的弱分或未知仍不能因为 B 上强命中而通过 A 的 coverage，最终所有 required facets 仍须满足原门槛。它因此不与 v5 拒绝“跨查询混合 min-max”矛盾，也不降低 grade、grounding 或 absolute floor。

设计中的真实 sync/async Workflow→RetrieveSkill 重叠回包、交换顺序、未知/弱组合、相等保原、输入未污染及 client 完整核验回归足够。未知 fixture 须按真实 helper 定义构造：仅把 rerank_probability 设 None、却留下可回算的 raw/applied 或 grade，并不是真未知。另应明确断言弱方面分值仍弱，不能只看最后保留了两篇文档。

交叉裁决接受 critic F-RCQ-06 的同一机制、完整替换建议与有限验证范围，不新增重复编号。F=E+H5 应维持同 CPU reranker、24 题/280 文档/并发与核验标准；E 的失败与未知完整保留。受控修复通过后，真实 Woolf/其他同题事实与答案仍须单独验证，不能提前据此启用两个实验开关。


## Revision v7 Implementation Re-review

**Review date**: 2026-10-24。独立复核 selector diff、永久回归和已完成日志，再交叉核对 critic.md:235–247。**F-RCQ-06 的实现与定向验证接受；无新增 Critical/High，实现阻断为 0。** 当前未将运行中的全矩阵或未核验的修复提交写作 closed，F 的真实收益仍 pending。未运行模型、测试或 probe。

`core/retrieval/selector.py:31–41` 先保存两个输入的独立 support/matched；`:42–45` 按既有 evidence_relevance 选择更高已知来源，完整复制获胜 metadata，`:46–47` 再写回合并记录。未知不切换、相等保原由严格 > 条件直接保证；first-entry 仍创建输出副本（`:49`），函数没有原地改写输入。阈值、正文、facet 数量和后续完整核验未变化，非方面去重分支不受新增选择逻辑影响。

永久回归与适用证明：

- 真实 Workflow→RetrieveSkill 的 sync/async × 两种对象顺序，都会让每个 facet 返回两份相同正文、自己方面强而另一面弱。修复后两个来源保留、should_generate=True、missing=[]；这直接覆盖原先先到低分丢侧的组合路径。
- 已知/未知、相等、弱＋未知、全未知使用真实 helper；这些 unknown 不残留可回算的 raw/grade。逐 facet 支持分值仍与原输入相同，并比较完整输入 model_dump 未变。相等分数组合已覆盖，严格保留哪个来源的结论主要由代码 > 分支确认，不夸称该测试用不同元数据区分了 tie 来源。
- 新的 stale grade_score 反例让旧记录为 0.1、新命中仅有 raw=3；输出不能残留旧 grade_score，文档 relevance 等于新命中，而原低分 facet 仍是 0.1。这能检测错误使用 update 留下旧评分字段，以及把最佳分数复制给其他方面的错误。
- JSON/SSE × judge True/None 的四个比较 HTTP 场景改用重叠回包，生成前仍断言两份出生事实，随后执行 grade、两次 judge，未知 raw_score=None/degraded 保持。它证明修复后完整证据链进入原核验，不证明真实模型判断已正确。

已亲读 `data/performance-runs/reasoning-cost-v7-red.log`：**9 failed、16 passed，3.98s**。四个顺序/同步异步用例分别只剩先到强侧；一个未知→已知用例仍为 None 而非 3；四个 HTTP 比较场景因缺侧终态未执行预期 grade（0 而非 1）而失败。没有把它们全部描述成同一个生成正文断言。

`reasoning-cost-v7-targeted.log`：**54 passed，4.55s**，日志未列 warning。全矩阵完成与提交另行读回后再补闭环；A-CPU 已结束才开始测试的调度由主代理负责，本评审未增加负载。E 的失败、未知与 unsupported 仍保留，实际 Woolf/同题答案及 F-RCQ-02 推广门槛仍须 F 的完整同条件证据。


## Revision v8 Design Review

**Review date**: 2026-10-24。独立阅读 REQ-010、design.md:73–79、tasks.md:19 及 profile/GenerateSkill/runner 接线后，再交叉核对 critic.md:249–266。**设计接受，可进入 golden/client 红绿和受控实验；新增未缓解 Critical/High = 0。** 本次不新增 finding ID，不把尚未实现或验证的 H6 写作优化成功。F 仍在计时，本评审未运行测试、模型或 probe，未读取进行中的结果作推断。

H6 的成本假设合理：在生成前减少未被询问且不支持结论的旁支声明，可以减少后续核验工作量，同时不改变每条生成声明的核验标准。design.md:75 明确保留比较两侧事实、桥接中间关系、全部子问题和明确要求的详细解释/完整列表，不设硬词数上限，也不缩减 claim/token/时间预算。会改变结论的条件、例外、不确定性以及资料冲突属于必要答案内容，不能作为“未问背景”删去。保持默认 general、原 agent 检索改写和两个实验开关关闭，是针对现有质量退步的合理最小取舍。

### Implementation Boundaries

“仅覆盖 generate_system”需要在有效配置和真实生成入口上成立：

- `DomainProfile.from_dict`（core/prompts/domain_profile.py:228–240）从 builtin defaults 合并，而非继承 general.yaml；当前 builtin chat_keywords（:128）与 general.yaml:23–32 不同，拒答文案（:159–162）也与 general.yaml:56–62 不同。新 YAML 保留 general 的这些现有覆盖并核对有效字段，便可满足原范围；除生成 prompt 与必要实验标识外，关键词、intent/agent/rewrite/grade、拒答和其他行为配置保持一致。无需增加 profile 继承框架。加载器自动追加的人工纠错约束仍保留。
- `GenerateSkillConfig.system_prompt`（agent/skills/generate/skill.py:44）在 import 时取值，生成链随后缓存（:112–121）。隔离子进程须在应用导入前得到 DOMAIN_PROFILE；client 回归应在真实 chain 的模型边界观察实际 system 消息，或显式以新 profile 构造配置。只 setenv 后复用已创建的旧链，或替换整条 chain 返回固定答案，都不能证明新 prompt 已接入。
- runner 当前由 runtime_environment 创建隔离环境，再设置本轮参数（scripts/run_public_qa.py:186–194），settings 记录参数（:202）。按设计在子进程启动前设置显式 profile、默认 general 足够；不需要修改部署默认值或扩展请求级热切换接口。两个来源场景继续通过真实 harness 验证 grade、逐声明 judge 与 None/degraded 回执，不能用更短输出掩盖原有覆盖上限。

### Experimental Decision

G/A-CPU 明确是组合候选对照（design.md:77），因为 G 包含先前确定性修复；它足以决定整体候选是否值得继续，但不能证明 focused prompt 的独立收益。若结果有信号、后续需要声称 prompt 单项贡献，再在相同修复代码、两个开关关闭、相同设备/语料/并发下只切换 general/general_focused。当前不额外增加尚无收益信号的大规模实验门槛。

保留全部 24 题分母、逐题 known→unknown 门槛和人工答案/证据检查；短答案的 F1 上升不能替代必要关系、限定及全部子项完整性。少量独立详细请求控制用于确认详细回答例外，mock 接线回归不能替代真实遵循能力。模型操作/HTTP 尝试、实际发表与核验声明分母、unknown、回答长度和延迟应分别报告；少生成无关声明不能表述为每条 judge 更快。已有最多 16 条的核验预算不变，超出或未完成部分仍按原覆盖/未知契约报告。

交叉裁决接受 critic 的有限实施建议：源码事实可达；有效配置和 prompt 接线可用现有 golden/client 验证，成本小且直接属于本设计；保持必要条件与详述例外属于回答完整性，不是扩大防御范围。无新增未缓解发现。真实质量、详述控制、延迟收益、实现提交及最终矩阵仍待后续证据，本轮仅通过设计门禁。


## Revision v8 Implementation Re-review

**Review date**: 2026-10-24。独立复核新 YAML、runner diff、golden/unit、client 及已完成红绿日志。**v8 实现与定向验证接受；新增未缓解 Critical/High = 0。** 未运行测试、模型或 probe；全矩阵、真实详细请求控制、G 的质量/性能结果及提交闭环未在本轮提前接受。

`data/profiles/general_focused.yaml:55–66` 只增加生成内容组织规则：直接答案、必要多跳链与全部子项，两侧比较事实，中间关系，条件/例外/不确定性，缺环时说明，明确详解/完整列表时充分展开。原上下文限制、信息不足说明、来源标注仍在；没有硬词数上限或核验预算调整。其余字段复制 general 的现有覆盖，解决设计时 builtin 与 general.yaml 不完全一致的问题；默认 general 文件、profile 加载器与 GenerateSkill 生产代码本轮 diff 未改变。

`tests/unit/test_focused_profile.py:14–28` 加载两份真实配置，完整 asdict 比较只排除 name/display_name/profile_label 和 generate_system；不仅比较几个关键词。生成 prompt 全文 golden 包含新的必要关系/详解规则，并断言沿用 general 的完整人工纠错后缀（:17–21）。这是现有单源加载机制的有限利用，无需新配置继承或热切换框架。

`tests/e2e/test_focused_generation_e2e.py:56–75` 使用新建真实 AgentHarness，原图和 RetrievalWorkflow；模型替身在 `RunnableLambda` 接收已渲染消息，显式设置新 profile 的生成配置，未替换生成 `_chain`。JSON/SSE × judge True/None 四种场景在 :90–99 断言仅生成一次、focused system 前缀和两份事实均到达模型，两个声明均调用 judge，total=2；不可用时 judged=0、raw_score=None、degraded=True。替身的答案遵循 fixture，故这些测试证明 prompt 接线与原逐条核验仍执行，不证明真实模型会保留所有复杂详述内容。

runner 的代码变化仅 `scripts/run_public_qa.py:189` 将显式 profile 写入隔离子环境，:364 新参数默认 general；已有 settings 记录命令参数。新 profile 在子进程应用导入前选择，未引入进程内缓存 prompt 的热切换，也未改变默认部署 profile、检索开关或模型预算。

已亲读 `data/performance-runs/reasoning-cost-v8-red.log`：**5 failed，2.91s**。一个是缺少可选 YAML 后加载回退 general 的名称断言，四个是实际生成模型边界收到旧 system prompt、与 focused golden 前缀不符；不是 import/fixture 故障。此前 intent fixture 错路由不计作该功能红证据。`reasoning-cost-v8-targeted.log` 为 **41 passed，13.74s**，日志未列 warning。

真实详细控制和 G 全部 24 题仍须检查必要事实、关系、条件与全部子项，继续报告 unknown、实际核验声明分母及延迟；不把 F 的个别比较修复成功或更短答案当作 focused profile 的真实收益。G/A-CPU 维持已声明组合对照边界，默认 general 不推广。


### Completed Matrix and Cross-review

随后亲读已结束的 `reasoning-cost-v8-full-tests.log`：**1976 passed、6 skipped、3 warnings，162.55s**，另有退出时 SWIG deprecation warning；六项跳过均为显式真实 Ollama opt-in。`reasoning-cost-v8-test-exit.json` 的 exit_code=0。此项补齐上述尚 pending 的完整矩阵，不改写先前评审时点；真实详细控制、G 收益和提交仍未在本轮核验。

已交叉核对 critic.md:268–282，与独立实现结论一致；接受其“模型替身只证实接线与核验、真实控制不混入 QA 计时、组合收益不能提前归因”的有限边界。无新增 Critical/High，不新增 finding ID，也不因确定性检查通过提前推广默认 profile。


## Revision v8.1 Detailed-control Re-review

**Review date**: 2026-10-24。独立读取 design.md:82–84、修订 YAML/golden、归档 v1 的 prompt/完整回答，以及已完成的 `data/performance-runs/reasoning-cost-focused-controls-v2.json` 两条完整生成原文。**v8.1 的有限设计细化接受；真实详细控制未通过，H6 候选停止，不启动 G、不推广 general_focused。** 没有运行模型或测试；新增代码级 Critical/High = 0，不能把实验失败改写为通过。

修订仍是原“只用上下文”的明确化：`general_focused.yaml:63–66` 保留全部子问题、比较两侧、中间关系、条件/例外/不确定性及所需详情，只禁止未载明的可能原因和无必要重复。没有修改 grade、judge、声明/时间预算或默认 general。它适合针对 v1 已复现的原因臆测作一次最小试验；design.md:84 已预先明确再失败即停止，不继续反复调到这两题通过。

### Actual Answers

| Control | Necessary information | Unsupported material | Decision |
|---------|-----------------------|----------------------|----------|
| detailed-comparison | 保留每月/每周、温度高于 60℃/湿度高于 80%、校准前停机 30/10 分钟，逐项来源与可直接比较的差异完整 | v2.json:17 的末段称差异“具体由各自对应的环境参数（温度/湿度）及设备设计要求决定”，并标证据1/2。原文只给周期、触发阈值和停机时间，没有说明设备设计成因，也不能把环境参数推广为三类差异的共同原因 | **fail** |
| detailed-bridge | v2.json:33 完整保留 Orion → Alder Instruments → Harborview，明确厂商、总部与制造设施所在城市，并引用两份证据 | 未发现新增无据关系；首尾重复结论不是本次拒绝候选的决定因素 | limited pass |

v1 focused 比较虽然 `all_markers_present=true`，仍明确添加环境敏感性、内部结构/材料、降温和校准效率等可能原因；v2 删除了大部分具体臆测，但残余总结仍越过资料。v1 的 general 比较原文则仅报告六项事实及可直接推出的周期/停机长短和阈值类型差异，未以这些未提供的原因作解释。因而本次拒绝基于实际事实边界，不是对 focused 采用不同关键词或篇幅标准。

五步裁决：① 逐字核对 v2 的原因断言及控制上下文，事实成立；② 已在真实生成原文触发，而非设想异常；③ 为已声明停止规则保留失败结果即可，无需追加工程修复；④ 必要答案有据、不得新增旁支原因正属于 H6 范围；⑤ 单纯删除失败句、只数六个 marker 或用另一条桥接成功抵消，都不能等价满足原质量门槛。依 design.md:84 停止候选是本轮应执行的结论，不新增通用防御或第三轮 prompt 调整任务。

### Evidence Limits

文件明确为 generation-only 控制，未运行完整 guarded answer；因此不能声称完整线上护栏已把该无据句发布给用户，也不能据此评价 judge 的误判率。两条控制不是全量 QA 或统计收益实验；v2 输出更短、必要事实齐全均不能替代有据性。既有 1976 项通过的矩阵对应 v8.0 实现，不能自动移用为修订 prompt/golden 的新验证；v8.1 确定性检查若另行完成须分别记录。失败归档与默认 general 保持不变，不把未运行的 G、validation 或速度收益补写为成功。
