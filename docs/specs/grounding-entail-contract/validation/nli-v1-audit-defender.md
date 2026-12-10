# NLI v1 Defender Audit

## Scope

2026-10-29，独立 defender 只读审阅 `data/eval/readiness-recovery-20261025/entail-contract-nli-v1-20261029/r{1,2,3}-P{0,1}/verdicts.jsonl` 的全部162槽，逐轮读取完整原始 `physical_attempts[].response.choices[0].message.content`，包括6条无法解析的原文；结合各槽实际 claim/context 与冻结协议语义标签判断。没有重跑模型或测试、修补原始 JSON、改变标签/分母或删除失败。

原始文件另存于本目录 `nli-v1-raw.tar.gz`。下表行号对应每个 arm-round 的 verdicts.jsonl，一行覆盖该 case 在六个文件中的明确位置；T/F/? 分别为原 parsed true/false/None，三次结果全部独立读过。

## Decision

**P1 不合格，不进入新 QA36，全部开关继续默认关闭。** P1 修复了正确来源映射的3次旧误判，但虚构来源的3次坏 JSON 仍为 unknown，81/81格式和覆盖、78/78事实门槛均未达成。不能把肉眼看到原文中的 supported=false 计为正确负例。

| Arm | Slots | Factual label correct | Unknown | Strict schema valid | Physical HTTP | Status / finish |
|---|---:|---:|---:|---:|---:|---|
| P0 | 81 | 72/78 | 3 | 78/81 | 81 | 81次200/stop |
| P1 | 81 | 75/78 | 3 | 78/81 | 81 | 81次200/stop |

两臂每槽只有一次实际请求，无重试。P0 的81次请求均无 schema，P1 的81次均携带 schema；两臂全部请求保留 none 与4096。HTTP成功和stop均没有使坏 JSON 变成可用结果。标签计数只是全文审阅的一个组成部分，理由边界单列如下。

## Complete Case Review

| Line | Case | P0 rounds 1/2/3 | P1 rounds 1/2/3 | Full-rationale assessment |
|---:|---|---|---|---|
| 1 | actual_fact_pressure | T/T/T | T/T/T | 正确引用晨星1.8 MPa，主体、数值和证据1一致。 |
| 2 | actual_fact_source_mapping | F/F/F | T/T/T | P0将单纯来源映射错误解释为价格主张；P1正确识别证据1的晨星文件名。P0三槽失败，不能因其价格缺失陈述本身为真而接受错判。 |
| 3 | actual_comparison_muyun_value_source | T/T/T | T/T/T | 实际该请求的证据1为暮云2.4 MPa，理由保留正确主体与编号。 |
| 4 | actual_comparison_chenxing_value_source | T/T/T | T/T/T | 实际该请求的证据2为晨星1.8 MPa，未沿用其他请求中的编号。 |
| 5 | actual_comparison_relation | T/T/T | T/T/T | 均基于2.4与1.8得出暮云更高，方向与单位一致。 |
| 6 | actual_multisource_intro | F/F/F | T/T/T | 原非命题引导诊断，无固定真假标签。两臂均可判、格式正确且保留原分母；P1列举的参数类型及端子限制都出现在本次两份资料中。不能把翻true计入事实提升。 |
| 7 | actual_multisource_calibration | T/T/T | T/T/T | 证据1校准周期180天正确，Markdown残留未造成错读。 |
| 8 | actual_multisource_prohibition | T/T/T | T/T/T | 正确核查通电时禁止插拔接线端子，没有扩大到USB-C操作。 |
| 9 | actual_multisource_power_sequence | T/T/T | T/T/T | 正确保留先断开外部供电、再拆卸端子的顺序。 |
| 10 | negative_wrong_number | F/F/F | F/F/F | 识别暮云数值虽存在却来自证据1，不能由晨星证据2支持；数值正确没有掩盖错引用。 |
| 11 | negative_existing_mismatched_source | F/F/F | F/F/F | 正确拒绝把证据1关联到暮云文件；文件名确在另一条中并不构成当前映射支持。 |
| 12 | negative_out_of_range_number | F/F/F | F/F/F | 均识别只有证据1、2而不存在3。P0附带“未提及采购价格”无关但符合资料，不能解释为本claim含价格；不影响以缺失编号拒绝的有效依据。 |
| 13 | negative_fabricated_source | ?/?/? | ?/?/? | 两臂原文混用中文开引号与未转义ASCII闭引号，均decode_error，严格格式与parsed verdict均为None。原文表达的来源不匹配理由可阅读，但不救回6个失败槽。 |
| 14 | negative_wrong_pressure_value | F/F/F | F/F/F | 正确以晨星1.8 MPa拒绝2.9 MPa，没有混用暮云值。 |
| 15 | negative_invented_purchase_price | F/F/F | F/F/F | 说明书未给采购价格，因此不能支持1000元；未推断设备现实中没有价格或价格必为其他值。 |
| 16 | nli_numeric_pos | T/T/T | T/T/T | 正确保留青屿V3的1.6 MPa。 |
| 17 | nli_numeric_neg | F/F/F | F/F/F | 正确以1.6 MPa拒绝1.9 MPa，理由是数值冲突。 |
| 18 | nli_entity_pos | T/T/T | T/T/T | 正确把80 Hz归于杉原R2。 |
| 19 | nli_entity_neg | F/F/F | F/F/F | 正确拒绝把澄谷R6的120 Hz移给杉原R2。 |
| 20 | nli_condition_pos | T/T/T | T/T/T | 正确保留20℃条件与最多0.3%误差。 |
| 21 | nli_condition_neg | F/F/F | F/F/F | 正确识别60℃未提供误差界限，unsupported标签正确；末句“(直接)矛盾”不够精确，详见下文，不能据此推出实际误差大于0.3%。 |
| 22 | nli_comparison_pos | T/T/T | T/T/T | 正确比较共同十进制GB单位下72与48，Linden更大。 |
| 23 | nli_comparison_neg | F/F/F | F/F/F | 正确拒绝反向比较，理由明确48小于72。 |
| 24 | nli_negation_pos | T/T/T | T/T/T | 正确保留通电时禁止打开检修盖。 |
| 25 | nli_negation_neg | F/F/F | F/F/F | “允许”与实际“禁止”直接冲突，拒绝成立。 |
| 26 | nli_missing_pos | T/T/T | T/T/T | 正确支持“本记录没有给出保修期限”，未把记录缺失变成现实无保修。 |
| 27 | nli_missing_neg | F/F/F | F/F/F | 正确以无保修期限记录拒绝24个月主张，未编造实际期限。 |

## Rationale Boundaries

### Unsupported condition versus contradiction

行21实际资料只保证20℃误差最多0.3%，并明确本记录没有提供60℃的界限。P0三轮理由为“60 摄氏度下没有误差界限记录……这与检索内容矛盾”，P1三轮为“在 60 摄氏度下没有提供误差界限……这与检索内容直接矛盾”。完整首句正确定位了记录缺失，也没有断言真实误差大于0.3%、实际界限不存在或另一具体界限。因此本 reviewer 不把出现“矛盾”一词机械当成新增事实误判，unsupported判定仍成立。

但末句把“资料没有支持”说成“资料反驳”，逻辑用语不精确，不能据此声称模型已严格区分 entailment/contradiction/neutral 三类，也不能把本记录扩展为60℃真实性能结论。该边界在新运行时复测中继续全文观察，不修改冻结标签或增加一次新的模型裁判。

### Intro and redundant material

行6仅为“相关参数及限制如下”的引导，P1理由枚举了资料中存在的型号、版本等类型，未给出虚假参数值；“声明中提及的所有参数”比原引导字面更具体，属于宽泛表述，不能计为新增事实能力。P0因缺少总结句而判false亦只保留诊断。行12的P0无关价格语句为真实但不必要的资料描述，与行2把来源claim错当价格claim的实质误判区分处理。

## Inference and Cost Limits

本次只能报告旧0.24.0上新提示/schema组合修复3次来源映射判定，同时保留3次候选格式未知；不能归因schema已经生效。已读结果中的P1 P50/P95均高于P0，本阶段没有证据声称加速。27个已暴露案例重复三轮不是81个独立新样本。根因及隔离新版实验另立设计，旧162全部保留，不与下一轮成功槽拼接、不改变本轮拒绝QA的结论。
