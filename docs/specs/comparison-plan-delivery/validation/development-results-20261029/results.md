# Development Results

## Decision
**FAIL: compact candidate cannot proceed to unseen holdout or defaults.** 原42已曝光问题和57份资料，E8/E10各一轮、84 API请求、2独立预热。E8完整质量34/42，E10为37/42；程序比较分支改善3题，没有配对退步，39回退答案和实际模型输入逐题相同。候选仍有5项整题失败，不能只凭相对不退步放行。

## Core Findings
五个共享失败分别为单边缺测题的错误开场概括、扫描速度比较丢失A4/灰度/150dpi、两道多来源题丢失V3.4/V4.6、维护周期丢失“建议”性质。它们都违反原始manual，非追加标准。三个程序比较题完整保留原值、换算、压力条件、缺测边界、明确关系及引用。

E10的首段P50/P95为949.242099/2277.731220 ms，E8为1078.356580/3235.772119 ms。这里的一轮分位只作描述，质量失败优先；不能替代9F、三轮及c1/c4原门槛。实际81次生成和2次预热，无额外补写/重试；三个程序结果的模型span缺省为None，非零耗时伪造。

## Next Action
保留已通过三轮诊断的ComparisonPlan，撤回compact因素，复用现有完整evidence-led规则；E6 full对E11 full+plan开展相同84槽检查。没有新增prompt补句或扩大原问题，独立新12题保持未揭示。完整原始结果、失败、自动分数、未知grounding与逐槽独立审阅见同目录归档。
