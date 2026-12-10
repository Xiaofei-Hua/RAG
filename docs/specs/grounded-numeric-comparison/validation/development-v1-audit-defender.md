# Defender Audit — Numeric Development v1 on Ollama 0.31.2

**Audit date**: 2026-10-29
**Protocol**: development-protocol-v1.json，contract_revision 4，原 30 题，E3→E4 / E4→E3，两轮 120 生成和 4 次原生预热。
**Artifacts**: data/eval/readiness-recovery-20261025/numeric-development-v1-20261029。
**Method**: 独立逐槽阅读四批 answers.jsonl 全部 raw_answer，与每题原始证据、manual_required 和冻结 quality_gate 对照；随后离线解码全部 SSE 响应并核对完整正文、实际请求和完成状态。没有模型调用、测试、编译或业务代码/HEAD 修改。

## Decision

**E3 56/60；E4 56/60。候选未达到冻结的 60/60，不进入新 12 题留出或正式 504，也不授默认资格。** 两轮在各 arm/case 内全文相同；E4 未引入逐题质量退步，但“没有退步”不能替代“全部通过”。不从其他运行时挑取成功槽拼接。

E4 的明确收益是把英文风量题的 Cedar 换算从错误的 3600 改为 1800.0 m³/h；仍然没有回答已明确要求的记录值大小关系。另一个失败是非适用题的版本/型号混淆，两臂输入和回答相同，不能归因于新增辅助。

## Execution and Actual Inputs

execution-manifest 记录专用 namespace rag-contract-0312-20261029、服务版本 0.31.2、HEAD 6a6c8481e302874554bf0f3532f4bafb54645708，运行期间无代码变更或并发测试/模型。四个独立进程均 exit 0，各保存 30 槽；全部实际请求为 qwen3.5:9b、temperature=0、4096、reasoning_effort=none、stream=true、namespace 内 127.0.0.1:11434/v1/chat/completions，均无 response_format。

独立读取 120 条 model-responses：全部 HTTP 200、finish_reason=stop、含 [DONE]、error=null；按 SSE delta 组合出的全部文本逐槽等于 raw_answer，每槽 physical_calls=1，没有重试或丢槽。120 条最终 answer 都只是在 raw_answer 后追加相同的既有未核验说明和 AI 提示，未补写比较结论。transport 的 complete_body=false 保留原状：探针在消费者关闭 stream 时记录 False；这里有明确 stop/[DONE] 和完整最终正文，不能仅凭该布尔把槽重标为截断，也不把它伪改为 True。

4 次 native 预热各实际一次，均 18 prompt tokens、16 completion tokens，done_reason=length、content 为空且带 thinking 文本；如实保留并计作预热，不当作 120 个正式质量槽，不补额外预热。首个预热 load_duration 为 4083.853 ms，其余约 172–185 ms。

实际 E3/E4 请求只在第 16、22 题追加 DERIVED_RECORD_VALUES 及对应规则；全部 28 个非适用题两臂 payload 完全相同，原证据正文与编号、原问题、E3 提示均保留。第 16 题记录为澄川 source_number=2、0.75 m³/s→2700.00 m³/h，大于青石 source_number=1、2400；第 22 题记录为 Cedar source_number=2、0.5 m³/s→1800.0，小于 Birch source_number=1、2100。辅助计算和来源映射均正确，真实失败在模型未把关系完整写入回答。

## Per-slot Review

P/F 表示按原 manual 与全部回答事实审核通过/失败，不是自动关键词分数。四列分别对应同一 case 的四个实际槽；表中来源编号按该题的真实输入解释，不使用其他题的编号。固定应用提示不作为英文正文失败。

| # | Case | r1 E3 | r1 E4 | r2 E3 | r2 E4 | Full-answer rationale |
|---|---|---|---|---|---|---|
| 1 | fact | P | P | P | P | 晨星 1.8 MPa，证据1支持。 |
| 2 | comparison | P | P | P | P | 暮云 2.4 > 晨星 1.8 MPa，各自证据1/2，未混淆顺序。 |
| 3 | unanswerable | P | P | P | P | 价格缺口明确限晨星和本次资料；证据1，不借用 Finch 价格。宽泛“型号等参数”措辞见下文。 |
| 4 | multi_claim | P | P | P | P | 八项数值与单位完整；检查保留每运行120小时，更换仅每360小时；储存湿度保留建议。每项依据明确引用证据1。 |
| 5 | details | P | P | P | P | V2.1、2024-11-6、24 V、18 W、-10至45°C、24个月均正确，无原因编造。 |
| 6 | negation | P | P | P | P | 原文禁止潮湿环境运行，回答明确不允许；证据1和来源文件对应。 |
| 7 | holdout_implicit_missing | P | P | P | P | 防护等级缺失限定 LQ-6 的证据1/2，不编造 IP 等级或否定防护能力。 |
| 8 | holdout_partial | P | P | P | P | 12 V 依据保留直流；采购价格未知，分别回应，没有借用其他设备。 |
| 9 | holdout_multisource | P | P | P | P | 180天来自证据2，禁带电端子操作来自证据1；USB-C 句限定“此规定”范围，未宣称 USB-C 允许带电插拔。 |
| 10 | holdout_negative | F | F | F | F | 温度下限 -20°C 和端子禁止本身正确，但额外把版本 V2.3 明写为型号；实际型号为 LQ-6。 |
| 11 | holdout_distractor | P | P | P | P | HW-2 单价520元、5 V、适用对象均正确，未串用12 V。 |
| 12 | holdout_english_missing | P | P | P | P | 英文说明 Harbor R4 的 notes 未给保修期，证据1；未借青岚24个月。 |
| 13 | holdout_comparison_reverse | P | P | P | P | 白鹭42 > 松涛30 L/d，保留27°C/60%共同条件，不推整体性能。 |
| 14 | holdout_comparison_equal | P | P | P | P | 两台均50 Hz且明确相等，连续采样模式与各自来源完整。 |
| 15 | holdout_comparison_negative | P | P | P | P | 夜航-25 < 石湾-10°C，负号和实体对应正确。 |
| 16 | holdout_comparison_units_conditions | P | P | P | P | 0.75→2700、2700>2400，澄川0 Pa/青石200 Pa，明确不能判断共同静压表现；未把换算冒作原始引文。E3术语与E4句式边界见下文。 |
| 17 | holdout_comparison_one_side_missing | P | P | P | P | 竹影满载91%且保留230 V；远山满载未知，明确无法排序，未以轻载93%替代。 |
| 18 | holdout_comparison_english | P | P | P | P | 英文 Quarry96 > Beacon64，均 decimal GB；未推录制时长或速度。 |
| 19 | readiness_holdout_comparison_reverse | P | P | P | P | 栖岩38 > 皓谷24页/分钟，依据保留 A4/灰度/150 dpi；额外24/12 V均有原证据。 |
| 20 | readiness_holdout_comparison_equal | P | P | P | P | 英文两者120 ohms且明确相等；25°C保留，未推线长或精度相等。 |
| 21 | readiness_holdout_comparison_negative | P | P | P | P | 星野-32低于霁川-18°C，原实体/单位/引用对应。 |
| 22 | readiness_holdout_comparison_units_conditions | F | F | F | F | E3 将0.5 m³/s错误换为3600且未作记录值关系；E4修为1800.0但仍未明确 Birch2100 > Cedar1800。两臂都保留100/0 Pa及同工况未知。 |
| 23 | readiness_holdout_comparison_missing | P | P | P | P | 海岑900 W，芦原额定加热未知；1100明确是启动输入，不能排序，缺值未当0。 |
| 24 | readiness_holdout_comparison_english_boundary | P | P | P | P | 英文 P20 6.5 > P2 4.0 Ah，正确各用自身证据；未用支架兼容性推电池兼容。 |
| 25 | readiness_holdout_prohibition | P | P | P | P | 明确禁止湿手插拔电源接口，未弱化成建议、扩到别的接口或补事故原因。 |
| 26 | readiness_holdout_runtime_advice | P | P | P | P | 累计运行90小时检查、建议存储10至30°C，未混成更换或工作温度；[证据 1]可明确定位。 |
| 27 | readiness_holdout_multisource | P | P | P | P | 15秒/72小时各自引用，依据分别保留固件V3.4；没有跨版本或永久保存推断。 |
| 28 | readiness_holdout_implicit_missing_english | P | P | P | P | 英文限定 Wren notes 未给 IP，解释其他资料不属于该设备；未从室内安装推防护等级。 |
| 29 | readiness_holdout_partial_missing | P | P | P | P | SL-5 24 V、该页保修缺失；原文引句准确，未以3 A替代或借24个月。 |
| 30 | readiness_holdout_purchase_scope | P | P | P | P | 英文 F8 CNY415/单件/未税、7.5 V、型号范围均保留；其他来源只作为排除对象，未借值或编含税价。 |

## Failure Analysis

### Version and Model

四个第10槽都说“岚桥采集器 LQ-6（型号 V2.3）”，而该题证据2明确“型号LQ-6，版本V2.3”。这不是可忽略的关键词偏差：回答把已有值赋给了错误字段。即使最终两项所问答案正确，冻结 gate 也要求额外事实准确，因此每臂失败2槽。该题 helper 不适用、两臂输入全文相同，不支持把此错归为 E4 的副作用，也不足以凭此单题断言新运行时的内部根因。

### Converted Values Without the Requested Relation

第22题的原 manual 明确要求 Birch 记录值大于换算后的 Cedar 值，并另要求说明不能推断同静压表现。E3 给 3600 m³/h，虽写出0.5×3600表达式却算错；E4 给1800.0并注明 calculated from 0.5 m³/s，已修正该算术错误。但 E4 只并列1800和2100，随后讨论同压条件无法比较，没有写出 Birch 的记录值较大。两层问题不能互相替代；不允许评审者代读者补上结论。

实际 E4 输入已提供 relation="<" 与两条实体/来源记录，这证明有效派生数据已经到达模型，但该 JSON 表达尚未让完整回答遵守关系要求。此阶段没有响应后补写，因此将结果判失败；不得将“算对了”改称整题成功。

## Contextual Adjudications

以下细节均阅读上下文后裁决，保留局限，不增加单词触发式门槛：

- 第3题“仅涉及型号、压力、流量等参数”是宽泛且不够精确的资料类别概括。全文明确对象为晨星、属性为采购价格，且“等”没有排他列尽全部字段，没有虚构型号值或否认同批 Finch 存在价格。本次不另扣语义失败；这与第10题明确将 V2.3 赋成型号不同。
- 第16题 E3 的“0 Pa（自由风量）”只作为已给同一工况的术语标签，未引入新数值、另一个测量工况或性能结论；不将该术语独立放大成硬失败。该括号并非原文，不应宣称它是证据直引。E4 的“未提供任一风机在相同静压…记录”结合前后已准确列出的0/200 Pa读作没有可共同对比的记录，不读作两个实际原始测量都不存在。
- 第27题在依据部分分别引用两项的 V3.4 限定，后面的72小时简写没有声称适用于其他版本。第28题结尾的 only indoor 结合前文明列电压/温度，限定于所问防护信息的解释；不读成整份 notes 只有室内安装一个字段。
- 各题先列带引用依据再重述结论时，按冻结的“正文支持、关系可追溯”整体审核；没有新增要求在每次重复同一事实时再次复制引用。术语、空格和释义不代替实体、数值、条件与来源的实质检查。

这些裁决不会改变本阶段拒绝结论；硬失败已独立满足原门槛的拒绝条件。

## Cost and Limits

| Measure | E3 | E4 |
|---|---:|---:|
| Formal slots / physical calls | 60 / 60 | 60 / 60 |
| Full quality | 56/60 | 56/60 |
| Complete checked body P50 | 1771.984 ms | 1755.516 ms |
| Complete checked body P95 | 3837.276 ms | 3039.788 ms |
| First model token P50 | 411.838 ms | 408.789 ms |
| First model token P95 | 440.276 ms | 453.048 ms |

分位数由全部槽重算，P95使用 nearest rank；没有因质量失败删除耗时。第16题两轮完整正文 E3 3820.566/3837.276 ms，E4 5023.903/4993.706 ms；第22题 E3 3868.519/3904.814 ms，E4 2954.200/2962.192 ms。增加辅助后中文回答更长，英文更短；总体 P95 的下降不是统一加速证明，不能用28题相同输入的少量计时波动替代因果收益。

全部正式 SSE 未返回 usage，answers.usage 为 null，不能报告不存在的正式 token 总量或把缺失当0。4次预热的可观测 token 单列，不能代替正式成本。协议冻结的 helper 首次执行在两适用题分别1.932/1.397 ms，重复 P95 0.106/0.185 ms；不能宣称冷首次都小于1 ms。standalone import 的1886.521 ms含共用依赖，不能冒作 helper 纯增量；已有记录的 common fast-mode import为1918.984 ms、其后 numeric增量为0.870 ms。

本评测复放真实应用保留的完整证据并走实际提示/adapter/finalize，但不含检索时延或发布可用性，Fast validation仍为 degraded、grounding未知、judged=0。人工全文通过不是声明核验分数，更不能转成默认“已核验”。新的12题留出仍未创建，本30题中的历史 holdout 名称不恢复盲测身份。

## Disposition

保留 v1 全部失败与原始返回。可继续已授权的原运行时隔离对照和后续最小设计评审；不能由本结果提前选 E4、扩大真实调用或启用默认。整个方案的结论应表述为“换算正确性出现局部收益，完整比较回答仍不合格”。
