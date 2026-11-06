# Implementation Critic — Comparison Plan Scope

**Date**: 2026-11-06  
**Review target**: 当前工作树相对 `da198914` 的 planner/helper 与关联单元、进程内 API diff，以及本 spec。  
**Review mode**: 完整 critic；独立静态代码评审。未读取其他实现评审，未运行模型或测试。  

## Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- 结论：未发现本修复的阻塞问题，实现与已批准设计一致。可以继续既定完整后端矩阵及归档；本报告不代替尚未执行的矩阵，也不给候选组合新的默认资格。

## Findings

无新增 findings。当前 diff 限制的是 typed 接管范围，未将基线共同的 facet_gap、条款漏召回或生成零值错误扩入本修复。

## Code Review

| Boundary | Evidence | Assessment |
|----------|----------|------------|
| 检查先于覆盖 | `core/retrieval/planner.py:152–158` | typed 非空后先核对完整问题；否定时清空本次 typed，尚未改动原 facets/query_type。不存在先覆盖再尝试恢复的残留状态 |
| 原计划完整等价 | `planner.py:159–167`，`tests/unit/test_typed_comparison.py:47–51` | 拒绝接管后继续使用原 query_type/facets、final_k 和 channel_health；typed 为空也不会写 facet_anchors/attribute。单元以整个 RetrievalPlan 等价断言覆盖预算、权重及其余字段，而非只比较 facet 数量 |
| 英文完整性 | `core/retrieval/comparison_selection.py:24–58` | 主体模式从句首匹配，末尾只允许结束或逗号；逗号后的每个子句必须完整属于已有白名单。新增 `giving each value` 是大小写归一后的整句相等判断，不能吞掉其后的保修要求；分号附加问题不被当成已覆盖 |
| 中文完整性 | `comparison_selection.py:59–68` | 主体及允许的表达尾句使用 fullmatch，三个纯表达/条件选项没有通配尾部。新增“并分别给出数值”不能匹配“并分别给出数值误差”；带未表示前置条件或独立保修子问的实际失效形状回原计划 |
| 既有 golden | `tests/fixtures/typed_comparisons.json:3`、43、51，`tests/unit/test_typed_comparison.py:14` | 新增表达尾句均有原 fixture 来源；原 golden 未改写，已有实体、属性和预算断言继续约束修复。未扩展更多数值或比较题型 |
| helper 共享与调用方 | `comparison_selection.py:19`、79，`planner.py:150` | 原 helper 改名后 planner 与原相关性/selection 链继续用同一判断；检索源码与测试中没有遗留旧 helper 名引用。没有新增全局状态或缓存 |
| None 与异常 | `comparison_selection.py:84–86`、95–97，`planner.py:168–173` | 未改变评分检查或把 None 转为 0。正常“不覆盖”保留原计划；检查异常仍进入既有 degraded bounded safe plan，selection 异常仍保留原证据。未修改重试预算或过滤范围 |
| 调用及发布范围 | 源码 diff 与 `design.md:12–21` | 无新增 LLM 调用、默认开关变更或发布检查绕过。部分问题恢复原计划可能比错误的两条查询增加检索次数，这是恢复原行为，不能宣称本修复带来整体提速 |

**praise (non-blocking)**：修复在 planner 的覆盖动作之前落地，单元比较完整 plan，直接验证了需求的核心不变量；没有用“最后答案看起来正确”掩盖规划错误。

## API Test Review

新增 `tests/e2e/test_fast_record_answer.py:154–212` 覆盖中英文附加问题及流式/非流式四组合：

- 使用实际 client 调用 `/api/chat` 与 `/api/chat/stream`，接入真实 Fast 方法、真实 RetrievalWorkflow 及 RecordingPlanner 形态的子类。记录的不是底层每个 facet 的派生子计划。
- `incoming == [query]` 保证完整原问题送入 workflow；`plans[0] == baseline` 验证实际 planner 输出和关闭 typed 时的完整原计划相同。
- 返回空证据的 fake retriever 不尝试模拟“保修问题已回答”。`sources == []`、`confidence is None` 对真实 API 终态作有限且适当的检查；这些用例证明范围保留，不证明旧召回已修复。
- 两个 API 入口均实际调用 planner，避开了只测试低层直接 HybridRetriever 端点而未经过待修逻辑的问题。

**praise (non-blocking)**：将早先误认 facet 子计划的测试替身改为记录实际 planner 结果，是正确的测试修复；没有修改产品逻辑来迁就错误断言。

## Validation Evidence and Remaining Work

以下执行状态来自实现方本次交接；本评审检查了相应测试代码，但没有自行重跑或读取原始测试日志：

| Check | Reported result | Interpretation |
|-------|-----------------|----------------|
| 新增 unchanged-route 产品回归 | 实现前 4 failed、8 passed | 新增四个真实范围边界先红 |
| 三个关联单元文件 | 123 passed | 已有 typed golden、范围边界及关联单元回归为绿 |
| 新增实际 API/workflow/planner 用例 | 4 passed | 中英文 × 流式/非流式通过 |
| API 初次 fixture 失败 | 4 failed，随后修正 RecordingPlanner | 属于测试替身取错层级，不能列为产品红→绿证据 |
| 完整后端矩阵 | 交接时尚待一次运行 | 由主任务执行，完成后再更新 tasks 与验证归档 |

既有 None/缺失评分、异常降级和预算用例仍在关联测试中，源码没有改变这些判定；本次也未虚构新 helper 异常注入已被单独执行。最终归档应保留产品回归与 fixture 修正的区别，并填写真实矩阵结果。

## Limits

本修复能阻止额外子问被 typed 局部计划覆盖，但不会让原有完整计划自动召回 QZ-14，也未修复 ih2_05 的生成错误。冻结 v2 运行结果保持原判，修复后源码不能冒充该轮已测版本。
