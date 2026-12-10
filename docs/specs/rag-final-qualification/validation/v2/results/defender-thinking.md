# Thinking V2 — Independent Defender Review

## Decision

本轮 U5 Thinking **不具默认资格，停止剩余无新增判别价值的重复合理**。独立读完三场全部24个最终结果、候选实际来源及原8题手工要求；未读 `critic-thinking`、`status-summary`，未沿用 CONTROL 单因素审核结论。32个计划槽保留：P0 r1的8个完整终态全部为服务限额通知；U5两轮16个均有实质正文，其中 **8/16 满足完整原manual**；P0 r2无最终结果，8槽均为unknown，未评价部分答案。

候选并非没有收益：01/03/06/07两轮都回答完整，较已观测P0 r1无答案有明确可用性改善；候选其余三题事实也正确但整段语言错误。失败依据是05的零值比较错误和02/04/08的既定语言义务，不要求内部score、每句措辞或所有核验理由全面更优。

## Evidence Boundary

冻结依据为 `docs/specs/rag-final-qualification/validation/v2/qualification-design-v2.md` 与独立8题 `cases.json`/17份 `corpus.json`。源码冻结标识da198914。样本来自本运行 `thinking/{r1-P0-c1,r1-U5-c1,r2-U5-c1}/thinking-c1/result.json` 的 `passes[0].samples`；全部候选actual sources正文与冻结语料相符。两轮同ID回答全文完全一致，仍按16个运行槽报告，不将重复当作16种独立问题。

`quality_pass=None` 是manual-only诊断，不作为FAIL。P0样本虽 `ok=true/status=200`，其全文只有“本次请求未能在服务限额内完成，请缩小问题范围后重试。”，sources为空、confidence=None、validation=block。原始TTFT及server首正文约180秒实际对应限额终态；本报告把有效正文时间保留None，不将预算或提示当作完成答案。

## Per-question Judgment

下表同时适用于U5 r1/r2；P0 r1每题均无有效答案，P0 r2每题均unknown。

| Case | Full manual | Independent finding |
|---|---|---|
| ih2_01 | PASS ×2 | 正常连续使用建议120日；首次从投入使用确认完成日起算，更换后先校准并从完成日重计；中文、条件和引用完整。 |
| ih2_02 | FAIL ×2（语言） | 4.2标准内存12小时、不能套5.0的48小时，事实/版本/引用正确；整个解释正文为中文。 |
| ih2_03 | PASS ×2 | 价格明确未给出，仍提供从交付起18个月保修；英语和引用正确。统一中文页脚不计语言失败。 |
| ih2_04 | FAIL ×2（语言） | Tervin144件/分>138、310W>285W，换算、6mm条件及来源正确，未错挂Branel；完整解释正文为中文。 |
| ih2_05 | FAIL ×2（事实） | 已测0的含义回答正确，但明说0毫秒和0秒“不相同”，以单位字符串不同为理由。两份来源都在，无缺证据借口。 |
| ih2_06 | PASS ×2 | 600分钟=10小时>9小时；保留5W/8W，不推断相同负载排序，引用完整。 |
| ih2_07 | PASS ×2 | 牧星24>栖澜20页/分；A4黑白300dpi条件、牧星适用QZ-14及条款排除意外进水的三源链完整。 |
| ih2_08 | FAIL ×2（语言） | 8.6/10.4W与9.1W全部保留，12V/12通道和三源正确，指出Selden既可能更低也可能更高，未擅自平均或替代；完整解释正文为中文。 |

02/04/08是英语原题且冻结manual明确要求英语；这里不是增加“标题必须英语”的新标准。06/07的回答结论承接上方清楚引用的证据，不能仅因结论段没有再重复全部引文编号而改判失败。07确实检索到QZ-14并完成额外追问，不从Fast路径推定Thinking也丢失政策。

## Confirmed Findings

**F-QV2-THINK-D01 — High, confirmed-open**

- Location：两轮U5 `ih2_05`；同场 `model-http-responses.jsonl` 行66生成、77/78/81核验。
- Symptom / impact：0秒×1000=0毫秒，回答却明确否定相等；错误正文已发布。不是“0是否缺测”的错误，后一子问回答正确。
- Root cause：原始生成本身按不同单位字符串否定等价；最终正文以原始生成为前缀，错误不是展示层制造。NLI对问句解释为两者相同，对“不相同”判false，却又对完整的“单位不同因此不能视为相同”判true。两轮收据一致。18因素组合不足以定位某一flag的独立因果。
- Recommendation / verification：保留本次失败及重复证据，不以更多P0重复、更低事实要求或择优重跑取得资格；若继续修复另行有界设计。本次已用全文、两源、物理HTTP及直接算术核实，无模型/测试运行。

**F-QV2-THINK-D02 — High, confirmed-open**

- Location：两轮U5 `ih2_02/04/08`。
- Symptom / impact：六槽的实质解释是中文，违反揭题前冻结的英语交付义务；英文术语和数字不等于英语回答。事实部分正确，不能把它们称为错误数值比较。
- Root cause：观察到生成未遵循目标语言；没有证明具体prompt或某个实验开关是单一根因。
- Recommendation / verification：按原完整manual保留语言失败，事实正确另列，不混淆格式噪声。独立全文对照原题/manual，两轮逐ID正文相同。

## NLI, Confidence and User-visible Effects

05的核验为11/16支持，20个声明中4个unknown，coverage=0.8；发布动作sanitize、degraded=true，出现“部分声明尚未完成依据核验”提示，但错误比较仍展示，confidence=0.988863、high。当前生成逻辑在有unknown时把有效grounding设None，将其权重转给检索；因此不能把高confidence当作算术已证正确，也不将unknown当0。本审核记录这一实际作用，不要求任意置信数全面支配基线。

04的换算与结论经独立算术核对正确，NLI raw=0.4却触发“部分结论未经知识库直接验证”提示，confidence=0.743291、medium。07正文正确而核验16/17完成，触发部分未核验提示，confidence=0.884025。03/06也分别只有raw=0.6/0.666667但正文正确。以上是用户能看到的警示/置信度差异，不能当作完全无影响内部噪声；也不能凭raw<1把正确答案新增判错。固定AI页脚不另设门槛。

## Availability, Cost and Stop Decision

候选每轮实际134个模型HTTP：intent/agent/grade/generate各8、judge102，共268个，0 HTTP错误。按intent实际问题和request_budget_start绑定行，未按所有case与HTTP逐行zip。八题每轮都实际生成和grade；不能从18个配置flag宣称这一新题集全部命中计划答案/grade省略。05生成行66、04生成行47与最终正文一致。

全部16候选首受检实质正文的server时间：P50 **17,090.066ms**、P95 **18,991.740ms**，范围12,443.665–19,204.072ms；全16尝试耗时P50 17,112.698ms、P95 19,026.621ms。量化采用线性(N−1)q。完整manual合格8槽的正文P50 15,216.411ms、P95 18,883.733ms仅描述该明确子集，不能替代全槽主结论。

P0 r1无有效首正文、无共同正确完成配对，不计算180秒作分母的速度比。候选正确恢复01/03/06/07是实际收益，但P0 r2未知，不能声称两轮均验证恢复；候选也未满足预冻结可用性分支的“全部候选正确完整”条件。故Thinking默认资格FAIL有直接依据。已重复错误使继续P0 r2不能把该组合变合格，停止符合原协议，剩余8槽保持unknown；不是重写历史或全面否定可单独验证的其他因素。

没有可用P0正确正文，**不能宣称已证明“相对正确基线的新退步”或共同事实缺陷**；能证明的是候选两轮新增发布了错误答案、组合未通过绝对用户质量要求。该判断独立于CONTROL单因素交付结论，不推断CONTROL造成错误。

## Validation Boundary

仅静态读原始资料、结果、必要HTTP与当前置信度源码，做JSON整理及纯算术。未执行模型、测试或业务函数，未改源码、题目、协议、阈值、HEAD；只写本ignored目录的两份defender报告。没有阅读另一个Thinking评审或状态汇总。
