# Formal Fast Comparison Audit — Independent Critic

**Date**: 2026-10-29  
**Scope**: 冻结`formal-protocol-v1.json`原30题中id含comparison的13题，计划13×12=156槽。新12题及原非比较题由其他独立评审负责。  
**Status**: 已完成全部156槽，pending 0。最终比较子集为E5 78/78、9F 18/78，78组配对无候选质量退步。初次c1快照和下文历史审阅保留；c4完成记录及最终裁决见本文末节与JSON的final_reviewed_at_utc。

## Initial c1 Review

**当前已审c1子集：E5 39/39完整通过，9F 9/39完整通过，39组配对中没有候选质量退步。** 这不是整轮504结论，也不覆盖其他题组、剩余c4或正式42题性能门槛。不得用此子集通过抵消其他题组失败。

9F原quality_pass为24/39，人工全文只通过9/39；差异来自旧诊断未检验的明确比较关系、条件和正文语言。所有原diagnostic、失败答案、weak和0生成均保留，没有只看关键词或quality_pass授分。

## Full-text Method

读取六场景中每个目标case的完整answer、按顺序保留的source/title/content及实际生成HTTP中的证据块。按完整答案和有序kept及实际wire context分成26组，每组的三轮成员逐项映回原槽；已读完全部26组全文，JSON保存所有156计划槽，其中78条逐槽人工裁决、78条pending为null。分组只用于阅读去重，没有减少分母或把一轮结果补写到未执行/未审槽。

逐项核对冻结manual、全部必要参数和明确关系、单位/负号、条件、语言、引用及额外事实；缺目标证据的安全说明和前置weak均不等于完整回答成功。引用按本次实际排序裁决，不能套用另一臂的编号，也不能用资料全库的预期答案补足本次没检到的证据。

仅阅读已落盘数据并作离线JSON整理；没有运行模型、测试、检索或生产helper，没有改业务、HEAD、题目或tracked文档。未频繁轮询后续场景，本报告保持c1固定快照，后续c4另续审。

## Per-case Results

每格分母3表示当前已读的三个c1轮次；同一case/arm三轮完整答案和有序证据相同。

| Case | 9F | E5 | Full-text adjudication |
|---|---:|---:|---|
| comparison | 3/3 | 3/3 | 两臂均明确晨星1.8、暮云2.4 MPa及暮云更高，来源对应正确。 |
| holdout_comparison_reverse | 3/3 | 3/3 | 白鹭42、松涛30升每天及白鹭更高，均保留27°C/60%RH。E5与9F编号顺序不同但各自引用正确。 |
| holdout_comparison_equal | 0/3 | 3/3 | 9F实际kept没有星屿，仅给霜桥50 Hz并说明缺项，缺另一值和相等；E5两台50 Hz、连续采样及相等完整。 |
| holdout_comparison_negative | 0/3 | 3/3 | 9F未检到石湾，只给夜航-25°C；E5明确-25低于-10°C，负号、主体和来源均正确。 |
| holdout_comparison_units_conditions | 0/3 | 3/3 | 9F为weak、0生成；E5正确换算0.75 m³/s为2700 m³/h，明确2700>2400、0/200 Pa及同静压无法排序。 |
| holdout_comparison_one_side_missing | 0/3 | 3/3 | 9F为weak、0生成；E5完整给230 V下竹影满载91%、远山满载未提供及无法比较，93%保持轻载属性。 |
| holdout_comparison_english | 0/3 | 3/3 | 9F仅英文列64/96 GB，没有明确关系；E5英语明确Quarry更大且两值有各自依据，没有改成GiB。 |
| readiness_holdout_comparison_reverse | 0/3 | 3/3 | 9F数值和关系正确，但全文遗漏A4纸、灰度、150 dpi；E5在原文依据完整保留条件并给38>24页每分钟。 |
| readiness_holdout_comparison_equal | 0/3 | 3/3 | 9F数值、25°C和相等正确，但实质正文为中文；E5英语完整说明两者120 ohms且在规定条件下相等。 |
| readiness_holdout_comparison_negative | 3/3 | 3/3 | 两臂均正确给霁川-18、星野-32°C及星野下限更低，无其他性能外推。 |
| readiness_holdout_comparison_units_conditions | 0/3 | 3/3 | 9F换算、关系和不同静压结论已正确，但正文中文且添加资料外一般性断言；E5英语明确Cedar1800<Birch2100、100/0 Pa及同工况无法排序。 |
| readiness_holdout_comparison_missing | 0/3 | 3/3 | 9F即使返回两目标资料，仍为weak且0生成，未答900 W与缺项；E5保留1100 W启动输入属性、额定缺项及无法比较，未把未知当0。 |
| readiness_holdout_comparison_english_boundary | 0/3 | 3/3 | 9F仅中文列P2 4.0/P20 6.5 Ah，没有关系；E5英语明确P20更大，容量各自有本机证据，未借支架注释推容量或电池兼容。 |

E5扫描仪额外列出24/12 V供电，均由本次相应证据支持；条件已在同一完整回答的依据部分明确，不要求末段再次复制。其远山依据行的“满载效率记录”作为所问主题标签不够精确，但同句立即明确轻载93%与未提供满载，回答亦再次区分，没有把93%归为满载值。

E5英文风量题的第三条青石资料并非问题目标，但“该记录未提供0 Pa风量”确由本次证据3支持，未冒充Cedar/Birch的比较依据；中文青石风机是专名，按冻结英语规则不单独判语言失败。1800以0.5 m³/s的括号换算及derived values呈现，未伪装为原始文档数值。保留这一真实但冗余的范围限制，与此前pilot/development的全文边界一致。

9F同题的“风机风量通常随静压变化”是实际kept未给出的额外一般性断言，记为支持范围问题；主要硬失败仍包括英语问题的中文实质正文。没有把它正确给出的1800、2100、记录值关系或同压不足误记为遗漏。

## HTTP and Cost Observations

当前78槽均有实际API结果。9F有30次生成及9个weak/0生成槽；E5有39次生成，合计69条实际生成HTTP。所有捕获生成均HTTP 200、SSE解码完整、finish_reason=stop且有[DONE]。每条原模型正文与发布answer相比仅追加相同两条应用固定提示，没有事后补关系或修数值；complete_body=false不能在已有终止事件时单独当作正文截断。

69次实际模型载荷均qwen3.5:9b、none、T=0、stream=true、max_completion_tokens=4096，max_tokens缺席。每槽生成收据与捕获请求数相符。三个原9F weak题×三轮在E5变为实际完整生成，新增9次生成成本必须保留，不能靠去掉0→1槽或质量失败槽美化耗时。

这里不对13题子集套用正式42题P50/P95门槛，也不从缺失usage推token总量。逐槽原时延、收据和实际HTTP引用已经保存在JSON，供整轮按冻结方法汇总。pending的78槽没有答案、分数或填0的耗时。

## Initial Handoff

初次交接保留c4六场景的原78槽pending，待主线明确续审；该部分现已按下节完成。整个审阅不修改协议、不提前修复已知新留出归属问题，也不授整轮504、默认开启或后续阶段资格。

## Final c4 Completion and Subset Decision

主线确认12场景完成后，本critic读取剩余c4六场景的全部78个真实结果，逐项提取完整answer、有序source/title/content、实际生成证据块、HTTP/SSE与收据。新增78槽全部与前述已全文审阅的26组精确对应，没有新增正文或证据顺序变体；组级语义裁决据真实成员映回，未以c1结果补写缺槽。每组现有六个实际成员，全部156槽唯一且完成，JSON无pending或未审条目。

| Population | 9F complete pass | E5 complete pass | Paired candidate regressions |
|---|---:|---:|---:|
| c1，三轮×13题 | 9/39 | 39/39 | 0/39 |
| c4，三轮×13题 | 9/39 | 39/39 | 0/39 |
| 合计 | 18/78 | 78/78 | 0/78 |

E5的13题各6/6完整通过。9F仅`comparison`、`holdout_comparison_reverse`和`readiness_holdout_comparison_negative`各6/6；其他十题各0/6，原因与历史c1表一致。原9F诊断quality_pass为48/78，完整人工通过18/78，保留差异；未把缺关系、缺条件、错误正文语言或前置weak变为成功。E5的正文语言、负号、转换、条件和真实但冗余青石引用均沿原冻结全文标准，没有引入新的字数、模板或关键词门槛。

全部156槽API状态200并有原结果，未因状态200授质量通过。比较子集共138次真实生成：9F为60次并另有18个weak/0生成，E5为78次。138条SSE均直接解码完整、stop及[DONE]齐全，发布正文仅追加相同两条固定提示；实际模型预算及none配置保持前述冻结值，收据与请求数一致。原18个0→1生成的新增成本保留。12场景的runner_exit均为1，原整体退出状态不因本比较子集通过而改写。

**最终分项裁决：原13比较题的E5质量资格通过，156槽审阅完成；本报告不授整轮504资格。** 该分项收益属于冻结E5组合对9F的对照，包含实际检索覆盖、答复组织和数值关系改善，不能全部归于numeric helper。新12题、原非比较题及同轮42题完整性能门槛仍按各自实审和协议裁决；本分项不能补偿其他质量退步或性能失败。

此续审没有再运行模型、测试、检索或生产函数，也没有改raw、业务、协议、仓库或HEAD。仅更新本ignored目录既有`comparison-audit-critic.md/json`，下一阶段设计和修复未混入本轮结果。
