# Design

## Evidence and Hypothesis

E7首轮实际Cobalt回答为“The recorded airflow rates are … Cobalt blower 3240.0 m³/h”，随后只把数值比较关系称derived，未说3240是0.9 m³/s的换算。原query要求统一单位且manual要求present 3240 as a conversion；值与方向正确不能替代来源性质。完整54已完成独立实审：E5 9/18、E6 18/18、E7 15/18；三轮同一转换表达遗漏，E7不能按速度改善入选。旧54归档后才实施本阶段。

延续fast-record-answer已完成的规则/证据研究和grounded-numeric-comparison的有来源计算路线：确定性层提供原文值、单位与换算结果；生成层须把计算与直接原文区分，减少重复不等于消除来源性质。此前陈述“换算值是计算结果，不是原文直引”没有直接要求在正文显式说明，是本地可验证假设；不增加模型或扩泛型单位解析。

## Change

仅修改DomainProfile的fast_numeric_comparison_rules一句：
原“换算值是计算结果，不是原文直引。”
候选“实际发生单位换算时，须在正文明确说明换算结果及对应的原文数值和单位，并保留引用；不得把换算值写成原文直引。”

E8=E7的已审owner/how-long/compact＋此句。E6基线使用同代码但compact=false且原E6 numeric规则冻结（本地应用，不用当前新规则冒充）。已有numeric_comparison提供的原文数值/单位与record_value_relation继续提供可信计算，不改变数据/单位范围或唯一性。无post-processing、第二次生成、额外judge、额外state、持久化、阈值及模型/默认变化；数值辅助不可用仍None回旧有据答复。所有flag保持false；回滚本句或禁用原数值实验。成本是少量提示和必要转换说明token，实测报告，不声称必加速。

## Validation

先本三段式归档docs/specs/fast-conversion-attribution，独立并行critic/defender后编码。golden和真实HTTP/SSE的数值提示回归先红后绿；既有missing/None、同单位与不同单位/多实体/条件/无额外调用回归保持。复用已稳定全矩阵，因本次prompt实际有变，定向后再跑完整unit/E2E及Ruff，独立实施评审；无前端改动。

完整旧54保留，E6若合格仍不能把失败E7挑选为可用候选。新36为E6/E8两臂6题×三轮，交叉顺序E6/E8、E8/E6、E6/E8；每场原native16token预热，完整57资料；原case对象/manual不改。E8/E6各18必须完整质量合格、18真实完成单生成及测量可用；全部18的client ttft和唯一generate span墙钟P50/P95均按线性(N−1)q、四比值≤1.0方可选择E8。未测None不选成功子集；无质量退步且实际时延获益才继续原168、独立新12及原同轮9F≤+10%正式门槛，不能用失败基线取巧。没有额外新门禁或降低旧门槛。

## Readiness

本阶段仅解除已复现的转换来源表达遗漏；不能凭一个题修复默认启用。P4核验契约独立继续，3/4仍待精确组合的完整质量/正式性能资格以及混合排队/段落后置条件证据。
