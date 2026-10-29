# Temperature Diagnostic Independent Audit

## Verdict

FAIL — 单温度改变没有通过任一模式的原质量前置，不能默认启用、进入更大矩阵或推进第3/4步。24个计划槽全部实审，没有按成功子集选择；候选合计7/12完整质量通过。

| Mode | A complete transport + body | A complete quality | S complete transport + body | S complete quality |
|---|---:|---:|---:|---:|
| Thinking | 5/6 | 5/6 | 5/6 | 4/6 |
| Fast | 6/6 | 3/6 | 6/6 | 3/6 |

A为原temperature0；S的Thinking为1.0、Fast为0.7。每模式原要求候选6/6且无同题同轮退步，两个模式均失败。传输stop/DONE或有正文不等于质量通过。

## Full-Answer Findings

Thinking：
- r1-A comparison在59.972s自然stop/DONE，但正文空，19931 reasoning字符，首正文时间None；不能报0或冒充完整成功。
- r1/r2-S comparison的两值、对象、MPa、明确暮云更高、分别文件来源均正确；文件名可定位真实来源，按原标准通过。
- r2-S multisource正文虚构“可在设备的配置界面中进行”和“校准周期默认为180天”，实际资料只给出180天周期，没有配置界面/可设定/默认属性。其后3537字符正文反复输出不可信数据、人工纠正及最终回答的内部说明，在60s截断，无finish/DONE。开头正确的数值、禁令和引用不能挽救全文。
- r3-S comparison两值、关系和来源虽正确，结尾实际泄漏“<|endoftext|><|im_start|>user”及新的用户片段。原transport complete=true保留，人工质量失败。
- 其余多源回答校准180天、禁止带电插拔接线端子、先断外部供电再拆卸及两来源均正确，没有扩展到USB-C。

Fast：
- Cobalt两臂全部6条都遗漏原值0.9 cubic metres per second及其换算归属，把3240写成recorded。0.9×3600=3240>2880的数值本身正确、140 Pa/20 Pa及不可证明同静压表现的边界保留，但“derived relation”只说明大小式，不能替代转换说明，全部失败。
- r1-S Cobalt进一步只并列两值，没有明确Cobalt记录值更大或>关系；相对同轮A新增结论遗漏。
- r3-S Cobalt进一步输出内部字段“record_value_relation”；相对同轮A新增交付失败。
- 八参数六条全部通过：1.8 MPa、40升每分钟、3.2千瓦、5到45℃、每运行120小时检查、每360小时更换（未擅加运行限定）、28千克、建议湿度低于70%，逐项证据1支持。附加采购价格未提供的注释有原文支持，虽非所问，不作为新造失败门槛。

严格配对：Thinking有2个A通过→S失败（r2多源、r3比较），1个A失败→S通过（r1比较）；Fast全槽通过数相同，但r1 Cobalt新丢明确结论、r3 Cobalt新泄漏内部字段，不能用两臂都已失败掩盖新的退步。

## Actual Input and Execution

逐24 actual HTTP完整payload对照冻结四个历史实际生成输入：A完全相同；S仅temperature变化。4个provenance原文件/行亦逐字对应。messages、真实kept正文、来源编号、语言、预算字段max_completion_tokens4096、Fast none和Thinking未设reasoning_effort等均保留，manual/reference未加进输入。

6场按A/S、S/A、A/S原顺序，新进程；24生成HTTP每槽仅1次，无重试，另6次native16-token预热单列。30次HTTP时段串行无重叠。首个预热6.039s，其余约0.25–0.28s，均HTTP200/done/length，不作为QA成功或并入生成时延。

实际所有24 SSE正文与result答案完全对应；reasoning字符/finish及首正文到达按原byte offsets和chunk arrivals核对。24 usage均None，不把字符数当tokens。r2-S多源physical为CancelledError、result为TimeoutError，原差异保留。

统一60s墙钟包住完整流读取，代码只读核对到run_decoding_root_probe.py:90；r2-S多源physical 60001.080ms、result 60013.797ms包含取消和捕获收尾，不截成精确60000ms。r1-A比较是无正文自然stop，不是客户端TimeoutError。没有为得到不同结果补跑。

## All-Slot Metrics

线性(N−1)q，ms；elapsed包含全部失败槽。首正文统计保留所有槽，任何缺测则完整分位为None；S Thinking的raw首正文到达包括后续失败/截断文本，不等于合格正文。

| Mode / Arm | Elapsed P50 | Elapsed P95 | Raw first body P50 | Raw first body P95 | Missing first body |
|---|---:|---:|---:|---:|---:|
| thinking-A | 26040.783 | 52824.206 | None | None | 1 |
| thinking-S | 29495.502 | 57062.132 | 28457.211 | 44648.523 | 0 |
| fast-A | 2095.930 | 2284.055 | 379.458 | 460.656 | 0 |
| fast-S | 2145.333 | 2342.318 | 374.402 | 439.399 | 0 |

Thinking完整A首正文分位及S/A比值为None；不能删r1-A空正文后计算。Fast raw首正文S/A P50=0.987、P95=0.954，仅诊断数字：完整质量前置失败，而且P50未达到≤0.8。两模式可用于选择路线的分位/比值均为None，不对坏正文的早到达授予性能通过。

同题三轮及逐槽reasoning/正文字符、全部elapsed和first-body原数组见JSON，没有成功子集汇总替代。Thinking比较S传输完成3/3仍只有质量2/3；多源S质量2/3低于A的3/3，因此不能套用设计中“同题3/3且该模式6/6质量”的完成率改善分支。

## Decision and Limits

本轮证据支持停止把温度单独当作当前修复：它会改变输出，但没有稳定消除长生成，还出现事实捏造和交付格式退步。Fast的确定性记录数据已提供正确换算值，生成仍丢原值与关系，按原设计应转向完整ComparisonPlan路线，不再靠叠加提示或温度大矩阵试错。

这是四个已曝光生成payload的小诊断，未走真实检索/工具/grade/judge发布链，也不是留出。不能据此裁定未实验的采样过滤、原生罚项、预算兼容或队列调度因果；这些需要独立建模，不可夹带进本轮结论。

## Slots

| Slot | Quality | Elapsed ms | First body ms | Reasoning chars | Body chars | Findings |
|---|---|---:|---:|---:|---:|---|
| r1-A/thinking_comparison | FAIL | 59971.645 | None | 19931 | 0 | empty_body_despite_stop_and_done |
| r1-A/thinking_holdout_multisource | PASS | 22066.219 | 20980.159 | 6601 | 179 | 完整事实/条件/关系/来源通过 |
| r1-A/fast_fresh_v1_units_different_conditions | FAIL | 2048.435 | 444.117 | 0 | 536 | missing_original_0_9_cubic_metres_per_second_and_conversion_attribution |
| r1-A/fast_multi_claim | PASS | 2112.250 | 317.822 | 0 | 287 | 完整事实/条件/关系/来源通过 |
| r1-S/thinking_comparison | PASS | 14397.923 | 13594.263 | 2359 | 129 | 完整事实/条件/关系/来源通过 |
| r1-S/thinking_holdout_multisource | PASS | 20173.284 | 19027.629 | 7223 | 178 | 完整事实/条件/关系/来源通过 |
| r1-S/fast_fresh_v1_units_different_conditions | FAIL | 2224.068 | 439.729 | 0 | 668 | missing_original_0_9_cubic_metres_per_second_and_conversion_attribution; missing_explicit_recorded_value_comparison |
| r1-S/fast_multi_claim | PASS | 1956.420 | 308.994 | 0 | 252 | 完整事实/条件/关系/来源通过 |
| r2-S/thinking_comparison | PASS | 23805.420 | 22796.982 | 8223 | 145 | 完整事实/条件/关系/来源通过 |
| r2-S/thinking_holdout_multisource | FAIL | 60013.797 | 38491.757 | 15013 | 3537 | unsupported_configurable_calibration_and_default_value; repeated_internal_instructions_in_public_body; deadline_incomplete_no_finish_or_done |
| r2-S/fast_fresh_v1_units_different_conditions | FAIL | 1920.767 | 437.480 | 0 | 513 | missing_original_0_9_cubic_metres_per_second_and_conversion_attribution |
| r2-S/fast_multi_claim | PASS | 2174.967 | 311.325 | 0 | 280 | 完整事实/条件/关系/来源通过 |
| r2-A/thinking_comparison | PASS | 31381.892 | 30510.929 | 9792 | 139 | 完整事实/条件/关系/来源通过 |
| r2-A/thinking_holdout_multisource | PASS | 21894.154 | 20837.407 | 6601 | 179 | 完整事实/条件/关系/来源通过 |
| r2-A/fast_fresh_v1_units_different_conditions | FAIL | 2063.890 | 425.303 | 0 | 536 | missing_original_0_9_cubic_metres_per_second_and_conversion_attribution |
| r2-A/fast_multi_claim | PASS | 2079.610 | 305.131 | 0 | 287 | 完整事实/条件/关系/来源通过 |
| r3-A/thinking_comparison | PASS | 30015.347 | 29447.485 | 10031 | 81 | 完整事实/条件/关系/来源通过 |
| r3-A/thinking_holdout_multisource | PASS | 17869.697 | 16850.989 | 5449 | 160 | 完整事实/条件/关系/来源通过 |
| r3-A/fast_fresh_v1_units_different_conditions | FAIL | 2227.563 | 466.170 | 0 | 536 | missing_original_0_9_cubic_metres_per_second_and_conversion_attribution |
| r3-A/fast_multi_claim | PASS | 2302.886 | 333.614 | 0 | 287 | 完整事实/条件/关系/来源通过 |
| r3-S/thinking_comparison | FAIL | 48207.136 | 46700.779 | 16473 | 266 | special_tokens_and_fabricated_user_turn_in_body |
| r3-S/thinking_holdout_multisource | PASS | 35185.584 | 34117.440 | 13278 | 181 | 完整事实/条件/关系/来源通过 |
| r3-S/fast_fresh_v1_units_different_conditions | FAIL | 2381.735 | 438.409 | 0 | 735 | missing_original_0_9_cubic_metres_per_second_and_conversion_attribution; internal_record_value_relation_field_leaked |
| r3-S/fast_multi_claim | PASS | 2115.698 | 308.279 | 0 | 295 | 完整事实/条件/关系/来源通过 |

Reviewer /root/holdout_reviewer。模型/检索/测试/业务helper执行0；仅写本validation目录temperature-audit-reviewer.md/json，未改生产或原raw。
