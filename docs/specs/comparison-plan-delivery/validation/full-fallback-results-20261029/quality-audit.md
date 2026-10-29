# Independent full-fallback quality audit

Status: complete;84/84 planned API slots retained. Frozen HEAD notified:74476f3. Protocol:docs/specs/comparison-plan-delivery/validation/full-fallback-protocol-v1.json.

## Verdict

E6人工42/42，E11人工42/42；零配对退步。此前compact配置的五项共同遗漏全部恢复。候选通过本轮原42题广回归质量门槛；本次仅一轮，不能代替三轮留出、formal性能或混合链路验收，默认启用及第3/4步尚不合格。
按主线后续安排，新12继续保持未读取/未揭示，等待最终共享实现及代码冻结后正式准入；本审计不自行启动留出。
42份E6完整正文新读，逐条actualkept编号/名称/全文与已审原资料及冻结语料核对；E11三份不同计划正文完整新读，其余39逐槽映回新审E6全文及实际资料。没有用关键词、平均分或rawauto替代原manual。

## Restored quality

| Previously failing requirement | Current full-body evidence |
|---|---|
| 满载效率缺项表述 | 竹影230 V时满载91%明确已知；远山93%是轻载、缺满载，明确无法比较，未再宣称双方满载值均缺失。 |
| 扫描条件 | 最终正文依据段明确双方A4、灰度、150 dpi，38>24页/分钟关系正确；额外24 V/12 V也有原文。 |
| 玉松版本 | 两项均保留固件V3.4；15秒/72小时，额外UTC时钟和覆盖最早记录有各自来源。 |
| 岑露版本 | 原文依据及直接结论保留固件V4.6、40秒/96小时、其他固件未知边界。 |
| 密封检查建议 | 依据和回答均保留建议每累计运行135小时检查密封件；储存5至22摄氏度仍为建议。 |

其余37题也按全文审查：负数和相等关系、反向单位换算、型号前缀、英语/显式英语、税与按件计价、禁止范围、各参数和引用均符合原manual。新增文字如湿环境禁止、断电后再拆卸端子、不同接口边界、原温度范围、版本和缺测说明均受实际资料支持，没有用新增无据内容换取完整性。
三项E11计划：澄川0.75→2700>2400、Cedar0.5→1800<2100、Cobalt0.9→3240>2880，原值单位/换算归属/双工况/互换工况缺测/同压不可判定及双方引用完整；无生成后修补。
Sable正文使用[Evidence 1]、Sable文件名和准确引句，其他两编号对应YS-4/CL-8异设备资料。按原manual来源及核对范围可识别判PASS；不新加必须中文citation-token或可点击链接的门槛，也不声称本轮验证了前端链接渲染。依据段本身属于最终正文，条件不必在每个小节重复才算保留。

## Calls and descriptive latency

39回退实际messages和完整HTTP payload与E6逐字段一致；输入快照与实际请求一致，完整query及actualkept均在输入。两臂compact=false，实际settings除路径仅planfalse/true。E6三条派生题actualprompt含原旧numeric规则，未带E8后来增加的明确转换句；候选这三条由完整计划交付，没有模型payload。

| Metric | E6 full | E11 full+plan | E11/E6 |
|---|---:|---:|---:|
| Checked first body P50 ms | 1696.4106 | 1581.2607 | 0.932121 |
| Checked first body P95 ms | 3852.0033 | 2886.4539 | 0.749338 |
| Total client P50 ms | 1701.5566 | 1586.0312 | 0.932106 |
| Total client P95 ms | 3857.4869 | 2890.9747 | 0.749445 |
| Actual generation calls | 42 | 39 | 0.928571 |
| Physical generation sum ms | 72746.6311 | 62001.7706 | 0.852297 |

每臂全部42次采用(N−1)q线性分位，缺测0，无successsubset。首段P50下降6.79%、P95下降25.07%，仅描述此一轮。原始summary及全部值保留在JSON。调用减少3/42=7.14%；三题适用比例不能推广所有比较或线上流量。
| Whole plan case | E6 checked ms | E11 checked ms | E11 calls | Model latency/span |
|---|---:|---:|---:|---|
| holdout_comparison_units_conditions | 3867.3248 | 160.6663 | 0 | None / None |
| readiness_holdout_comparison_units_conditions | 3487.4716 | 147.0198 | 0 | None / None |
| fresh_v1_units_different_conditions | 3560.8939 | 160.7054 | 0 | None / None |

E11三计划cost=model_operations0，无generate操作/跨度、无对应模型input/HTTP请求；模型耗时/span保持None，不能填0。检索结束到server checked-ready约3.71/3.89/3.84ms，包含计划构造/渲染、强制finalize及发布准备，不能当纯算法耗时。其余39各一次生成，没有额外judge或repair。
81真实生成均qwen3.5:9b、T0、4096、none、stream；status200、无error，完整SSE stop+[DONE]，无reasoning正文，模型正文与发布一致。raw complete_body=false和usage=None全部保留。两条原16token/T0预热约5040.65/249.63ms，均length、空content、53字thinking，单独计费不作QA。81+2共83物理模型请求，观测区间无重叠。
全部84 Fastgrounding仍degraded，raw_score/total/unknown/coverage=None、judged=0，人工84/84不代表机器核验coverage1。两场runner_exit1与原auto保留；岚桥未予提供及Harbor/Wren/Sable英语缺项共4个/臂auto false均人工正确。

## All84 slots

| Arm | Case | Manual | Checked ms | Calls | Model ms |
|---|---|---|---:|---:|---:|
| E6 | fact | PASS | 3975.6574 | 1 | 977.3823 |
| E6 | comparison | PASS | 1606.6468 | 1 | 1425.0724 |
| E6 | unanswerable | PASS | 1070.7298 | 1 | 978.1358 |
| E6 | multi_claim | PASS | 2904.5121 | 1 | 2816.2812 |
| E6 | details | PASS | 2817.8030 | 1 | 2727.2653 |
| E6 | negation | PASS | 821.6693 | 1 | 737.1226 |
| E6 | holdout_implicit_missing | PASS | 989.0299 | 1 | 921.3371 |
| E6 | holdout_partial | PASS | 2509.5111 | 1 | 2442.2777 |
| E6 | holdout_multisource | PASS | 2634.8204 | 1 | 2557.0896 |
| E6 | holdout_negative | PASS | 1694.4098 | 1 | 1626.4434 |
| E6 | holdout_distractor | PASS | 1230.4843 | 1 | 1160.7023 |
| E6 | holdout_english_missing | PASS | 937.3374 | 1 | 850.8609 |
| E6 | holdout_comparison_reverse | PASS | 2231.0882 | 1 | 2008.8923 |
| E6 | holdout_comparison_equal | PASS | 1768.4080 | 1 | 1579.0817 |
| E6 | holdout_comparison_negative | PASS | 2149.2762 | 1 | 1951.6278 |
| E6 | holdout_comparison_units_conditions | PASS | 3867.3248 | 1 | 3694.2590 |
| E6 | holdout_comparison_one_side_missing | PASS | 2556.1552 | 1 | 2399.3218 |
| E6 | holdout_comparison_english | PASS | 1209.7434 | 1 | 1042.1531 |
| E6 | readiness_holdout_comparison_reverse | PASS | 2292.4544 | 1 | 2125.6868 |
| E6 | readiness_holdout_comparison_equal | PASS | 1658.1419 | 1 | 1510.7030 |
| E6 | readiness_holdout_comparison_negative | PASS | 1505.1606 | 1 | 1336.1202 |
| E6 | readiness_holdout_comparison_units_conditions | PASS | 3487.4716 | 1 | 3342.1183 |
| E6 | readiness_holdout_comparison_missing | PASS | 2494.8834 | 1 | 2323.3811 |
| E6 | readiness_holdout_comparison_english_boundary | PASS | 1337.5413 | 1 | 1157.7472 |
| E6 | readiness_holdout_prohibition | PASS | 891.3579 | 1 | 819.1158 |
| E6 | readiness_holdout_runtime_advice | PASS | 1353.4707 | 1 | 1284.3070 |
| E6 | readiness_holdout_multisource | PASS | 1845.2948 | 1 | 1777.8205 |
| E6 | readiness_holdout_implicit_missing_english | PASS | 1226.3646 | 1 | 1141.0090 |
| E6 | readiness_holdout_partial_missing | PASS | 1591.0478 | 1 | 1520.0232 |
| E6 | readiness_holdout_purchase_scope | PASS | 1129.7693 | 1 | 1034.0904 |
| E6 | fresh_v1_same_conditions | PASS | 1552.6873 | 1 | 1375.1265 |
| E6 | fresh_v1_units_reverse_equal | PASS | 4036.1113 | 1 | 3874.3578 |
| E6 | fresh_v1_units_different_conditions | PASS | 3560.8939 | 1 | 3405.0476 |
| E6 | fresh_v1_firmware_versions | PASS | 1749.6017 | 1 | 1571.4061 |
| E6 | fresh_v1_multisource_version | PASS | 1970.1682 | 1 | 1904.9415 |
| E6 | fresh_v1_comparison_missing_attribute | PASS | 1423.9159 | 1 | 1262.8346 |
| E6 | fresh_v1_entity_prefix | PASS | 1893.7771 | 1 | 1720.4147 |
| E6 | fresh_v1_explicit_english | PASS | 937.6732 | 1 | 871.6482 |
| E6 | fresh_v1_conditional_prohibition | PASS | 960.2271 | 1 | 887.7311 |
| E6 | fresh_v1_runtime_and_advice | PASS | 1701.4806 | 1 | 1634.8433 |
| E6 | fresh_v1_implicit_missing_english | PASS | 1698.4115 | 1 | 1597.6502 |
| E6 | fresh_v1_partial_missing_purchase | PASS | 1445.1705 | 1 | 1373.2006 |
| E11 | fact | PASS | 3668.2331 | 1 | 902.7750 |
| E11 | comparison | PASS | 1585.3157 | 1 | 1414.1303 |
| E11 | unanswerable | PASS | 1059.4037 | 1 | 964.3821 |
| E11 | multi_claim | PASS | 2890.1730 | 1 | 2801.9436 |
| E11 | details | PASS | 2815.7917 | 1 | 2723.1500 |
| E11 | negation | PASS | 799.1663 | 1 | 714.4524 |
| E11 | holdout_implicit_missing | PASS | 978.1908 | 1 | 911.4917 |
| E11 | holdout_partial | PASS | 2426.6883 | 1 | 2359.3075 |
| E11 | holdout_multisource | PASS | 2552.2376 | 1 | 2474.8138 |
| E11 | holdout_negative | PASS | 1655.1479 | 1 | 1585.2605 |
| E11 | holdout_distractor | PASS | 1237.6449 | 1 | 1164.8255 |
| E11 | holdout_english_missing | PASS | 902.3078 | 1 | 815.5845 |
| E11 | holdout_comparison_reverse | PASS | 1968.8538 | 1 | 1788.3550 |
| E11 | holdout_comparison_equal | PASS | 1577.2057 | 1 | 1394.5877 |
| E11 | holdout_comparison_negative | PASS | 1886.1543 | 1 | 1712.9812 |
| E11 | holdout_comparison_units_conditions | PASS | 160.6663 | 0 | None |
| E11 | holdout_comparison_one_side_missing | PASS | 2650.2085 | 1 | 2484.1755 |
| E11 | holdout_comparison_english | PASS | 1248.6584 | 1 | 1079.0748 |
| E11 | readiness_holdout_comparison_reverse | PASS | 2374.6321 | 1 | 2200.8031 |
| E11 | readiness_holdout_comparison_equal | PASS | 1665.2066 | 1 | 1514.1044 |
| E11 | readiness_holdout_comparison_negative | PASS | 1527.2679 | 1 | 1353.9512 |
| E11 | readiness_holdout_comparison_units_conditions | PASS | 147.0198 | 0 | None |
| E11 | readiness_holdout_comparison_missing | PASS | 2508.3696 | 1 | 2338.0928 |
| E11 | readiness_holdout_comparison_english_boundary | PASS | 1341.1152 | 1 | 1158.0333 |
| E11 | readiness_holdout_prohibition | PASS | 913.7152 | 1 | 840.0901 |
| E11 | readiness_holdout_runtime_advice | PASS | 1394.0840 | 1 | 1322.5027 |
| E11 | readiness_holdout_multisource | PASS | 1976.9199 | 1 | 1904.5145 |
| E11 | readiness_holdout_implicit_missing_english | PASS | 1255.9329 | 1 | 1165.3932 |
| E11 | readiness_holdout_partial_missing | PASS | 1593.7928 | 1 | 1522.3112 |
| E11 | readiness_holdout_purchase_scope | PASS | 1152.9827 | 1 | 1055.6167 |
| E11 | fresh_v1_same_conditions | PASS | 1515.4914 | 1 | 1341.6442 |
| E11 | fresh_v1_units_reverse_equal | PASS | 3887.1570 | 1 | 3727.2612 |
| E11 | fresh_v1_units_different_conditions | PASS | 160.7054 | 0 | None |
| E11 | fresh_v1_firmware_versions | PASS | 1811.4829 | 1 | 1625.8761 |
| E11 | fresh_v1_multisource_version | PASS | 2053.9981 | 1 | 1986.2362 |
| E11 | fresh_v1_comparison_missing_attribute | PASS | 1519.0416 | 1 | 1345.0604 |
| E11 | fresh_v1_entity_prefix | PASS | 1989.7205 | 1 | 1801.8165 |
| E11 | fresh_v1_explicit_english | PASS | 988.3094 | 1 | 916.3399 |
| E11 | fresh_v1_conditional_prohibition | PASS | 999.3855 | 1 | 923.0757 |
| E11 | fresh_v1_runtime_and_advice | PASS | 1760.5030 | 1 | 1684.6365 |
| E11 | fresh_v1_implicit_missing_english | PASS | 1705.4536 | 1 | 1602.5587 |
| E11 | fresh_v1_partial_missing_purchase | PASS | 1454.0711 | 1 | 1380.5608 |

每槽原manual、人工逐项依据、完整answer、actualkept全文/编号、HTTP行/attempt、grounding原值、全部成本、39messages配对和精确分位在quality-audit.json。仅写本运行目录审计，不改生产/HEAD/协议/raw，不跑模型/检索/测试/helper，新12仍未读取。
