# Defender — Supported Comparison Relevance

**Review date:** 2026-11-06  
**Scope:** `requirements.md` REQ-009/010/011、`design.md:109–132`、对应 tasks 与当前 grade/retrieval/generate/comparison_plan 源码。独立只读评审；未运行模型、测试或应用函数。新 8 题留出包保持不变，未以其内容设计特例。

## Decision

新增 findings 0，当前未见设计阻断。可以按既定范围进入红绿实现：两个独立开关默认 false，分别复用受限比较的相关性依据、既有完整比较计划，省去对应 grade 或 generate 调用。REQ-011 的独立意见见末节。此结论不代表候选整体质量合格，仍须真实接口复验。

| Review item | Decision | Evidence |
|---|---|---|
| 明确缺测仍属相关 | 支持 | `comparison.py:89–119` 的 witness 按所问属性逐项检查归属；缺测分支只放宽 `recorded` 的匹配，不提供数值。`design.md:113,118` 明确不制造分数或肯定比较结论。 |
| 原问题与实际证据绑定 | 支持 | 原 grade 从最后一个 HumanMessage 取问题（`agent/skills/grade/skill.py:229–234`）。新设计用同一问题和当前 `retrieval_evidence` 重做判定，不把工具简写 query 的空 facets 当覆盖证明。 |
| 额外义务与未知退回 | 支持 | 复用 `comparison_selection.py:21–65` 的完整问题语法，而不是只接受 typed 前缀；原集合版本冲突、未知分数、任一对象缺 witness 均不建立快捷判据（原实现第79–93行）。未知/异常返回 False 只意味着继续原 grade，不是资料无关或 0 分。 |
| 安全终态及发布 | 支持 | 新路径位于既有 `_terminal` / `_approved_exact` 之后，且要求 accept、`should_generate is True`、`degraded is False`。`GradeSkill` 只返回既有 generate 路由；`generate/skill.py:582–622` 的覆盖复验及其后的生成、核验和发布保持原链。 |

## Evidence and Benefit

独立核对 U4 Thinking 的 `supported-selection-api-v1/thinking/r1-U4-c1/thinking-c1/model-http-responses.jsonl:166`：实际 grade 收到完整原问题、Westhaven 数值记录及 Norwick 明确未提供风量的记录；原 system prompt 已要求将此类负证据视为相关，实际仍在 335.358 ms 返回 `no`。对应 result 的 cp11 为 accept/未降级，随后 rewrite 耗至约180秒，只交付服务限额文案。因而本方案针对真实重复判断失误，有直接收益假设；不是再增加提示或在线纠错调用。

正常适用请求直接减少一次 grade；异常负判引发的后续无效 rewrite 有机会一并避免。当前不能把原180秒全部计为已取得收益：U5仍须实际完成生成和发布，按真实HTTP与时序测量净收益。纯函数复用为当前证据量内的文本扫描，无新增检索、模型调用、共享状态或持久化。

抽取时应保持 selection 原有 plan 一致性检查、所有目标记录保留及跨源引用回退不变。grade不删证据，只证明相关性；不要求为这一步证明每个内部字段完美，亦不把 witness 当作答案真值验证器。

## Validation and Limits

设计已要求同步/异步、开关关闭、明确缺测、未知分数、额外义务、弱/冲突/降级和异常的原路径回归，以及实际 harness/API 保留 generate 与检查后发布。既有12题选择 golden 验证抽取不改变范围；这些均为必要的行为验证，不替代真实模型质量复验。

直接读到的 U4 Thinking 正文另有独立质量问题：cp02/cp06完成换算与同条件限制，却遗漏所问记录值的明确大小比较；cp12把 `0.375 × 3600` 写成2700并给出错误大小关系，实际应为1350、与另一记录相等。这些不是相关性问题，不能因省去grade而标记已修复。U4原失败保留；U5须重新审阅全部用户义务、计算、引用与条件，不能提前获得默认资格。

并行 critic 的正式 findings 若有，按同一事实与触发边界逐项裁决；本独立评审未提出新增阻断或扩展工作项。

## REQ-011 — Complete Comparison Plan in Thinking

追加范围独立发现0，可以与相关性策略分别实现、分别开关验证。此处确实新增针对cp02/cp06/cp12生成错误的确定性交付路径，前述“grade不能修复生成错误”不应被读成否定这一追加方案。

独立读取同轮Fast实际结果，cp02明确 `0.225 < 0.3` 并保留不同静压限制，cp06明确 `0.48 > 0.44` 及相应限制，cp12将 `0.375 m³/s` 换为 `1350.000 m³/h`，与1350相等。它们支持复用现有算法；Fast当时的未核验提示仍照实保留，不冒充深度核验已经通过。

源码支持这一有界复用：`comparison_plan.py:83–148` 对整题完整匹配，再要求每对象唯一、未降级且全文可解析的记录，并核对数值来源编号；额外字段、同对象多份记录或不完整数值不会产出完整计划。`numeric_comparison.py:87–109` 用Decimal完成单位换算与关系判定，`comparison_plan.py:160–223` 交付原值、换算、明确关系、来源和静压条件。因此无需在此设计扩大解析器，也不应将相关性witness直接当作完整计划。

入口约束与既有Deep实现相容：`generate/skill.py:119–159`已有本地shared-generation与profile/prompt适用判定；`prepare_evidence`可能裁剪、替换child证据或处理发布状态，所以使用实际prepared编号，并要求原kept正文完整、无truncated/degraded、无注入历史及普通工具混合是必要范围约束。未知或自定义情形返回None，继续原生成。同步入口的本地资格须对应其实际SDK endpoint，异步对应现有chain入口，不以另一入口的配置代替。

最重要的控制流在设计中已明确：只在原模型调用的位置选择 `planned_answer`，不直接返回SkillResult。同步后续 `add_conflict_notice → grounding → confidence → work.check_active` 位于 `generate/skill.py:284–326`；异步对应第809–825行，随后仍由harness执行after-skill检查再发布（`orchestrator.py:727–728`）。这保留NLI不可用时的None、PII及终态行为；固定status不是提前公开计划正文。实现评审应直接核实两条路径共用这些代码，而非复制较弱的Fast finalize流程。

收益上，计划适用时确实少一次generate模型调用，但仍承担原深度NLI与发布成本；净延迟和最终质量要由U5实测确定。cp11负证据不被强行数值化，仍走完整生成；双属性、额外追问与重复记录等原不支持范围不因这次接入扩张。默认不变，两个因素可单独消融，U4失败不追溯改判。
