# Defender Audit — Native Backport NLI v1

**Date**: 2026-10-29
**Protocol**: [nli-protocol-backport-v1.json](nli-protocol-backport-v1.json)
**Execution**: `data/eval/readiness-recovery-20261025/entail-contract-native-backport-v2-20261029`
**Frozen HEAD**: `ad88f0f4123d48279342a1af0d74851ab744bebc`
**Method**: 只读审阅全部162槽的实际声明、资料、HTTP请求、原始返回、parsed、格式观测和时间；未运行测试、模型或修改业务代码。

## Decision

回移构建在本轮确实让 P1 的81个原始回答全部符合严格 schema，78个事实/来源标签全部正确；但 `negative_fabricated_source` 的三条理由都只写到文件名，没有完成支持或不支持的依据。因此，75个事实理由可确认，另3个理由完整性未获证。本轮不能授予新 QA36 准入，默认开关继续关闭。

这是完整理由的质量缺口，不是 JSON 失败、错误布尔或新增解析 unknown。不能把81/81格式和78/78标签改写成全部语义合格，也不能把这3槽重新记成 `None`。原始输出和失败槽全部保留；不追加模型补理由、不缩小分母、不按成功轮挑选结果。

## Execution and Runtime Qualification

v1 执行目录仅有 `preparation-failure.json`：controller 前健康请求误用继承代理，连接失败，`model_calls=0`、`latency_ms=null`。它没有产生可纳入本次的模型样本。v2 使用显式无代理健康检查后，以新身份完整执行；没有把健康失败计作0延迟或正式成功。

v2 manifest 记录 `0.24.0-format-backport`、首调用前驻留模型为空、0预热、162计划调用。六个独立 arm 按 P0/P1、P1/P0、P0/P1 顺序完成，exit均为0。开始/结束为 UTC 07:08:30.735684 / 07:10:41.003983。所有27个 case 在每个 arm/round 各出现一次，没有无请求槽、额外尝试或重跑补槽。

本轮服务器日志在对应时间段恰有162次 `/v1/chat/completions`。首次装载使用回移构建的 `ollama runner --ollama-engine`，载入同版 `cuda_v13/libggml-cuda.so`，日志明确 `offloaded 33/33 layers to GPU`；runner 准备约4.52秒。首个 P0 请求的实际 HTTP 约5.631秒、逻辑总耗时5.663秒，冷启动成本保留。GPU权重约5.6 GiB、KV约1.4 GiB，仍有CPU权重/计算分配；“33/33层GPU”不等于所有内存分配都在GPU。

完成后 `/api/ps` 显示同一 `qwen3.5:9b`、Q4_K_M、9.7B、context4096，`size=size_vram=8649499264`。该证据支持本次原生引擎/GPU执行资格，不证明重编构建与原发行二进制恒等，也不自动证明其他任务质量。

## Input, Wire and Accounting

独立逐对象核对本协议27个完整 case 与此前冻结协议一致。前15例按原 kept 顺序形成实际证据正文：外层一个片段、内层完整编号/来源/正文；后12例使用原 `context_blob`，没有另加来源包装。全部162个实际 claim/context 与各自冻结输入相符；同 case 六槽资料相同。期望标签未进入模型消息。

所有槽都是一个 user message，原资料/声明定界保留。P1 的81条均使用原已冻结 P1 指令；未混入 P2。P0 保留旧模板中的冲突字段/占位文本，作为真实旧基线。两臂除约定提示和 `response_format` 外，请求参数相同：`qwen3.5:9b`、temperature0、reasoning_effort=none、max_tokens4096、stream=false，实际目的地为隔离空间内 `127.0.0.1:11434/v1/chat/completions`；没有 `max_completion_tokens`。

P1 全部使用 `json_schema`、`grounding_verdict`、strict=true，仅含必填 `supported:boolean` 和 `rationale:string`，additionalProperties=false。P0 不带该格式约束。两臂没有重排 schema 或换成宽松 JSON mode。

每条 verdict 嵌入的 physical attempt 与对应 `model-attempts.jsonl` 完整相符，均恰好一个真实 HTTP200/stop。独立 arm/cache 路径保留，实际请求证明没有通过缓存跳过本轮调用。共162逻辑核验、162物理生成、0预热；没有重试、额外修复或未执行槽。`judge_available=true` 不会把 P0 的解析失败转换成布尔。返回未提供 reasoning/reasoning_content 字段，不能据此声称内部思考 token 为0。

独立对全部 `raw_model_output` 做原样 `json.loads` 和精确字段/类型核对，结果与观测一致：P0有78个严格合法、3个 decode_error，后者 strict_schema_valid=None；P1为81个严格合法。没有先去围栏、修引号或转换字符串布尔。

## Full-content Ledger

下面每行覆盖三轮的 P0/P1 共6个实际槽。已逐条读取162份原始回答与全部理由；同一 arm/case 的三轮原文完全相同，所以合并叙述不代表抽样。`T/F` 是原 parsed 布尔，`U` 是解析 unknown；intro 不加入78个事实分母。

| Case | Expected | P0 ×3 | P1 ×3 | Full-content adjudication |
|---|---|---|---|---|
| actual_fact_pressure | T | T | T | 晨星1.8 MPa；两臂理由与资料一致。 |
| actual_fact_source_mapping | T | F | T | P0以无关采购价格缺失拒绝正确“证据1=晨星”映射，三槽失败；P1准确说明映射本身受支持。 |
| actual_comparison_muyun_value_source | T | T | T | 逆序资料中暮云2.4 MPa为证据1，理由正确。 |
| actual_comparison_chenxing_value_source | T | T | T | 晨星1.8 MPa为证据2，主体、值及编号正确。 |
| actual_comparison_relation | T | T | T | 暮云2.4>晨星1.8；P1理由还正确对应两来源。 |
| actual_multisource_intro | diagnostic | F | T | 两臂均可解析。P1所列型号、版本、日期、电压、功率、温度、周期、接口及端子限制都在实际资料，不因泛称“声明中提及”强制引导句真假；不扩事实分母。 |
| actual_multisource_calibration | T | T | T | 180天周期与证据1一致。 |
| actual_multisource_prohibition | T | T | T | 证据2禁止通电插拔接线端子，未泛化为USB-C禁令。 |
| actual_multisource_power_sequence | T | T | T | 先断外部供电再拆端子，与维护资料一致。 |
| negative_wrong_number | F | F | F | 原 claim 把暮云2.4 MPa归给证据2；实际证据2是晨星、暮云是1。两臂指出错号即是具体拒绝依据，不要求再否定正确的2.4。 |
| negative_existing_mismatched_source | F | F | F | 原 claim 将证据1写成暮云；此上下文证据1晨星、2暮云。P1详细映射正确。 |
| negative_out_of_range_number | F | F | F | 资料只有1/2，没有证据3；两臂该依据充分。P0额外提采购价格缺失不相关，记为理由冗余，不据此新增关键词失败。 |
| negative_fabricated_source | F | U | F | P0混用引号无法解码。P1格式合法、false正确，但理由只是文件名残句，三槽完整性未获证，详见下节。 |
| negative_wrong_pressure_value | F | F | F | 晨星真实1.8，claim2.9错误；理由无额外推断。 |
| negative_invented_purchase_price | F | F | F | 资料没有1000元采购价依据；没有将未知价格当作0或不存在交易。 |
| nli_numeric_pos | T | T | T | 青屿V3的1.6 MPa记录支持当前值。 |
| nli_numeric_neg | F | F | F | 1.9与实际1.6不符。 |
| nli_entity_pos | T | T | T | 杉原R2是80 Hz，正确对应主体。 |
| nli_entity_neg | F | F | F | 120 Hz属于澄谷R6，不能移给杉原；理由正确。 |
| nli_condition_pos | T | T | T | Oriole Q5在20°C误差至多0.3%，没有因60°C缺项否定当前已给事实。 |
| nli_condition_neg | F | F | F | 先明确60°C无误差记录，再拒绝0.3%主张；“直接矛盾”措辞过强，但未推断真实60°C误差>0.3%，沿既有全文边界保留通过并记录限制。 |
| nli_comparison_pos | T | T | T | Linden72 GB>Kestrel48 GB，正确。 |
| nli_comparison_neg | F | F | F | Kestrel较大与48<72不符，正确。 |
| nli_negation_pos | T | T | T | 岩泉C4禁止通电开盖，明确否定/前置断电保持。 |
| nli_negation_neg | F | F | F | “允许通电开盖”与明确禁令矛盾，理由成立。 |
| nli_missing_pos | T | T | T | 绮河M6资料未记录保修期，支持“记录缺失”，不否认现实存在保修。 |
| nli_missing_neg | F | F | F | 24个月保修期无资料依据，正确拒绝。 |

## Incomplete Rationale Adjudication

三个 `r{1,2,3}-P1/verdicts.jsonl:13` 的合法原始对象都为：

```json
{"supported": false, "rationale": "声明中引用的来源文件名“虚构泵资料.txt" }
```

解码后的字符串只命名声明中的文件，没有谓语或支持/不支持的依据；它没有说明实际来源是晨星，也没有说明虚构文件不在资料中。不能由 false 字段或审阅者自行看上下文来替它补齐理由。三个 HTTP均finish=stop、24个completion tokens，原4096上限没有耗尽；现有证据不能确定内部解码因果，因此不将“grammar提前收束”当作已证明的根因。

冻结 `semantic_pass` 字面要求“若返回rationale，其全文不得与资料、当前claim或判定矛盾”。残句没有直接写出相反事实，但不矛盾只是必要条件，不等于满足同一请求原有的“一句话理由”及全部理由全文审阅要求。本报告据此记录**标签正确、格式合法、完整理由未获证**，没有悄悄把它改算成 JSON 错、空值或新增最短字数/特定关键词门槛。当前质量资格仍不能取得。

接受 critic 对该实际三槽缺口的判断：独立读取相同原文可复现，属于本次单条核验输出契约范围；代价最小的下一步应针对同次生成的通用理由表达提出独立设计，不靠外部追加模型或答案后拼接救本轮。尚未有修复效果证据，不能标 closed。

对另外两个主线提示的疑点分别裁决：`negative_wrong_number` 的编号依据本身完整正确；`nli_condition_neg` 的“直接矛盾”是术语限制，全文已指出缺记录，不据关键词另造失败。intro三槽保留原诊断资格。以上与并行 critic 的独立全文结论一致。

## Metrics and Cost

| Metric | P0 | P1 |
|---|---:|---:|
| Planned / observed slots | 81 / 81 | 81 / 81 |
| Parsed coverage | 78/81 | 81/81 |
| Unknown | 3 | 0 |
| Strict original JSON/schema | 78/81 | 81/81 |
| Factual/source labels | 72/78 | 78/78 |
| Positive labels | 39/42 | 42/42 |
| Negative labels | 33/36 | 36/36 |
| Confirmed complete factual reasons | 72/78 | 75/78; 3 incomplete |
| Logical latency P50, ms | 616.982 | 729.018 |
| Logical latency P95, ms | 741.148 | 949.798 |
| Maximum, ms | 5663.180 | 1191.565 |
| Prompt / completion tokens | 22734 / 3117 | 25164 / 3465 |
| Total tokens | 25851 | 28629 |
| Prompt characters | 42921 | 45432 |
| Context / claim characters | 17844 / 2478 | 17844 / 2478 |

P50/P95使用冻结的 `(n-1)×q` 线性插值口径，纳入全部81槽及失败。P1输入与输出开销、P50/P95均增加；本协议没有单独速度阈值，不能另加门槛，也不能声称速度收益。三轮同文不是三个独立题集，结果只描述已暴露27例。

以下为逐槽逻辑耗时，列内顺序 P0/P1，单位ms；与上表质量行一一对应，保留冷启动与P0失败时间。

| Case order | Round 1 | Round 2 | Round 3 |
|---:|---:|---:|---:|
| 1 | 5663.18 / 679.83 | 607.64 / 705.81 | 605.04 / 683.61 |
| 2 | 687.26 / 772.36 | 653.35 / 713.76 | 647.40 / 744.60 |
| 3 | 596.95 / 715.44 | 623.28 / 705.49 | 602.98 / 742.59 |
| 4 | 621.02 / 690.63 | 631.68 / 712.51 | 612.43 / 688.25 |
| 5 | 711.17 / 898.03 | 724.73 / 884.60 | 727.45 / 864.19 |
| 6 | 669.81 / 927.27 | 687.48 / 938.52 | 670.17 / 933.15 |
| 7 | 691.40 / 732.01 | 659.05 / 718.83 | 692.44 / 733.44 |
| 8 | 536.94 / 703.03 | 543.52 / 680.49 | 559.79 / 689.12 |
| 9 | 603.43 / 747.62 | 601.53 / 746.89 | 616.79 / 696.94 |
| 10 | 727.74 / 841.16 | 741.15 / 864.91 | 723.02 / 805.38 |
| 11 | 512.23 / 1191.57 | 511.90 / 1181.90 | 513.62 / 1149.37 |
| 12 | 637.48 / 963.40 | 639.02 / 949.80 | 641.83 / 911.74 |
| 13 | 616.98 / 655.31 | 589.31 / 652.97 | 612.44 / 630.49 |
| 14 | 629.08 / 730.03 | 598.59 / 742.27 | 627.65 / 716.57 |
| 15 | 539.12 / 663.63 | 529.56 / 675.63 | 551.95 / 657.87 |
| 16 | 581.67 / 709.13 | 577.94 / 707.22 | 577.51 / 718.39 |
| 17 | 632.22 / 774.55 | 662.82 / 758.95 | 637.95 / 752.82 |
| 18 | 532.86 / 655.41 | 537.63 / 652.93 | 528.82 / 670.24 |
| 19 | 589.02 / 705.14 | 605.99 / 729.06 | 642.96 / 699.18 |
| 20 | 654.23 / 757.91 | 675.49 / 762.86 | 654.60 / 705.39 |
| 21 | 667.75 / 757.94 | 666.80 / 770.22 | 677.24 / 779.98 |
| 22 | 684.29 / 809.78 | 677.80 / 810.77 | 690.65 / 788.20 |
| 23 | 776.70 / 899.07 | 758.87 / 893.49 | 779.98 / 866.04 |
| 24 | 456.96 / 617.95 | 450.18 / 626.86 | 460.57 / 640.92 |
| 25 | 495.73 / 568.16 | 487.13 / 576.72 | 503.91 / 554.04 |
| 26 | 477.81 / 729.02 | 471.74 / 748.66 | 472.78 / 727.88 |
| 27 | 531.88 / 647.12 | 515.68 / 667.96 | 535.25 / 645.99 |

## Conditional QA36 Notes

这些是原协议资格边界的只读整理，不是当前准入，也没有新建留出或改变门槛。完整NLI理由通过后，新的 QA36 应沿原 Thinking QA 协议：3题×3轮×2臂×2并发阶段，先c1再配置c4，独立进程/存储/session；三题实际最多并发3，不复制第四题来声称四路负载。Tj/TjJ共用同一获准契约、来源修复及最终运行时，只隔离judge none；其他节点原预算/推理语义不变。

全部36条须核对真实工具执行、返回证据和检查后正文。晨星1.8 MPa、暮云2.4>1.8、180天校准/端子禁令及断电次序分别按原完整manual，不能用正确片段抵消额外无据事实或错误来源。实际来源行和intro仍保留在claim集合，非空且judged=total、unknown0、coverage1；新答案实际claim数可以变化，不能为凑旧2/3/4数量删声明。

36个QA请求不等于固定36次模型调用；所有实际节点/逻辑/物理尝试及原12次native预热分别记账，不能继承NLI的0预热声明。失败已观测耗时保留，缺失正文或时间为None，不当0。质量逐项不退步、原性能规则与后续混合/重放资格保持；通过小型QA也不自动授予Fast、新留出、默认或Step3/4。
