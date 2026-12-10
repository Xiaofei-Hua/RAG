# Supported Grade and Deep Comparison Critic

**Date**: 2026-11-06  
**Scope**: REQ-009–011，Supported Comparison Relevance Recovery 与 Complete Comparison Plan in Thinking；已读根/core/agent 规范、critic 模板及实际 grade/generate/evidence/ComparisonPlan 源码。独立静态评审，未运行模型、测试或业务函数，未读取新 8 题。

## Decision

新增 Critical/High/Medium/Low **均为 0**。两项最小策略可进入既定红绿实现和独立代码复核；没有理由增加题量、模型调用或泛化门禁。默认保持关闭，U4 既有失败不翻判，U5 须另行冻结实测。

## Actual Failure and Mechanism

U4 Thinking 原始收据确认 cp11 检索 accept/未降级、两源包含已知 0.26 m³/s@45 Pa 及 Norwick 明确未提供风量；物理 HTTP 第166行 grade 在 335.358 ms 返回 no，其后两次 rewrite ReadTimeout（各约60秒）及第三次物理尝试被总预算取消，最终只有180秒限额文案。原 prompt 已允许负证据相关，继续叠提示没有直接依据。

同时 cp02/cp06 分别遗漏 `.225<.3`、`.48>.44`，cp12 将 `.375×3600` 算成2700并错误排序。HTTP第178行judge误支持错误算术，第180行又否定最终比较；结果raw_score=5/7、confidence约.874/high，错误仍已发布。因此仅省 grade 无法闭合整个 Thinking，新增 REQ-011 对应独立已复现生成问题是必要且有界的。

## Boundary Review

- `GradeSkill.execute/aexecute` 原条件边仅返回路由，不写图状态。新策略放在原终态/精确纠错判断后，要求当前 accept、should_generate 字面 True、degraded 字面 False、非空结构化实际证据；以当前用户原题重新检查完整受限语法、原集合版本冲突、全部已知概率和两对象完整 witness。它不依赖被工具简化后的空 facet 列表，也不把缺测当0、把相关当肯定答案。证据转回 Document 可复用现有 `evidence_to_document`，保留真实 metadata/分数来源。
- 抽取 `comparison_is_supported` 后 selection 仍保留原 plan 一致、字面对象记录及跨源依赖退回，原12题选择 golden 不变。未知/异常只表示快捷判据不可用并回原 grade，不制造模型分数或更新 confidence；无新 shared_state、持久化或实例请求状态。
- `core/retrieval/comparison_plan.py:78–157` 已以整题及完整记录匹配，拒绝额外字段/属性、同对象重复与非完整记录，精确关系来自同一既有数值实现。Deep 仅在 general 默认 profile/生成 prompt、本地 shared-generation、完整未降级 kept、无历史和普通工具混合条件下复用原 build/render。实际 kept 编号决定引用，不重建文件名归属，也不扩大 Fast 解析语法。
- `GenerateSkill.execute:280–327` 与 `aexecute:791–825` 的既有结构允许只替换 answer 的产生方式，随后共用冲突提示、深度 NLI、confidence、预算取消检查及原状态写回；mandatory PII/输出检查和持久化仍在外层原流程执行。设计已明确禁止提前 return 弱检查结果，因此不等同将 Fast 的未核验发布搬到 Thinking。

`praise (non-blocking)`：相关性捷径与精确完整正文是两个独立开关和两种证明。cp11 的缺测只使 grade 认可相关，仍由正常生成表达未知；只有已有计划覆盖的 cp02/03/06/08/10/12 才省生成。双属性、保修、温差、多记录冲突继续原模型，保持最小适用范围。

## Existing Validation Plan

按三段式所列直接红绿即可：grade 明确缺测时不调用预设 no 模型；同步/异步、关闭、未知、额外义务、终态/降级/异常回原；Deep计划以错误算术/漏关系的模拟生成验证模型未被调用，并核对自定义 profile、历史、工具和裁剪回原。进程内 JSON/SSE 使用真实 harness 验证省 grade/generate 后仍执行 grounding、None/PII 及检查后发布/持久化，复用原计划与公开生成契约回归。

真正收益按新冻结 U5 物理 HTTP、完整质量与阶段时序裁决，不以本静态结论宣称 cp11 已恢复或所有内部核验指标更优；不需要为这项复用重复无关全量测试。
