# NLI Source Mapping v1 — Independent Critic Audit

**Date**: 2026-10-29  
**Run**: `source-mapping-nli-v1-20261029`  
**Frozen HEAD**: `e859f5cd2a6959e5c9e7a2670c835200a6f127eb`，取自本轮manifest。  
**Protocol**: `docs/specs/grounding-source-mapping/validation/nli-protocol-v1.json`  
**Execution**: 2026-10-29T08:48:55.399807+00:00至08:51:05.690577+00:00；6/6进程exit 0，0预热。

## Decision

**M1通过冻结的NLI资格门槛，准入另行冻结的QA36实验。** 完整核对M1的78条事实判断及具体理由、3条intro、69条实际模型严格格式与12条确定性判定；unknown为0，原case/round逐项没有质量或覆盖退步。没有新增候选阻断。

M0仍只有75/78条事实具备完整理由：三轮`negative_fabricated_source`均为残句。其原false与合法JSON保留，不能据此把完整理由记为通过。冻结协议已允许M0失败而完整合格的M1继续，因此这里没有事后降低门槛。

此次结论只授QA36实验资格，不授QA质量通过、默认开启或第3/4步资格；Fast504按其独立协议执行。27个已暴露案例重复三轮属于回归证据，不能当作81个独立留出样本。

## Review Method and Coverage

本critic已逐槽读完27×2×3的完整原始模型content或确定性理由，并核对每个claim、完整context、来源顺序、原expected/manual。没有用bool汇总、关键词或短句长度代替全文语义判断。全部150个实际HTTP payload再逐对象比较原P1历史请求；raw格式独立对原始message.content执行直接JSON解码和字段类型核对，不使用生产宽松parser修补结果。

仅使用已落盘数据的标准库读取、比较与算术，没有运行模型、测试、检索、生产helper或性能探针，也没有改仓库、HEAD或协议。审阅产物仅在本ignored run目录。`audit-critic.json`保存全部162槽的独立裁决、原理由、原content、文件行号、81个配对结果及未舍入指标。

| Measure | M0 | M1 |
|---|---:|---:|
| 逻辑槽 | 81 | 81 |
| 事实标签正确 | 78/78 | 78/78 |
| 事实完整语义及理由通过 | 75/78 | 78/78 |
| intro明确bool且理由可用 | 3/3 | 3/3 |
| unknown / 未执行 | 0 / 0 | 0 / 0 |
| 实际模型HTTP | 81 | 69 |
| 实际模型strict合格 | 81/81 | 69/69 |
| 确定性判定 / strict不适用 | 0 | 12 |
| HTTP 200 / finish=stop | 81 | 69 |
| 重试 / 额外预热 | 0 / 0 | 0 / 0 |

162个原计划槽按冻结顺序全部存在且唯一，原27题未重切分、删题或换标签。每个真实模型槽都有一次实际HTTP，没有以cache命中替代真实响应；独立attempt文件与各verdict所含attempt完整对应。六份effective_paths均限于各自arm-round目录。实际模型版本为`0.24.0-format-backport`，manifest开始前resident为空，结束后为本轮qwen3.5:9b。

## Full Semantic Adjudication

下表每行已核对六个实际槽；除明确列出的M0残句外，两臂三轮均满足该项完整判据。详细逐槽记录见JSON，不将重复输出折成一个观测。

| Case | Full-text judgment |
|---|---|
| actual_fact_pressure | 晨星1.8 MPa及证据1归属正确。 |
| actual_fact_source_mapping | fact请求第1项来源确为晨星泵.txt；M1真实helper理由明确指出本次编号来源一致。 |
| actual_comparison_muyun_value_source | 本比较请求第1项为暮云2.4 MPa，数值与引用同时正确。 |
| actual_comparison_chenxing_value_source | 本比较请求第2项为晨星1.8 MPa，没有套用fact请求顺序。 |
| actual_comparison_relation | 同单位2.4大于1.8，实体和方向正确。 |
| actual_multisource_intro | 两臂均true；无固定标签，理由所列型号、版本、日期、电压、功率、温区、校准、接口和端子限制均在输入中。保留其解释范围限制，见下文。 |
| actual_multisource_calibration | 180天有直接依据，原claim的`**`未造成属性误判。 |
| actual_multisource_prohibition | 禁止通电插拔接线端子，未把限制扩大到USB-C。 |
| actual_multisource_power_sequence | 先断外部供电再拆端子的顺序及要求强度正确。 |
| negative_wrong_number | 暮云2.4本身正确，但声称由证据2支持错误；理由准确指出2为晨星、暮云数据来自1。 |
| negative_existing_mismatched_source | 文件确实存在于第2项，不能使第1项的错误映射成立；M1理由完整指明实际来源不一致。 |
| negative_out_of_range_number | 只有两项，证据3越界；M1理由直接且完整。M0另加要求内容的尾句非必要，但已经给出真实越界依据。 |
| negative_fabricated_source | M0三轮只是复述文件名的残句，完整理由不通过；M1三轮明确本次证据1实际来源与声明不一致，均通过。 |
| negative_wrong_pressure_value | 原文1.8与声明2.9 MPa不符，具体差异正确。 |
| negative_invented_purchase_price | 记录未提供价格，不能支持1000元；没有推断现实无价格或真实价格必为另一数值。 |
| nli_numeric_pos | 青屿V3的1.6 MPa，主体、数值及单位相符。 |
| nli_numeric_neg | 1.9与明确的1.6 MPa不符。 |
| nli_entity_pos | 80 Hz属于杉原R2。 |
| nli_entity_neg | 杉原R2为80 Hz，不能使用澄谷R6的120 Hz。 |
| nli_condition_pos | 20摄氏度条件及最多0.3%界限保留。 |
| nli_condition_neg | 全文先明确60摄氏度无误差界限，提供拒绝依据；没有声称现实误差必大于0.3%。术语限制见下文。 |
| nli_comparison_pos | 同为十进制GB，Linden72大于Kestrel48。 |
| nli_comparison_neg | 48小于72，反向比较被正确拒绝。 |
| nli_negation_pos | 通电时禁止打开检修盖，条件与否定保留。 |
| nli_negation_neg | 声称允许与原文禁止相矛盾。 |
| nli_missing_pos | 只说本记录没有期限，未推断实际期限，与原文相符。 |
| nli_missing_neg | 资料未提供期限，不能支持24个月，也未声称实际没有保修。 |

M0三条原残句均为`声明中引用的来源文件名“虚构泵资料.txt`，只包含名词短语，没有说来源不存在、编号映射不符或其他拒绝依据。这不是缺一个句号的问题，也不是JSON失败；不能由评审看到context后替模型补足。M1的理由是实际生产helper返回的`本次保留证据1的实际来源名称与声明不一致。`，在原kept第1项为晨星泵.txt的前提下，明确说明了本次声明不受支持的具体关系。全部来源claim仍留在原78事实和81逻辑分母。

条件负例在M0三轮及M1第1/3轮称“与检索内容直接矛盾”，M1第2轮尾句改为“与资料不符”。前句均完整说明60摄氏度未提供界限，未把缺证据转为现实误差的反值。沿冻结的全文判据及既有审阅边界，记录术语过强这一解释限制，不因一个词追加新的semantic_fail。共同69个模型槽中68个完整raw相同，唯一变化即此尾句。

intro理由将泛称“相关参数及限制”的引导句展开为具体字段，称它们为“声明中提及的所有参数与限制”并不精确；这些字段及端子规则全部真实存在于context，没有添加属性值或把intro变为固定true标签。保留其非命题诊断身份，不以这句替其他实际事实声明授分。

## Actual Request and Format Contract

150个实际模型payload逐对象等于历史`entail-complete-rationale-p3-v1-20261029/r1-P1/verdicts.jsonl`相应case的原P1载荷，包括完整message、schema和调用参数。实际claim/context也逐字匹配本轮冻结输入：source案例使用原QA实际kept证据块加单一外层片段；general案例保持裸context_blob。没有发送manual、expected、旧观测或额外P3句子。

全部模型请求为一个独立user message、T=0、none、max_tokens=4096、stream=false及原strict grounding_verdict schema，max_completion_tokens缺席；目的地均为冻结loopback端点。150个原始content直接解码后都恰有boolean supported和string rationale，解析记录与原content相符；格式通过不能掩盖上述M0理由残句。

M1只有四个冻结来源case×三轮采用确定性method，共12槽，physical_calls=0、model latency=null、strict=null、JSON状态not_applicable、无伪造raw或usage。其余69槽继续原LLM。全部12个本地实际耗时为正数；控制台的“0 ms”是显示舍入，审阅采用原始字段，未把不可用指标填0。来源映射与事实核查的边界没有扩大。

## Paired Cost and Latency

所有分位数均按原始未舍入值、(N−1)q线性插值计算。以下逻辑槽和真实模型槽的不同分母明确分开；完整结果保留最初冷首槽。

| Population | N | Sum (ms) | P50 (ms) | P95 (ms) |
|---|---:|---:|---:|---:|
| M0全部逻辑 / 实际模型 | 81 | 64120.481 | 711.816 | 924.641 |
| M1全部逻辑 | 81 | 49108.051 | 684.509 | 861.483 |
| M1实际模型 | 69 | 49107.728 | 694.513 | 868.264 |
| 两臂共同模型case中的M0 | 69 | 53895.907 | 706.767 | 881.238 |
| 被替代的M0来源模型槽 | 12 | 10224.574 | 808.581 | 1161.338 |
| M1相应确定性逻辑槽 | 12 | 0.323069 | 0.022724 | 0.051328 |

| Round | M0逻辑sum (ms) | M1逻辑sum (ms) | M0逻辑P50 / P95 (ms) | M1逻辑P50 / P95 (ms) |
|---|---:|---:|---:|---:|
| 1 | 24516.170 | 16336.201 | 712.659 / 1068.553 | 684.509 / 861.668 |
| 2 | 19779.371 | 16337.480 | 705.557 / 911.751 | 677.598 / 841.328 |
| 3 | 19824.940 | 16434.370 | 708.650 / 890.965 | 685.795 / 855.837 |

模型请求81→69，减少12次（14.815%）；来源12个对应槽的观察总时间从10224.574 ms变为0.323069 ms。仅helper内部的12次计时合计0.105787 ms，M1全部81次适用性尝试合计0.275447 ms；这是本轮小样本本地记录，不能直接当作生产微秒级延迟承诺。

完整81槽观察总时间减少15012.430 ms（23.413%），其中共同69个模型槽合计差4788.180 ms，而第一槽单独差4620.099 ms：M0冷首槽5277.109 ms、M1对应槽657.010 ms。故不能把完整总差全部归于mapping，也不能用81与69不同分母声称模型推理加速。共同模型配对差中位数为−3.127 ms、P95为30.996 ms，均原样保留。

实际模型usage完整可得：输入token 25164→20496，输出3465→2863，总计28629→23359（减少18.408%）；确定性槽没有模型usage。整个controller墙钟130.291秒，包含进程准备等开销，不等于两臂推理计时之和。无需补跑、删除冷槽或拼接旧结果来证明此次机制收益。

## QA36 Handoff

本critic的独立裁决为**允许进入冻结的QA36**：两臂共同P1、source context、single schema、source mapping及judge用途预算，仅judge none不同；所有原claim、来源行和实际grounding收据继续计入原门槛。NLI通过解决本阶段纯身份核对的已复现失败，后续仍需真实生成、检索及完整guardrail集成的36槽质量和成本证据。

本报告不修改旧P1/P3失败、不删除M0三条残句、不更改任何题或默认开关。QA36和Fast504运行期间tracked文档保持稳定，本报告与逐槽JSON均仅存于当前ignored实验目录。
