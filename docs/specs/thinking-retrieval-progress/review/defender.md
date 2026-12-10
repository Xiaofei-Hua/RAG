# Defender review

2026-12-10，依据 [Critic review](critic.md) 复核 [Design v1](../design.md)。代码位置均指基线 `18e4e025`。

## Decisions

| ID | Severity | Decision | Evidence | Revision |
|---|---|---|---|---|
| F-01 | High | accepted | `core/retrieval/corrections.py:103` 会用当前文档数覆盖最初返回数，`core/retrieval/evidence.py:172–182` 解封时丢弃顶层降级位。 | v2 逐轮保留首次可比性，复核最终证据 |
| F-02 | High | accepted | `agent/mcp/tool_calls.py:129–137` 先按类型筛选，`agent/skills/tools/skill.py:53–75` 丢弃错误或空白结果。 | v2 从完整调用批次判断两轮资格 |

## F-01

1. `agent/skills/retrieve/skill.py:389–401,496–552` 在生成首份证据前做相对分过滤。`core/retrieval/workflow.py:640–647` 记录的是工作流返回数。两者可能不同。
2. 三段满批滤成一段后，纠错可把计数重置为一。另一条路径上，超长正文首次截断后在合并时由 `agent/skills/retrieve/skill.py:262–265,302` 重新封装，第二次只见 4,000 字。只比较最终结果会误停。
3. 在现有单个工具结果上保留本轮可比性，代价是一次有界扫描，无额外检索和正文副本。
4. 这是 REQ-001、REQ-003 的直接边界。`core/retrieval/evidence.py:142–146` 允许未标明已重排的分数进入展示字段。采用 `core/retrieval/coverage.py:19–27` 判断独立分，未知时继续。
5. 接受建议。保留首次结果的降级信息、实际数量及预算约束，随后复核最终证据。满批后过滤、首遍截断、无独立分和后续找回均需回归。

## F-02

1. `agent/skills/retrieve/skill.py:107–123,299–302` 统计检索子集，无法推断普通工具执行情况。
2. 同批计算失败而检索成功时，错误消息可发回图，工具证据仍为空。若仅检查本轮，上一轮的混合请求也会被遗漏。
3. `agent/mcp/tool_calls.py:121–126` 已能读取整批调用，无需改工具协议或增加推理。
4. REQ-003 明确排除混合工具。首轮和补检轮分别判断，缺任一轮资格即继续原路由。
5. 接受建议。对两种轮序都验证失败普通工具加成功检索，显式否定仍触发改写。

## Limits

无范围外转单。保留一次补检和排除截断只能降低错过迟到证据的风险。固定召回的对照能测量节省的控制调用，无法证明开放语料中所有后续改写都无收益。应分别报告固定输入的收益与可恢复样例的结果。
