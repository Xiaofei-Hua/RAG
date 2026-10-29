# Single-temperature Results

2026-10-29，冻结HEAD 1724d4f，实际12:40:43–12:48:14 UTC。24次生成与6次原短预热完整结束，无补跑、重试或弃样。两模式均不合格，不实施采样改动，不扩大失败因子矩阵。

| Mode | Original T0 whole quality | Changed T whole quality | Decision |
|---|---:|---:|---|
| Thinking | 5/6 | 4/6 | FAIL，r2多源新增无据设置说明并循环到60秒；r3比较泄漏特殊token |
| Fast | 3/6 | 3/6 | FAIL，三轮Cobalt转换出处遗漏仍存在，候选另有关系遗漏和内部字段泄漏 |

原T0比较r1虽200/stop/DONE但没有正文，first_body_ms=None。候选不能用完整传输掩盖质量退步。Thinking完整TTFT分位/比值因缺项保持None。Fast原始首正文P50/P95比值为0.986676/0.953855，但质量前提不成立；这也不是应用受检首正文时间。

已验证根因边界：原生引擎T0走greedy并忽略抽样过滤，presence/repeat参数没有执行，不等于T0是循环唯一成因。独立调温结果反证了“仅调温就能修好”的路线。单执行位仍会放大长生成占用；本诊断没有测纯排队。现转向可确定比较计划直接交付，后续Thinking仅最终生成无思考需另行独立设计和对照。

原四份输入、逐调用输入/所有reasoning/content、失败/None和各时延见temperature-results-20261029.tar.gz；独立逐条完整审计见temperature-audit-reviewer.{md,json}。全部默认保持false，未改部署或共享运行时。
