# Defender Report — Grounding Contract Only

**Date:** 2026-11-06  
**Decision:** 无阻断发现；允许实现、冻结并执行所列16个逻辑NLI槽。仅准入该冷诊断，不授予生产默认或完整API资格。  
**Scope:** 独立审阅三段式、protocol-v1.json、fixed-inputs-v1.json、范围报告及复用函数；未读取另一评审，未运行模型或测试。

## Decision and Evidence

| Review point | Verdict / evidence |
|---|---|
| 单因素身份 | design.md:9–10 将现有 single 指令与 schema 作为一个完整契约因子。两臂保留 thinking、原预算字段和其余开关；不能分别归因文字或 grammar，也不能以旧 none/compat 组合的零值失败直接否决此不同条件的对照。 |
| 精确输入 | legacy_intro 与 legacy_fact 的 claim/context/source_payload 分别与 mixed 原始 JSONL 第5/7行完全一致；零值错句/对句及完整 context 与既有 batch 固定材料完全一致。四个 group 各1条，没有删引导句、裁剪来源或暗送期望答案。 |
| 标签与理由 | 引导句 expected=null 仅指不设事实真值标签，并非期望运行时 None。三个事实标签有资料及0ms=0s依据；应逐项审查完整理由，不能只凭合法JSON。legacy_fact 的8W/9h有支持，但原 context 无文件名映射，该限制应继续单列，不能假称来源身份已获核验（scope-review.md:29–32）。 |
| 旧预算边界 | 既有5918 completion tokens已反证当前 wire4096是有效封顶的说法。design.md:10 明确保留该行为，未趁本实验同时修映射或关闭思考；实际token、超时与重试仍必须记录。 |
| 复用路径 | group_result:21–54 对单声明保留一个位置、原完整context、180s RequestBudget、None与异常；aentail_many 的单项委托沿原 aentail。新启动器仅复用函数，不能直接执行会强制 none/compat 的旧CLI（scope-review.md:20–25）。 |
| 固定成本与停止 | K0/K1/K1/K0、每场4条串行、独立进程/cache，合计16逻辑槽及4次零输出预载。16不是含SDK重试的绝对HTTP上限；60s/1次SDK重试、每组180s均保持，无实验级补跑，环境无效保留未执行None并停止（design.md:14）。 |

## Acceptance Boundary

候选两轮三个硬事实正确且可用，是这次直接核验用途的有限语义边界，不是要求全部RAG生成、语言或内部指标全面优于基线。必须保留K0超时/空正文的计划分母；K1恢复可用可以记为恢复，不能把缺失补0或只挑成功槽宣称速度比。基线与候选的未知、错误bool和理由失真应分列（design.md:15–16）。

只有局部改善且满足原边界，才有另冻新题及真实API验证的依据；若仍不可用或出现语义错判，保持此因子off并停止，不连带阻止独立CONTROL/引擎研究。引导句的无事实属性可以如实解释，不得靠它要求所有资料先额外提供同义定义。

## Implementation Boundary

实现前已有明确的最小测试范围：仅single因子改变、完整claim/context、未知保留及无补跑。实施复核应确认K0原wire不动、K1使用当前profile而非旧P1覆盖，两臂均未意外出现reasoning_effort=none或max_tokens映射。该项属于本设计已有的直接因子验证，无需重跑全后端矩阵或增加模型试验。

本次无Critical/High finding；四条均为暴露诊断材料，重复不等于新独立题。原NLI格式冲突是可验证假设，不先宣称全部长思考由它单因造成。默认与发布边界保持不变。


## Pre-freeze Label Correction

在任何真实K0/K1调用之前，认可将 legacy_fact 的 whole-claim expected 改为 manual-only，并单列 factual_component（8W、9小时）=true。原声明包含文件名归属，而 bare context 只有片段与正文，不能强求对整句无条件支持；原文本、context、payload和16槽均保持。若理由因缺少文件映射而保守拒绝，应记录 caller 的证据边界，不记为数学或事实退步；但不得否定已经给出的8W/9小时事实。两个零值整句仍维持明确false/true硬标签，intro仍为manual-only，人工标签不进模型。设计中的“三个硬事实全支持”应同步改为这两个硬标签及上述分项审查，避免文字继续形成旧门槛。此为事前标签粒度修正，不是根据结果放宽标准；不授予当前开关默认资格，真实API阶段仍须审完整事实与来源。
