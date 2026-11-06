# Critic — Comparison Evidence Boundaries

**Date**: 2026-11-06  
**Mode**: Independent full critic, scoped to reproduced retrieval/generation failures.  
**Objects**: requirements/design/tasks, including the precise implementation clarification recorded before coding.

## Decision

Critical 0 / High 0 / Medium 0 / Low 0。无未决阻断，可按已明确的最小范围编码；不代表修复已通过真实质量验证或获得默认资格。

## Evidence and Invariants

- **praise**：四类改动对应已复现原因，未把所有问题归为模型能力不足。`numeric_comparison.py` 的失败确发生在无事实标题先于真实标量被枚举；仅跳过 `re.fullmatch(re.escape(anchor) + "风量记录", clause)` 可让真实值可达。其他解析失败仍为 `None`，完整计划的 `_record` 继续保留条件、交叉缺测、唯一记录及 kept 引用。实际“此记录”缺测句不被当前 owner 续接枚举，无需泛化跳过否定句。
- `planner.py` 在 typed 开关下纳入 `MULTI_CONSTRAINT`，仍以既有明确双对象解析成功为前提，能避免 cp01 输出要求成为 facet；视觉/全局/程序优先路线和原问题不变。多属性 witness 以每属性均被同一对象拥有的片段覆盖为准；可选 `continuation_terms` 传全属性只用于字段续接，numeric 不使用，避免把跨字段聚合带入严格单值推导。
- cp11 的英文续接只覆盖已复现的 static pressure setting / supply voltage 直接字段；负证据仅在明确 no/not/missing 条款中允许省略 recorded，nominal/rated 等语义限定保留。第三方/另一对象仍切断归属，缺值、分数未知及异常不会变零，也不降低相关性阈值。
- 显式 Spanish/西班牙语 hint 与“依据须目标语言复述”针对真实模型输入保留要求却局部中文的失败；不改变引用/条件、PII或检查后发布。提示共用来源与原单次生成路径，无新 shared_state/API/持久化、重试或核验绕行。

## Verification and Cost Boundary

已定红→绿范围足够：精确标题与事实标题、零值/逆换算、多属性正负归属、明确缺测/第三方/未知分数、语言及共享提示 golden、进程内 SSE 的0或1次生成和检查后发布。保留定向矩阵后一次全量矩阵，以及先用已暴露题真实开发复验再另冻新留出；不追加其他语法或防御门禁。

“不增加模型调用”按不新增额外推理轮次理解：恢复原先错误 weak 拒答的题，实际可能由0次变为1次正常生成，该成本必须按 REQ-006 全槽记录，不能声称总调用数永不增加。此为既有完整回答路径的成本边界，不要求新调用机制。

本评审为静态源码/设计核对，未运行测试、模型或编译，未修改生产代码、协议或 HEAD。细节实现与真实收益仍由后续红绿及实际结果确认；旧 U1 失败不重判。
