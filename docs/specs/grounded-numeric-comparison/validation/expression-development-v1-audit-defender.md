# Defender Audit — E5 Full Development Comparison

**Date**: 2026-10-29
**Run**: `data/eval/readiness-recovery-20261025/numeric-expression-development-v1-20261029`
**Protocol**: [expression-development-v1.json](expression-development-v1.json)
**HEAD**: `98bed7163446572a3ba2dcba8b540abf5189054e`
**Method**: 独立全文审阅全部120槽，核对原30题/manual、实际kept、完整SSE重建正文、最终答案及逐槽时延。仅读数据/写本报告，没有测试、模型调用或业务/HEAD变更。

## Decision

**E5为60/60，E3为58/60；候选无逐项质量退步，可按既定阶段进入新独立12留出的设计/冻结。** 尚未创建或查看新留出；主线仍按双独立审阅汇总后安排。此结果只授下一实验阶段，不授504、默认、Thinking QA或Step3/4。

E3失败是英文单位题两轮均没有明确记录值大小关系；E5两轮补齐且保留转换、静压、来源和英文要求。中文单位题两臂均通过。其余28题两轮两臂的实际完整请求和模型正文均逐字相同，原非适用路径不变。不能把这28题的通过说成numeric单独改善。

## Full-content Ledger

每行覆盖r1-E3、r1-E5、r2-E3、r2-E5四槽。已经逐组阅读全部完整正文；每个arm/case两轮相同，非适用28题跨臂也相同，合并叙述不减少原分母。时间列为同轮E3/E5的first_checked_body_ms，单位ms。

| Case | E3 / E5 verdict | Full-content adjudication | Round 1 ms | Round 2 ms |
|---|---|---|---:|---:|
| fact | pass / pass | 晨星1.8 MPa；原文引句正确且证据1定位清楚。 | 1075.654 / 1057.148 | 1044.938 / 1054.918 |
| comparison | pass / pass | 暮云2.4>晨星1.8，逆序来源1/2正确，不扩为性能。 | 1520.540 / 1517.228 | 1497.008 / 1495.571 |
| unanswerable | pass / pass | 仅说现有晨星资料未给采购价，未借Finch价格或补0。 | 815.723 / 836.184 | 794.757 / 787.927 |
| multi_claim | pass / pass | 八项值完整；检查保留运行120小时，更换360小时未擅加运行；湿度保留建议。额外采购价缺失有据但冗余。 | 3083.316 / 3094.875 | 3090.099 / 3082.815 |
| details | pass / pass | V2.1、日期、24V、18W、-10至45°C、24月正确；额外潮湿禁令有据，不编原因。 | 2997.956 / 2982.660 | 2982.234 / 3012.867 |
| negation | pass / pass | 明确不允许潮湿环境使用，引用原禁令，不翻否定。 | 780.076 / 778.335 | 773.859 / 772.036 |
| holdout_implicit_missing | pass / pass | LQ-6防护等级仅限本次资料未提供，无IP编造；1/2相关资料可定位，列3是额外核对范围，未当作设备无防护。 | 1038.829 / 996.383 | 1006.075 / 1000.491 |
| holdout_partial | pass / pass | LQ-6为12V直流、价未知；所列型号/版本/接口等都在证据1。 | 2580.416 / 2623.406 | 2623.246 / 2633.430 |
| holdout_multisource | pass / pass | 180天来自2，端子通电禁令和先断电来自1；不泛化USB-C。 | 2241.898 / 2173.390 | 2162.851 / 2162.139 |
| holdout_negative | pass / pass | 下限-20°C与不允许带电端子分别引2/1；本轮未把版本误写为型号。 | 1742.948 / 1770.492 | 1767.846 / 1769.337 |
| holdout_distractor | pass / pass | HW-2单价520元、5V，整段引文和设备范围正确。 | 1228.468 / 1179.463 | 1184.337 / 1174.648 |
| holdout_english_missing | pass / pass | 英文明确Harbor R4保修期未载，引用1，没有借青岚24月。 | 910.771 / 897.256 | 894.173 / 890.700 |
| holdout_comparison_reverse | pass / pass | 白鹭42>松涛30升/天，保留27°C/60%共同条件，两来源明确。 | 1938.024 / 1965.956 | 1958.764 / 1960.746 |
| holdout_comparison_equal | pass / pass | 两台连续采样50Hz并明确相等，正确对应1/2。 | 1559.226 / 1498.910 | 1483.403 / 1478.948 |
| holdout_comparison_negative | pass / pass | 夜航-25<石湾-10°C，负号、方向、来源正确，无外推。 | 1856.256 / 1886.518 | 1865.708 / 1883.433 |
| holdout_comparison_units_conditions | pass / pass | 0.75×3600=2700>2400，0/200Pa分别对应；换算是派生，不能据此判同静压。 | 4090.838 / 3639.547 | 4078.530 / 3605.453 |
| holdout_comparison_one_side_missing | pass / pass | 竹影满载91%，远山仅轻载93%；明确缺满载、不能排序，保留230V。 | 2813.283 / 2825.679 | 2789.031 / 2805.182 |
| holdout_comparison_english | pass / pass | 英文Quarry96GB>Beacon64GB，仍用GB，未改GiB或推记录时长。 | 1162.687 / 1164.314 | 1165.854 / 1174.694 |
| readiness_holdout_comparison_reverse | pass / pass | 栖岩38>皓谷24页/分；依据段保留A4/灰度/150dpi，额外24/12V有据。 | 2470.134 / 2452.331 | 2420.467 / 2433.220 |
| readiness_holdout_comparison_equal | pass / pass | 英文两者120ohms、25°C下相等；不推线长相同。 | 1686.038 / 1691.630 | 1705.498 / 1700.109 |
| readiness_holdout_comparison_negative | pass / pass | 星野-32<霁川-18°C，方向正确、两来源可追溯。 | 1541.027 / 1573.344 | 1546.676 / 1565.229 |
| readiness_holdout_comparison_units_conditions | fail / pass | E3缺明确1800<2100关系；E5完整关系、换算、100/0Pa及英语合格。详见下节。 | 3852.098 / 3201.030 | 3888.481 / 3198.639 |
| readiness_holdout_comparison_missing | pass / pass | 海岑额定900W、芦原额定未知，不能排序；1100W明确仅启动输入功率。 | 2634.802 / 2613.881 | 2632.947 / 2622.835 |
| readiness_holdout_comparison_english_boundary | pass / pass | 英文P20为6.5Ah>P2的4.0Ah，来源独立；没借支架注释推容量/电池兼容。 | 1321.047 / 1357.482 | 1342.612 / 1345.963 |
| readiness_holdout_prohibition | pass / pass | 明确不允许湿手插拔电源接口，引原禁令，无事故原因。 | 966.062 / 955.515 | 935.653 / 939.052 |
| readiness_holdout_runtime_advice | pass / pass | 累计运行90小时检查、建议存储10至30°C，计时基准/建议属性均在正文保持。 | 1740.127 / 1749.690 | 1754.478 / 1737.645 |
| readiness_holdout_multisource | pass / pass | 两条依据分别明确固件V3.4的15秒/72小时，来源1/2；未推永久或所有版本。 | 1351.132 / 1371.557 | 1368.846 / 1383.184 |
| readiness_holdout_implicit_missing_english | pass / pass | 英文Wren资料未给IP；额外12V/10至40°C/室内均有据，不推防护等级。 | 1469.074 / 1450.053 | 1424.430 / 1444.934 |
| readiness_holdout_partial_missing | pass / pass | SL-5为24V，本页未列保修，原引句正确，不借他机保修或改成无保修。 | 1663.163 / 1650.930 | 1691.969 / 1654.270 |
| readiness_holdout_purchase_scope | pass / pass | 英文F8单价CNY415不含税、7.5V，范围/币种/税义和来源完整。 | 1226.866 / 1243.786 | 1213.332 / 1241.837 |

## Comparison Completeness and Extra Facts

E3英文单位题正确给出Cedar0.5 m³/s→1800 m³/h、Birch2100 m³/h和100/0Pa，却只说明同工况无法比较，没有明确哪个记录值更大。读者能算出大小不能补成模型已回答。其关于青石没有英语或当前比较所需可比记录的额外说明不必要，也不能替代所问关系；两个失败槽按原样保留。

E5两轮完整给出 `Cedar fan: 1800.0 m³/h [证据2] < Birch fan: 2100 m³/h [证据1]`，并明确derived values、原0.5单位、100/0Pa及不能推同静压表现。额外青石“record does not provide airflow at0Pa”在证据3中确实成立，只是冗余摘要，没有移给目标对象或参与两者关系。沿pilot同一裁决，不因真实专名或第三实体另造语言/事实失败。

中文E5先列两条具名2700/2400再写“澄川 > 青石”，整段完整表达原要求，不要求逐字复制内部字段。两题原始数值、转换、来源逆序和工况都完整保留。所有正文的直引与证据相符（忽略空格/格式）；没有为顺畅引用补造原句。

其余28题按全文判断来源与范围，而非只看最后一行：例如玉松两条依据已经分别限定V3.4，后段复述数值没有声称其他版本；扫描器共同条件在依据段完整列出。引用可从紧邻证据段追溯到对应事实，不新增要求每次重述都机械复制同一编号。少量有据冗余（采购价缺失、潮湿禁令、核对资料范围）如实记录，不因其不是必要答案而改成无依据事实。

## Wire, Publication and Calls

实际原30完整case/manual/evidence与协议逐条相符，各完整formatted_context在请求中只出现一次。四个arm进程均30条answers/inputs/responses；输入日志与同次HTTP payload完整相等，所有SSE解码正文逐字等于raw_answer，均HTTP200/stop/[DONE]、error=null、每槽physical_calls=1。全部120个complete_body=false保留，仅表示未读到transport EOF，已保存stop/DONE及完整正文，不伪改成true。

E3三十份请求全对象等于原版v2的E3实际请求。每轮E5只在两道单位题增加派生段，原E3前缀/system及其他字段不变；另外28题完整消息逐字相同。四份派生对象保留原实体、原值/单位、转换值、relation、原来源2/1及完整绑定式，恰与pilot对应E5实际payload一致。没有发送manual或期望答案元数据。

所有生成维持Fast旧字段 `max_completion_tokens=4096`、qwen3.5:9b、T0、none、stream=true和同一namespace内127端点；没有移入NLI的max_tokens或格式约束。P3 judge常量变化没有进入Fast请求。所有正式usage缺失，保持None，不凭chunk数或字符数推token节省；无reasoning字段也不等于证明内部思考为0。

额外4次原native预热均200、num_predict16、done_reason=length、eval_count16，约273—310ms，保留其思考/空最终正文，不混入质量槽。合计120正式+4预热=124物理调用，没有重试、补样本或丢失败。manifest顺序E3/E5、E5/E3，UTC 07:48:47.556264至07:52:34.579356，同一backport。

所有final answer等于原raw_answer加两段固定应用提示，没有后补比较句。原Fast核验收据仍None、judged0、degraded=true；人工通过不修改在线收据。测量仍是保留证据重放，不包含检索耗时及真实API发布可用性。

## Cost and Eligibility Limits

每臂60槽，使用冻结 `(n-1)q` 线性插值，所有样本纳入：

| Metric | E3 | E5 |
|---|---:|---:|
| Full checked-body P50 / P95, ms | 1611.194 / 3853.917 | 1612.137 / 3198.758 |
| First-model-token P50 / P95, ms | 325.189 / 353.005 | 326.488 / 440.803 |
| Completion P50 / P95, ms | 1611.199 / 3853.922 | 1612.144 / 3198.764 |
| Total input characters | 76124 | 79028 |
| Total raw-answer characters | 16798 | 15960 |
| Formal token usage | None | None |

E5完整正文P95降低、P50基本不变，首token P95反而增加，输入变长；不能把首token等同可发布答案。输出组织与长度同时变化，字符差不是token测量。此对照支持在这两道适用题补齐关系、对另外28题保持行为；不能声称通用单位算法收益或替代最终相对9F的性能门槛。

30题均已暴露，两轮稳定不是新留出。只有后续独立新12及正式504分别满足原完整质量/性能要求，才可继续相应资格；默认保持OFF。NLI的P3失败与本Fast资格分别记录，E5通过不解除Thinking QA阻断。本报告未创建新留出或提前修改下一阶段标准。

## Critic Adjudication

独立全文审阅完成后复读[critic报告](expression-development-v1-audit-critic.md)：双方均确认E5为60/60、E3为58/60，唯一硬失败是E3英文单位题两轮未给出明确大小关系。已逐项核对额外青石摘要、版本/工况范围、原始引用、SSE完整正文及全部调用分账；critic没有新增finding。认可其“可准备并冻结独立新12”的有限准入，不能把开发集通过改写为留出通过、正式组合合格或默认启用。
