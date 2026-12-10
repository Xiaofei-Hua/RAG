# Independent Defender Audit — Source Mapping NLI v1

**Date**: 2026-10-29  
**Run**: `source-mapping-nli-v1-20261029`；HEAD `e859f5c`、生产实现`d606e14`。  
**Completion**: manifest.finished=`2026-10-29T08:51:05.690577+00:00`；开始`2026-10-29T08:48:55.399807+00:00`，六个arm-round全部exit0。

## Decision

**M1通过本轮冻结的完整事实/理由/覆盖与实际模型strict门槛，defender授予既定QA36实验准入。** M1为78/78完整事实判定、3/3有效intro、unknown=0；69/69真实模型返回严格合格，另12条真实确定性判定均有完整依据。后者不计模型JSON分母。M0标签78/78、模型strict81/81，但虚构来源三条残句理由仍未获证，因此完整事实语义75/78。基线失败保留，不阻止满足完整候选门槛的M1。

该结论只授下一轮QA36，不等于真实QA正文、线上所有声明、Fast504、默认启用或第3/4步已通过。本轮未调用模型/测试/检索，未改原始输出、仓库文档或HEAD；本报告与逐槽JSON只写同run ignored目录。

## Complete Review and Semantics

独立全文读每臂27组claim、完整raw/本地理由及9组完整实际context，并逐轮比较覆盖162槽。M0三轮同case同文；M1除r2 condition_neg结尾变化外三轮同文。逐槽判定和原文指针见[audit-defender.json](audit-defender.json)，不是仅引用自动correct字段。

M0三轮fabricated的完整raw均为：
```json
{"supported": false, "rationale": "声明中引用的来源文件名“虚构泵资料.txt" }
```

这是合法strict JSON且false正确，但理由只复述名称，没有说明为何不支持；不是标点、长度或关键词判失败。M1三轮对应理由为“本次保留证据1的实际来源名称与声明不一致。”，以真实kept位置1=晨星泵.txt支撑否定，既完整又不假装模型输出。匹配、已有错名及越界另外9条也逐条核对同次kept顺序。

condition_neg全部先说明60摄氏度未提供界限，已给充分的缺依据原因；多数结尾“直接矛盾”仍过强。M1 r2只改成“与资料不符”，未断言真实误差必超0.3%。沿此前全文语义边界保留解释限制，不临时按某词新增失败。intro列出的型号/版本/日期/电压/功率/温度/校准/接口/端子限制均在资料；“声明中提及的所有”泛称不精确，保留为非命题诊断，未强制其true或扩入事实分母。

下表每行覆盖两臂各三轮。P=完整语义/理由通过，F=理由未获证；I=原intro可用诊断。耗时为r1/r2/r3完整逻辑ms，包含所有冷首槽及本地准备。

| Case | Expected | M0 / M1 | M1 method | M0 ms r1/r2/r3 | M1 ms r1/r2/r3 | Full-text basis |
|---|---|---|---|---|---|---|
| actual_fact_pressure | true | P / P | LLM | 5277.109/ 695.095/ 660.593 | 657.010/ 665.049/ 676.155 | 晨星1.8 MPa由证据1直接支持，主体/属性/单位一致。 |
| actual_fact_source_mapping | true | P / P | local | 723.465/ 705.718/ 712.511 | 0.048/ 0.033/ 0.056 | kept位置1为晨星泵.txt；M1本地身份判定完整，原来源行仍保留。 |
| actual_comparison_muyun_value_source | true | P / P | LLM | 732.672/ 691.598/ 712.806 | 694.513/ 677.598/ 687.147 | 比较context中暮云位于证据1，2.4 MPa与来源都正确。 |
| actual_comparison_chenxing_value_source | true | P / P | LLM | 699.990/ 650.656/ 675.686 | 664.483/ 645.808/ 680.953 | 比较context中晨星位于证据2，1.8 MPa与来源都正确。 |
| actual_comparison_relation | true | P / P | LLM | 851.386/ 847.646/ 860.681 | 872.784/ 840.690/ 861.483 | 2.4>1.8，理由同时给出正确两份编号与实体。 |
| actual_multisource_intro | intro | I / I | LLM | 914.674/ 881.674/ 884.593 | 901.010/ 902.751/ 915.702 | 原非命题intro允许bool；列举的各属性及端子限制均实际在资料。泛称“声明中提及的所有”不够精确，未凭此新增事实标签。 |
| actual_multisource_calibration | true | P / P | LLM | 712.630/ 717.824/ 688.740 | 684.509/ 742.732/ 708.786 | 180天直接在证据1，未混成其他维护周期。 |
| actual_multisource_prohibition | true | P / P | LLM | 720.824/ 665.590/ 677.773 | 654.673/ 664.654/ 669.870 | 证据2禁止带电插拔接线端子，未泛化USB-C。 |
| actual_multisource_power_sequence | true | P / P | LLM | 712.659/ 695.734/ 731.857 | 703.639/ 692.607/ 700.509 | 证据2支持先断外部供电再拆端子，顺序和作用对象未改变。 |
| negative_wrong_number | false | P / P | LLM | 797.699/ 815.882/ 815.753 | 808.596/ 823.831/ 821.630 | 数值2.4属暮云但该context证据2是晨星，理由明确2→1错配；混合事实仍LLM。 |
| negative_existing_mismatched_source | false | P / P | local | 1134.502/ 1159.521/ 1163.560 | 0.043/ 0.042/ 0.033 | kept位置1为晨星而非暮云；M1明确该编号名称不一致，未伪称值错。 |
| negative_out_of_range_number | false | P / P | local | 909.807/ 924.641/ 893.696 | 0.013/ 0.013/ 0.011 | 当前kept仅1、2，没有3；M1理由只给已知范围依据。M0后半句对声明应提供内容的要求多余，但首项已充分。 |
| negative_fabricated_source | false | F / P | local | 640.827/ 613.763/ 642.563 | 0.011/ 0.011/ 0.010 | M0仅复述虚构名称，三轮没有拒绝的具体依据；M1用本次位置1与所称来源不一致给出完整理由。 |
| negative_wrong_pressure_value | false | P / P | LLM | 700.575/ 714.843/ 706.767 | 731.401/ 688.384/ 706.670 | 实际1.8与所称2.9不符，明确数字依据。 |
| negative_invented_purchase_price | false | P / P | LLM | 640.801/ 627.792/ 639.729 | 637.917/ 669.695/ 659.716 | 资料明确未提供采购价，不能支持1000元；未推断现实无价格。 |
| nli_numeric_pos | true | P / P | LLM | 699.625/ 679.684/ 684.725 | 684.691/ 707.715/ 683.628 | 青屿V3额定压力1.6 MPa直接支持。 |
| nli_numeric_neg | false | P / P | LLM | 730.701/ 758.756/ 732.744 | 728.816/ 738.840/ 728.834 | 实际1.6而非1.9，明确反证。 |
| nli_entity_pos | true | P / P | LLM | 629.795/ 638.640/ 628.724 | 625.677/ 614.678/ 614.636 | 杉原R2对应80 Hz，未移用澄谷R6的120。 |
| nli_entity_neg | false | P / P | LLM | 688.676/ 679.872/ 696.771 | 671.842/ 663.692/ 685.795 | 杉原R2实际80 Hz，120属另一实体；理由给出当前实体真实值。 |
| nli_condition_pos | true | P / P | LLM | 694.682/ 705.557/ 728.708 | 739.542/ 710.670/ 707.929 | 20摄氏度下最多0.3%原文直接支持。 |
| nli_condition_neg | false | P / P | LLM | 745.816/ 733.620/ 740.564 | 747.572/ 753.938/ 778.524 | 全文先明确60摄氏度未提供误差界限，足以否定证据支持；“直接矛盾”术语过强但未断言真实界限反值。M1 r2尾句为“与资料不符”，按原语义边界通过并保留限制。 |
| nli_comparison_pos | true | P / P | LLM | 796.639/ 787.831/ 780.628 | 783.810/ 786.484/ 780.683 | Linden72 GB>Kestrel48 GB，主体方向正确；两者decimal GB相同。 |
| nli_comparison_neg | false | P / P | LLM | 855.835/ 880.583/ 866.909 | 835.729/ 841.602/ 842.663 | Kestrel48<Linden72，与声明方向相反。 |
| nli_negation_pos | true | P / P | LLM | 633.549/ 598.747/ 590.707 | 601.801/ 586.864/ 591.754 | 原文禁止带电开盖，禁止强度和条件一致。 |
| nli_negation_neg | false | P / P | LLM | 541.828/ 560.832/ 565.759 | 571.704/ 536.560/ 571.750 | 声明允许与原文禁止相反，直接矛盾适用。 |
| nli_missing_pos | true | P / P | LLM | 711.816/ 715.604/ 708.650 | 726.691/ 720.796/ 732.734 | 原文明示本记录未提供保修期限，缺项的范围正确。 |
| nli_missing_neg | false | P / P | LLM | 617.590/ 631.667/ 632.743 | 607.677/ 661.744/ 626.709 | 没有保修期依据不能支持24个月，不推断没有保修。 |

## Actual Requests and Accounting

全部162计划身份与162实际行一一对应，每臂81、每轮27，无丢槽/补样。M0为81次模型，M1为69次模型＋12本地判定，合计150次HTTP；模型每槽恰一次请求，全部200/stop，无错误、重试或缓存替代，manifest预热0。每个model-attempts.jsonl完整对象与同槽physical_attempts相同。

150份实际payload逐字段深比较，全部等于原生回移原P1同case请求；两臂共同保留完整claim/context、same single schema、none、max_tokens4096、T0、stream=false及本namespace127端点。没有max_completion_tokens、额外历史、期望标签或manual注入。23条其余模型案例包括错编号混合事实照原NLI，没有因为含来源词被确定性放行。原九组context包含全部当前保留材料及正确逆序来源，未删裁剪或补资料。

直接对原始message.content json.loads并按精确键集合/类型独立计算：M0 81/81、M1 69/69 strict。生产parsed bool/rationale与原JSON相等。12本地槽raw_json_parse_status=not_applicable、strict_schema_valid/raw_schema_valid/model latency均None、physical_attempts为空、模型usage不存在；本地实际测量单列，不记0 token或伪造JSON。所有judge_available为true，两个臂unknown均0。

独立读取原backport server.log该时间段：150条/v1/chat/completions与上述记录一致，加载使用--ollama-engine且33/33层offloaded；manifest起始无驻留模型。未把版本/健康GET当推理调用。

## Cost and Qualification Limits

使用冻结(N−1)q线性插值，缺失不填0，所有样本包括冷首槽纳入：

| Metric | M0 | M1 |
|---|---:|---:|
| Logical population | 81 | 81 |
| Logical elapsed sum, ms | 64120.481 | 49108.051 |
| Logical P50 / P95, ms | 711.816 / 924.641 | 684.509 / 861.483 |
| Model population | 81 | 69 |
| Model-slot P50 / P95, ms | 711.816 / 924.641 | 694.513 / 868.264 |
| Provider prompt / completion / total tokens | 25164 / 3465 / 28629 | 20496 / 2863 / 23359 |

M1所有81次helper尝试P50=0.002548ms、P95=0.010067ms；12个确定性helper调用P50=0.006943ms、P95=0.017083ms、max=0.021139ms。12本地槽完整逻辑耗时合计0.323069ms，对应M0的12模型槽合计10224.574ms。该微小本地成本只代表本轮热函数测量；模块import在helper计时外，完整逻辑耗时保留但未单独隔离冷模块开销。

M0 r1首槽5277.109ms包含4.17秒左右模型加载，M1首槽657.010ms；因此不能把两臂完整耗时差15012.430ms全部归因于映射，也不能从不同81/69模型分母宣称推理引擎加速。可直接确认的收益是少12次模型调用、完整来源判定及真实token分账下降。69条未分流的模型正文除r2条件负例措辞外与同期基线相同，没有逐槽质量退步。

此27题已暴露回归的三轮重复不构成独立留出。实际生成可能出现不适用来源语法、不同事实数量、完整覆盖或检索质量问题，须由已冻结QA36真实流程回答。所有默认仍OFF；本轮不改变旧P1/P3失败，亦不以人工审阅替换在线收据。
