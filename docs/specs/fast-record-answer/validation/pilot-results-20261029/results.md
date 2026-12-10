# Pilot Results

冻结HEAD f231db7，完整57语料、原6已暴露诊断题、E5/E6/E7三轮，54真实API问答与9native预热。旧E5的owner及numeric静态alias、language regex、三规则均冻结，首调前完整HTTP mock验证；没有模型/预算混杂。

独立全文/实际kept审阅：E5 9/18（两个weak＋英语中文三类，各三轮）、E6 18/18（9改善、0回退）、E7 15/18（相对E6三回退）。E7三轮Cobalt数值3240/方向/140Pa与20Pa/不能同工况比较均正确，但只称recorded airflow与derived relation，未按原manual第4项把3240呈现为单位转换。没有把正确关系替代来源性质，也没有事后修改标准。

| All18 observed | E6 | E7 | E7/E6 |
|---|---:|---:|---:|
| Checked body P50 ms | 2436.98 | 1729.37 | .70964 |
| Checked body P95 ms | 4836.72 | 4215.89 | .87164 |
| Generate interval P50 ms | 1757.95 | 1191.54 | .67780 |
| Generate interval P95 ms | 3756.55 | 2163.40 | .57590 |

四比值下降但18/18质量前置失败，不能选择E7或自动进入原168。E5/E6/E7分别12/18/18次生成HTTP、39/27/27次检索；48完整stream stop/[DONE]保留，观察器complete_body=false未被覆盖，未收到usage故token未知。所有原样本/失败/预热及完整评审在本目录raw包。

下一步fast-conversion-attribution按原条件修补显式换算说明，再以冻结合格E6对照E8；不是补跑E7拼接成功结果。默认off及3/4门槛保持。
