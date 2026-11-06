# Qualification V2 Status Summary

## Review Status

**主线程核对原始结果与两模式独立双评审后归档。当前冻结 U5 组合在 Fast、Thinking 均未取得资格，实验开关保持默认关闭。** 本文汇总既有证据和已完成评审，不是新的独立质量评审，也不是默认配置变更。

Fast 已有 [独立 critic](critic-fast.md) 与 [独立 defender](defender-fast.md)，两者对实质缺陷及资格结论一致。Thinking 也已有独立 critic 和 defender，两份全文评审独立完成。主线程逐题核对最终结论后归档，不把初稿作者重复标为第二评审。

## Frozen Scope

- 冻结源码：`da198914e4d0b9f1e15f79d8d5d05fabcfeb85d1`。
- 冻结决策：[qualification-design-v2.md](../qualification-design-v2.md)；执行协议为同目录 `heldout-fast-v2.json` 与 `heldout-thinking-v2.json`。
- 同一套独立留出 **8 题、17 份语料**，两模式分别 2 轮、P0/U5 两臂，原计划 **64 个 QA 槽**。顺序为 r1 P0→U5、r2 U5→P0；不是 64 道独立题，也不是 64 次物理模型调用。
- P0 为当时当前默认，U5 为 18 项实验因素组合；单并发、隔离进程/存储、原生 backport runtime、4096 全 GPU，保持原 60s provider / 180s work / 240s client 预算及原发布规则。
- 本轮保留全部实际结果与缺失槽，没有改题、改门槛、挑题补跑或以当前结果追溯修订旧实验判定。

## Execution Accounting

**56 个 QA 槽有完整结果记录，8 个槽没有完整终局。完整记录包括失败、拒答和预算安全终态，不等于有效或合格回答。**

| Mode | Scene | Planned | Complete result | No complete outcome | Actual state |
|---|---|---:|---:|---:|---|
| Fast | r1-P0-c1 | 8 | 8 | 0 | 已完成 |
| Fast | r1-U5-c1 | 8 | 8 | 0 | 已完成 |
| Fast | r2-U5-c1 | 8 | 8 | 0 | 已完成 |
| Fast | r2-P0-c1 | 8 | 8 | 0 | 已完成 |
| Thinking | r1-P0-c1 | 8 | 8 | 0 | 全部为预算安全终态 |
| Thinking | r1-U5-c1 | 8 | 8 | 0 | 已完成 |
| Thinking | r2-U5-c1 | 8 | 8 | 0 | 已完成 |
| Thinking | r2-P0-c1 | 8 | 0 | 8 | 首题部分执行，其余 7 题未执行 |
| Total | — | 64 | 56 | 8 | 保留所有已发生调用及缺失槽 |

末场 `thinking/r2-P0-c1/thinking-c1/` 没有完整 `result.json`。首题 ih2_01 留下 **4 条物理 HTTP 记录**：intent、agent、grade 各一次完成，以及一次没有完整正文终态的 generate 部分请求。后者不能因 HTTP status 200 或 error=null 被记成完整回答。该题最终结果/有效首正文为 `None`，实际调用与成本仍保留；其余 7 题未启动。不能把这 8 槽统称零调用，也不能补成失败分数或成功。

物理日志口径下，Fast 四场共 24 次 generate；Thinking 两场 U5 各 134 次，r1-P0 为 57 次，r2-P0 部分场为 4 次。以上为 scene 模型 HTTP 记录计数，不是独立 QA 数，亦不包括单列的预热。

## Quality Summary

以下数字来自已链接评审，严格区分完整义务、事实内容、语言及可用性；自动 `quality_pass=None` 均属 manual-only 未知诊断，没有被当作失败或零分。

| Mode / arm | Complete results / planned | All frozen obligations met | Facts, comparisons, conditions and sources complete, before language | Key limitation |
|---|---:|---:|---:|---|
| Fast P0 | 16/16 | 2/16 | 2/16 | 预算/空答、共享拒答/漏条款及无据生成 |
| Fast U5 | 16/16 | 4/16 | 8/16 | 2 槽新增零值错误、4 槽主体语言错误、6 槽共享未完整回答 |
| Thinking P0 | 8/16 | 0；另 8 槽终局未知 | 已完成 8 槽均未交付有效回答 | r1 全预算安全终态；r2 部分后停止 |
| Thinking U5 | 16/16 | 8/16 | 14/16 | 2 槽零值相等错误、6 槽主体语言错误 |

候选同题两轮正文一致；每题仍只代表一个独立问题。下表概括 U5 的两轮结果，不将模式之间不同的来源和错误混为一谈。

| Case | Fast U5, both rounds | Thinking U5, both rounds |
|---|---|---|
| ih2_01 校准建议与起算 | 完整通过：120 日历日、正常使用、建议性质、初始和更换起算条件及引用 | 完整通过 |
| ih2_02 固件与内存 | 事实/条件/引用完整：4.2 标准内存 12h，不能套用 5.0 的 48h；主体中文，未满足英文 | 同样事实完整、主体语言未通过 |
| ih2_03 缺价与已知保修 | 英文完整给出价格未提供、交付起 18 个月保修及引用；两轮恢复 P0 失答 | 完整通过 |
| ih2_04 两属性比较 | 与 P0 共有 weak 整拒；实际所需资料齐全但未交付比较 | 正确 144>138 items/min、310>285W，6mm 条件与归属齐全；主体语言未通过 |
| ih2_05 已测零值与相等 | 错判 0ms 与 0s 不相同，并错称不能确定 0 是否已测；两轮新增实质退步 | 错判 0ms 与 0s 不相同；正确保留了“已测零值”，不可附会 Fast 的另一错误 |
| ih2_06 不同负载续航 | 与 P0 共有 weak 整拒，未交付记录值排序与条件限制 | 完整通过：600min=10h>9h，保留 5W/8W，不推导同负载优劣 |
| ih2_07 速度与跨源保修 | 与 P0 共有缺 QZ-14 正文；速度正确、保修子问未完成 | 完整通过：实际取到 QZ-14，速度、条件、进水排除及三源引用链完整 |
| ih2_08 同对象多记录 | 三条记录、条件、冲突比较完整；相比 P0 无据生成有改善；主体语言未通过 | 事实/条件/三源完整；主体语言未通过 |

三类现象不可互相抵消：实质错误直接改变结论；主体语言错误违反明确交付要求，但不应被写成数字和引用也错；共同拒答/检索遗漏仍是可用性缺陷，但不是候选新增错误。固定中文安全提示、个别标题或措辞差异没有被设为实质退步。

Thinking 的核验也有真实用户影响：ih2_05 错误最终以约 0.988863 的 high confidence 发布，并有部分未核验提示；实际 judge 对不同 claim 给出不一致理由。其它正确正文的部分核验误报影响警示/置信度，已在 critic 中单列。没有要求所有内部 score=1，也没有将这些可见影响说成无影响措辞。

## Stop and Qualification Decision

[stop-decision.json](stop-decision.json) 按揭题前冻结的停止分支记录：候选 Thinking 的 ih2_05 在两轮重复实质错误，已经阻止该方向取得资格，因此停止剩余 P0 轮次。最后一场已经启动，其部分请求和真实成本保留；停止不是把两模式之一完全取消，也不是选择性删去不利结果。

Fast 的两份独立评审均判当前 U5 精确组合不通过；Thinking critic/defender也独立判该精确组合不通过。即使暂不计语言问题，零值结论错误本身已触发质量优先规则。当前组合不进入其混合负载或默认晋级。

P0 失败本身不是永远无法资格的数学门槛：冻结的 Missing Baseline 分支允许真正恢复可用性的候选。但该分支要求全部候选计划槽正确完整，本次两模式均不满足。ih2_03 等真实恢复和其它事实改善被保留，不能据这些子集宣称全模式通过。

预算消息约 180s 的到达时间不是有效答案 TTFT；空正文、未完成和无用终态的质量有效时间保留 `None` 或单列状态。不以 180s 补分母，不拿错误/拒答更快当收益，也不凭少量共同正确题宣布整体速度门槛达标。本文不新增全局性能比率或新的评审门槛。

## Preserved Boundaries

- 旧 U1、旧留出、S 资源条件不满足、既有 FAIL/None 及历史实验标签全部保留，不被本报告改判。
- 本轮失败属于 U5 组合及其实际回答，不能归因到没有独立控制的某一因素，更不能据此否定所有组件已有收益。CONTROL 单独证据和其待确认的集成边界另见 [control-release-critic.md](../../../../control-call-cost/review/independent-release-critic.md)，本报告不授予其默认资格。
- Step 4 的有限收益/no-go 证据与当前组合质量失败分开，不把后续流式架构研究变成所有已合格改动的无限交付门槛。
- 当前结果不证明或排除推理引擎、上下文或采样机制的具体根因；任何后续同权重、同完整输入跨 runtime 研究须单独冻结、单独归档，不更改本轮判定。
- 归档不改变被测源码、协议、题目、门槛和默认配置；独立审核为离线读取，没有补跑或补造未完成终态。

## Evidence Index

- [Stop decision](stop-decision.json)
- [Fast critic](critic-fast.md) / [逐槽 JSON](critic-fast.json)
- [Fast defender](defender-fast.md) / [逐槽 JSON](defender-fast.json)
- [Thinking critic](critic-thinking.md) / [逐槽及控制收据 JSON](critic-thinking.json)
- 原始回答/元数据与物理请求分别位于 `fast/*/fast-c1/`、`thinking/*/thinking-c1/`。
- 原始留出输入位于 `../independent-holdout-v2/{cases,corpus}.json`；该套数据自本次运行后已暴露，不应再次称作新的盲测题。

- Thinking第二份独立审核：[defender-thinking.md](defender-thinking.md) / [JSON](defender-thinking.json)。
- 完整运行记录归档：raw.tar.gz；原始被测HEAD da198914、56完整/8无终局和全部实际调用保留。
