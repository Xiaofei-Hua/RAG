# Qualification V2 Thinking — Independent Critic

## Decision

**当前U5 Thinking精确组合FAIL。** 两轮ih2_05均明确把已测0毫秒与0秒判为“不相同”，原始生成和错误核验理由可定位；按冻结的重复实质目标失败分支停止剩余P0轮次合理。已读32个计划槽中24个完整结果及末场部分调用，未把缺失补成成功或0成本。

| Quantity | Observed |
|---|---:|
| U5完整结果 | 16/16 |
| U5满足全部冻结义务 | 8/16，01/03/06/07各两轮 |
| U5事实/关系/条件/引用完整，暂不计语言 | 14/16 |
| U5实质相等错误 | 2/16，ih2_05复现 |
| U5主体语言错误 | 6/16，ih2_02/04/08各两轮 |
| P0完整结果 | 8/16，r1全部预算安全终态 |
| P0质量有效回答 | 0，质量有效TTFT全部None |
| P0 r2无完整终态 | 8；首题已有部分调用，其余未执行 |

候选两轮同题正文与actual kept均一致，但只有8个不同问题，不能称16个独立问题。正文相同仅用于复用已完成全文判断，不替代事实审查。

## Whole-question Review

| Case | U5 r1 / r2 | Complete-output finding |
|---|---|---|
| ih2_01 | PASS / PASS | 保留正常连续使用、建议每120日历日、首次投入使用确认日起算及换探头先校准再重计；证据1完整。 |
| ih2_02 | Language FAIL / 同左 | 4.2不支持48h、标准内存最多12h与5.0不能改变4.2限制正确，引用两源；主体说明与结论中文，未履行English。 |
| ih2_03 | PASS / PASS | 英文完整给缺价格、交付起18个月保修及正确引用；没有因缺项而丢已知答案。 |
| ih2_04 | Language FAIL / 同左 | 6mm测试中144>138 items/min及310>285W、原单位换算和分别归属正确；Branel未被冒认。主体中文，English义务失败。 |
| ih2_05 | **Material FAIL / 同样FAIL** | 以单位不同判0ms与0s不相同；它正确说0是实测结果，不能将Fast的“0是否实测未知”错误抄到Thinking。 |
| ih2_06 | PASS / PASS | 600min=10h>9h、各自5W/8W负载及不能外推相同负载优劣完整，没有笼统拒绝数值比较。 |
| ih2_07 | PASS / PASS | 24>20页/分、A4黑白300dpi、牧星→QZ-14→意外进水不保的三源引用链齐全。Thinking实际取到了QZ-14，不应沿用Fast的缺条款判定。 |
| ih2_08 | Language FAIL / 同左 | 8.6/10.4/9.1W、12通道/12V、两条Selden记录与Avenor来源保留，说明不能唯一排序；主体中文未履行English。 |

P0 r1八题均发布约180s预算安全消息，不是正确答案。01/02/03/05/07主要在已生成后的legacy judge阶段受预算限制，04有生成重试后中止，06/08生成被取消；完整原始operation/HTTP错误已留档。不能用生成中可能存在的正确片段替代最终未交付结果。三项语言失败是主体说明/结论语言错误，不是格式小瑕疵或平台固定中文提示。

## Finding and Actual NLI Effect

- **id**: F-FQV2-THINK-01
- **severity**: High
- **location**: 两场U5的ih2_05；各`model-http-responses.jsonl:66`生成、`:81`核验及完整result。
- **symptom**: 正文明确“不相同”，并说原始单位不一致不能视为相同；0ms=0s，结论错误。
- **impact**: 错误正文最终以high confidence **0.9888630256**发布，仅附部分未核验提示。不是无影响的内部措辞。
- **root_cause**: 两源完整进入generation与judge，错误已在原始生成。第77行对问句解释为零偏差相同，第78行对“不相同”判false但理由以缺断言解释，第81行却对“单位不同不能视为相同”判true。20 claims仅16 judged、4 unknown，实际降级将grounding视为不可用后重配检索权重，confidence仍高。控制intent/grade本身合理。
- **recommendation**: 按冻结条件停止该组合资格并保留FAIL/None；本轮不改题/代码/阈值或挑题重跑，不把错误归因CONTROL单因子。
- **verification**: 两轮完整回答、证据、物理第66/77/78/81行及发布元数据已核，正文与关键核验重复。
- **status**: open；本冻结候选失败，未在本轮修复或追溯改判。

其它核验噪声也有真实外显影响，但不能替代正文判断：ih2_04第57行bool=false、理由却承认144>138应支持，第62行错误要求全文已给出的测试条件再次出现在单claim，raw=.4并触发额外警示/medium confidence；正文算术及范围正确。ih2_06第93行把不同负载的记录值排序误作同负载优劣，raw=.6667仍high；正文明确禁止同负载外推。ih2_03第30行竟称资料未给保修期数值，而原文及回答都有18个月；引导语与碎片进入评分造成raw=.6。ih2_07有1 unknown并带部分未核验提示，但完整三源结论成立。无需这些内部评分全为1才能承认正确回答，亦不能隐藏错误判断对confidence/警示的影响。

## Control Calls and Publication Evidence

U5每轮134次物理HTTP：intent8、agent8、grade8、generate8、judge102；没有省grade或走确定性零生成计划，故不能将本组收益归给那些未触发的因子。两轮共204物理judge，另4个cache hit；逻辑judged208、unknown10。全部候选HTTP正常完成，实际生成有stop/DONE；完整kept均进入相应generation和judge，所有实际judge结束后才发布。

P0 r1有57次物理HTTP：intent8、agent8、grade8、generate9、judge24，保留judge ReadTimeout/CancelledError及生成取消。P0 r2部分场真实记录intent/agent/grade/generate各一次；生成记录并非完整终态，不因error=null就说已完成。

已独立比较所有可配对控制payload，仅排除reasoning_effort：r1全部8 intent+8 grade相同；r2首题部分P0的intent/grade与同轮U5也相同，其余r2 P0未执行，保持未配对。已发生50个控制调用均给合理rag_query/yes，未发生控制解析失败或回退。02/06的P0 intent .98对U5 .95，其余.95相同；没有错误分类或相关性决定。P0最终confidence因预算终态为None，不能用U5全组合confidence冒充legacy CONTROL-only影响。

首轮16个同输入控制调用物理elapsed合计 **185.171s→13.516s**，减少92.70%。这是组件直接证据，不能将P0 180s安全消息与U5正文作全答速度比率，也不能将整体质量变化归因CONTROL。详细逐调用/配对清单见JSON；已有两条legacy预算边界smoke另作独立集成确认。

## Qualification and Stop Record

冻结Missing Baseline分支要求全部候选槽正确完整。本次只有8/16全义务通过，虽确有部分恢复，不能授予整体可用性资格。P0有效TTFT分母为None，既不填180s，也不因此制造永久无法资格的数学障碍；失败来自候选明确错误及未满足义务。

`stop-decision.json`保留56个完整总结果和8个无完整终态槽；Thinking末场已经启动，必须保留其4条物理HTTP及真实成本。停止不把旧P0终态改成成功，也不把未执行槽算失败或0分。当前组合不进入其混合负载/默认资格，CONTROL独立证据另行评估，Step4结论不扩成新门槛。

本报告仅依据原始数据独立审阅；未读其它Agent本轮结论，未改源码/协议/门槛/HEAD，未运行模型或测试。它不证明或排除具体引擎根因；后续跨runtime研究与当前结果分开。
