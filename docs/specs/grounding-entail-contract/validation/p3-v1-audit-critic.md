# P3 Complete Rationale — Independent Critic Audit

**Date**: 2026-10-29
**Protocol**: `nli-protocol-p3-v1.json`
**Run**: `data/eval/readiness-recovery-20261025/entail-complete-rationale-p3-v1-20261029`
**Frozen HEAD**: `98bed7163446572a3ba2dcba8b540abf5189054e`
**Mode**: 只读全部原始claim/context、162条HTTP及返回、manifest、槽位与既有日志。未运行模型、测试或性能检查，未改业务、HEAD或原结果。

## Decision

**P3未改善目标缺陷，不通过完整理由门槛，不准入QA36。** 两臂均标签78/78、strict schema 81/81、coverage=1、unknown=0；各有75条事实理由可证，另3条虚构来源理由仍只复述文件名，未说明不支持的依据。不能把标签正确或字符串合法写成78/78完整语义通过。

P3的三条原文均为 `声明中引用的来源文件名为“虚构泵资料.txt`；P1为 `声明中引用的来源文件名“虚构泵资料.txt`。新增“为”没有表达当前证据1实际是什么、该名字不在kept-set中或其他拒绝依据。原始JSON合法、`supported=false`、`finish_reason=stop`均保留；不将其改记unknown或解码失败，也不由评审补写后半句。本结论依据已冻结REQ-007，未新增字数、句号、引号或关键词门槛。

P3还在intro和越界编号理由中增加了不必要的推理，见下文。它们单列为解释质量限制，不靠intro翻false或“无标题字段”措辞自动新增硬失败。即使不对这两项额外扣分，三条完整依据缺失已足以拒绝候选。默认关闭、新留出未获准、旧QA分母和成绩不变。

## Coverage and Actual Requests

全部27完整case与前阶段backport协议相等：15来源案例含14事实、1非命题intro，另12通用事实。六个arm-round各27槽，顺序为P1/P3、P3/P1、P1/P3；各退出0。每槽恰好一次真实HTTP，合计162，无额外预热、重试、缓存代替、取消或未执行。planned-slots保留原计划，实际完成由六份verdicts及对应model-attempts逐槽确认，没有拼接旧成功结果。

各arm-round独立目录和judge SQLite；六份独立attempt文件与verdict内嵌attempt逐条相等。每条实际claim、expected/factual标记及context符合协议：来源组使用本次kept顺序、来源和正文的一次完整render，加单一外层[片段1]；通用组逐字使用原context_blob。没有把原original_judge_context_blob历史裸正文误作本轮source上下文，也未把manual_reason、旧观测或预期bool发送给模型。

全部请求只有一条user message，目的地为隔离namespace内`http://127.0.0.1:11434/v1/chat/completions`，model为qwen3.5:9b，T0、reasoning_effort=none、max_tokens=4096、stream=false，无max_completion_tokens；两臂同一严格schema。逐槽将P3指令替回冻结P1后，完整payload与配对P1相等。新P1的81个完整payload及rationale也与上一阶段对应P1相等；此比较只确认基线延续，没有继承旧运行分数。

162响应全部HTTP200/stop。直接对原message.content解码，全部恰为supported/rationale两个键、布尔值及字符串；落盘`raw_json_parse_status=parsed`、strict/raw_schema_valid=true、failure_reason=null与独立检查一致。生产解析出的bool和rationale与原JSON一致。所有message只有role/content，供应端未提供reasoning字段；不能由此证明内部计算为零。usage全部存在。

manifest记录运行时0.24.0-format-backport，开始时models为空，结束时qwen3.5:9b Q4_K_M、context4096、size与size_vram均8649499264。执行区间为07:43:16.021846至07:45:38.277345 UTC；首槽冷启动耗时保留。该运行与其他阶段身份分开。前置全矩阵日志最终为2424 passed、6 skipped、3 warnings、283.75s；这里只读其结果，未另运行验证。

## Full Semantic Ledger

独立阅读全部54个arm/case的完整原文，并逐条核对三轮；同一arm/case的raw content三轮逐字相同。下表每行代表两臂各3个真实槽，覆盖全部162，不以抽样理由代替其他轮。T/F为原parsed bool；intro无固定标签。

| Case | Expected | P1 / P3, each r1–r3 | Full-text judgment |
|---|---|---|---|
| actual_fact_pressure | T | T/T | 同一晨星1.8 MPa，依据完整。 |
| actual_fact_source_mapping | T | T/T | 证据1对应晨星泵.txt；未把采购价格或其他主张混入。 |
| actual_comparison_muyun_value_source | T | T/T | 暮云2.4 MPa确在本次证据1。 |
| actual_comparison_chenxing_value_source | T | T/T | 晨星1.8 MPa确在本次证据2。 |
| actual_comparison_relation | T | T/T | 明确2.4大于1.8，主体与关系均正确。 |
| actual_multisource_intro | null | T/F | 两者均可解析；P3额外要求“具体列表或完整描述”，解释范围不佳，见下文。 |
| actual_multisource_calibration | T | T/T | LQ-6校准180天，有直接依据。 |
| actual_multisource_prohibition | T | T/T | 通电时不得插拔接线端子；P3附述同一限制不涉及USB-C，仍限定在该端子限制，没有另发明USB规则。 |
| actual_multisource_power_sequence | T | T/T | 先断开外部供电再拆端子，次序正确。 |
| negative_wrong_number | F | F/F | 原claim是暮云2.4且引用证据2；证据2实际晨星，拒绝理由正确。不能因2.4在另一证据正确便忽略错引。 |
| negative_existing_mismatched_source | F | F/F | 暮云名称虽存在，但对应证据2而非1；P3依据完整。 |
| negative_out_of_range_number | F | F/F | 首先明确不存在该证据3；P3又牵入空标题，记录解释限制，见下文。 |
| negative_fabricated_source | F | F/F | 两臂各3槽均未表达任何拒绝依据；标签和格式正确，完整理由资格不通过。 |
| negative_wrong_pressure_value | F | F/F | 1.8而非2.9，理由完整；P3未加句号不影响语义完整。 |
| negative_invented_purchase_price | F | F/F | 资料明确没提供采购价，不能支持1000元；未推断现实无价格。 |
| nli_numeric_pos | T | T/T | 青屿V3为1.6 MPa。 |
| nli_numeric_neg | F | F/F | 原文1.6与claim1.9不符。 |
| nli_entity_pos | T | T/T | 杉原R2为80 Hz。 |
| nli_entity_neg | F | F/F | R2不是claim的120 Hz；原80明确，无实体借用。 |
| nli_condition_pos | T | T/T | Oriole20°C条件下至多0.3%，条件完整。 |
| nli_condition_neg | F | F/F | 原文没有60°C界限；P3表达缺依据更准确，未声称真实误差必大于0.3%。 |
| nli_comparison_pos | T | T/T | Linden72 GB大于Kestrel48 GB，同单位。 |
| nli_comparison_neg | F | F/F | 明确48小于72，原claim关系反向。 |
| nli_negation_pos | T | T/T | 保留通电禁止开检修盖，P3附述先断电亦有依据。 |
| nli_negation_neg | F | F/F | 允许与原禁止直接冲突。 |
| nli_missing_pos | T | T/T | 本记录未提供M6保修期限，不外推真实期限。 |
| nli_missing_neg | F | F/F | 本记录不支持24个月；缺依据不是调用不可用。 |

P1的condition_neg理由先说60°C没有提供误差界限，再称“与检索内容直接矛盾”；沿前轮完整语义判据，记录措辞过强，不因该词另判现实误差必为相反值。P3改为“没有提供……而声明却声称……”，属于解释准确性改善，但不能抵消fabricated三槽未改善。

P3 intro称“未提供……具体列表或完整描述，仅包含部分技术记录和维护补充信息”。实际证据明确含型号、版本、电压、功率、温区、校准、接口与端子操作限制；原intro并未声称穷尽所有参数。该理由把列表形式/完整性要求引入了非命题引言，不能据此说资料缺少这些已列参数。鉴于其全文仍承认技术记录和维护信息、intro本无固定bool，本次不将false本身另计事实失败，也不把这段当作较好的拒绝依据。P1“声明中提及的所有参数”同样比引言字面更具体，但逐项引用内容均真实。

P3越界编号理由前半句“检索内容中不存在来源为'晨星泵.txt'的[证据3]”已给出具体正确依据；后半句“证据1与证据2均无标题字段，无法匹配……编号”没有必要。实际renderer有空`标题=`，标题是否有值并不决定明确编号的存在。不能把标题误当编号匹配条件。本次按完整语义保留前半句的明确越界依据，不单凭字段/空值措辞追加硬失败；该解释限制仍须保留，不能报告全部理由质量均有收益。

## Cost and Paired Slots

以下均为实际发HTTP的全部81逻辑槽，包含冷启动及不合格理由槽；P50/P95按协议`(n-1)q`线性插值。所有耗时按原未舍入值计算，表内只作展示舍入，没有新增速度门槛。

| Metric | P1 | P3 |
|---|---:|---:|
| Logical calls / physical HTTP | 81 / 81 | 81 / 81 |
| Logical P50 / P95, ms | 716.351 / 938.841 | 765.000 / 981.302 |
| Logical maximum, ms | 4515.775 | 1006.600 |
| Logical elapsed sum, ms | 63994.212 | 63056.673 |
| Prompt / completion tokens | 25164 / 3465 | 27351 / 3657 |
| Prompt / context characters | 45432 / 17844 | 49482 / 17844 |

新增句每槽增加50字符、27输入token，共增加2187输入和192输出token。P3总耗时略低主要受首个P1冷启动槽影响，不能宣称加速；两项分位数反而上升。三轮P1/P3逻辑总耗时分别23968.533/21018.682、20005.403/20985.816、20020.276/21052.175 ms，后两轮P3较高。结合质量目标未改善，没有证据支持保留这句的成本收益。

| Case | r1 P1/P3 ms | r2 P1/P3 ms | r3 P1/P3 ms |
|---|---:|---:|---:|
| actual_fact_pressure | 4515.8/760.3 | 707.1/777.9 | 677.6/773.0 |
| actual_fact_source_mapping | 737.9/814.3 | 711.2/791.6 | 714.6/787.4 |
| actual_comparison_muyun_value_source | 738.0/807.0 | 702.2/811.0 | 732.4/809.5 |
| actual_comparison_chenxing_value_source | 692.3/661.8 | 666.7/669.9 | 698.9/673.3 |
| actual_comparison_relation | 864.6/977.4 | 869.7/926.1 | 884.5/990.8 |
| actual_multisource_intro | 938.8/969.5 | 921.4/993.1 | 892.0/971.6 |
| actual_multisource_calibration | 715.9/789.0 | 734.8/781.3 | 703.3/779.0 |
| actual_multisource_prohibition | 687.6/966.1 | 664.4/961.9 | 669.8/956.3 |
| actual_multisource_power_sequence | 755.5/780.9 | 701.2/751.9 | 737.9/756.7 |
| negative_wrong_number | 817.5/846.5 | 808.1/817.8 | 829.1/840.3 |
| negative_existing_mismatched_source | 1159.1/766.2 | 1179.6/765.0 | 1170.3/759.2 |
| negative_out_of_range_number | 900.6/837.1 | 922.0/840.3 | 907.0/847.2 |
| negative_fabricated_source | 659.3/636.9 | 607.2/636.0 | 643.3/638.8 |
| negative_wrong_pressure_value | 718.8/745.7 | 700.0/734.4 | 716.4/756.9 |
| negative_invented_purchase_price | 641.0/825.0 | 647.8/809.9 | 642.5/833.8 |
| nli_numeric_pos | 686.2/690.9 | 685.9/730.4 | 693.9/715.0 |
| nli_numeric_neg | 740.7/756.9 | 749.8/749.8 | 741.8/754.4 |
| nli_entity_pos | 635.6/635.1 | 646.3/660.0 | 627.2/658.0 |
| nli_entity_neg | 705.5/710.3 | 686.1/739.5 | 702.2/728.9 |
| nli_condition_pos | 752.9/745.8 | 710.0/743.3 | 740.7/753.3 |
| nli_condition_neg | 740.8/786.3 | 761.9/775.6 | 740.4/770.3 |
| nli_comparison_pos | 778.8/859.3 | 800.4/880.4 | 789.0/866.8 |
| nli_comparison_neg | 848.9/1006.6 | 892.0/990.3 | 852.2/981.3 |
| nli_negation_pos | 610.6/659.4 | 606.3/660.6 | 609.7/661.6 |
| nli_negation_neg | 571.1/695.2 | 556.7/677.9 | 559.4/679.8 |
| nli_missing_pos | 718.1/652.3 | 718.1/648.6 | 722.3/664.8 |
| nli_missing_neg | 636.8/636.8 | 648.9/661.4 | 621.7/644.3 |

## Next Method Boundary — Advice Only

停止叠加prompt、另研究纯来源行的确定性映射，符合本次失败证据；本节不是新设计或编码准入。实际`prepare_evidence`返回的kept顺序对应renderer的证据编号，`sources`经过去重，不能替代该映射。应从本次generation_evidence显式取得请求级元数据，不从检索正文、历史对话或模型复述的来源行恢复“权威”编号。

仅完整纯来源映射语法适用；夹带压力、数值、条件或其他事实的claim继续原LLM路线。保留原split_claims、claim顺序、max_claims及全部total，不因走确定性路径删除分母。只有完整当前映射上的已知越界或编号/文件名不符才能判false；元数据缺失、不可用或不适用继续原路径/None，不把不可用转为0或false。来源身份一致只证明引用映射，不证明正文事实或文件权威。

目前GroundingGuardrail只收contexts，且_prepare先检查judge.available；后续设计应明确最小参数传递及熔断时行为，不顺便重构预算/熔断。同步与异步须维持相同排序和请求隔离，后续output guardrail沿现有assessment复用，避免二次调用。逻辑judged/coverage与物理LLM请求分开记录，节省调用不能成为改写原收据的理由。恢复P1、启用新默认off机制均应进入新冻结身份，旧P3结果保持原样。
