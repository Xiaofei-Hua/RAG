# Defender Review — Thinking Performance

**Review target**: requirements/design/tasks 初版及独立 critic 报告  
**Review date**: 2026-10-24  
**Scope**: 性能假设、批量核验质量、公开评测有效性与 profiling 口径；仅编辑本报告，不运行测试/模型、不修改业务或索引。

## Independent Assessment

批量核验值得做受控实验，尚不能称为已证明的主要瓶颈修复。当前每条声明均经单独模型调用，异步只用每回答最多 2 个并发（`agent/guardrails/grounding_guardrail.py:156–181`）；`agent/eval/judge.py:512–560` 为每条重复构造同一 context 的 prompt。B=4 能减少正常情况下的模型往返数，但输出更长、批内干扰、补核及 provider 缓存会改变净收益，仍须用真实对照决定是否启用。

初始默认 B=1、最多 16 条候选、并发不超过 2、原 judge/model 配额不变是合理单机取舍。没有理由为了本轮强行上全局调度、多模型 judge、全量 leaderboard 或大规模新 NLI 数据集。采用官方 dev 的固定 64 题足以形成这一轮工程回归集；不能据此宣称业务准确率、顶尖排名或统计稳定的 P95 SLA。

## Decision Table

| Finding | Severity | Decision | Independent evidence and smallest change | Design revision |
|---|---|---|---|---|
| F-TP-01 | Medium | accepted | SQuAD2 的无答案标签相对原 paragraph；合并 corpus 不能自动继承该标签。对该库有/无答案均复用同一原段落 scope，并标注段落内拒答诊断 | 初版 design:19–22 待补 |
| F-TP-02 | High | accepted | 合法全 true 可保持 judged/total=1、unknown=0；覆盖与最终答案指标不足以衡量批量核验的 false support。补少量混合真值 golden 和逐声明误判门槛 | 初版 design:32–35,44 待补 |
| F-TP-03 | Medium | accepted | 三库评分定义不同，generation evidence 与 final citations 也不是同一集合。固定 scorer/集合/空 gold/不可用定义 | 初版 design:22,35 待补 |

## F-TP-01

1. **Fact**: [SQuAD 官方项目页](https://rajpurkar.github.io/SQuAD-explorer/) 明确答案/无答案针对给定段落。初版 design:21 拟合并样本段落，未写每题范围。
2. **Reachability**: 某题在段落 A 无答案，而其他题的段落 B 有答案时，跨库检索 B 会被原无答案 gold 错罚。此为评测设计允许的触发情形，未声称抽出的 64 题已经发生冲突。
3. **Cost versus impact**: 复用既有 filter 并在离线 fixture 验证即可，无须修改线上权限或新建隔离系统。
4. **Scope**: 直接关系 REQ-002/003 的质量判据，属于本轮性能实验的必要定义。
5. **Alternative**: 逐题人工重审混合 corpus 的无答案 gold 也可，但成本更高且变成新标注集。接受原段落 scope；不将这一组文档召回与跨文档检索能力混称。

## F-TP-02

1. **Fact**: `GroundingGuardrail._result` 只根据 verdict 是否可用增加 judged，并按 supported 计分（`agent/guardrails/grounding_guardrail.py:125–145`）。若四条声明中仅一条受支持而模型返回四个合法 true，则 coverage 仍为 1，unknown 为 0；这是直接由聚合公式推出，并非运行模型得到的结果。
2. **Reachability**: 批量 prompt 是新核验算法输入；逐项 ID 解析正确不保证每项事实判断正确。将多条声明放在同一 prompt 后，可能发生批内相互影响，现有答案/引用指标也可能完全不变。
3. **Cost versus impact**: 在冻结公开 context 上建立少量来源直接支持、明确矛盾和未提及三类声明及依据，是低成本、直接验证算法质量的工作。无需追加另一外部 judge 或大规模人工业务盲测。
4. **Scope**: REQ-005/006 要求速度不能由弱化核验换来；此项是启用 B=4 的核心质量条件，不是泛化防御扩张。
5. **Alternative**: 永久关闭 B>1 可消除上线风险但无法完成性能假设检验。接受 critic 最小建议：混合批及顺序置换、逐声明 false support/false reject/unknown 与分歧；全 true 响应不能通过质量评分。固定 golden 无新增 false support、总体正确数不下降、coverage 不退步且真实调用与延迟达标后才可考虑启用。B=1/2/4 的结论分别记录，不能把对 B=2 的验证转授 B=4。

批量格式继续使用领域 entail 事实规则，补充“各声明独立只依据 context，其他声明不是证据”；批内 ID 按输入位置映射，不能用返回顺序替代。缺失或不合法项保持 unknown，补核只处理需要补核的声明，仍共享原预算和并发上限。批量失败已消耗的调用不回退计数；例如 16 条分四批后再全量补核可能超出 16 次 judge 配额，留下 unknown 符合现行预算取舍，不能为凑 coverage 扩配额。

## F-TP-03

1. **Fact**: [CMRC 官方 scorer](https://raw.githubusercontent.com/ymcui/cmrc2018/master/baseline/cmrc2018_evaluate.py) 使用中文字符与英文分词混合、连续共同片段长度计算 F1、多参考取最大；[Hotpot 官方 scorer](https://raw.githubusercontent.com/hotpotqa/hotpot/master/hotpot_evaluate_v1.py) 含 yes/no/noanswer 特例；[SQuAD2 官方 scorer](https://raw.githubusercontent.com/rajpurkar/SQuAD-explorer/master/evaluate-v2.0.py) 有空答案与多参考规则。统一英文空格 token F1 不能称三库官方分数。
2. **Reachability**: 中文部分重合、英文 yes/no、原始两个支持文档仅一篇进入生成或最终引用、无答案空 gold，都在计划数据类型内。
3. **Cost versus impact**: 固定小型 scorer fixtures 与明确集合来源即可；复用现有评测脚本，避免重建平台。
4. **Scope**: 评分是“质量不下降”的前提，直接属于 REQ-003/005。
5. **Alternative**: 统一自定义评分可用，但必须命名项目指标且冻结实现。优先按库适配并单列项目补充指标；文档级 evidence/citation recall 不能冒称 Hotpot 官方 supporting-fact F1。gold-empty 为不适用并保留样本数，系统失败与普通拒答分开统计。

## Profiling and Delivery Clarifications

- **Operation versus skill**: 当前 `core/request_budget.py:175–219` 包裹被计费操作，judge 的实际范围为 `llm.invoke/ainvoke`（`agent/eval/judge.py:412,446`）。只在预算 start/finish 增加 span，能得到操作墙钟区间与累计量，不能得到整个 skill 的预处理/hook/缓存读取时间。最小可接受方案是明确命名 operation wall time 和请求未解释余量；如果坚持完整阶段墙钟，再补对应 scope wrapper。没有必要扩成全量 tracing。
- **Native replay**: 独立 native 请求可辅助说明 load/prefill/decode，但不能把另一请求的分项从生产请求墙钟直接相减得到“精确队列”。保留未知与 residual 的设计正确；模型未返回缓存字段时保持未知。
- **Experiment conditions**: profile 后、运行候选前固定对照工作负载、并发数与缓存条件。冻结输入的 judge A/B 与可变化回答的 HTTP A/B 分开解释；16 题留出只做候选锁定后的验收，失败不得用于反复挑选同一留出上的最佳开关。
- **Recovery attribution**: 环境重启后原 /tmp 快照已丢失。初版 design:13 与 REQ-001 的“分离任务前内容”须改为基于实际恢复点 `refs/codex/recovery/pre-performance-20261024=5a9bfda6` 保存现有树并明确混合归属；不猜测旧文件内容。旧 24 项可引用真实包含实现、集成和永久回归的提交组合；既有集成验证不代表每个中间提交独立通过。该项是交付事实更新，不新增业务整改。

## Gate Conclusion

初版主方案接受；F-TP-01/02/03 与 operation/skill 测量口径需写入设计后可进入对应红测试和实现。本次没有新增线上防御工作项。设计接受不等于实现完成或实验通过；默认 B=1，真实收益与质量均达到预定门槛之前不启用 B>1。

已先独立读三段式、现行 judge/grounding/budget 与官方数据说明，再读取并交叉核验 `review/critic.md:18–57`。三个 finding 均按事实、触发、成本、范围、替代五步接受；没有借 critic 权威省略独立核验。


## Revised Design Gate — Accepted

2026-10-24 再读修订版 `design.md:13–53` 后，F-TP-01/02/03 均已被实质吸收，允许进入数据/评分、请求 profiling 和批量实验的红测试与实现。F-TP-01 由原段落 scope 保持标签定义；F-TP-02 已落实至少 32 条中英文混合真值，B=1/2/4 分别比较 false support/false reject/unknown，合法全 true 不得通过；F-TP-03 已分开数据集评分、generation evidence 与用户 citations，异常与正常拒答区分。默认 B=1、只以真实声明质量和端到端收益共同决定启用的约束保持。

`design.md:28–30` 已将预算区间明确称为模型操作墙钟，预处理/hooks 等保留未解释余量，native replay 与生产请求分开解释，profiling 澄清接受。CMRC 第 23 行“最长公共子序列”应按已确认官方源码改成最长连续共同片段；这是 F-TP-03 的术语修正，不新增门禁或扩大实现范围。

只读核对交付：实际存在 28 个提交，完整组合基线 `1f293a5051`，其后 `7faddf7` 只修改 delivery/tracking 文档；逐项读取旧 24 行所引用的提交文件清单，确实包含相应实现及永久回归。`validation/delivery-python.log` 为 1842 passed / 6 skipped / 3 warnings，180.84s，另退出 SWIG warning；本辩护者没有重跑。接受使用真实提交闭环、明确混合归属与中间状态未独立验收的交付方式，不恢复已不存在的旧快照。

本次接受的是设计与前轮交付证据，不是新批量实现或真实收益。没有剩余设计阻断；本轮三个 finding 的后续实现/实验状态由主代理在 tracking 记录，本报告不修改 tracking。
