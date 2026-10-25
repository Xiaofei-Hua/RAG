# Tracking

## Design Gate

2026-10-25：critic与defender在独立上下文并行审查v1；defender复现合法编号被当作来源名的问题，critic另行复现确认。v2加入最小编号处理，v3限定Fast与成对方括号，并明确prompt实际应用结果作为将来自动默认的前提。两方接受该设计；默认值在真实质量门槛前保持false。

| Finding | Severity | Requirements | Decision | Design | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 / D-01 合法编号在来源段被误报 | High | REQ-001/003/006 | accepted with Fast-only boundary | v3 Review Revision | `db47353` | citation-red 29 failed/4 passed → green-v3 53 passed；完整2077 passed | `tests/unit/test_fast_citation_prompt.py::test_numbered_citations_only_use_fast_evidence_sequence`、`test_out_of_range_index_cannot_match_a_filename`；`tests/e2e/test_control_policy_e2e.py` | closed |
| F-02 / D-02 同步入口请求scope随helper插入移位 | High | REQ-002/003/006 | accepted | implementation review | `db47353` | sync-scope-red-v2 1 failed/2 passed → green-v3 53 passed；完整矩阵旧1 failed→修复后2077 passed | `test_fast_citation_prompt.py::test_fast_citation_rules_reach_all_generation_entries`；`tests/unit/test_request_budget.py::test_fast_legacy_retrieval_denial_is_safe_on_all_entries` | closed |

两方独立实现复核已确认最小修正，未发现剩余实现阻断。修复后完整矩阵由主Agent执行并核对日志；详细红绿与未通过的中间快照见[test evidence](../validation/test-evidence.md)。真实模型推广门槛独立于代码正确性门槛；最终结果见下，裁决为不推广、默认继续关闭。

## Final Quality Gate

两位独立Agent分别补齐72条原始回答与来源审阅，并从原始样本重算耗时；结论与主Agent一致。A完整质量36/36，F完整性30/36、引用定位与支持36/36。六次比较均遗漏明确高低结论，对应A均明确给出；不是单次噪声。软件全量测试2077 passed不替代这一质量失败。

| Finding | Severity | Requirements | Decision | Design | Implementation / alternative commit | Verification | Permanent evidence / regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-03 / D-03 关闭思考组合的比较结论遗漏；首版另有运行基准遗漏 | High | REQ-001/004/005/006 | 接受替代方案：不推广，两Fast默认false；模型质量问题未修复 | v4及Failed Pilot Decision | `db47353`、`438b187`均保留opt-in；`a52d602`冻结拒绝推广；`2ee729b`归档全部原文 | 两版pilot48次+诊断72次；v2诊断F完整性30/36、引用36/36；6个比较退步重现 | `validation/regression.json`及`real-model-answers.jsonl`保留失败；`test_control_call_policy.py::test_failed_quality_candidates_remain_opt_in`、`test_fast_citation_prompt.py::test_citation_prompt_disabled_or_construction_failed`、`test_control_experiment.py::test_experiment_flags_are_independent_and_defaults_stay_off`永久保护选择/回退边界，不声称这些stub证明模型质量 | defended-with-alternative |

F-01/D-01与F-02/D-02仍为代码修复闭环closed；F-03/D-03不是closed，不用默认关闭冒充模型问题已修复。没有剩余Critical；当前交付限明确可选实验，所有High均closed或defended-with-alternative。留出未调用、默认资格未实施，第3、4步继续暂缓。

## Review Correction and Evidence Limits

首次评审主要定位运行120小时限定遗漏，未将首版N/P/F同样缺少比较结论计入完整性失败；最终按冻结维度补记这一漏判，旧报告和原输出保留。两版都未曾获准推广，补记不逆转任何默认决定。v2 P另擅加运行360小时，也未通过完整质量门槛。

原关键词把六次语义正确的缺价拒答判false，却把比较结论遗漏判true；自动与人工语义各30/36但失败题不同，报告分开列明。Fast语义judge仍未执行，None/0 judged/degraded保留；没有外部真人盲评。耗时为受检正文等待，模型token使用未记录，不能由时间倒推token节省。详细结果与完整测试命令见[results](../validation/results.md)和[test evidence](../validation/test-evidence.md)。
