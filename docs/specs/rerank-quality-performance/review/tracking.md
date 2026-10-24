# Review Tracking

## Decision

用户已确认质量/速度平衡。v4 设计完成独立 Critic/Defender 审查后开始编码；后续 v5/v6 的复现与最小修订均独立复评。当前无剩余 Critical/High 实现阻塞。正式状态为 **implemented / independently verified / commit pending**，不伪造 `closed` 或修复 commit。

## Findings

| Finding | Severity | Requirement | Decision / Design | Fix Commit | Verification | Permanent Regression | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RQP-C01 | High | REQ-RQP-004/005 | accepted / v2：完整缓存纳入实例与代际 | pending | 两个独立完整链路 Event 竞态探针 | `test_outer_cache_observes_reranker_generation` | implemented / verified, commit pending |
| RQP-C02 | High | REQ-RQP-002 | accepted / v2：成功和失败清 producer 旧分数 | pending | evidence/grade/HTTP 均不消费旧分数 | `test_invalid_batch_falls_back_without_stale_scores_or_lost_candidates`；`test_new_prediction_replaces_stale_probability_and_preserves_independent_grade` | implemented / verified, commit pending |
| RQD-01 | High | REQ-RQP-001/005 | accepted / v4：首加载等待同一锁 | pending | sync/async × 成功/失败 Event 测试 | `test_concurrent_first_load_waits_for_shared_result` | implemented / verified, commit pending |
| RQD-02 | High | REQ-RQP-003 | accepted / v4、v6：当前 Document id、深拷贝和安全异常回退；RRF 传递 id | pending | 本次属性/嵌套对象/跨筛选/索引更新独立复验 | `test_uncopyable_metadata_cannot_escape_failure_boundary`；`test_dedup_zero_hit_small_cache_and_current_documents`；`test_reuse_across_filtered_and_updated_results_keeps_current_candidates` | implemented / verified, commit pending |
| RQP-IC01 | High | REQ-RQP-002/005 | accepted / v5：重排失败不入完整缓存 | pending | Critic 4 组、Defender 4 组瞬时故障恢复探针 | `test_outer_cache_does_not_preserve_transient_prediction_failure` | implemented / verified, commit pending |
| RQP-ID01 | High | REQ-RQP-001/005 | accepted / v5：getter 单例锁及双重检查 | pending | 独立真实 getter/构造 Event probe，模型只加载一次 | `test_singleton_first_access_constructs_only_one_instance` | implemented / verified, commit pending |
| RQP-ID02 | Medium | REQ-RQP-006 | accepted：CPU worker 显式关闭 native sparse | pending | 原不兼容 profile 的独立冷导入测试 | `test_cpu_study_profile_imports_under_native_sparse_deployment` | implemented / verified, commit pending |

所有永久回归位于 `tests/unit/test_reranker_score_contract.py`、`tests/unit/test_reranker_score_cache.py`、`tests/unit/test_reranker_study.py`，HTTP/Workflow 合同位于 `tests/e2e/test_reranker_quality_boundary.py`。原始真实分数缺陷由 `tests/fixtures/reranker_raw_logits.json` 和 `test_explicit_activation_preserves_raw_logit_golden` 固化。

## Research Checks

两名独立审查者重算了 4 份真实报告的 196 行、数据/源码指纹、排名/属性/状态、数值差异、质量、计时与实际 pair 数，均与汇总一致。未用模型故障或缺失分数制造速度收益。原始数据保留在 `../experiments/`，正文边界与结论见 `../validation.md`。

`summarize` 当前只消费同次 main 产生的完整成功 worker 输出；未来若增加导入任意外部报告功能，需额外提供预期样本 manifest。当前 main 没有该外部输入入口；审查者将此记录为适用边界，不虚构已发生的 High。

## Merge Gate

未创建 PR/commit，故四向追溯中的修复提交列仍 pending。若后续提交或合并，按 A/B/C stage 拆分，补齐 commit、测试命令/结果与 spec checklist 后再正式关闭；本次不作「已合并/已部署」声明。
