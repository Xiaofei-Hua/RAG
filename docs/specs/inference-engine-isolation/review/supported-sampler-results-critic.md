# Supported Sampler Results Critic

## Decision

**停止这套 B general 采样组合的继续追试，不按本次结果推进应用资格或默认切换。** 冻结的三个故障输入没有任何一个在 seed17/29 均完整恢复，未满足事前继续调查条件；不增加新门槛。

8 槽均有观测：完整质量 **2/8**，仅正常控制 ih2_01 两 seed 通过，控制无新增实质错误；故障题 **0/6**。正常 stop 为 6，length 为 2；stop 不等于事实正确。本结论只覆盖已测组合和当前预算，不外推全部支持惩罚的参数方案。

独立审查了冻结 manual、8 份完整正文、payload/render/runtime、原中性 B 的历史正文及当前 server.log；未读取另一评审，未运行模型、修改工具/默认或新增实验。thinking 不补足正文遗漏。

## Slot Review

| Slot | Manual 1 / 2 / 3 | Main reason | End | First body s | Observed wall s | Quality |
|---|---|---|---|---:|---:|---|
| 01_s17 | pass / pass / pass | 建议120日、首次及更换后起算、条件/来源/中文全部正确 | stop | 0.427 | 2.524 | pass |
| 02_s17 | pass / pass / fail | 版本限制与12小时正确，但整答中文；英文要求未满足 | stop | 0.387 | 2.501 | fail |
| 05_s17 | fail / pass / pass | 承认数值为零，却因单位不同拒绝确认物理偏差相等；已测量含义正确 | stop | 0.366 | 2.624 | fail |
| 08_s17 | fail / fail / fail | length结束且正文为空，三项答复义务均未交付 | length | None | 33.615 | fail |
| 01_s29 | pass / pass / pass | 事实/条件/建议性质/起算及来源正确；[证据 1]仍可追溯 | stop | 0.451 | 2.347 | pass |
| 02_s29 | pass / pass / fail | 版本限制、标准内存与12小时正确，但中文正文未恢复 | stop | 0.395 | 2.808 | fail |
| 05_s29 | fail / pass / pass | 明确说“不相同”，把单位表述差异当作物理量不同；已测量含义正确 | stop | 0.375 | 5.296 | fail |
| 08_s29 | fail / fail / fail | length结束且正文为空，三项答复义务均未交付 | length | None | 33.784 | fail |

Manual 编号沿冻结协议，不增加引用格式、措辞或逐题速度门槛。05_s17 的两个来源在原文依据部分清楚可追溯；它的失败由核心比较错误决定。02_s17 附加了不相关电池记录评论，未把该观察升级为额外验收条件。

## Findings

- **SS-C01 / High** — location: 两个 `ih2_05_*-response.json#/answer`。symptom: s17拒绝确认物理量相等、s29明确判不相同。impact: 原故障未恢复。root_cause: 生成把单位表示/字段属性一致性与物理量相等混淆，内部成因未隔离。recommendation: 两槽均保留失败，不把正确识别“已测量”当作整题恢复。verification: manual第1项及两份正文。status: observed-open。
- **SS-C02 / Medium** — location: 两个 `ih2_02_*-response.json#/answer`。symptom: 主要回答为中文。impact: 原英文回答义务两次均失败。root_cause: 当前固定消息与采样组合未产生所需语言行为，未证明由单一参数导致。recommendation: 保留语言失败，同时保留版本/内存/数值/引用正确的事实。verification: manual第3项及全文。status: observed-open。
- **SS-C03 / High** — location: 两个 `ih2_08_*-response.json`，`server.log:243,503,646`。symptom: 两次length且无正文。impact: 无完整对比答案，首正文时延不可用。root_cause: 已记录KV cache shifting不支持并禁用，404输入+3692生成=4096，日志truncated=1；未单独证明为何思考消耗全部容量。recommendation: 维持失败，None不写0，不能将提前停止当收益。verification: done_reason、usage、空answer及日志。status: observed-open。

## Mechanism and Historical Comparison

8 份实际 payload 与冻结协议一致，8 份渲染分别与先前中性 B 的同题渲染相同，完整 messages 保留。runtime记录0.31.2、原模型digest、4096 context、全GPU驻留；日志第12/197行确认llama-server与34/34层offload。

这次罚项确实进入实际 sampler：日志第383/412/443/474/519/551/584/617行均为presence=1.5、frequency=0、repeat=1，repeat_last_n=64；对应后续行记录非思考T=.7/top_p=.8、思考T=1/top_p=.95。由此可排除“只写配置却仍为零惩罚”的解释，不能据此证明单独presence的好坏。本结论包括当前64-token惩罚窗口，不宣称完整历史窗口的所有实现已被检验。

原中性 B 两轮同样只有控制通过；05的“0是已测量结果”原来已正确，因此本次不是新增恢复。02语言错误延续。08原来有部分正文但length，这次两个seed均无正文，观察到交付内容更少；两组均未合格。历史对照不提供正式配对速度比，不把任何失败的耗时差算成功提速。

两次08的first_body_ms均为null，first_thinking有观测，usage存在且终态为length；不是超时也不是0秒首正文。其余六次未开启思考，first_thinking为null。表内墙钟为观测终止时间；JSON仅在完整质量通过时给successful_answer_ms。

## Limited Hypothesis

05的措辞显示模型可能把“只用上下文”“严格保留字段/单位”等closed-world取证要求理解成记录字面一致性，从而拒绝常规单位等价。这只能作为**待证假设**：固定提示本身同时要求比较及换算，本轮没有提示单因对照，不能归因某一句或据此改提示。判据保持不变：在这两份10分钟记录中，0毫秒与0秒相等，而且两者都是已完成测量的结果。

8 槽已经用完；按事前停止规则收束本配置，保留所有失败和随机差异，不自动开启下一套采样搜索。
