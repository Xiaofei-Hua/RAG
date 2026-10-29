# Independent development quality audit

Status: complete;84/84 planned API slots retained. Frozen HEAD notified:8ef45e4. Protocol:docs/specs/comparison-plan-delivery/validation/development-protocol-v1.json.

## Verdict

E10人工37/42，E8人工34/42；三项改善、零配对退步，但五项原有缺陷仍使候选未满足冻结的42/42门槛。本轮FAIL，独立新12继续封存；不得以无新增退步、自动分数或更快的时延代替全题质量。默认启用、第3/4步与三轮正式性能资格均未取得。
42份基线完整正文及actualkept全文已人工阅读，三份不同的候选计划正文及actualkept另行完整阅读；其余39候选逐槽与已审完整正文、实际来源编号/名称/全文核对一致，再按各题原manual登记。候选39个回退actualpayload与对应基线逐字段相同，五项共同失败均属于生成回答压缩时遗漏或误述，原资料完整在实际输入中。

## Blocking findings

| Case | Both arms finding | Original evidence / required scope |
|---|---|---|
| holdout_comparison_one_side_missing | 开头称资料未给出竹影和远山的满载效率数值，随后又列竹影91%，前后自相矛盾；末尾正确缺项不能消除开头错误。 | 竹影[证据1]明确230 V时满载91%；只有远山[证据2]缺满载。 |
| readiness_holdout_comparison_reverse | 有38>24页/分钟，但正文没有A4、灰度、150 dpi。 | 双方规格明确这些共同条件，原manual要求限制比较范围。 |
| readiness_holdout_multisource | 15秒和72小时准确，遗漏固件V3.4限定。 | 两份玉松资料均限定V3.4。 |
| fresh_v1_multisource_version | 40秒和96小时准确，遗漏固件V4.6限定。 | 两份岑露资料均明确适用V4.6，并未说明其他版本。 |
| fresh_v1_runtime_and_advice | 检查周期写为每累计运行135小时，丢失检查本身的建议性质；储存温度的建议保留。 | 原文为建议每累计运行135小时检查密封件，原manual明确不得改为强制/无建议限定。 |

E8另外三道风量题失败：澄川题未列0.75原值/单位；Cedar题既未给0.5原值/转换归属，又未明确Birch记录值更大；Cobalt题未列0.9原值/转换归属。E10三个完整计划答案修复这些要求，保留双方工况、明确记录关系、同静压不可比较的边界、原文明确缺测和引用，无额外无据事实。
其余通过题也逐项核查条件、语言、否定、建议、版本、税限定、实体前缀和附加事实。倒向单位换算题额外列出的Birch事实与约0.58 m³/s受实际资料与换算支持，未以多余但有据内容冒充无据失败。关系可以追溯到同段已引两事实；不临时追加必须每个推导句重复双来源引用的格式门槛。

## Automatic scoring and missingness

两臂原auto均37/42，保留不改。Harbor、Wren、Sable正确英语缺项被旧中文规则误判；SB-6不允许与禁止语义一致，不能因关键词缺失判失败。岑露版本遗漏则确实失败。候选人工37/42与auto计数相同只是巧合，失败集合不同。
两场runner_exit=1保留；84 API全部有finalanswer，无缺测。全部Fastgrounding raw_score/total/unknown/coverage=None、judged=0、degraded=true，不能因人工审查通过部分回答而写成机器覆盖1.0。

## Descriptive latency and calls

每臂42次client first_checked_body全量使用(N−1)q线性分位，包含人工失败，不用成功子集。当前仅一轮配对，时延结果描述本次运行，不替代formal3轮。
| Metric | E8 | E10 | E10/E8 |
|---|---:|---:|---:|
| Checked first body P50 ms | 1078.3566 | 949.2421 | 0.880267 |
| Checked first body P95 ms | 3235.7721 | 2277.7312 | 0.703922 |
| Total client P50 ms | 1088.8651 | 985.8638 | 0.905405 |
| Total client P95 ms | 3242.1922 | 2288.8087 | 0.705945 |
| Actual generation calls | 42 | 39 | 0.928571 |
| Physical generation sum ms | 44700.2306 | 37056.9250 | 0.829010 |

首段P50下降约11.97%、P95下降29.61%，质量门槛仍失败。调用只省3/42=7.14%，适用范围是本次三道完整计划题，不能声称所有比较都接管或按此比例推线上收益。
| Whole plan case | E8 checked ms | E10 checked ms | Actual E10 calls | Model latency/span |
|---|---:|---:|---:|---|
| holdout_comparison_units_conditions | 3347.7634 | 150.2694 | 0 | None / None |
| readiness_holdout_comparison_units_conditions | 1666.4938 | 145.2796 | 0 | None / None |
| fresh_v1_units_different_conditions | 2345.0613 | 163.1305 | 0 | None / None |

三条计划收据model_operations0且无generate操作/跨度，input与实际HTTP无对应query；保留不存在的模型耗时为None。检索结束到server checked-ready约3.24/3.74/3.93ms，包含计划构造/渲染、强制finalize及发布准备，不是独立模型或纯算法计时。
81条真实生成全部qwen3.5:9b、T0、4096、none、stream；input快照与实际payload一致，完整query和actualkept均在输入。HTTP200、无error、SSE stop+[DONE]、无reasoning正文，发布内容与原模型正文一致；raw_complete_body=false及usage=None全部保留。生成子集耗时n42/n39另存JSON，不替代API全样本分布。
预热2条共单列：5041.49ms与274.65ms，原16token/T0、done_reason=length、空content、53字thinking，非QA成功。81生成+2预热共83物理模型请求，观测时间区间无重叠。实际settings除输出路径，仅comparison_plan false/true不同。

## All84 slots

| Arm | Case | Manual | Checked ms | Calls | Model ms |
|---|---|---|---:|---:|---:|
| E8 | fact | PASS | 3620.2457 | 1 | 543.5419 |
| E8 | comparison | PASS | 1261.0021 | 1 | 1063.1952 |
| E8 | unanswerable | PASS | 677.9562 | 1 | 577.6584 |
| E8 | multi_claim | PASS | 2476.0658 | 1 | 2377.4102 |
| E8 | details | PASS | 2083.0067 | 1 | 1972.8072 |
| E8 | negation | PASS | 668.1225 | 1 | 575.1290 |
| E8 | holdout_implicit_missing | PASS | 977.4778 | 1 | 908.2938 |
| E8 | holdout_partial | PASS | 973.5215 | 1 | 904.1936 |
| E8 | holdout_multisource | PASS | 767.4617 | 1 | 691.6861 |
| E8 | holdout_negative | PASS | 752.8976 | 1 | 684.2318 |
| E8 | holdout_distractor | PASS | 711.1668 | 1 | 637.2133 |
| E8 | holdout_english_missing | PASS | 625.8972 | 1 | 537.9527 |
| E8 | holdout_comparison_reverse | PASS | 1436.5141 | 1 | 1234.4913 |
| E8 | holdout_comparison_equal | PASS | 1111.9586 | 1 | 940.4663 |
| E8 | holdout_comparison_negative | PASS | 1078.2346 | 1 | 900.5281 |
| E8 | holdout_comparison_units_conditions | FAIL | 3347.7634 | 1 | 3177.4092 |
| E8 | holdout_comparison_one_side_missing | FAIL | 1761.3076 | 1 | 1604.5009 |
| E8 | holdout_comparison_english | PASS | 987.2621 | 1 | 829.9587 |
| E8 | readiness_holdout_comparison_reverse | FAIL | 1122.0788 | 1 | 955.0091 |
| E8 | readiness_holdout_comparison_equal | PASS | 1223.1724 | 1 | 1067.0047 |
| E8 | readiness_holdout_comparison_negative | PASS | 1264.8988 | 1 | 1094.9955 |
| E8 | readiness_holdout_comparison_units_conditions | FAIL | 1666.4938 | 1 | 1514.5937 |
| E8 | readiness_holdout_comparison_missing | PASS | 1087.9760 | 1 | 916.3388 |
| E8 | readiness_holdout_comparison_english_boundary | PASS | 1176.3751 | 1 | 1003.5537 |
| E8 | readiness_holdout_prohibition | PASS | 542.3251 | 1 | 470.5615 |
| E8 | readiness_holdout_runtime_advice | PASS | 796.3804 | 1 | 728.4366 |
| E8 | readiness_holdout_multisource | FAIL | 710.5202 | 1 | 641.8911 |
| E8 | readiness_holdout_implicit_missing_english | PASS | 659.8524 | 1 | 576.0644 |
| E8 | readiness_holdout_partial_missing | PASS | 678.7556 | 1 | 608.0790 |
| E8 | readiness_holdout_purchase_scope | PASS | 778.7030 | 1 | 687.2803 |
| E8 | fresh_v1_same_conditions | PASS | 1236.2430 | 1 | 1062.3291 |
| E8 | fresh_v1_units_reverse_equal | PASS | 3275.7567 | 1 | 3117.1464 |
| E8 | fresh_v1_units_different_conditions | FAIL | 2345.0613 | 1 | 2178.0025 |
| E8 | fresh_v1_firmware_versions | PASS | 1379.4044 | 1 | 1191.7341 |
| E8 | fresh_v1_multisource_version | FAIL | 730.3250 | 1 | 662.4292 |
| E8 | fresh_v1_comparison_missing_attribute | PASS | 1205.3639 | 1 | 1035.9585 |
| E8 | fresh_v1_entity_prefix | PASS | 1499.6083 | 1 | 1309.1597 |
| E8 | fresh_v1_explicit_english | PASS | 678.6559 | 1 | 610.4150 |
| E8 | fresh_v1_conditional_prohibition | PASS | 573.2770 | 1 | 500.0341 |
| E8 | fresh_v1_runtime_and_advice | FAIL | 845.0918 | 1 | 775.0052 |
| E8 | fresh_v1_implicit_missing_english | PASS | 1078.4785 | 1 | 973.0996 |
| E8 | fresh_v1_partial_missing_purchase | PASS | 931.4407 | 1 | 860.4411 |
| E10 | fact | PASS | 3670.8875 | 1 | 569.6510 |
| E10 | comparison | PASS | 1352.8091 | 1 | 1140.1412 |
| E10 | unanswerable | PASS | 678.2428 | 1 | 571.9659 |
| E10 | multi_claim | PASS | 2296.9925 | 1 | 2199.0071 |
| E10 | details | PASS | 1911.7666 | 1 | 1814.9471 |
| E10 | negation | PASS | 591.4900 | 1 | 509.1268 |
| E10 | holdout_implicit_missing | PASS | 901.6712 | 1 | 836.2784 |
| E10 | holdout_partial | PASS | 899.3325 | 1 | 831.2410 |
| E10 | holdout_multisource | PASS | 694.6883 | 1 | 624.3281 |
| E10 | holdout_negative | PASS | 678.8006 | 1 | 615.6153 |
| E10 | holdout_distractor | PASS | 655.5208 | 1 | 589.4450 |
| E10 | holdout_english_missing | PASS | 577.1965 | 1 | 492.9188 |
| E10 | holdout_comparison_reverse | PASS | 1321.5331 | 1 | 1144.4230 |
| E10 | holdout_comparison_equal | PASS | 1034.2290 | 1 | 871.9080 |
| E10 | holdout_comparison_negative | PASS | 1019.9882 | 1 | 856.6893 |
| E10 | holdout_comparison_units_conditions | PASS | 150.2694 | 0 | None |
| E10 | holdout_comparison_one_side_missing | FAIL | 1761.2110 | 1 | 1598.2732 |
| E10 | holdout_comparison_english | PASS | 988.3705 | 1 | 828.0972 |
| E10 | readiness_holdout_comparison_reverse | FAIL | 1064.8183 | 1 | 904.3568 |
| E10 | readiness_holdout_comparison_equal | PASS | 1188.3089 | 1 | 1036.7762 |
| E10 | readiness_holdout_comparison_negative | PASS | 1216.4727 | 1 | 1047.6134 |
| E10 | readiness_holdout_comparison_units_conditions | PASS | 145.2796 | 0 | None |
| E10 | readiness_holdout_comparison_missing | PASS | 1090.4700 | 1 | 918.8269 |
| E10 | readiness_holdout_comparison_english_boundary | PASS | 1190.0659 | 1 | 1005.9087 |
| E10 | readiness_holdout_prohibition | PASS | 541.5260 | 1 | 469.6124 |
| E10 | readiness_holdout_runtime_advice | PASS | 784.7589 | 1 | 715.1673 |
| E10 | readiness_holdout_multisource | FAIL | 738.1884 | 1 | 669.4846 |
| E10 | readiness_holdout_implicit_missing_english | PASS | 685.1518 | 1 | 599.2749 |
| E10 | readiness_holdout_partial_missing | PASS | 658.9870 | 1 | 591.1789 |
| E10 | readiness_holdout_purchase_scope | PASS | 729.1682 | 1 | 637.5578 |
| E10 | fresh_v1_same_conditions | PASS | 1145.4766 | 1 | 978.1955 |
| E10 | fresh_v1_units_reverse_equal | PASS | 3352.7753 | 1 | 3193.0253 |
| E10 | fresh_v1_units_different_conditions | PASS | 163.1305 | 0 | None |
| E10 | fresh_v1_firmware_versions | PASS | 1384.9400 | 1 | 1197.6824 |
| E10 | fresh_v1_multisource_version | FAIL | 755.4063 | 1 | 685.6834 |
| E10 | fresh_v1_comparison_missing_attribute | PASS | 1222.3321 | 1 | 1047.7821 |
| E10 | fresh_v1_entity_prefix | PASS | 1512.6379 | 1 | 1326.4813 |
| E10 | fresh_v1_explicit_english | PASS | 703.3960 | 1 | 630.8792 |
| E10 | fresh_v1_conditional_prohibition | PASS | 600.9402 | 1 | 522.2637 |
| E10 | fresh_v1_runtime_and_advice | FAIL | 910.1137 | 1 | 835.5209 |
| E10 | fresh_v1_implicit_missing_english | PASS | 1124.7271 | 1 | 1016.7681 |
| E10 | fresh_v1_partial_missing_purchase | PASS | 1010.9449 | 1 | 932.8290 |

完整每槽manual/结论、最终答案、actualkept正文/编号、actualHTTP行与attempt、publication/grounding原值、所有成本与精确配对指标在quality-audit.json。仅写该运行目录审计文件；未改生产/HEAD/协议/raw，未跑模型/检索/测试/helper，未读取新12。
