# Defender Review — Comparison Evidence Boundaries

**Date**: 2026-11-06  
**Scope**: requirements/design/tasks、实际失败记录、相关源码及 Reviewed Implementation Detail；独立先审，随后核对 critic。

## Decision

当前 findings 0，无未处置阻断，可进入最小编码与红绿验证。已阅读 `review/critic.md`，其 0 findings 与独立结论一致；不代表真实质量/默认资格已通过。

- `numeric_comparison.py:78` 先将无事实标题当标量，失败即 None；`comparison_plan.py:90` 因此到不了完整记录检查。仅整串匹配当前 anchor+“风量记录”后跳过可切断根因；其余未解析断言仍 None，完整 `_record`、唯一性、条件、缺测及实际 kept 引用不变。
- `planner.py:190` 的 MULTI_CONSTRAINT 原未进入 typed。新增该入口仍要求明确两对象解析成功；两个 facet 排除输出指令，全部所问属性须分别有同一对象归属证据。`continuation_terms` 只供 witness 续接，numeric 不传，避免将跨字段聚合带入单值推导；高优先级路由不改。
- 英文仅增加直接 static pressure setting / supply voltage 续接；仅明确 no/not/missing 句可省 recorded 匹配词，rated/nominal 保留。另一对象/第三方切断归属，负证据保留记录内未知，不变零、不替换为电压等其他属性、不降低相关性阈值。
- 显式 Spanish 映射和目标语言复述规则针对已复现的局部中文输出；保留原问题、引用和条件，无法识别/冲突语言不猜。语法和语言类别的有界覆盖合理，没有实体名、case ID、文件名或答案数值白名单，不需扩成通用 NLU。

## Rejected Hypothesis

| Item | Decision | Evidence |
|---|---|---|
| Defender 最初怀疑 cp02 跳标题后仍被“此记录未提供…”拒绝 | rejected (factual error) | `comparison.py:134` 只续接“本记录”，实际“此记录”在第140行先清空 owner。按原 query/sources 纯函数回放，素湾仅输出标题与“风量为810立方米每小时”，锦鹭仅标题与“风量为0.3立方米每秒”；cp03亦仅标题与零标量。已撤回，无需泛化跳否定 |

## Limits and Validation

cp01 是共享失败，不记 U1 新增回退；cp11 丢失实际已有信息；cp03 已给同0Pa与0=0，不能改称零值当缺测。设计保留这些区别。恢复错误 weak 的正常生成可能由0次变1次：“不加调用”仅指无新增推理轮次/机制，实际调用成本必须报告；不能承诺总次数永不增加。

现有定向红绿、归属正负例、语言/共享提示 golden 和 SSE 的0或1次生成及检查后发布覆盖直接修改范围。提示效果仍须真实复验；先已暴露题，再候选冻结后的新结构独立留出合理。所有失败/超时保留原分母，正确子集耗时不能替代全槽指标或重判旧协议。默认、PII、发布、取消、None、shared_state/API/持久化契约保持。

未改源码/协议/HEAD，未运行模型或测试矩阵；仅按主线程要求，对原始记录做一次 `_owned_attribute_clauses` 纯函数回放以纠正上述推断。尚未编写新留出题。
