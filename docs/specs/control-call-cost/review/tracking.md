# Tracking

## Design Gate

2026-10-25：critic和defender独立并行评审v1/v2后均允许进入编码；v1的结构化绑定、参数归因、Fast范围测量问题先由v2设计处置。规格提交为`e1e5615`，早于实现`d437de8`。两位评审随后分别检查实现、测量和真实结果；各报告保留历史阶段的open状态，最终处置以最终评审及下表为准。

| Finding | Severity | Requirements | Decision | Design | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 Structured binding | High | REQ-003/004/008 | accepted | v2 Review revisions | `d437de8` | actual ChatOpenAI HTTP与JSON/SSE E2E通过；真实C的12 intent/13 grade带none，其他用途不带 | `test_control_call_policy.py::test_purpose_options_reach_actual_structured_http`、`test_actual_intent_and_grade_chains_keep_policy`；`test_control_policy_e2e.py` | closed |
| F-02 Token limit attribution | High | REQ-005/007 | accepted | v2 Stage B / Review revisions | `d437de8`、`fbc5a06` | A/P/C/F均无新增max_tokens；T单列；真实短控制记录字段与stop；不外推长输出等价 | `test_control_call_policy.py::test_token_compatibility_is_an_independent_factor`；`test_control_experiment.py::test_experiment_flags_are_independent_and_defaults_stay_off` | closed |
| F-03 Fast measurement scope | High | REQ-007/008 | accepted alternative | v2 Validation / Review revisions | `fbc5a06`、`b9c7ad6` | 独立Fast语料/runtime，A/F参数与来源等价，真实comparison_eligible为true；measurement-gates 5 passed | `test_control_experiment.py::test_fast_benchmark_uses_own_runtime_and_matching_retrieval_budget`；`test_control_policy_e2e.py` | closed |
| F-04 Response-only capture | Medium | REQ-007 | accepted | measurement review | `62b4bca` | 发送前创建尝试，响应仅补充；无响应与非JSON回归通过，refinement-green 46 passed | `test_control_experiment.py::test_probe_counts_attempts_without_responses_and_ignores_unparseable_capture` | closed |
| F-05 Successful-only latency | Medium | REQ-007 | accepted | measurement review | `62b4bca` | 全尝试耗时、失败及缺正文独立保留；未测不补0，refinement-green 46 passed | `test_control_experiment.py::test_failed_attempts_cannot_disappear_from_latency_summary` | closed |

所有单元文件位于`tests/unit/`，E2E文件位于`tests/e2e/`。无Critical；三项High均有修复提交、验证与永久回归后closed。完整矩阵及红绿命令/结果见[测试证据](../validation/test-evidence.md)，真实逐题结果见[results](../results.md)。

## Promotion Gate

| Variant | Observed limitation | Final disposition | Regression / evidence |
|---|---|---|---|
| P | Teru错误拒答、廖立无据扩写、不可用增加 | rejected-default-off | 原始公开pilot及独立逐题审阅；`b9c7ad6`的`test_joint_planning_remains_opt_in_after_quality_regression` |
| C | 新增NY/Sudan无据关系；平均改善不能替代逐题不退步 | rejected-default-off | 原始公开pilot及独立逐题审阅；`b9c7ad6`的`test_failed_quality_candidates_remain_opt_in` |
| F | 内容保持，拒答正文来源定位减弱 | rejected-default-off | 独立Fast A/F两种并发逐题审阅；同一默认关闭回归。规则分差与引用差异分开处理 |
| T | 短题字段验证不足以验收长输出完整性 | evidence-incomplete-default-off | 独立T短控制与同一默认关闭回归；不宣称完整质量通过 |

以上质量问题没有冒称已修复；它们阻止默认推广。业务`.env`未改，四个默认值false。`protocol.json`仅对通过因素要求3对重复和组合，因此停止失败候选符合预设规则；独立critic与defender均接受。评审来自Agent独立上下文，并非外部真人盲审。没有为交付扩大为检索算法、调度或分段发布改造。

## Requalification v2 — 2026-11-06

独立critic/defender并行完成；0 Critical、0 High、1 Medium。新报告为requalification-v2-critic.md / requalification-v2-defender.md，不覆盖历史。

| Finding | Severity | Requirements | Decision | Revision | Commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-CQ2-01 | Medium | REQ-007/008 | defended-with-alternative | design v2.1、protocol.metrics_and_gate.aggregation | 本次协议冻结提交（git history可定位） | 两方静态确认＋final-critic/final-defender独立从36原始槽线性重算；见requalification-results-v2.md | 文档/离线聚合，无生产改动；既有样本收据保留测试复用 | closed — 两方独立按36原始槽线性重算与主报告一致 |

准入仅为新默认关闭探索实验；没有将旧D2不完整记录补齐或将关键词诊断视为完整质量资格。

最终复核新增CONTROL实质回退0、未定0；共享B-R1-D2-01保持open且不作为本因子必须顺便修复的前置项。两份最终报告及原始数据已归档；本闭环不授默认资格。

## Supported Comparison Controls
| Finding | Severity | Decision | Fix commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|
| F-SCC-01 | High | accepted; sync eligibility must use its actual SDK endpoint | 7ed1810d90687848f1bea045e1d92891862e89ea | supported-controls-code-{critic,defender}.md; validation/supported-controls-code/results.md; endpoint red1→green147 | tests/unit/test_supported_comparison_control.py::test_sync_plan_uses_actual_sdk_endpoint | closed |


## Independent Local Release (2026-11-06)
REQ012–014由independent-release-final-critic/defender独立放行，Critical/High剩余0。限本地9b/native0.24backport只启CONTROL；两条legacy边界保留安全180s/None，4个主服务控制确认通过。更多judge尝试、总体未恢复及运行中docs HEAD变化照实归档，不追加全QA门槛、不改旧FAIL。置信权重副分析的文档错误已按源码更正，无产品公式改变。
