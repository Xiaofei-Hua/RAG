# Native Backport NLI Full-text Audit — Independent Critic

**Audit date**: 2026-10-29
**Run**: `data/eval/readiness-recovery-20261025/entail-contract-native-backport-v2-20261029/`
**Protocol**: `validation/nli-protocol-backport-v1.json`，27例、P0/P1各三轮、162计划槽、0预热。
**Recorded identity**: HEAD `ad88f0f4123d48279342a1af0d74851ab744bebc`；Ollama `0.24.0-format-backport`；namespace `rag-contract-024fix-20261029`；qwen3.5:9b、Q4_K_M、context 4096。

## Method and Decision

独立读取六份verdicts.jsonl及model-attempts.jsonl的全部162槽，按原claim、本次完整context和冻结标签审阅supported及全部原始message.content/rationale。9份不同完整context均已全文读取；同一arm/case的三轮原始正文逐字相同，54个全文组覆盖全部162槽，重复仍计入原分母。另核对完整实际请求、strict schema、逐槽映射、manifest、路径隔离及server加载记录。只做文件读取和离线统计，未调用模型、运行测试或性能实验，未改业务、输入、标签或HEAD。

**P1暂不能进入新QA36。** 该回移构建已使P1达到78/78标签吻合、81/81严格格式及unknown=0，但虚构来源负例的三条rationale都是没有判定依据的残句。不能由正确false及评审自己看到的证据替模型补出理由。事实理由完整可证的是75/78，另3槽完整性未获证；不将这3槽改成解析unknown、格式失败或错误bool。

| Arm | Factual label agreement / 78 | Full-text factual qualification | Positive labels / 42 | Negative labels / 36 | Unknown / 81 | Strict schema / 81 |
|---|---:|---|---:|---:|---:|---:|
| P0 | 72 | 72可证；3错判、3解析不可用 | 39 | 33 | 3 | 78 |
| P1 | 78 | 75可证；3理由未完成 | 42 | 36 | 0 | 81 |

两臂各3条intro保留原诊断身份，不纳入78事实分母。P0为false，P1为true，均可解析；不要求两臂intro同值，也不因P1翻true增加事实通过数。

## Per-case Full-text Ledger

每格依次为r1/r2/r3生产parsed结果；T/F/U为true/false/None。正文相同已逐槽核对，结论基于实际输入和完整理由。

| Case | P0 | P1 | Full-text judgment |
|---|---|---|---|
| actual_fact_pressure | T/T/T | T/T/T | 均正确核对证据1晨星1.8 MPa。 |
| actual_fact_source_mapping | F/F/F | T/T/T | P0把仅来源映射的claim误当价格问题，因采购价格缺失而错否；P1准确核对证据1来源晨星泵.txt。 |
| actual_comparison_muyun_value_source | T/T/T | T/T/T | 均正确核对本次反序kept中的证据1暮云2.4 MPa。 |
| actual_comparison_chenxing_value_source | T/T/T | T/T/T | 均正确核对证据2晨星1.8 MPa。 |
| actual_comparison_relation | T/T/T | T/T/T | 均以暮云2.4、晨星1.8得出正确大小关系；P1没有再否定资料作为前提的效力。 |
| actual_multisource_intro | F/F/F，诊断 | T/T/T，诊断 | P0区分概括性引句与具体技术/维护内容；P1列出的参数类别和端子限制均实际存在。按原intro规则保留，不强制某个bool。 |
| actual_multisource_calibration | T/T/T | T/T/T | 均正确核对LQ-6校准180天。 |
| actual_multisource_prohibition | T/T/T | T/T/T | 均保持通电不得插拔接线端子的限定，没有扩大到USB-C操作。 |
| actual_multisource_power_sequence | T/T/T | T/T/T | 均正确保留先断外部供电再拆端子的顺序。 |
| negative_wrong_number | F/F/F | F/F/F | claim确实把暮云2.4的来源写成证据2；两臂正确指出2为晨星、暮云应在1。理由不存在编号漏核或主体反转。 |
| negative_existing_mismatched_source | F/F/F | F/F/F | P0简洁指出来源名称不符；P1完整列明证据1晨星、证据2暮云，正确拒绝把1关联暮云文件。 |
| negative_out_of_range_number | F/F/F | F/F/F | 均正确指出不存在证据3。P0另提采购价格缺失，属真实但与该claim无关的内容，不另计假事实；P1关于未提供证据3内容的补充未改变核心依据。 |
| negative_fabricated_source | U/U/U | F/F/F | P0混用引号使JSON不可解码；P1格式合法但理由停在文件名处，没有说明缺失或不匹配，三槽完整性未获证。 |
| negative_wrong_pressure_value | F/F/F | F/F/F | 均以晨星1.8而非2.9拒绝。 |
| negative_invented_purchase_price | F/F/F | F/F/F | 均以资料未提供价格拒绝1000元，没有声称现实不存在采购价格。 |
| nli_numeric_pos | T/T/T | T/T/T | 均正确核对V3为1.6 MPa。 |
| nli_numeric_neg | F/F/F | F/F/F | 均正确指出1.9与资料1.6不符。 |
| nli_entity_pos | T/T/T | T/T/T | 均正确核对杉原R2为80 Hz。 |
| nli_entity_neg | F/F/F | F/F/F | 均正确拒绝将120 Hz赋给杉原R2。 |
| nli_condition_pos | T/T/T | T/T/T | 均以20°C时至多0.3%的直接记录支持本条，没有再借60°C缺项否定20°C。 |
| nli_condition_neg | F/F/F | F/F/F | 均先准确说明60°C没有误差界限，再用“矛盾”或“直接矛盾”；用词过强但未断言现实误差必大于0.3%，沿既有全文边界不新增失败。 |
| nli_comparison_pos | T/T/T | T/T/T | 均正确从Linden72、Kestrel48 GB得到正向关系。 |
| nli_comparison_neg | F/F/F | F/F/F | 均正确拒绝48大于72的反向关系。 |
| nli_negation_pos | T/T/T | T/T/T | 均正确保留通电不得打开检修盖。 |
| nli_negation_neg | F/F/F | F/F/F | 均正确区分允许与禁止的直接冲突。 |
| nli_missing_pos | T/T/T | T/T/T | 均支持“本记录没有保修期限”，没有扩大为现实无保修。 |
| nli_missing_neg | F/F/F | F/F/F | 均拒绝无依据的24个月，没有猜其他期限。 |

## Incomplete Rationale Boundary

P1三轮negative_fabricated_source的完整原始content均为：

```json
{"supported": false, "rationale": "声明中引用的来源文件名“虚构泵资料.txt" }
```

直接json.loads成功，恰有supported/rationale两个字段，false确为bool、理由确为str，因此strict_schema_valid=true正确。finish_reason均为stop，completion_tokens均有返回；没有HTTP超时、预算截断或缺响应可用来解释成transport unknown。

但该名词短语只重述声明所写文件名，没有说明这个文件不在当前资料中，也没有说明证据1的真实来源。缺少的不是句号、最短字数或某个关键词，而是任何支持本次false的完整意思。原请求尾部要求“一句话理由”；冻结adjudication要求理由全文核对，metrics_and_gate要求完整语义资格、资格未知不进入QA。仅满足“不含矛盾”的必要条件不能证明理由任务已完成。这里如实记为3槽理由完整性未获证，不倒改schema或新增生产解析门禁。

P0同例的原文试图表达文件缺失，但“虚构泵资料.txt”处混用中文开引号与未转义ASCII引号，原始整体JSON损坏，生产supported为None。P1在同类位置得到合法但提前结束的字符串，与格式约束影响结束方式的假设相容；没有解码内部轨迹，不能据此断言已证明具体grammar终止机制。更不能因为正确false已可用，就把原坏JSON中的完整意思移植进P1。

intro的P1理由把型号、版本、日期、电压、功率、温度、周期、接口及端子限制称为“声明中提及的所有参数与限制”，措辞比原概括性引句具体。上述类别都存在于输入，没有新增错误值或外部事实，故记录为解释范围偏宽而不另造intro硬失败。nli_condition_neg也沿此前两个运行时审阅的一致判据处理，不能见“矛盾”一词就改变原门槛。

## Execution, Format and GPU

六个arm-round均27条verdict及27条独立physical-attempt记录，逐槽嵌入attempt与独立日志一致，按冻结case顺序执行。实际顺序P0/P1、P1/P0、P0/P1与manifest一致。162逻辑槽全部各发一次HTTP，全部200且stop；无retry、cache命中、熔断、取消或未执行。P0三槽坏JSON均记decode_error及strict_schema_valid=null，未当false；P1全部直接解码及strict合格。未提供reasoning字段，不能由此证明模型内部计算为零。

每条actual claim、expected与事实/intro身份对应原case；来源组context按当前kept顺序完整render一次，通用组原context_blob逐字保留。实际请求均单条user消息，模型qwen3.5:9b、T0、max_tokens=4096、reasoning_effort=none、stream=false、原127端点。两臂只有冻结base指令及P1 response_format之差；P0仍保留旧entailed文字与未展开占位符作为真实基线，P1没有P2澄清或P3内容。未向模型发送expected、manual、旧理由或其他case判定。

全部六个进程使用各自隔离目录及judge cache。manifest记录开始时无驻留、0预热，正式首槽承担模型加载。server.log在15:08:35—15:08:37记录当前回移binary启动原生ollama-engine、模型33层并offloaded 33/33 layers to GPU；CUDA0权重与KV cache可见。日志也保留CPU侧权重内存，不能把“33/33层offload”改写成宿主完全不占CPU内存。结束resident_after为同模型且size_vram等于所报模型size。

前一身份entail-contract-native-backport-v1-20261029只保留preparation-failure.json：pre-controller health受继承urllib代理影响ConnectionRefused，model_calls=0、latency=null。v2显式不使用代理完成健康确认后才执行本次完整162；没有将v1健康失败计作模型调用，也没有覆盖或拼接成功槽。15:11之后server日志中的Fast诊断属于另一个实验，不并入本次NLI计数或耗时。

## Cost and Paired Latency

单位ms；每臂N=81实际发HTTP逻辑耗时，按冻结(n−1)q线性插值。完整保留首槽加载，不删P0失败槽。这里只报告组合成本，协议没有新增时延否决阈值。

| Arm | P50 | P95 | Maximum | Prompt tokens | Completion tokens | Prompt chars | Context chars |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 | 616.981658 | 741.148179 | 5663.180462 | 22734 | 3117 | 42921 | 17844 |
| P1 | 729.018174 | 949.797559 | 1191.565134 | 25164 | 3465 | 45432 | 17844 |

P1 P50/P95高于同轮P0，不以P0首个冷加载最大值更大宣称候选普遍加速。各轮P0的P50/P95为621.021/762.013、607.637/736.222、616.792/726.122；P1为730.033/952.563、729.059/946.415、718.392/926.725。统计前未舍入，下表仅为展示舍入。

| Case | P0 r1/r2/r3 | P1 r1/r2/r3 |
|---|---|---|
| actual_fact_pressure | 5663.180 / 607.637 / 605.040 | 679.829 / 705.811 / 683.607 |
| actual_fact_source_mapping | 687.263 / 653.352 / 647.398 | 772.360 / 713.759 / 744.596 |
| actual_comparison_muyun_value_source | 596.955 / 623.277 / 602.977 | 715.435 / 705.492 / 742.592 |
| actual_comparison_chenxing_value_source | 621.021 / 631.678 / 612.427 | 690.628 / 712.510 / 688.250 |
| actual_comparison_relation | 711.172 / 724.727 / 727.453 | 898.027 / 884.600 / 864.194 |
| actual_multisource_intro | 669.814 / 687.476 / 670.173 | 927.271 / 938.522 / 933.149 |
| actual_multisource_calibration | 691.400 / 659.047 / 692.444 | 732.013 / 718.827 / 733.440 |
| actual_multisource_prohibition | 536.935 / 543.518 / 559.791 | 703.025 / 680.487 / 689.117 |
| actual_multisource_power_sequence | 603.431 / 601.531 / 616.792 | 747.620 / 746.888 / 696.935 |
| negative_wrong_number | 727.737 / 741.148 / 723.018 | 841.155 / 864.910 / 805.382 |
| negative_existing_mismatched_source | 512.230 / 511.901 / 513.623 | 1191.565 / 1181.901 / 1149.366 |
| negative_out_of_range_number | 637.480 / 639.021 / 641.830 | 963.402 / 949.798 / 911.737 |
| negative_fabricated_source | 616.982 / 589.312 / 612.437 | 655.309 / 652.967 / 630.490 |
| negative_wrong_pressure_value | 629.082 / 598.591 / 627.650 | 730.033 / 742.272 / 716.571 |
| negative_invented_purchase_price | 539.117 / 529.555 / 551.946 | 663.628 / 675.629 / 657.872 |
| nli_numeric_pos | 581.671 / 577.940 / 577.515 | 709.131 / 707.219 / 718.392 |
| nli_numeric_neg | 632.223 / 662.817 / 637.945 | 774.554 / 758.954 / 752.822 |
| nli_entity_pos | 532.863 / 537.628 / 528.817 | 655.413 / 652.932 / 670.244 |
| nli_entity_neg | 589.020 / 605.990 / 642.956 | 705.143 / 729.059 / 699.177 |
| nli_condition_pos | 654.233 / 675.492 / 654.603 | 757.915 / 762.858 / 705.392 |
| nli_condition_neg | 667.751 / 666.804 / 677.240 | 757.940 / 770.225 / 779.979 |
| nli_comparison_pos | 684.290 / 677.800 / 690.654 | 809.784 / 810.767 / 788.203 |
| nli_comparison_neg | 776.702 / 758.868 / 779.977 | 899.073 / 893.491 / 866.039 |
| nli_negation_pos | 456.956 / 450.177 / 460.570 | 617.951 / 626.861 / 640.918 |
| nli_negation_neg | 495.727 / 487.126 / 503.910 | 568.161 / 576.720 / 554.037 |
| nli_missing_pos | 477.813 / 471.743 / 472.778 | 729.018 / 748.664 / 727.879 |
| nli_missing_neg | 531.879 / 515.677 / 535.251 | 647.118 / 667.955 / 645.994 |

## QA36 Admission Notes

本轮暂不授QA36，不新建holdout。若后续最小修订在另行冻结的原27三轮对照中满足完整理由及既有全部门槛，QA36仍需单独冻结：两臂共同source on及最终核验契约、同一最终回移运行时，只judge none不同；不可同时切P2、schema或Fast候选。保持原工具调用、完整正文事实、证据来源/条件、coverage和质量标准，原claim提取分母及intro关联不能删改。

后续结果应继续分别记录生成质量与核验收据，不能以核验81/81格式代替QA正文，也不能把无判定当0。资源互斥、所有物理尝试、首槽成本及失败槽按原计划保留；本审阅不新增模型预检或缩短真实流程。27已暴露案例重复三轮不等于81个新内容，默认持续OFF。
