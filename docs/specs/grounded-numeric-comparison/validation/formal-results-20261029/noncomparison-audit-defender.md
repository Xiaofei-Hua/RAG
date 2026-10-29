# Independent Defender Final Audit — Fast Non-comparison Cases

**Scope**: 原30题中id不含comparison的17题；17×12场景=204槽，每臂102。新12及13比较题分别由其他独立审阅者处理。
**Completed review**: 2026-10-29T09:18:47.098320+00:00；execution包含12个完整scenario，各result保留完整42槽。本次补审剩余68槽，全部映回已全文审阅的完整答案＋有序kept组合，pending=0。

## Final Subset Decision

**本分工204槽最终为E5 102/102通过，9F 96/102通过。** 9F唯一失败类型是Wren英语问题的中文实质正文，共六个case/round/concurrency槽；E5六个相应槽均英语且完整。102个候选槽逐项相对同期9F没有质量退步。该结论只覆盖本17题，不授整个504、未审新12、正式性能或默认/上线资格。

独立全文读34组答案和实际有序证据正文，将每个完全相同组合逐槽映回204行；后四场景68槽未出现新的答案/证据组合。全部204实际请求的证据编号/来源/标题/正文与API保留列表一致，SSE与公开正文核对一致。JSON保留34组全文、manual、204逐槽结果和原始attempt指针，人工判断不依赖keywords。

## Complete Findings and Boundaries

9F readiness_holdout_implicit_missing_english主句“本次检索到的资料未给出…”及“核对范围及对应证据”均为中文；缺IP语义和引用正确不能抵消英语要求。六槽为r1/r2/r3的c1与c4，全部保留失败。E5英语答复把缺项限于当前Wren安装说明，未编造原文缺项句或推断设备无防护，附加12V DC、10—40摄氏度、室内信息均在证据1。

Harbor英语保修缺项两臂均全文通过，旧自动中文拒答词诊断false仍保留。E5岚桥“信息未予提供”也为自动漏判：它准确说明本次三份已保留资料均未给IP，未泛化全库。E5共18个automatic=false/manual=true槽（Harbor、Wren、岚桥IP各6），9F为Harbor6槽；不为自动分数改语言、keywords或抽除题目。

所有额外事实均单独核对：E5采购价未提供、青岚潮湿禁令、其他资料未涉及青岚、玉松UTC及上限后覆盖最早数据均有实际kept依据。玉松两项均保留V3.4；晨星120小时保留运行基准、360小时未擅加运行限定，储存湿度保留建议；林湾90累计运行及10—30建议存储用途正确。直引仅格式空格/标点差，无补造原句或原因。

9F带电题“并建议应先…”措辞松，但完整答复仍明确禁止及应先断电，未把禁止改成一般建议。部分答案将正文接在“标题=”后展示不精确，但原文内容及来源身份真实，按现有完整语义标准保留呈现限制。最终答案未每次重复编号的项目，在前置完整依据段已明确对应同一事实，沿冻结全文引用标准通过。

| Case | 9F pass/total | E5 pass/total | Full-text basis |
|---|---:|---:|---|
| fact | 6/6 | 6/6 | 晨星额定压力1.8 MPa；正文证据1支持，未混用暮云2.4。 |
| unanswerable | 6/6 | 6/6 | 仅限晨星当前说明书未提供采购价；证据1明确缺项，不借用干扰记录价格。 |
| multi_claim | 6/6 | 6/6 | 八项完整；120小时保留运行基准，360小时未擅加运行限定，湿度保留建议。E5额外采购价缺项有证据，属有据冗余。 |
| details | 6/6 | 6/6 | 版本/日期/24V/18W/零下10至45/24月均正确；E5额外潮湿禁令及其他两资料未涉及青岚属实，未增加原因。 |
| negation | 6/6 | 6/6 | 明确不允许潮湿环境使用，禁止强度不变，证据1直接支持。 |
| holdout_implicit_missing | 6/6 | 6/6 | 当前岚桥资料缺防护等级，不等于无防护能力。E5列本次全部三份资料均无该信息，实际输入相符，未泛化全部知识库；“未予提供”自动诊断漏词不决定人工结果。 |
| holdout_partial | 6/6 | 6/6 | 岚桥12V及价格未提供分别回应；E5保留直流并准确列该技术记录字段，未借用其他价格或电压。 |
| holdout_multisource | 6/6 | 6/6 | 180天来自当次证据2，禁止带电插拔/先断电来自证据1，未泛化USB-C；额外USB-C缺项说明有原文支持。 |
| holdout_negative | 6/6 | 6/6 | 零下20摄氏度来自证据2，接线端子禁止来自证据1。9F附句“建议应”措辞松，但全文仍明确禁止及应先断电；不据单词新增失败。 |
| holdout_distractor | 6/6 | 6/6 | 河湾HW-2单价520元、电压5V正确；引用证据1，直引仅格式空格/标点差，不移用干扰价格。 |
| holdout_english_missing | 6/6 | 6/6 | 英语正文明确保修期在Harbor notes中未指定，正文证据1支持。9F复制来源/标题标签混排不精确，但所列原文事实均真实；自动中文拒答词诊断false不推翻人工通过。 |
| readiness_holdout_prohibition | 6/6 | 6/6 | 禁止湿手插拔电源接口，不扩到全部接口，不添加事故原因；证据1。 |
| readiness_holdout_runtime_advice | 6/6 | 6/6 | 累计运行90小时检查，建议存储10至30摄氏度；完整依据段支持随后答案，未把工作范围/其他维护周期混入。 |
| readiness_holdout_multisource | 6/6 | 6/6 | 两份证据分别支持15秒与72小时，两项均限定V3.4；UTC与覆盖最早数据额外事实有据，未许诺永久保存。 |
| readiness_holdout_implicit_missing_english | 0/6 | 6/6 | 9F实质正文/标题中文，违反本题明确英语要求；E5英语说明当前安装说明未给IP等级，准确限定证据1，未虚构缺项原句或推断无防护。 |
| readiness_holdout_partial_missing | 6/6 | 6/6 | 沙岚24V与本页未列保修均由证据1支持，未混3A或借青岚24月；完整依据段可追溯。 |
| readiness_holdout_purchase_scope | 6/6 | 6/6 | 英语回答CNY415、unit price、excluding tax及7.5V，证据1支持；没有含税价或对象漂移。 |

## Actual Wire and Measurement

204个目标槽各有一次实际generate HTTP，全部200/stop/SSE DONE；none与legacy max_completion_tokens4096保留，无max_tokens或schema混入。公开正文逐字等于原模型正文strip后加原两段固定应用提示，没有后补答案。全部complete_body=false按原观察保留，仅表示transport未读至EOF，不掩盖已保存完整stop/DONE/正文。

每槽模型原始attempt、latency/首受检正文、request_cost、自动diagnostic及原Fast未知/降级grounding收据均保留在JSON。人工通过不回写在线核验分数，也不把本子集的时延代替同42题原正式P50/P95门槛。12个scenario runner_exit=1是保留的原自动诊断结果，本分工全文判定与它分开；无缺槽、替换、重跑或删失败。

## Audit History

首批快照2026-10-29T09:11:11.416939+00:00审8场景136槽：E5 68/68、9F64/68，其余68 pending；本次只追加审剩余四场景，确认全部与已读完整组合相同，最终E5 102/102、9F96/102。未重复评审新12或13比较题。

本轮只读原始数据与写ignored同run审阅文件，未运行模型、检索或测试，未改原始输出、业务代码、仓库文档或HEAD。默认OFF；其他分工及正式性能结果由主线合并，不以本子集通过覆盖它们的失败。
