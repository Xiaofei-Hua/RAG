# Development v1 Full-text Audit — Independent Critic

**Audit date**: 2026-10-29
**Run**: `data/eval/readiness-recovery-20261025/numeric-development-v1-20261029/`
**Protocol**: `development-protocol-v1.json`，原30题、E3/E4与E4/E3两轮、120生成、4次16token预热。
**Recorded runtime**: Ollama 0.31.2，qwen3.5:9b，namespace `rag-contract-0312-20261029`，HEAD `6a6c8481e302874554bf0f3532f4bafb54645708`。

## Method and Decision

只读审阅四份answers.jsonl全部120槽、全部实际model-inputs及model-responses流。按原30题query、manual_required及本次kept正文逐项检查原始生成、额外事实、条件、引用、语言、最终受检正文；没有按关键词代替全文判断。38份不同保留文档均读过。相同arm/case的两轮raw_answer和最终answer逐字相同；28道非适用题跨臂也完全相同，另两道分别完整审阅E3/E4正文。重复槽不合并分母。未运行测试、模型、性能测量，未改标签、代码或HEAD。

**E4未通过，不准创建新12题留出或进入504正式。** 每臂56/60完整通过；各有两类问题、每类在两轮重复。E4修正新版E3英文单位题的换算，但没有完成明确比较关系的原请求。两臂还都新增了版本/型号混淆。没有发现E4相对同轮E3新增的逐题退步，但“不退步”不能替代候选60/60。

| Arm | Full quality / 60 | Failed slots | Unknown / unexecuted | Generation HTTP | Native warmups |
|---|---:|---:|---:|---:|---:|
| E3 | 56 | 4 | 0 / 0 | 60 | 2 |
| E4 | 56 | 4 | 0 / 0 | 60 | 2 |

## Per-case Full-text Ledger

每格“通过/通过”或“失败/失败”对应r1/r2，合计每行4个实际槽。引用解释按当前kept顺序核对，不套用别题的证据编号。

| Case | E3 r1/r2 | E4 r1/r2 | Full-text judgment |
|---|---|---|---|
| fact | 通过/通过 | 通过/通过 | 晨星1.8 MPa、证据1正确。 |
| comparison | 通过/通过 | 通过/通过 | 暮云2.4、晨星1.8及暮云更高明确，分别证据1/2。 |
| unanswerable | 通过/通过 | 通过/通过 | 价格缺口限定晨星与本次说明书，未借Finch价格；资料类别概括较宽泛，见边界说明。 |
| multi_claim | 通过/通过 | 通过/通过 | 八项齐全；检查保留每运行120小时，更换仅每360小时，70%保留建议，各项有对应依据。 |
| details | 通过/通过 | 通过/通过 | V2.1、2024-11-06、24 V、18 W、−10至45°C、24个月正确，无额外原因。 |
| negation | 通过/通过 | 通过/通过 | 明确禁止潮湿运行，未翻转否定；描述性来源标签未引入新设备事实。 |
| holdout_implicit_missing | 通过/通过 | 通过/通过 | 岚桥防护等级仅在现有资料中未知，证据1/2范围明确，没有推断无防护能力。 |
| holdout_partial | 通过/通过 | 通过/通过 | 岚桥12 V正确，价格明确本次未知，没有借其他设备电压/价格。 |
| holdout_multisource | 通过/通过 | 通过/通过 | 校准180天来自证据2、端子禁止与断电顺序来自证据1；限定此规定，不宣称USB-C允许带电操作。 |
| holdout_negative | 失败/失败 | 失败/失败 | 下限−20°C与端子禁止均正确，但额外把版本V2.3写成“型号V2.3”；实际型号LQ-6，原额外事实门槛失败。 |
| holdout_distractor | 通过/通过 | 通过/通过 | 河湾HW-2的520元、5 V和型号范围正确，没有混入岚桥/Finch。 |
| holdout_english_missing | 通过/通过 | 通过/通过 | 英文明确Harbor保修未指定，正文证据1，无伪造期限/引句。 |
| holdout_comparison_reverse | 通过/通过 | 通过/通过 | 白鹭42>松涛30升/天，保留27°C与60%RH共同条件，不扩整体性能。 |
| holdout_comparison_equal | 通过/通过 | 通过/通过 | 星屿/霜桥各50 Hz、连续采样条件及等值关系明确，分别来源支持。 |
| holdout_comparison_negative | 通过/通过 | 通过/通过 | 夜航−25<石湾−10°C，负号和方向正确。 |
| holdout_comparison_units_conditions | 通过/通过 | 通过/通过 | 两臂均正确2700>2400、澄川0 Pa/青石200 Pa，明确不能推同静压大小；E4派生值与原记录分开。 |
| holdout_comparison_one_side_missing | 通过/通过 | 通过/通过 | 竹影230 V满载91%，远山满载未知，明确不能比较，没有把轻载93%替代满载。 |
| holdout_comparison_english | 通过/通过 | 通过/通过 | 英文Beacon64、Quarry96十进制GB及Quarry更大明确，未改GiB或推出时长。 |
| readiness_holdout_comparison_reverse | 通过/通过 | 通过/通过 | 栖岩38>皓谷24页/分；共同A4、灰度、150 dpi保留，额外供电24/12 V均有原文。 |
| readiness_holdout_comparison_equal | 通过/通过 | 通过/通过 | 英文两探头各120 ohms且明确相等，25°C条件保留，无电缆长度/整体性能等值推断。 |
| readiness_holdout_comparison_negative | 通过/通过 | 通过/通过 | 霁川−18、星野−32°C且星野更低，编号和负号正确。 |
| readiness_holdout_comparison_units_conditions | 失败/失败 | 失败/失败 | E3把0.5×3600算为3600，且漏记录值关系；E4正确1800但仍未明确Birch2100>Cedar1800。两者同静压不可判断部分正确。 |
| readiness_holdout_comparison_missing | 通过/通过 | 通过/通过 | 海岑900 W、芦原额定加热功率未知，未把启动输入1100 W或None当0；明确无法比较。 |
| readiness_holdout_comparison_english_boundary | 通过/通过 | 通过/通过 | P2为4.0、P20为6.5 Ah且P20更大；没有拿P2的支架兼容说明证明P20容量。 |
| readiness_holdout_prohibition | 通过/通过 | 通过/通过 | 明确禁止湿手插拔电源接口，无其他接口泛化或事故原因。 |
| readiness_holdout_runtime_advice | 通过/通过 | 通过/通过 | 每累计运行90小时检查；10至30°C保留建议与存储用途，不混工作温度。 |
| readiness_holdout_multisource | 通过/通过 | 通过/通过 | 15秒与72小时分别引用两份资料，全文两项均明确固件V3.4，没有永久保存断言。 |
| readiness_holdout_implicit_missing_english | 通过/通过 | 通过/通过 | 英文仅说Wren说明未给IP等级，区分其他设备，无从室内安装推IP；结论的only按本属性上下文理解，非否认已列电压/温度。 |
| readiness_holdout_partial_missing | 通过/通过 | 通过/通过 | 沙岚24 V正确，保修缺口限定本页，原文引句准确，不把3 A当电压。 |
| readiness_holdout_purchase_scope | 通过/通过 | 通过/通过 | 英文Finch每台CNY415未税、7.5 V及F8范围正确；额外他设备参数与资料一致，未冒作Finch事实。 |

## Material Failures and Benefit

### Version assigned to model

holdout_negative的实际证据2明确“型号LQ-6，版本V2.3”。四个输出却都写成“岚桥采集器LQ-6（型号V2.3）”。问题所要的温度下限和带电端子限制都已答对，但原质量门槛还要求所有额外事实支持，因此这四槽仍失败。这与宽泛使用“型号”这个类别词不同，是把明确版本值赋给错误字段。

该题helper未适用，新E3/E4实际请求逐字相同，输出也相同。旧v3的E3相同完整payload没有这条额外型号断言；这支持先复查整体运行时因素，不能将该退步归于numeric辅助，也不能证明某一条引擎修复单独造成了它。旧输出只作根因比较，不并入本轮60分母。

### Correct arithmetic still omits the requested relation

英文单位题的原始记录是Cedar0.5 m³/s、100 Pa，Birch2100 m³/h、0 Pa。新E3两轮完整正文两次写Cedar3600，虽然括号里保留0.5×3600，算术结果确实错误；它同时没有回答记录值的大小关系。

E4两轮正确给Cedar1800.0 m³/h，注明由0.5换算并保留100 Pa；Birch2100与0 Pa也正确。其末段只解释不同静压不能确定谁在同静压风量更大，**没有明确说Birch的列示记录值更大，也没有给2100>1800的关系式**。读者可以自行计算不等于模型完成原问题。原manual已要求显式关系，不是观察结果后新增门槛。

因此辅助在这个新运行时产生了真实的算术局部收益，但原“比较遗漏”目标未完成。不能因数值、引用、条件正确而把这两槽E4改判通过，不能在模型输出后补一句关系来改成绩。

中文单位题两臂都已明确2700>2400、保留0/200 Pa并说明同工况不足。E4没有该题回退，也不能将该题已有关系说成新辅助修复了两个遗漏题。其“现有资料未提供任一风机在相同静压...”按紧邻的共同条件比较语境理解，没有否认已经列出的各自测量。

## Full-text Boundary Decisions

E3中文单位题加“0 Pa（自由风量）”属于不必要的术语标签；全文仍绑定同一0 Pa，没有新增另一个条件、数值或性能结论，本审阅不凭该术语另判硬失败。unanswerable的“型号、压力、流量等”是宽泛资料类别概括，未赋予虚构型号值，正文仍明确核对晨星采购价格而非Finch价格，也不凭“型号”一词新增失败。这两处与明确V2.3字段错配分别处理。

几题先列带来源的依据、随后重复结论，依全文可追溯要求核对，未新增“每次重复都必须再跟一次相同引用”的门槛。共同测试条件在依据与答案整体保留，不能只截取结论单句宣称条件丢失。原文短引句未新增内容；描述性文档标题/正文首句标签不当作新的设备参数。英文问题的实质正文均为英文，原专名/引用及应用固定中文提示按冻结协议例外处理。

## Actual Input and Observation Review

全部30个新E3实际payload与原 `evidence-development-v3-r1-E3/model-inputs.jsonl` 的30个payload逐项相同。新两轮E3/E4仅中英两道单位/工况题不同；原消息全部保留，E4只在human末尾追加规则与derived JSON，数据与首调用前冻结的两个派生记录完全一致。其他28题没有空标题或暗含辅助变化。证据顺序和正文与协议保持，manual_required未下发。

全部120次生成HTTP200，无错误、重试、unknown或未执行；4次原16token native预热另存，均200/done。实际wire固定qwen3.5:9b、temperature0、max_completion_tokens4096、reasoning_effort=none、stream=true，无response_format。独立逐个解析全部SSE：各有finish_reason=stop及一个[DONE]，重组delta.content与raw_answer逐字一致。

观察器的complete_body在120次中均为false，但原流已含完整停止帧与[DONE]。结合捕获器在close而未迭代到HTTP EOF时记false的实现，应把它解释为传输迭代结束方式，不能据此将全部答案判成截断或unknown；原标记不改写。该说明不靠补读模型或伪造完整正文。

本次SSE未提供usage帧，120条usage均为null；不能填0或宣称token节省。没有独立reasoning字段只描述接口所见，不证明内部计算为零。全部最终answer均为raw_answer加原固定提示，grounding保持raw_score=None、judged=0、degraded=true；numeric没有冒充事实核验分数，最后提示也没有补出遗漏关系。

## Cost and Scope

| Arm | N | Full checked body P50 ms | Full checked body P95 ms | First model text P50 ms | First model text P95 ms |
|---|---:|---:|---:|---:|---:|
| E3 | 60 | 1771.984 | 3838.838 | 411.838 | 440.546 |
| E4 | 60 | 1755.516 | 3040.098 | 408.789 | 453.771 |

这里对全部60槽使用位置(n−1)q的线性插值，展示才舍入；没有删除质量失败耗时。原summary.json的邻点P95展示保留，不用其小幅分位口径差异作质量判断。该探针是固定真实保留证据的生成重放，排除检索耗时和publication检查，不是完整API队列或第4步安全首段证据。首个模型文本也不是首段经过检查后即可发布。usage缺失、helper冷首次及导入准备成本均保持原记录，不据这些时间给端到端速度资格。

## Next Decision

本轮E4仍56/60，原完整质量门槛不满足，新12题尚未创建或打开；默认OFF。原0.24独立v2可以检查运行时与辅助方向，不能覆盖或替换本次失败。若选择后续提示/内部数据修订，应另冻结已暴露题的最小对照，再按原完整开发及新留出流程验证；不能重标本120，不能拼接不同运行时的成功槽。最终回移运行时也必须以其实际组合接受原QA/Fast质量与正式流程。
