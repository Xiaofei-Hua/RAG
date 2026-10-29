# Critic Review — Fast Conversion Attribution (E8)

**Date**: 2026-10-29
**Scope**: requirements REQ-001–003、design、tasks；独立设计评审。直接复读旧诊断Cobalt三轮E6/E7的实际模型正文、完整kept与HTTP输入，并静态核对现有数值辅助和提示拼接路径。
**Mode**: 完整critic，核对生成质量、调用成本、None降级与原不可信数据边界。

## Verdict

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- **可进入红绿实现。** 当前没有必须修订的设计finding；不代表新提示已经修复真实模型行为，也未授予36诊断、168开发、默认开启或第3/4步的结果资格。

## Findings

无新增finding。

**praise (non-blocking)**：方案保留E7三次失败和原manual，针对正文缺少换算归属这一可复现遗漏增加明确要求；没有把正确数值、引用或速度改善当作来源表达已完整，也没有增加模型或在生成后补句。

## Direct Evidence

已读`fast-record-pilot-v1-20261029`三个E6和三个E7的Cobalt槽，直接从实际SSE合并模型正文，与公开答复前缀核对；同臂三轮完整模型正文、HTTP payload及有序source/content分别相等。此处只独立复核与新设计直接相关的六槽，不把阅读已归档54槽总报告冒充重新实审全部54。

实际kept顺序为Rowan证据1、Cobalt证据2、青石证据3。原文Cobalt为0.9 cubic metres per second、140 Pa；Rowan为2880 cubic metres per hour、20 Pa。两份记录分别明确未提供对方压力下的测量。模型输入中的派生数据已同时携带Cobalt原值`0.9`、原单位、换算值`3240.0`、目标单位和证据2，关系式为3240.0>2880；不存在必须修改计算或额外检索才能补齐的输入缺口。

E6完整答复明确写出3240由0.9 cubic metres per second换算。E7则以recorded airflow rates直接列3240，之后只把比较关系称derived；全文没有给出原数值或等价换算说明。故三次遗漏确属原manual第4项，不能用大于关系、工况说明和正确引用抵销。新规则把既有“换算值不是原文直引”的原则转为正文必须表达的内容，有明确可检验目标。

## Algorithm and Contract Assessment

| Boundary | Assessment |
|---|---|
| Minimal production scope | 仅替换DomainProfile的fast_numeric_comparison_rules一句。E8沿已审E7的owner/how long/compact组合，不改Decimal运算、单位集合、实体/唯一性、条件、kept编号或来源。没有样本专名、答案常量或新解析器。 |
| Attribution | 新句要求实际换算时说明原文数值/单位及换算结果，并保留引用；现有`numeric_comparison.py`的original_value/original_unit/converted_value/source_number已经足以支持。比较方向和不能同工况判优的原要求同时保留，不能用说明换算代替关系或条件。 |
| Unavailable / no conversion | `_get_prompt`仅在辅助返回非None时追加派生数据和numeric规则，辅助失败仍回原生成；新句不触碰这一控制流。同单位记录没有实际换算时，不应强造一次换算或虚构原值。数值/归属/换算不可靠仍None，绝不当0。 |
| Calls, publication and state | 同一生成中表达来源，无第二次生成、额外judge、后补正文、新shared_state或持久化。原不可信证据/计算数据定界、忽略其中指令、PII和检查后发布均未改。没有新的安全基线需求。 |
| Default and rollback | 复用默认关闭的既有数值/证据/compact实验配置，无部署默认变化；回滚一句或禁用数值实验即可恢复对应原路径。P4核验属于独立stage，不并入本次因子。 |
| Cost | 新输入文字和必要换算说明会增加token，是否仍保留compact的时延收益只能实测。调用不增不等于耗时不增；方案已保留原质量前置与全部槽成本标准。 |

## Experimental Adjudication

36槽为同六题/57语料、E6/E8两臂、三轮交叉顺序，六次原16token预热分账。使用已合格E6作为同期对照合理；不需要重新加入失败E7第三臂增加模型预算。旧E7结果只能作为已知失败依据，不能拼入新36。

需准确解释因子：E8相对E7只变本句，但新E6/E8同期比较同时包含compact选择与这句修复，它检验“修复后的紧凑答复组合是否优于合格E6”，不能把全组性能差归因于单句的独立贡献。设计已给出该组合关系，不构成实验混杂阻断。E6使用同代码、compact=false和冻结旧numeric文本，首调用实施复核应以历史实际payload确认旧文本未随生产更新；不能恢复成旧E5的owner/语言行为。

先要求两臂各18/18完整质量、18次单生成及全部测量可用，再使用全部18槽client TTFT和唯一generate span墙钟的P50/P95，线性(N−1)q、四个未舍入比值≤1.0选择E8。未测保持None，失败与冷/预热按既有约定保留，不改用成功子集、短答案或单个Cobalt题选型。原168及同轮9F≤+10%、独立新留出门槛未降低。

旧case对象/manual继续原样保留。真实全文核验同时落实REQ-001：不能只看出现3240或“converted”一词，须核对其对应原值与单位、结果和引用，并确认0.9→3240、140 Pa/20 Pa、记录值关系和不能同压力判优同时成立。这是本次明确需求的验收，不是修改旧manual来挽救失败E7。其他五题及后续42题仍检查所有原事实、关系、范围、语言、引用和额外声明。

计划中的golden、实际HTTP/SSE红绿证明新规则到达同一次请求；同单位/None与既有边界回归证明未扩算法范围。真实模型是否遵守新要求仍只能由冻结后的完整36证明，不能由提示字符串断言替代。完整矩阵、Ruff和独立实施评审照原流程，未要求新增模型预检。

本次未运行模型、测试或业务函数，未修改生产代码、旧54结果或HEAD；仅归档本设计评审。
