# Critic Review — Grounding Batch Contract

**Review target**: requirements.md / design.md / tasks.md（设计阶段）
**Review mode**: 完整 critic；涉及 judge / grounding 热路径
**Review date**: 2026-11-06

## Decision

Critical: **0**；High: **0**；Medium: **0**；Low: **0**。**可进入最小实现。** 无未闭合的设计阻断，不要求先完成大矩阵或冷路径真实实验才能编码。

独立读取 AGENTS、critic 模板、三段式、当前 judge/profile/grounding 实现及对应已有测试；未读取 defender，未执行模型或测试，未修改产品。冷路径材料、完整调用计划及统计口径仍待独立准备并在首调用前冻结，不能据本评审声称实验已经执行或获得收益。

## Findings

无 actionable finding。

**praise (non-blocking)**：方案把修复范围限定在已核实的 batch 契约错位，并保留事实判定、理由和完整输入；把调用数、真实等待和质量分开验收，符合本次性能与正确性目标。

## Mechanism and Invariants

| Boundary | Review evidence and decision |
|---|---|
| 真实目标错位 | `agent/eval/judge.py:650` 的 batch 取 profile entail；`core/prompts/domain_profile.py:170` 包含未格式化 claim/context 和 entailed 对象，随后又追加 verdicts 列表要求。现有 single 已取 instruction-only entail_single 并绑定单条 schema。新设计切换规则来源、只保留列表协议，能直接移除这项冲突。 |
| 最小范围 | 仅本地且新 flag 打开时处理2–4项；默认false，单条、尾单条、非本地和off仍走既有分支。SINGLE/no-think/budget/source-mapping 均不被新开关隐式改变。 |
| 事实与位置 | 继续声明独立、其他声明不是证据；位置由整数ID映射，缺失/重复/越界/非法bool保留相应None。每项理由保留，新契约缺失/非字符串理由也为None；不以schema合法替代事实核验。 |
| 失败与取消 | profile规则获取/非空/format、局部bind、模型和解析失败均有None要求；不得退回冲突模板或补发逐条请求。取消传播与两路在途回归明确，未改变首16和完整total/unknown。 |
| 缓存与单例 | format绑定局部化，不改共享LLM；新batch prompt与旧prompt不同，现有prompt及策略身份可以隔离本次输入。保留原single缓存身份，不需要数据库迁移或通用缓存改造。 |
| 发布与状态 | manager消费新结果的进程内client验证已安排；检查后发布、None≠0/false、PII及原安全降级保留。无新增shared_state所有权、持久化、API或前端契约。 |
| 回归 | 已计划prompt/schema golden、sync/async一次HTTP、旧分支、尾单条、失败None、位置、缓存及取消；现有批量测试提供16上限/完整分母/两路取消基础。设计要求足够，实施时核对实际红绿与完整矩阵结果。 |

## B1 / B4 Comparison

共同完整声明/上下文、模型与运行时、T0/none、single契约、有效原预算、两路在途、16上限及独立缓存，可把本次差异限定到分组与列表协议。两边保留理由，source-mapping共同关闭，避免把另一项本地核对能力或省略理由算成批量收益。原两条C3实际生成正文与已暴露正反关系材料属于开发诊断；未来独立留出仍单独准备。

验收按**新增实质误支持/漏判、未知是否被冒充支持、已知错误关系能否拒绝**及整体核验等待决定。它没有要求每个理由措辞相同、所有内部score为1或每条请求都更快。共存旧缺陷与新增退步应按既定事实标签分别报告；设计明确指定的已知错误关系是本次负面机制检查，不能被正常题改善抵消。纯引导/碎片保持manual-only，不改标签给模型支持数加分。

P50减少至少15%、P95恶化不超过10%是有限冷路径晋级门槛，不是全应用SLA。实际输入、分位数采样单位/聚合方式、完整调用顺序与预算终止后的未执行记录应随既定protocol在首调用前写定；这属于已经安排的冻结工作，无需扩大题量或矩阵。失败应保留真实unknown/停止状态，不能靠未执行或更早失败制造较低核验耗时。

单条契约可据自身证据独立裁决；batch失败仅收束该B4配置，默认保持关闭，不无限绑定其他已获证据的修复。

## Research Boundary

[Batch Prompting论文](https://arxiv.org/abs/2301.08721)确实讨论批大小与任务复杂度影响，设计没有把其模型/few-shot收益直接外推本机9B。[Ollama结构化输出文档](https://docs.ollama.com/capabilities/structured-outputs)支持schema约束输出形状；本方案仍独立核真假与理由，因此研究使用范围合适。
