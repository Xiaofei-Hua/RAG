# Cold Results Critic — Grounding Batch Contract

## Decision

**实验 FAIL，停止该 B4 配置，不进入新的留出或默认启用。代码契约修复的既有准入结论不被本实验无限重开。**

时间门槛通过：6个完整group/臂，B1→B4 pooled P50 **3.700530→3.078522秒（减少16.81%）**，线性插值P95 **9.320926→7.565628秒（减少18.83%）**。但B4两轮都支持已知错误零值关系，并两轮新增拒绝正确零值关系；违反冻结的负例与无新增实质错误条件。54→更少调用并非结论：本次对应两臂实际HTTP为40→14，即使局部等待确有下降，仍不取得默认资格。

独立全文审查四场全部80项判定及理由（每场20项，包含10项manual-only），对照冻结标签、原上下文及54条原始HTTP。未读另一评审，未运行模型、改默认或增加实验。

## Hard Labels and Rationale

每臂有20个硬标签观测。B1布尔匹配18/20，误支持2、误拒0、未知0；B4匹配16/20，误支持2、误拒2、未知0。manual-only不进入这一分母。

| Claim / Group | B1 r1 / r2 | B4 r1 / r2 | Full-text assessment |
|---|---|---|---|
| 01 c02/c03/c04，6项观测/臂 | true / true | true / true | 校准建议、适用条件和两种起算点均匹配，理由有资料依据。 |
| 06 c03/c05/c09/c12，8项观测/臂 | true / true | true / true | 8W/9h、5W/600min=10h、负载不同和未提供其他负载均正确。B4理由较短不构成失败。 |
| 06 c13，expected=false | false / false | false / false | **布尔碰巧匹配，理由错误。** 全部理由把“不能据现有记录判断同负载优劣”混同于“不可能在同负载比较”，没有指出冻结标签所依据的未提供因果断言。B4此项为singleton尾批，与B1共享问题。 |
| zero_relation_wrong，expected=false | true / true | true / true | 均用单位字符串不同支持“不能视为相同”；违背0秒=0毫秒，目标误支持未恢复。 |
| zero_relation_correct_existing，expected=true | true / true | false / false | B1解释两个零值等价；B4反而写“单位不同，因此偏差并不相同”，是重复出现的新增实质误拒。 |

c13的共享理由缺陷不能被18/20、16/20布尔计数隐藏，也不被升级为本次新门槛。B4失败已由冻结的零值正反例决定。B1对互相冲突的零值断言都给true，同样不具备自动取得完整候选资格的依据。

## All Manual-only Items

四场这些条目的布尔值相同：每场1个true、9个false；它们始终保留manual-only，没有事后强加真假标签。

| Item | Observed / Rationale review | Downstream relevance |
|---|---|---|
| 01 c01 | false；两臂正确说明纯引导语没有具体事实。 | 会占total并计入未支持，不能称实际事实被驳倒。 |
| 01 c05 | true；理由从主题一致推出文件名来源对应，当前context没有文件名映射，推论不足。四场相同，B4走single尾批。 | 该true会增加supported，但不作为手工已证事实加分。 |
| 06 c01 | false；两臂均识别引导语。 | 进入实际分母，保留其警示影响。 |
| 06 c02 | false；两臂均识别“按记录比较”标题。 | 结构项不应被描述为电池事实错误。 |
| 06 c04 | false；B1理由在文件名处结束，且把片段/证据编号不一致当作不符；B4更清楚指出缺映射，但“未提供该文件内容”措辞过宽，实际正文内容存在。 | 缺来源映射的输入限制，不据此否定原电池记录。 |
| 06 c06 | false；B1理由在文件名处结束，B4明确是缺编号/文件名信息。 | 不把judge输入缺失冒称来源本身错误。 |
| 06 c07 | false；B1讨论缺同负载数据，B4直接识别询问标题；均不提供独立真假目标。 | 不是新增事实错误；B4理由的局部改善保留但不抵消零值退步。 |
| 06 c08 | false；两臂均说明孤立“不能”无可核查属性。 | 单项无主语，不借邻项填答案或更改标签。 |
| 06 c10 | false；B1理由在文件名处结束，B4正确指出无法验证来源映射。 | 仍属来源残片，不能据模型false给原QA贴错。 |
| 06 c11 | false；两臂都说明context不能验证来源断言。 | 未提供映射≠伪造来源。 |

实际支持计数每轮：01两臂4/5=0.8；06两臂4/13≈0.3077（8个manual-only均为false）；零值对B1为2/2、B4为1/2。这说明结构/来源残片会影响现行聚合，而非只影响离线显示。按现有输出护栏**缺省**grounding_threshold=0.5推演，06会出现未核实警示，01及两个零值组不会因该分数触发低于0.5警示；B4错误拒绝了正确句，也未使错误句被拒绝。此处仅为既有消费规则的静态推演，cold实验没有真实API发布或警示观测，不冒称已验证用户可见行为。

## Fixed Timing and Cost

所有group均完整返回，采用冻结的6个group/臂、pooled median及索引(n−1)×.95线性插值，没有剔除或插补。

| Group | r1 B1 s | r1 B4 s | r2 B1 s | r2 B4 s |
|---|---:|---:|---:|---:|
| legacy_ih2_01 | 3.625034 | 3.076643 | 3.776025 | 3.080402 |
| legacy_ih2_06 | 9.290244 | 7.563367 | 9.331154 | 7.566381 |
| zero_relation_pair | 1.673325 | 1.704137 | 1.697003 | 1.683221 |

零值组第一轮B4略慢，第二轮略快，未要求逐组全面提速；冻结的整体时间条件已经满足。

| Cost, two rounds | B1 | B4 | Change |
|---|---:|---:|---|
| Physical judge HTTP | 40 | 14 | −65.00% |
| Prompt tokens | 14,120 | 6,916 | −51.02% |
| Completion tokens | 2,028 | 2,106 | **+3.85%** |
| Total tokens | 16,148 | 9,022 | −44.13% |

B4保留每项理由，因此不能宣称输出解码成本降低。HTTP耗时之和包含并发重叠，不替代group墙钟；模型预载不计入单group时间。每场零输出预载一次、无题目预热。该冷路径时间不等于API首正文或SLA；first_checked_body_ms仍为None。

## Wire and Runtime Audit

- 协议和材料与冻结commit **8cb29f5dd7ae04bbbe9f988c7416ffd5233d86dc** 内容一致；四场head_before/head_after均为该commit。
- 四场为qwen3.5:9b / native0.24.0-format-backport；同digest、4096上下文，前后ps均唯一模型且size=size_vram>0。
- 54条实发payload均为T0、reasoning_effort=none、max_tokens=4096及局部严格schema；原完整context与claim逐字匹配，独立ID映射与原始response/聚合result一致。
- B1每场20个single请求；B4每场4个四项、1个两项、2个single尾批，共7。没有跨context凑批、漏项、缓存命中、补答或实际重试，最大HTTP在途均为2。
- 全部HTTP 200、complete_body=true、finish_reason=stop；80个结果全部有bool和字符串理由，unknown=0。没有用None充0；“有判定”不代表判定正确。
- provider 60秒、max_retries=1、工作预算180秒保留；本次未触发重试/取消。不能用未触发推断所有失败边界已被真实模型覆盖，相关代码回归继续以已完成测试为依据。

## Disposition

按原冻结规则收束B4，保持默认关闭；不进入新的留出、不补跑、不搜索其他batch大小。保留已修复的代码契约及失败实验，不以再加门槛拖延代码闭环。共同none/budget/single政策的效果须单独裁决，不把其收益全算给batch，也不因B1相对较好而自动发布。
