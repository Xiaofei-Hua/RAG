# Design

## Evidence and Hypothesis
`typed_comparison` 允许在问题中识别一段比较；`RetrievalPlanner.plan` 却把非空解析当成整题覆盖，覆盖原 facets。后面的证据选择已有完整问题资格检查，但不能恢复在规划时已丢掉的义务。因此把既有资格检查用于实际覆盖动作，能够消除这条新增丢项机制。无需扩大实体解析、换模型或追加调用。

## Algorithm and Boundaries
复用 `comparison_selection._closed_question` 的保守完整问题检查，改为明确命名的共享 helper；planner 在写入 typed facets 前调用。无法覆盖则将本次 typed 结果置空，保留之前计算的原 facets/query_type；不裁掉尾部再重试解析，不把附加子问当可选。

为保留已经通过的 `typed_comparisons.json`，完整问题检查同时接受现有 planner 已承认的纯表达尾句：中文“并分别给出数值”“并列出文档给出的数值”和英文“giving each value”。这些尾句不引入新属性；额外保修、工作温度、数值误差等事实要求仍不能通过。保留现有单位和同静压尾句边界，不扩展更多题型。helper 仍以原 anchors/attribute 校验，selection 和相关性复用继续调用同一检查。

## Architecture and State Contract
变更仅在 planner 的局部状态和已有 helper；无 REST、messages、shared_state 新键或持久化。全局开关和默认值不变。未覆盖问题得到与 typed 关闭时相同的原计划，包括预算、原问题和所有原 facets。已有判断失败由 planner 的安全降级处理，None 不代表零相关性。

## Benefit and Cost
直接收益：不再通过删除用户子问制造虚假的 coverage accept。CPU 增加一次线性问题匹配，无模型调用或新检索预算。被拒绝接管的附加子问题恢复原检索策略，可能比错误的两方面计划多执行已有检索；这是恢复义务的必要成本，不称提速。其余完整比较保留已经测得的调用节省条件。本修复不承担此前共享的 facet_gap/跨来源条款召回改造。

## Validation and Experiment
先将真实 ih2_07 形状及英文附加保修问题加入 unchanged-route 回归并记录红；再最小实现和绿。保持原 typed golden，覆盖真正额外参数尾句不被吞掉、标准纯表达尾句仍可接管。进程内 API 比较同题开关前后的请求计划和原始问题保留，不用完整答案模拟器掩盖 planner 差异。沿用现有 None/异常降级用例。迭代只跑关联单元与 API；最终合并前按仓库矩阵验证。当前64真实模型实验继续在另一固定工作树运行，不受本修复影响；新版本不冒充该轮被测源码。

## Rollback and Safety
回滚本提交或关闭已有 typed flag。无新安全边界、用户数据、模型或发布策略变化。PII、取消、原 grounding/发布检查不变。该修复仅保证完整问题资格，不能据此宣称所有比较回答正确；真实生成的新零值错误仍独立阻止其组合默认。
