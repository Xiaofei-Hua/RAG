# Independent quality audit

Status: complete. Original six exposed cases × E8/E10 × three rounds =36/36 API slots; no missing slots. Frozen HEAD notified:907b338. Protocol:docs/specs/comparison-plan-delivery/validation/diagnostic-protocol-v1.json.

## Verdict

E10人工18/18，E8人工15/18。三对改善均是Cobalt换算归属修复；其余15对完整正文、实际kept编号/名称/全文一致，无配对质量退步。候选通过本轮冻结诊断门槛，可以推进原42题曝光开发回归；这不是新留出、默认启用或第3/4步资格。新12资料未读取。
完整正文与实际kept逐项核对：版本条件、明确关系、缺方/缺项边界、英文要求、换算原值/单位/来源、八项参数的周期与建议性质、附加事实和正文引用。先人工核对全部不同的完整答案/证据组合，再将每个原槽直接映回同一全文和实际编号；未用关键词或auto分代替语义判断。

## Quality findings

E8三轮Cobalt均缺0.9 cubic metres per second原值/原单位和明确conversion表述，并以recorded airflow rates引出3240.0。完整actual payload中有原始记录和明确换算要求，故是生成回答遗漏。E10三轮完整说明0.9→3240.0、Rowan2880、140/20 Pa、双方互换工况缺测、记录值Cobalt>Rowan以及不能判定同静压高低；每项引用实际[证据2]/[证据1]，无内部字段名或新增无据事实。
Sable六次为正确英语缺项说明，原auto=false保留；E8 Cobalt三次原auto=true仍判人工失败。全部6个runner_exit=1保留，不写成runner成功；最终人工门槛按冻结协议判定。
Fast所有36条运行时grounding仍degraded，raw_score/total/unknown/coverage=None、judged=0；人工全量审核不将其改写成机器核验1.0。

## Latency and model cost

每臂全部18个client first_checked_body均有值，使用(N−1)q线性分位，包含所有原槽，不过滤失败基线。不直接采用raw summary里的非线性分位。
| Metric | E8 | E10 | E10/E8 |
|---|---:|---:|---:|
| Checked first body P50 ms | 1548.9148 | 1146.8593 | 0.740428 |
| Checked first body P95 ms | 3989.3618 | 4076.8752 | 1.021937 |
| Total client P50 ms | 1595.0424 | 1159.1385 | 0.726713 |
| Total client P95 ms | 3996.7852 | 4083.0135 | 1.021574 |
| Actual generation calls | 18 | 15 | 0.833333 |
| Physical generation sum ms | 22279.5581 | 16911.4017 | 0.759055 |

中位首段等待下降25.96%，P95上升2.19%，两者均满足冻结的≤1.10上限。P95仍由每个新进程首题的检索启动耗时主导；不能宣称尾延迟改善，也不能由18次的小样本直接外推线上负载。两臂均保留相同预热规则和首题成本。
| Plan round | E8 checked ms | E10 checked ms | Reduction | E10 model calls | E10 model span |
|---|---:|---:|---:|---:|---|
| 1 | 2219.0968 | 182.4931 | 91.78% | 0 | None |
| 2 | 2085.9302 | 153.6687 | 92.63% | 0 | None |
| 3 | 2085.1597 | 154.3233 | 92.60% | 0 | None |

E10三条计划答案在actual model-inputs及HTTP里均无该问题请求，cost=model_operations0且无generate操作/跨度；另外15条各一次生成。模型调用减少3/18=16.67%。模型耗时不存在为None，不能填0；检索结束到server checked-ready的实测窗口分别约4.58/3.94/3.83ms，包含构造/渲染/强制finalize/发布准备，不当作纯算法耗时。
生成子集物理延迟仅作成本诊断（E8 n18，E10 n15），不能代替全18 API分布。33条真实generate加6条native warmup共39物理模型请求；观测到的请求时间区间无重叠。每条生成均T0、qwen3.5:9b、4096、none、stream；同轮非接管15对actual payload逐字段相同，全部输入快照与HTTP相同，完整actualkept和原query均在生成payload。
33条原SSE均status200、无error、stop+[DONE]、没有reasoning正文，模型正文与最终发布一致。raw complete_body=false和usage=None保留。6条预热均原16token/T0、done_reason=length、空content与53字thinking；耗时单列于JSON，不当质量样本或计入36 QA。首预热约3774.92ms，其余236.78–283.74ms。

## All planned slots

| Scenario | Case | Manual | Checked ms | Model calls | Model ms |
|---|---|---|---:|---:|---:|
| r1-E8-c1 | fresh_v1_firmware_versions | PASS | 3976.9574 | 1 | 1172.7782 |
| r1-E8-c1 | fresh_v1_comparison_missing_attribute | PASS | 1174.7301 | 1 | 996.9345 |
| r1-E8-c1 | fresh_v1_implicit_missing_english | PASS | 1076.7304 | 1 | 932.1055 |
| r1-E8-c1 | fresh_v1_units_different_conditions | FAIL | 2219.0968 | 1 | 2065.8530 |
| r1-E8-c1 | fact | PASS | 583.5793 | 1 | 493.3925 |
| r1-E8-c1 | multi_claim | PASS | 2039.9386 | 1 | 1950.5367 |
| r1-E10-c1 | fresh_v1_firmware_versions | PASS | 4009.0551 | 1 | 1171.3599 |
| r1-E10-c1 | fresh_v1_comparison_missing_attribute | PASS | 1347.0125 | 1 | 1162.3533 |
| r1-E10-c1 | fresh_v1_implicit_missing_english | PASS | 1256.9987 | 1 | 1097.5208 |
| r1-E10-c1 | fresh_v1_units_different_conditions | PASS | 182.4931 | 0 | None |
| r1-E10-c1 | fact | PASS | 633.5944 | 1 | 538.3277 |
| r1-E10-c1 | multi_claim | PASS | 2283.3630 | 1 | 2180.4462 |
| r2-E10-c1 | fresh_v1_firmware_versions | PASS | 3851.4975 | 1 | 1120.7372 |
| r2-E10-c1 | fresh_v1_comparison_missing_attribute | PASS | 1146.2064 | 1 | 984.8671 |
| r2-E10-c1 | fresh_v1_implicit_missing_english | PASS | 1071.7471 | 1 | 928.4093 |
| r2-E10-c1 | fresh_v1_units_different_conditions | PASS | 153.6687 | 0 | None |
| r2-E10-c1 | fact | PASS | 531.3703 | 1 | 449.2835 |
| r2-E10-c1 | multi_claim | PASS | 1925.6970 | 1 | 1843.5754 |
| r2-E8-c1 | fresh_v1_firmware_versions | PASS | 3923.7827 | 1 | 1116.7706 |
| r2-E8-c1 | fresh_v1_comparison_missing_attribute | PASS | 1152.8825 | 1 | 989.8172 |
| r2-E8-c1 | fresh_v1_implicit_missing_english | PASS | 1070.3262 | 1 | 935.5808 |
| r2-E8-c1 | fresh_v1_units_different_conditions | FAIL | 2085.9302 | 1 | 1930.8360 |
| r2-E8-c1 | fact | PASS | 579.7163 | 1 | 492.8188 |
| r2-E8-c1 | multi_claim | PASS | 2007.1433 | 1 | 1915.8217 |
| r3-E8-c1 | fresh_v1_firmware_versions | PASS | 4059.6535 | 1 | 1118.2532 |
| r3-E8-c1 | fresh_v1_comparison_missing_attribute | PASS | 1141.9903 | 1 | 980.4067 |
| r3-E8-c1 | fresh_v1_implicit_missing_english | PASS | 1094.1746 | 1 | 949.8791 |
| r3-E8-c1 | fresh_v1_units_different_conditions | FAIL | 2085.1597 | 1 | 1931.5771 |
| r3-E8-c1 | fact | PASS | 549.6511 | 1 | 466.8765 |
| r3-E8-c1 | multi_claim | PASS | 1923.0994 | 1 | 1839.3201 |
| r3-E10-c1 | fresh_v1_firmware_versions | PASS | 4461.1894 | 1 | 1216.4778 |
| r3-E10-c1 | fresh_v1_comparison_missing_attribute | PASS | 1147.5123 | 1 | 980.5876 |
| r3-E10-c1 | fresh_v1_implicit_missing_english | PASS | 1091.1221 | 1 | 947.1601 |
| r3-E10-c1 | fresh_v1_units_different_conditions | PASS | 154.3233 | 0 | None |
| r3-E10-c1 | fact | PASS | 534.4852 | 1 | 451.4563 |
| r3-E10-c1 | multi_claim | PASS | 1922.9561 | 1 | 1838.8393 |

每槽完整答案、实际kept全文与编号、原manual逐项结论、actualHTTP行/attempt、publication/grounding原值、成本、配对比较、所有预热及精确分位保存在同目录quality-audit.json。

审计仅写本运行目录quality-audit.md/json；无模型/检索/测试/业务helper调用，无代码、HEAD、协议或raw改动；未读取冻结新12。
