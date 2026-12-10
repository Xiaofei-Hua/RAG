# Review Tracking

设计与实现经过独立并行 critic / defender 评审。以下修复均有真实提交、归档验证和永久回归。最终组合矩阵为 1886 passed / 6 skipped / 3 known dependency warnings；不声称每个中间提交单独跑过全矩阵。

| Finding | Severity | Requirement | Decision | Design | Fix Commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-TP-01 | Medium | REQ-002/003 | accepted | SQuAD2 原段落范围及最终路由检查 | `56d357cd0a`, `60b5b83730`, `ab9b3684a4` | `public-runtime-green-v2.log`, `public-scoring-green.log` | `test_public_qa_scope_and_evidence_survive_real_chat_route`, `test_scoped_question_that_bypasses_harness_is_unavailable` | closed |
| F-TP-02 | High | REQ-005/006 | accepted | 显式真值质量门槛、完整分母 | `7b9704e311`, `9fadefbd53` | `batch-controls-green-v2.log`, `grounding-ab.json`；速度未过门槛保持 B1 | `test_public_controls_defeat_position_only_judge`, `test_batch_guardrail_bounds_calls_and_keeps_full_claim_denominator` | closed |
| F-TP-03 | Medium | REQ-003 | accepted | 分集评分、证据与未知数量 | `60b5b83730`, `ab9b3684a4` | `public-qa-green.log`, `public-coverage-green.log` | `test_metrics_follow_dataset_specific_gold_contracts`, `test_grounding_totals_keep_partial_and_unreported_answers_distinct` | closed |
| F-TP-I01 | High | REQ-002/003 | accepted | 数字 gold 按官方语义转字符串，不改原件 | `60b5b83730`, `ab9b3684a4` | `public-numeric-red.log` → `public-numeric-green.log` | `test_cmrc_numeric_reference_uses_official_string_conversion` | closed |
| F-TP-I02 | High | REQ-003/005 | accepted | 仅结构化 refused=true 计拒答 | `60b5b83730`, `ab9b3684a4` | `public-scoring-red.log` → `public-scoring-green.log` | `test_missing_detail_in_substantive_answer_is_not_correct_refusal` | closed |
| F-TP-I03 | Medium | REQ-002/003 | accepted | 未执行范围检索为 scope_not_applied | `60b5b83730`, `ab9b3684a4` | `public-scoring-green.log` | `test_scoped_question_that_bypasses_harness_is_unavailable` | closed |
| F-TP-I04 | Medium | REQ-003 | accepted | 冻结 planned、observed、unmeasured 分母 | `56d357cd0a`, `ab9b3684a4` | `public-report-red.log` → `public-report-green.log` | `test_unmeasured_strata_keep_planned_denominators` | closed |
| F-TP-B01 | High | REQ-005/006 | accepted | 声明位置平衡、混合同类配对 | `7b9704e311`, `9fadefbd53` | `batch-controls-red-replay.log` → `batch-controls-green-v2.log` | `test_public_controls_defeat_position_only_judge` | closed |
| F-TP-B02 | Medium | REQ-004/005 | accepted | 三配置轮换及逆序 | `7b9704e311`, `9fadefbd53` | `batch-controls-green-v2.log` | `test_all_batch_sizes_rotate_through_measurement_positions` | closed |
| F-TP-I05 | Medium | REQ-003 | accepted | 补充包含率允许中文邻接；官方 EM/F1 不变 | `1ff68af1d7` | `public-inclusion-red.log` → `public-inclusion-green.log`（12 passed）；统一 v3 离线重算 | `test_supplemental_inclusion_recognizes_english_answers_in_chinese_prose` | closed |

所有日志位于 `../validation/`；初始失败与中间失败日志保留，不因文件名含 green 就视为通过。独立最终复评见 `critic-final.md` / `defender-final.md`：无剩余 Critical/High 实施阻断；拒绝启用 B2/B4 是实验结论，非省略待修复项。

F-TP-I05 的触发、影响与根因：真实后测正文包含 `根据资料，**My Favorite Martian** 是…`，`public_qa_metrics.answer_scores` 的空格边界却返回未包含，导致补充指标漏计；这不影响官方 EM/F1。修复只替换该边界并保留词内反例，设计与独立复核见 `design.md` Stage 2 及两份 final review 的 Supplemental Inclusion 小节。
