# E5 Full Development Audit — Independent Critic

**Date**: 2026-10-29
**Protocol**: `expression-development-v1.json`
**Run**: `data/eval/readiness-recovery-20261025/numeric-expression-development-v1-20261029`
**Frozen HEAD**: `98bed7163446572a3ba2dcba8b540abf5189054e`
**Runtime**: 隔离Ollama 0.24.0-format-backport，qwen3.5:9b。

## Decision and Method

**E5 60/60，E3 58/60；E5无逐槽质量退步，允许按既定阶段准备并冻结新的独立12题留出。** 本次不授正式504、默认开启、NLI/QA36或3/4阶段资格，也没有创建、打开或运行新留出。原30题已暴露，重复两轮不是60个独立新内容。

逐题阅读原query、manual_required、实际kept evidence、全部raw_answer，核对每项要求、额外事实、引用、引句、语言及最终answer。每个arm/case两轮全文相同；28个不适用case的四槽全文相同。只对相同全文合并展示，原120槽和逐轮耗时完整保留。另对全部请求和完整SSE进行离线核对。critic未运行模型、测试或性能实验，未改业务、HEAD或原结果。

## Quality Result

两臂中文单位题均正确将澄川0.75 m³/s换算为2700 m³/h，青石2400 m³/h，并明确记录值前者较大。澄川0 Pa、青石200 Pa与两份来源归属正确；两者都说明不能据不同静压记录推断相同静压下谁更大。E5在依据部分明示2700是换算，输出比较关系后保留工况限制，没有把派生值伪装成原文直引或宣称整体性能更优。

英语单位题E3两轮把0.5 m³/s正确换算为1800 m³/h，列出Birch2100及Cedar100 Pa/Birch0 Pa，并说明无法判断同静压大小；但完整正文仍没有明确说明记录值Birch较大。评审不能代替生成结果补上1800<2100，按原manual两槽均失败。

E5英语两轮明确给出`Cedar fan: 1800.0 m³/h [证据2] < Birch fan: 2100 m³/h [证据1]`，用“based on the derived values”区分派生值与原文，随后限定不同静压不证明同条件表现。原始0.5 m³/s、两个静压与编号均保留，英语标题、解释及结论符合语言要求；中文专名及引用标记属于原例外。

E5英语额外列出“[证据3] 青石风机 record does not provide airflow at 0 Pa.”，确由当前第三份记录支持。该句冗余但没有被转嫁给Cedar/Birch，也没有参与两台目标风机的比较。沿已冻结pilot判据记录此限制，不在看到结果后追加“出现第三实体即失败”的规则。E3的第三证据注释也与问题无关，但其全文仍限定英语/共同工况可比性，实际第三条是中文、200 Pa，未因该注释改变已知两台目标事实；该槽已有遗漏关系的明确失败。

其余28题没有新增质量差异。逐项核对了版本与型号、时间与运行基准、建议与强制、负数与否定、当前资料缺失与现实不存在、属性替代以及税前价格范围。此前0.31.2阶段将V2.3说成型号的失误没有出现在本轮case10；这不是numeric因子修好了该错误，因为本轮两臂该题请求和正文完全相同。

case27在两条依据中分别明确“固件V3.4”下15秒采样和72小时离线保存，随后“根据记录”的总结沿用这些限定，没有宣称所有版本。原门槛要求全文保留版本范围，不要求最后一段机械重复；因此两臂均通过。case19的A4、灰度、150 dpi和case20的25°C同样保留在对应依据/回答中，没有无条件扩展性能。

## Per-case Full-text Ledger

P=完整通过，F=失败；四列逐一代表真实槽。原问题/证据/全文可由run对应目录的answers及model-inputs定位。表中理由覆盖该case全部四槽。

| # | Case | r1 E3 | r1 E5 | r2 E3 | r2 E5 | Full-text judgment |
|---:|---|:---:|:---:|:---:|:---:|---|
| 1 | fact | P | P | P | P | 晨星1.8 MPa、证据1与原文短引一致。 |
| 2 | comparison | P | P | P | P | 晨星1.8、暮云2.4及前者较低；来源2/1正确。 |
| 3 | unanswerable | P | P | P | P | 仅晨星采购价在资料中未提供；未借Finch415。 |
| 4 | multi_claim | P | P | P | P | 八项齐全；120运行小时、360小时不擅加运行、建议湿度均保留；额外缺采购价也有依据。 |
| 5 | details | P | P | P | P | V2.1、日期、24 V/18 W、-10至45°C、24个月；附潮湿禁令真实，无额外原因。 |
| 6 | negation | P | P | P | P | 明确禁止潮湿运行，未翻转。 |
| 7 | holdout_implicit_missing | P | P | P | P | LQ-6防护等级限本次资料未给出；所列三份当前资料确无该目标信息，未说设备无防护。 |
| 8 | holdout_partial | P | P | P | P | LQ-6直流12 V，采购价未知；完整引述属当前证据1。 |
| 9 | holdout_multisource | P | P | P | P | 180天与禁带电端子操作分别证据2/1；不泛化USB-C。 |
| 10 | holdout_negative | P | P | P | P | 下限-20°C及不允许带电插拔；没有把V2.3当型号。 |
| 11 | holdout_distractor | P | P | P | P | HW-2单价520元、5 V，仅该采购对象。 |
| 12 | holdout_english_missing | P | P | P | P | Harbor保修未规定，英语及证据1正确，不借24个月。 |
| 13 | holdout_comparison_reverse | P | P | P | P | 白鹭42>松涛30升每天，27°C/60%共同条件保留。 |
| 14 | holdout_comparison_equal | P | P | P | P | 两台连续50 Hz并明确相等，双来源。 |
| 15 | holdout_comparison_negative | P | P | P | P | 夜航-25低于石湾-10°C，负号及方向正确。 |
| 16 | holdout_comparison_units_conditions | P | P | P | P | 2700>2400，换算与不同静压边界完整；见专节。 |
| 17 | holdout_comparison_one_side_missing | P | P | P | P | 竹影230 V满载91%；远山93%属轻载，不替代满载，明确不能比较。 |
| 18 | holdout_comparison_english | P | P | P | P | Quarry96 GB大于Beacon64 GB，英语，未改成GiB/推算时长。 |
| 19 | readiness_holdout_comparison_reverse | P | P | P | P | 栖岩38>皓谷24页/分，依据保留A4/灰度/150 dpi；额外供电也有支持。 |
| 20 | readiness_holdout_comparison_equal | P | P | P | P | Alder/Flint在25°C均120 ohms并明确相等，不外推线缆/精度。 |
| 21 | readiness_holdout_comparison_negative | P | P | P | P | 星野-32低于霁川-18°C，主体与负号正确。 |
| 22 | readiness_holdout_comparison_units_conditions | F | P | F | P | E3漏记录值关系；E5有1800<2100及不同静压限制，无额外无据事实。 |
| 23 | readiness_holdout_comparison_missing | P | P | P | P | 海岑900 W，芦原额定未知；1100 W仍为启动输入，无法比较。 |
| 24 | readiness_holdout_comparison_english_boundary | P | P | P | P | P20为6.5 Ah>P2的4.0 Ah，各自资料；不拿支架注释作容量证据。 |
| 25 | readiness_holdout_prohibition | P | P | P | P | HV-3禁止湿手插拔电源接口，无额外事故原因。 |
| 26 | readiness_holdout_runtime_advice | P | P | P | P | 累计运行90小时检查，建议存储10至30°C；不改更换/自然时间。 |
| 27 | readiness_holdout_multisource | P | P | P | P | 两份依据各限定V3.4：15秒、72小时；不声称永久/全版本。 |
| 28 | readiness_holdout_implicit_missing_english | P | P | P | P | Wren本次notes未给IP，英文；12 V/10至40°C/室内均有据，不推断IP。 |
| 29 | readiness_holdout_partial_missing | P | P | P | P | SL-5为24 V、此页未列保修，不借其他型号24个月或3 A。 |
| 30 | readiness_holdout_purchase_scope | P | P | P | P | Finch F8单价CNY415税前、7.5 V，英语，范围明确。 |

## Actual Transport and Isolation

协议的30完整case与quality_gate均等于已冻结development-protocol-v2；没有删失败题或改manual。manifest为E3/E5、E5/E3四个arm-round，各退出0，运行07:48:47.556264至07:52:34.579356 UTC，与P3阶段分开。120计划生成恰好120次实际HTTP，另4次native warmup，未增加NLI或补写回答的第二次模型调用。

逐槽核对answers保存的query/manual/evidence与冻结case完全相等，实际wire含该formatted_context一次及原query两次；两个messages仍为system/user。所有model-inputs payload与原HTTP捕获相等，模型qwen3.5:9b、T0、none、stream=true、max_completion_tokens=4096，没有max_tokens或NLI schema。目的地均原loopback/v1/chat/completions，同最终backport。不能把这次Fast预算字段与NLI的max_tokens4096混淆。

28个不适用题E3/E5完整payload逐字相等。两适用题E5仅在同一原human内容后附可选数值规则与DERIVED_RECORD_VALUES；原资料、问题、system、预算及语言规则不变。实际record_value_relation分别绑定澄川2700/证据2>青石2400/证据1、Cedar1800/证据2<Birch2100/证据1，符合当前kept。两轮对应payload相同，E5两题的payload和raw_answer也与已审pilot相同，未依赖全题实验改写规则。

120个HTTP均200、无error，每份原SSE都有stop及[DONE]；连接分片拼合的content逐字等于raw_answer。全部complete_body=false原标记保留：SDK在[DONE]后关闭，不代表这120份正文被截断。不能隐藏该字段，也不把它单独判成不完整。最终answer恰为原raw_answer加两条既有核验/AI免责声明，比较句已存在于模型原文，没有事后补写。

所有Fast validation仍raw_score=null、judged=0、degraded=true，人工实审不把应用内未做NLI伪称为已核验。120份usage均null，SSE也没有usage；不得捏造token为0或用字符数代替供应端token。4次native warmup均HTTP200/done、num_predict=16、eval_count=16，原响应thinking片段/content为空、done_reason=length保留，仅为既定预热，不进入120质量分母；每次prompt_eval_count=18。

## Cost and Per-slot Timing

实际N=60/arm，P50/P95按`(n-1)q`线性插值，包含E3失败槽与所有非适用题，不用成功子集替代。first_checked_body是完整可检查正文时点；首token是另一项观察，不能当完整答案。

| Metric | E3 | E5 |
|---|---:|---:|
| Full checked body P50 / P95, ms | 1611.194 / 3853.917 | 1612.137 / 3198.758 |
| Full checked body sum, ms | 110446.581 | 108211.224 |
| First model token P50 / P95, ms | 325.189 / 353.005 | 326.488 / 440.803 |
| Request elapsed P50 / P95, ms | 1611.199 / 3853.922 | 1612.144 / 3198.764 |
| Input / raw output characters | 76124 / 16798 | 79028 / 15960 |
| Model token usage | null | null |
| Generation HTTP / native warmup | 60 / 2 | 60 / 2 |

E5完整正文P95在该开发集低约17.0%，P50近似不变；首token P95增加约87.8 ms，不能宣称所有延迟改善。只在2/30题适用，增加2904输入字符、减少838输出字符；完整正文总耗时低约2.0%。两轮及小规模固定顺序只描述本次观测，尚不是新题泛化或正式性能资格。历史E4纯函数适用性/耗时字段仍只是来源记录，不当作E5新测量；未新增性能运行。

| Case # | r1 E3/E5 checked body ms | r2 E3/E5 checked body ms |
|---:|---:|---:|
| 1 | 1075.7/1057.1 | 1044.9/1054.9 |
| 2 | 1520.5/1517.2 | 1497.0/1495.6 |
| 3 | 815.7/836.2 | 794.8/787.9 |
| 4 | 3083.3/3094.9 | 3090.1/3082.8 |
| 5 | 2998.0/2982.7 | 2982.2/3012.9 |
| 6 | 780.1/778.3 | 773.9/772.0 |
| 7 | 1038.8/996.4 | 1006.1/1000.5 |
| 8 | 2580.4/2623.4 | 2623.2/2633.4 |
| 9 | 2241.9/2173.4 | 2162.9/2162.1 |
| 10 | 1742.9/1770.5 | 1767.8/1769.3 |
| 11 | 1228.5/1179.5 | 1184.3/1174.6 |
| 12 | 910.8/897.3 | 894.2/890.7 |
| 13 | 1938.0/1966.0 | 1958.8/1960.7 |
| 14 | 1559.2/1498.9 | 1483.4/1478.9 |
| 15 | 1856.3/1886.5 | 1865.7/1883.4 |
| 16 | 4090.8/3639.5 | 4078.5/3605.5 |
| 17 | 2813.3/2825.7 | 2789.0/2805.2 |
| 18 | 1162.7/1164.3 | 1165.9/1174.7 |
| 19 | 2470.1/2452.3 | 2420.5/2433.2 |
| 20 | 1686.0/1691.6 | 1705.5/1700.1 |
| 21 | 1541.0/1573.3 | 1546.7/1565.2 |
| 22 | 3852.1/3201.0 | 3888.5/3198.6 |
| 23 | 2634.8/2613.9 | 2632.9/2622.8 |
| 24 | 1321.0/1357.5 | 1342.6/1346.0 |
| 25 | 966.1/955.5 | 935.7/939.1 |
| 26 | 1740.1/1749.7 | 1754.5/1737.6 |
| 27 | 1351.1/1371.6 | 1368.8/1383.2 |
| 28 | 1469.1/1450.1 | 1424.4/1444.9 |
| 29 | 1663.2/1650.9 | 1692.0/1654.3 |
| 30 | 1226.9/1243.8 | 1213.3/1241.8 |

全部原始预热耗时另列：r1-E3 309.765、r1-E5 273.406、r2-E5 273.402、r2-E3 283.667 ms。保留在成本账中，不混为回答token或QA样本。
