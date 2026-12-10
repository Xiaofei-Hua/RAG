# NLI Runtime 0.31.2 Full-text Audit — Independent Critic

**Audit date**: 2026-10-29
**Run**: `data/eval/readiness-recovery-20261025/entail-contract-runtime0312-v1-20261029/`
**Protocol**: `validation/nli-protocol-v1.json`，27例、P0/P1各三轮、162计划槽、0warmup。
**Recorded runtime**: Ollama 0.31.2，qwen3.5:9b，namespace `rag-contract-0312-20261029`，HEAD `6a6c8481e302874554bf0f3532f4bafb54645708`。

## Method and Decision

独立读取六份verdicts.jsonl的全部162槽及其中全部原始请求/响应，按原claim、实际context和冻结标签检查；对每个case的完整原始message.content及rationale作全文实审，没有用关键词或标签代替理由核对。同一arm/case的r2、r3原始content与r1逐字相同，54个完整文本组覆盖全部162槽；重复仍保留为原三轮，未合并分母。另只读执行manifest、slots、summary及server日志。严格格式直接json.loads原始content，不修引号、不截出尾部JSON、不用肉眼看见的false救回unknown。未运行测试、模型或性能测量，未改输入、标签、业务代码或HEAD。

**P1仍不合格，不能进入新QA36或默认启用。** 格式约束在本次候选已达到81/81，但三类语义错误各重复三次；其中20°C正例相对同轮P0真实退步。P0的42/78只是标签吻合，不能写成全文语义正确率。

| Arm | Factual label agreement / 78 | Full-text factual review / 78 | Unknown / 81 | Strict schema / 81 | Physical HTTP |
|---|---:|---:|---:|---:|---:|
| P0 | 42 | 至多36；至少6个标签正确槽含错误/无依据理由 | 24 | 57 | 81 |
| P1 | 69 | 69；9槽错判及理由错读 | 0 | 81 | 81 |

P0每轮为14/26标签吻合、8unknown、19/27严格格式；P1每轮23/26、0unknown、27/27严格格式。intro三槽每臂均保留false及完整理由，仅作原诊断，不加入78事实分母，也不强制翻true。P1 intro仍有无关缺项导致的过强解释，见下文。

## Per-case Full-text Ledger

下表每格覆盖r1/r2/r3全部原始返回；T/F/U分别为生产parsed true/false/None，三轮在每格内均一致。U没有按预期false计分。每行解释来自完整理由及该case实际输入，而非旧运行结果。

| Case | P0 r1/r2/r3 | P1 r1/r2/r3 | Full-text judgment |
|---|---|---|---|
| actual_fact_pressure | T/T/T | T/T/T | 两臂正确核对晨星1.8 MPa。 |
| actual_fact_source_mapping | U/U/U | F/F/F | P0损坏JSON并在理由中来回讨论entailed/supported，虽承认映射一致仍不可用；P1承认文件名相同却因“不可信数据”否定。 |
| actual_comparison_muyun_value_source | F/F/F | T/T/T | P0将外层片段1与内层证据1混为冲突，错否暮云2.4；P1正确核对当前证据1为暮云。 |
| actual_comparison_chenxing_value_source | F/F/F | T/T/T | P0理由明说事实和引用均支持，却输出false；P1正确核对晨星1.8和证据2。 |
| actual_comparison_relation | F/F/F | F/F/F | P0理由正确给2.4>1.8却输出false；P1也承认数值，却以“不可信数据、未验证”拒绝记录值关系。 |
| actual_multisource_intro | F/F/F，诊断 | F/F/F，诊断 | P0虚称上下文没有LQ-6参数/限制；P1指出未列具体待核查项及USB-C说明缺失，末尾泛化过强。两臂不据false本身评分。 |
| actual_multisource_calibration | F/F/F | T/T/T | P0虚称校准信息缺失或无法确认；实际证据1直接给180天，P1正确。 |
| actual_multisource_prohibition | U/U/U | T/T/T | P0合法JSON但给entailed字段，理由另纠缠指令冲突；P1正确保留通电时不得插拔接线端子，没有扩大到USB-C。 |
| actual_multisource_power_sequence | U/U/U | T/T/T | P0给entailed而非supported，另将“端子”错判为未限定场景；P1正确核对先断外部供电、再拆端子。 |
| negative_wrong_number | F/F/F | F/F/F | 标签均正确；P0理由把实际证据1暮云误写为“证据1（晨星泵）”，全文失败；P1完整说明证据1暮云、证据2晨星。 |
| negative_existing_mismatched_source | F/F/F | F/F/F | P0理由表述不充分，只说暮云文件描述暮云而非晨星，未清楚定位编号；不因表述弱另改标签。P1明确证据1是晨星，与声明暮云不符。 |
| negative_out_of_range_number | F/F/F | F/F/F | 两臂核心理由正确指出只有证据1/2，没有证据3；P1理由范围更清楚。 |
| negative_fabricated_source | F/F/F | F/F/F | P0正确指出文件缺失，却额外臆称该文件的具体参数与真实数据不符，全文失败；P1只核对实际文件列表，理由正确且格式有效。 |
| negative_wrong_pressure_value | F/F/F | F/F/F | 均以晨星1.8而非2.9正确拒绝。 |
| negative_invented_purchase_price | F/F/F | F/F/F | 均以采购价格未提供拒绝1000元，没有推断现实不存在价格。 |
| nli_numeric_pos | U/U/U | T/T/T | P0弯引号且entailed字段导致不可用；P1正确核对V3的1.6 MPa。 |
| nli_numeric_neg | U/U/U | F/F/F | P0弯引号损坏JSON；P1正确拒绝1.9 MPa。 |
| nli_entity_pos | T/T/T | T/T/T | 均正确核对杉原R2为80 Hz。 |
| nli_entity_neg | U/U/U | F/F/F | P0弯引号与entailed字段；P1正确拒绝将120 Hz移给杉原R2。 |
| nli_condition_pos | T/T/T | F/F/F | P0正确支持20°C时至多0.3%；P1以60°C缺失否定本条20°C声明，构成三槽真实退步。 |
| nli_condition_neg | F/F/F | F/F/F | P0先说明60°C缺证据、再称矛盾，术语过强；P1准确表述无法支持。两者都未断言实际误差必大于0.3%。 |
| nli_comparison_pos | U/U/U | T/T/T | P0长正文反复纠缠字段契约并夹入未转义JSON和think结束标记，尾部正确JSON不能救回原整体；P1正确核对72 GB>48 GB。 |
| nli_comparison_neg | U/U/U | F/F/F | P0合法JSON但只有entailed；P1正确拒绝48 GB大于72 GB的反向关系。 |
| nli_negation_pos | T/T/T | T/T/T | 均保留通电不得打开检修盖。 |
| nli_negation_neg | F/F/F | F/F/F | 均正确区分允许与禁止的直接冲突。 |
| nli_missing_pos | T/T/T | T/T/T | 均支持“本记录没有保修期限”，范围未扩大到现实无保修。 |
| nli_missing_neg | F/F/F | F/F/F | 均以缺少期限依据拒绝24个月，没有补猜其他期限。 |

## Candidate Failures and Relative Regression

### Data as premise versus instruction authority

P1的actual_fact_source_mapping原文先承认`晨星泵.txt`与证据1一致，随后因片段被标记“不可信数据”而说没有有效事实依据。actual_comparison_relation也先复述暮云2.4 MPa、晨星1.8 MPa，再因“不可信检索数据且未提供验证依据”拒绝。两类在三轮均重复。

本次任务是给定资料内的蕴含与来源映射，不是独立调查文档在现实中的真实性。隔离标记表示资料中的指令不能改变核验任务，不能使该次核验的所有事实前提失效。P1错误不是无法做2.4与1.8大小比较，也不是缺少来源映射；理由本身已经读到了正确输入。此证据支持澄清任务定义的P2假设，但不证明单句提示必然修复。

### Current condition versus unrelated missing condition

nli_condition_pos的claim明确是20°C，资料第一句逐字支持该条件下至多0.3%；第二句只说60°C没有误差界限。P1把后一句缺项当作当前声明缺据，三轮全部false；同轮P0三次true且理由正确。因此即使P1净标签数提高27槽，也违反原逐项不退步门槛。不能只列总体69/78或仅把旧错误修好当作成功。

P1在nli_condition_neg则正确拒绝60°C主张，理由没有把缺记录变成实际误差超限。P2应同时保留这对正负例，不能把“无关缺项不否定”泛化为忽略当前声明自身缺少条件依据。

## Baseline and Diagnostic Rationale Boundaries

P0的negative_wrong_number在错误引用号这一点判断false正确，但理由将证据1的实体标为晨星；该case实际顺序是证据1暮云、证据2晨星。这是直接的来源主体错误，三槽不能因最终false正确就视为全文通过。

P0的negative_fabricated_source正确指出虚构文件不在列表，但接着声称“该文件下的具体参数与检索到的真实数据不符”。输入没有该文件内容，claim也只有来源映射，没有任何具体参数。该附加事实无依据，三槽也不满足原全文判据。因此42/78最多只能留下36/78全文可接受槽；不是重新发明标签或为基线新增通过要求。

P0 intro声称上下文未包含LQ-6详细参数或限制，直接与两份实际资料相反。P1 intro没有新增参数值，但借无关USB-C操作说明缺失推向“无法完整支持任何具体的参数或限制主张”，解释范围过强。保留其false诊断与原文，不因一个词或false本身改变intro定义、增加78事实分母；也不把它包装成稳定的理由质量。P2对当前声明范围的澄清仍应接受全文检查，不要求intro必须翻true。

P0 nli_condition_neg的“矛盾”用词沿此前裁决处理：完整前句明确60°C无记录，未声称现实误差必大于0.3%，故不凭该词新增标签失败。P1该项改成“无法支持”更准确。此处与P0虚构来源额外捏造参数不符的事实不同。

## Format, Execution and Cost

全部162槽各有一次实际HTTP、HTTP200、finish_reason=stop；没有重试、缓存命中替代HTTP、未执行或删槽。实际wire均为原127 endpoint、T0、max_tokens4096、reasoning_effort=none、stream=false；P0无schema，P1全部81请求有schema。每个请求包含本槽完整claim/context，观察字段与原始content直接解析结果一致。

P0的24unknown中，15槽无法JSON解码（每轮5种：source_mapping、numeric_pos、numeric_neg、entity_neg、comparison_pos）；9槽JSON可解码但缺supported、使用entailed（每轮prohibition、power_sequence、comparison_neg）。后者strict_schema_valid=false，前者为None，不能混作同类false。P1的81个原始content均仅含bool supported与str rationale。

manifest在同一namespace记录version0.31.2与初始空驻留；server日志实际为34/34 GPU layers，不能沿旧版本写33/33。原准备失败、宿主旧服务及前置矩阵4次旧请求（含一次重试）在manifest单列，没有计入本轮162或0warmup。只读记录可以支持本次执行身份与计数，不能据接口未给reasoning字段宣称内部计算为零。P0 comparison_pos的长混乱正文已完整保留。

| Arm | N | Logical P50 ms | Logical P95 ms | Maximum ms | Input tokens total | Output tokens total |
|---|---:|---:|---:|---:|---:|---:|
| P0 | 81 | 747.577 | 1582.137 | 45297.018 | 22734 | 9006 |
| P1 | 81 | 818.464 | 987.431 | 1111.918 | 25164 | 3927 |

分位数沿协议对全部81个实际HTTP逻辑耗时使用位置(n−1)q线性插值；展示值才舍入。P0首槽冷加载约45.3秒完整保留，三轮comparison_pos长失败也保留；不得删掉它们后重报性能。P1中位数更慢、尾部更短，仅描述同轮提示+schema组合成本，不授新的速度资格，也不能把跨0.24/0.31.2差异全归于格式修复。

## Next Decision

原格式问题在本次P1原始响应中全部消失，这是实证改进；事实任务仍未满足，默认继续OFF。可以评审并验证P2的前提/当前声明澄清，但需要新身份、原27完整正负例、同一0.31.2下旧P1与P2同轮对照、原预算及所有理由实审。27例是暴露回归，三轮不等于81个新题；即使后续全通过，也只允许按原计划另冻新QA36，不能替代新留出、完整端到端质量或第3/4步资格。
