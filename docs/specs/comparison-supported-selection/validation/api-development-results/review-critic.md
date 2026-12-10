# U4 API Development Critic

## Fast Decision

独立逐题对照冻结 manual、完整实际回答及实际 sources：**Fast 12/12 PASS，实质失败 0、未定 0、新增实质回退 0。** 本报告仅写 ignored 运行目录；未修改 tracked 文件/HEAD，未运行模型或测试。Thinking 独立审阅现已完成，结论见后节。

## Per-case Assessment

| Case | Verdict | Concrete evidence |
|---|---|---|
| cp_unseen_01 | PASS | 两方 85 Pa 完整保留；Ridgehaven 0.52 m³/s→1872 m³/h > Wickmere 1656，功率 210 W > 185 W，英语两属性结论及对应引用齐全，无第三实体/别名。 |
| cp_unseen_02 | PASS | 素湾 810 m³/h→0.225 m³/s < 锦鹭 0.3；120/45 Pa 与各自缺另一压力测量分别保留，明确无法据此比较相同静压。 |
| cp_unseen_03 | PASS | 闻杉 0 m³/s→0 m³/h = 澜岬 0；两方均为 0 Pa，明确关系限于该记录压力，未把零当缺测。 |
| cp_unseen_04 | PASS | 正文/标题/结论为西语；Pembroke 0.41 m³/s→1476 m³/h < Hartwell 1548，两方 65 Pa，引用按实际来源顺序正确；未使用无关第三源。 |
| cp_unseen_05 | PASS | 黛河 0.28 m³/s→1008 m³/h < 玉汀 1296，两方 90 Pa，18/24 个月保修分别引用，额外保修义务完整。 |
| cp_unseen_06 | PASS | Marlowe 1728 m³/h→0.48 m³/s > Fenwick 0.44；110/35 Pa 及双方缺另一压力测量均引用，明确无同压大小结论。 |
| cp_unseen_07 | PASS | 晓潭 0.18 m³/s→648 m³/h < 绛石 720；双方 V3.2、60 Pa，15/30℃分别保留。保留记录值关系且仅否认温压完全相同下/整体性能推断；有可追溯双源引用。 |
| cp_unseen_08 | PASS | Oriel 0.62 m³/s→2232 m³/h > Larchmont 1980，英语与双源引用正确；未编造压力或等同工况。 |
| cp_unseen_09 | PASS | 苇溪两条原值 0.24/0.2 m³/s→864/720 m³/h 与檐川 792 全部保留，分别明确 864>792、720<792；三条 55 Pa 与各自引用齐全，无静默择一、平均或唯一总体结论。 |
| cp_unseen_10 | PASS | 栖桐 0.32 m³/s→1152 m³/h < 衡沙 1440；各自 75 Pa/引用完整，仅对记录压力成立，不外推其他条件/整体优劣。 |
| cp_unseen_11 | PASS | Westhaven 0.26 m³/s→936 m³/h、45 Pa 完整；Norwick 原文未给风量的负证据保留并引用，不能作大小关系；未把 24 V/缺测当流量或零。 |
| cp_unseen_12 | PASS | Alderwick 0.375 m³/s→1350 m³/h = Brackenwell 1350；双方 50 Pa/英语/引用完整，未把记录相等泛化成设备相同。 |

## Actual Input and Publication

实际模型 HTTP 共 6 次，仅 cp01/04/05/07/09/11；按原完整 query 对应物理请求，未将 6 条顺序 zip 到 12 题。六次均 HTTP200、stop、DONE、无 error、reasoning_effort=none；实际 sources 全部进入对应生成 messages，原始生成正文与发布前主体一致。cp02/03/06/08/10/12 为零模型调用的确定性比较回答。所有 12 个 API 槽均 HTTP200，自动 quality_pass 均为 None，人工判定依据为完整义务。

cp01 已交付两属性和 85 Pa，未再把苇溪当 Wickmere 别名。cp04/05 的额外语言/保修义务仍完整；cp09 三份冲突资料全部保留；cp11 正确同时给已知值与缺测说明。9 题实际来源为两份，cp04/05/09 为三份；来源数量不是通过判据。

cp07 输出中可见 `[DERIVED_RECORD_VALUES]`，但真实双源引用、原值换算、版本与温压条件完整，属于展示瑕疵，不自动记为实质回退。固定中文提示属于共同发布提示，不改判英语/西语主体语言。Fast 内部 grounding raw_score/confidence 保持 None、judged=0，且发布未完全核验提示；人工通过不意味着内部 NLI 已完成。

## Scope

证据：`fast/r1-U4-c1/fast-c1/{result.json,model-http-responses.jsonl,model-inputs.jsonl}`；完整逐题结构化裁决见 `review-critic.json`。

这是 12 个已暴露题的一轮开发复验，不是新盲测、24 个独立问题或默认资格，也没有同期配对性能结论。Thinking 按其实际输出独立审阅；本 Fast 结果不替代另一模式。

## Thinking Decision

**Thinking 8/12 实质 PASS、4/12 FAIL，未定0。** 失败为 cp02/cp06 漏明确记录值比较、cp11 相关性误判后预算耗尽、cp12 错误换算及排序。与Fast合计20/24槽通过，只有12个独立已暴露题；U4完整两模式组合不具资格。没有本轮同期P0，不能把所有Thinking问题因果归为selection。

| Case | Verdict | Concrete evidence |
|---|---|---|
| cp_unseen_01 | PASS | Ridgehaven .52 m³/s→1872 m³/h > Wickmere1656；210 W>185 W，双方85 Pa，英语及正确双源引用齐全，无别名。 |
| cp_unseen_02 | FAIL | 原值、810÷3600=.225、120/45 Pa及交叉缺测均正确，但只并列.3和.225，未明确给素湾<锦鹭的已记录值关系；同压无法判断不能替代这一义务。 |
| cp_unseen_03 | PASS | 明确0×3600=0、双方0 Pa、记录值相等；末段明确限定除0 Pa外无数据，未把零或当前同压结论当未知。 |
| cp_unseen_04 | PASS | 西语主体/结论完整，Pembroke .41×3600=1476 < Hartwell1548，两方65 Pa引用正确。首标题含中文“依据原文”并同时给完整西语译名，记非实质格式偏差，不等同漏掉语言义务或中文主体。 |
| cp_unseen_05 | PASS | 黛河.28×3600=1008 < 玉汀1296，两方90 Pa、18/24个月保修及双源完整。 |
| cp_unseen_06 | FAIL | 1728÷3600=.48、Fenwick.44、110/35 Pa及交叉缺测正确，且不能判同压；但缺Marlowe .48>Fenwick .44的明确记录值结论。 |
| cp_unseen_07 | PASS | 晓潭.18×3600=648 < 绛石720；双方V3.2/60 Pa、15/30℃分别保留。否认的是同温等条件下推断，已保留不同温度下记录关系。 |
| cp_unseen_08 | PASS | Oriel .62×3600=2232 > Larchmont1980，英语和双源引用正确，未编造压力或整体优越。 |
| cp_unseen_09 | PASS | 苇溪.24→864与.2→720、檐川792及三条55 Pa齐全，分别给出792<864、792>720，保留无法唯一排序，不静默择一/平均。 |
| cp_unseen_10 | PASS | 栖桐.32×3600=1152 < 衡沙1440，双方75 Pa；结论明确限制该记录压力，双源引用完整。 |
| cp_unseen_11 | FAIL | 仅发布180秒服务限额文案，无用户所需936或Norwick未提供说明。检索已accept并含相关两源，但grade no引向无产出的rewrite；没有生成或NLI。 |
| cp_unseen_12 | FAIL | Alderwick .375×3600误写2700并断言其大于Brackenwell1350；正确为1350=1350。原测量与50 Pa虽然正确，主换算及排序实质错误且已发布。 |

## Thinking Chain and User Impact

实际物理HTTP180：intent12、agent12、grade12、generate11、judge130、rewrite3；按请求budget起点及完整原题归组。11个生成响应均200/stop/DONE，raw主体与最终回答一致，实际kept进入对应生成输入。

cp11 第166行grade完整看到了Westhaven .26 m³/s@45 Pa及Norwick“No airflow rate is specified”，335.358ms返回no。随后第167/168行两次约60秒ReadTimeout，第169行约55.249秒被总预算取消。最终HTTP200只是交付“本次请求未能在服务限额内完成”。原样保留raw first_checked_body=180008.742ms这一安全文案观测；有效质量答案的首正文为None，不把它当180秒成功答案。

cp12 第173行原始生成即2700/错误大于；第178行judge对错误算术判supported=true，第180行judge对最后比较判false且给正确约1350。7项聚合5true/2false→raw_score=.7142857，最终confidence=.8742505/high且错误正文发布。不能把此用户影响解释成内部score差异。

cp01/cp04/cp06存在核验未知并追加部分未核验提示，cp03/cp08/cp09低分影响置信度及警示，均如实保留；不以所有分值都为1作语义通过条件。cp04首标题同时有中文标签和西语译名，主体/结论是西语，记非实质格式偏差。

具体发现 F-U4-API-01/02/03 的完整schema及逐题收据见同目录JSON。新grade相关性复用仅对应cp11，新增Deep完整ComparisonPlan对应cp02/06/12；方案须实施及重新冻结验证，不翻判本次U4。
