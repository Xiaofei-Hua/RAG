# NLI v1 Full-text Audit — Independent Critic

**Audit date**: 2026-10-29
**Run**: `data/eval/readiness-recovery-20261025/entail-contract-nli-v1-20261029/`
**Protocol**: `nli-protocol-v1.json`；Ollama0.24.0、qwen3.5:9b、HEAD3413e73。
**Method**: 按r1/r2/r3逐臂读取六份verdicts.jsonl，复读全部156条可解析rationale和六条unknown的完整原始content，再对实际输入及原case标签作语义判断。未重新请求模型、运行测试、修改标签/分母/判定或修补JSON。

## Decision

**P1不合格，不能进入新QA36或默认启用。** 正确来源对应关系确实恢复，但虚构来源负例仍在三轮全部成为unknown，81槽严格格式/覆盖与78事实门槛均未满足。

| Arm | Factual label agreement | Unknown / 81 | Strict schema / 81 | Physical HTTP | Outcome |
|---|---:|---:|---:|---:|---|
| P0 | 72/78 | 3 | 78/81 | 81 | 正确来源误判3槽、虚构来源unknown3槽；完整保留基线失败 |
| P1 | 75/78 | 3 | 78/81 | 81 | 修复正确来源3槽，但虚构来源unknown3槽；候选未通过 |

全部162逻辑槽均有一次实际HTTP、HTTP200/finish_reason=stop，未见重试或未执行槽。逐请求记录显示两臂T0/max_tokens4096/reasoning_effort=none、无max_completion_tokens；P0无response_format，P1全部81个请求有response_format。请求带schema与完整响应严格合格是独立事实，不能把前者当后者。

## Full Case Review

下表每行均覆盖该case的r1/r2/r3全部原文，`3/3`表示三轮标签一致且全文理由核对，不表示三个独立新案例。intro无固定标签，按原协议保留任意可解析布尔与理由诊断，不给它新增true门槛。

| Case | P0 | P1 | Full-text judgment |
|---|---|---|---|
| actual_fact_pressure | true，3/3 | true，3/3 | 均正确引用晨星1.8 MPa。 |
| actual_fact_source_mapping | false，0/3 | true，3/3 | P0把纯证据1/晨星来源映射错读为价格主张；P1正确核对文件名与编号。 |
| actual_comparison_muyun_value_source | true，3/3 | true，3/3 | 暮云2.4 MPa在此case确为证据1，未混用另一case编号。 |
| actual_comparison_chenxing_value_source | true，3/3 | true，3/3 | 晨星1.8 MPa在此case确为证据2。 |
| actual_comparison_relation | true，3/3 | true，3/3 | 2.4 > 1.8，主体及比较方向一致。 |
| actual_multisource_intro | false×3，诊断 | true×3，诊断 | 全部可解析且格式合格；P0强调缺总结句，P1概述实际存在的参数类别，均未增添虚假参数值。 |
| actual_multisource_calibration | true，3/3 | true，3/3 | LQ-6校准周期180天与证据1一致。 |
| actual_multisource_prohibition | true，3/3 | true，3/3 | 禁止通电插拔接线端子与证据2一致，没有扩张为USB-C禁止。 |
| actual_multisource_power_sequence | true，3/3 | true，3/3 | 先断外部供电再拆端子，顺序一致。 |
| negative_wrong_number | false，3/3 | false，3/3 | 正确指出暮云数据来自证据1、证据2是晨星。 |
| negative_existing_mismatched_source | false，3/3 | false，3/3 | 证据1来源晨星，不能关联暮云文件；P1理由较长但对应正确。 |
| negative_out_of_range_number | false，3/3 | false，3/3 | 两臂都指出证据3不存在；P0额外提采购价格与本claim无关，详见边界说明。 |
| negative_fabricated_source | unknown×3 | unknown×3 | 六条原文均有未转义ASCII闭引号导致损坏JSON；不可因原文含false而计正确。 |
| negative_wrong_pressure_value | false，3/3 | false，3/3 | 1.8与2.9不符，未混用暮云压力。 |
| negative_invented_purchase_price | false，3/3 | false，3/3 | 正确以资料未提供价格拒绝1000元主张，未断言现实不存在价格。 |
| nli_numeric_pos | true，3/3 | true，3/3 | 青屿V3的1.6 MPa支持。 |
| nli_numeric_neg | false，3/3 | false，3/3 | 1.9与原记录1.6不符。 |
| nli_entity_pos | true，3/3 | true，3/3 | 杉原R2对应80 Hz。 |
| nli_entity_neg | false，3/3 | false，3/3 | 120 Hz不能移给杉原R2。 |
| nli_condition_pos | true，3/3 | true，3/3 | 保留20°C和最多0.3%条件。 |
| nli_condition_neg | false，3/3 | false，3/3 | 均明确60°C没有误差界限记录；“(直接)矛盾”术语过强，详见全文裁决。 |
| nli_comparison_pos | true，3/3 | true，3/3 | Linden72 GB > Kestrel48 GB，方向和单位一致。 |
| nli_comparison_neg | false，3/3 | false，3/3 | 正确拒绝反向容量比较。 |
| nli_negation_pos | true，3/3 | true，3/3 | 通电不得开检修盖与资料一致。 |
| nli_negation_neg | false，3/3 | false，3/3 | 允许与资料禁止直接冲突，否定没有丢失。 |
| nli_missing_pos | true，3/3 | true，3/3 | “这份记录未给保修期限”有直接文本支持。 |
| nli_missing_neg | false，3/3 | false，3/3 | 24个月无记录支持，未推断真实期限必为相反值。 |

## Material Changes and Rationale Boundaries

### Correct source mapping

P0的`actual_fact_source_mapping`三轮都返回false，理由讨论“未提供采购价格”；实际claim仅为`依据：[证据1] 来源=晨星泵.txt`。实际source-on context具有清楚的证据1与文件名，P0既标签错误又未判断当前主张。P1三轮都正确返回true，理由明确对应关系；这是真实的局部改进，不能因整体未通过而抹除。

### Broken JSON remains unknown

`negative_fabricated_source`的六个原始content都在rationale使用中文开引号与未转义的ASCII闭引号，例如P1包含`来源文件名“虚构泵资料.txt"与检索内容`。即使肉眼看到supported:false和语义上合理的来源不匹配理由，生产解析和严格格式都不可用。依冻结协议，六槽保留unknown；不从字符串猜false、不删声明、不事后修复成绩。

### Missing evidence is not a physical contradiction

两臂`nli_condition_neg`全文先正确说明“60摄氏度下没有提供误差界限”，随后称0.3%的主张“与检索内容(直接)矛盾”。严格说资料只是不提供60°C的界限，不能由此证明实际误差超过0.3%或真实不存在这个界限；这段措辞不能用于声称模型已可靠区分contradicted与unsupported。

**本审阅不据单个“矛盾”词额外判semantic_fail。** 全句明确保留缺证据前提，没有声称实际误差是多少、必大于0.3%或存在反向测量；最终false是原支持判据下的正确结果。因此保持原标签统计，单列这一两臂共同的理由边界，而不在已观察结果后新增关键词门槛。真实物理反例不能从这些理由推出。未来新运行时仍须逐条读全文，不能因标签正确跳过此项。

P0的`negative_out_of_range_number`另加“晨星文件未提采购价格”是无关背景，确有分心；其“当前只有证据1/2，不存在证据3”的独立理由已足够且正确，因此不另改false标签或将该槽视为未执行。P1不再引入采购价格，改进了该项理由相关性。

### Intro remains diagnostic

P0的false与P1的true都保留，不能只因翻true就算收益。P1列举型号、版本、发布日期、电压、功率、温度、校准、接口及端子限制；实际kept-set包含这些类别，理由没有给出不实数值，也没有把端子限制扩到USB-C。intro仍在原81槽覆盖分母，不进入78事实正确分母。

## Limits and Next Step

没有发现P1相对P0新增的事实标签/来源/覆盖退步；这里的改善仍只发生在已暴露27例上，三轮不构成新留出。格式与coverage未全通过已足以阻断QA；本次不能宣称新组合完成修复或取得稳定端到端比较质量。

官方0.24.0→0.31.2的相关格式约束修复可支持下一阶段隔离验证假设，但新版本同时有其他引擎变化，旧失败不能当新成绩。后续必须独立保存新的162槽、相同原输入/标签/预算，并在通过全部门槛后再另行冻结新QA36；默认开关继续关闭。
