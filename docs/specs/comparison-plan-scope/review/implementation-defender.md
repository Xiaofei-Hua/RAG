# Implementation Defender — comparison-plan-scope

**Date:** 2026-11-06  
**Workspace:** `/home/outsiderzz/Projects/RAG-scope-fix`  
**Scope:** 当前两个生产文件、关联 unit/API 测试及三段式设计；独立审阅，未读 critic。

## Decision

**未发现新增实质阻断，最小实现与已评审设计一致。** 这次修改直接阻止局部比较覆盖整问，同时保留原有 typed golden 的纯表达尾句。没有扩大数值/实体解析、改变默认、模型参数、核验或发布路径。

## Source Review

- `core/retrieval/planner.py:149–158` 在任何 typed facets/query_type 赋值之前调用 `comparison_request_is_closed(query, *typed)`；拒绝时把 typed 设为 None。因此原 `_classify/_facets` 结果继续进入 `_build`，且后续 facet_anchors/attribute 不会被错误填入。既有 original-query、预算和未知语义得以保留；不是只保留一个正文字符串而仍让错误元数据影响 coverage。
- `core/retrieval/comparison_selection.py:19–69` 仍对原文本与原 anchors/attribute 做完整受限匹配。新增英文 clause 必须恰为 `giving each value`；中文增加两个完整纯表达尾句。没有裁尾再试、宽泛 `.*` 放行、实体白名单或案例答案常量。`数值误差` 与额外保修并不等于这几个纯表达尾句。
- `comparison_is_supported` 继续调用同一个重命名后的 helper。已搜索生产与测试引用，未见遗留 `_closed_question` 调用。原 score/witness/版本冲突及 selection 的跨源引用保护未被改动；放行表达尾句不会自行把相关性或缺测改成已证明。
- 新检查仍在 planner 原 try/except 内；selection/相关性路径也保留原异常退路。没有新增状态键、持久化、网络调用或模型调用。不受支持但正常的问题回原计划；异常按原 bounded degraded plan 处理，不伪造 0 分。

## Tests and Evidence

`tests/unit/test_typed_comparison.py:39–51` 新增四个问题，覆盖实际中文附加保修、英文分号/逗号附加保修和“数值误差”这一非纯表达尾句。开关前后比较完整 dataclass，能发现 facets、类型、预算及 anchor 元数据变化；既有 `:14–25` golden 同时保留支持范围与预算，未为绿色结果修改 fixture。

`tests/e2e/test_fast_record_answer.py:154–212` 使用真实进程内 client、原 Fast 实现和 `RetrievalWorkflow`，以继承自真正 `RetrievalPlanner` 的记录器捕获整题计划。JSON/SSE × 中英文四槽检查原问题未改、首计划与关闭 typed 时相同，且后续记录仍保留原 facets/空 anchors。空 retriever 返回真实安全终态，source=[]、confidence=None；没有伪造一个正确回答来掩盖规划错误。该测试证明规划接入与发布 None 边界，不证明跨源保修召回已修好。

主线程提供的执行记录为：四项新增 unchanged-route 先 **4 failed / 8 passed**，实现后三个关联 unit 文件 **123 passed**，进程内 API 四槽 **4 passed**。API 最初四项失败来自夹具把逐 facet 子 plan 当整题计划，修为 RecordingPlanner 后通过；这部分明确是夹具修正，不算产品红测。本次本人只读复核，未自行运行测试；写入本报告时尚未定位原日志，因此这些计数归属主线程提供记录，不冒称独立重跑或已核日志。最终矩阵及 fix commit 尚待主线程按既有任务归档，不新增验证门槛。

## Limits

本修复关闭的是已复现的“typed 局部覆盖整问”机制。恢复原计划可能增加原来被错误省去的检索工作，不能称每题提速；原共享条款召回不足、自由生成零值错误及冻结 v2 FAIL 均保留。它不启用任何候选，也不改变另一个工作树正在运行的 64 请求。当前未发现需要扩展本补丁范围的具体缺陷。
