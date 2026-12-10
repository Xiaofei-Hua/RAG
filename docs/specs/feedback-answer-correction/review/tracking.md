# Tracking

## Gate Status

设计已通过独立并行 critic/defender；实现经过独立复核，当前无未解决的 Critical/High 技术问题。下表以永久测试验证记录工作树修复。用户未要求提交或创建 PR，修复 commit 尚不存在，因此严格按仓库门禁不将状态伪标为 closed；未来拆分提交/PR 时必须补入实际 SHA 后再关闭合并门禁。

## Traceability

| Finding | Severity | Requirement | Decision | Design revision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 / I-02 | High | REQ-004/005 | accepted | v2/v3 semantic symbols | 工作树，待提交 | passed | unit/test_feedback_corrections.py::test_exact_normalization_preserves_semantics | verified-uncommitted |
| F-02 | High | REQ-006/007 | accepted | v2 deterministic kept-set notice | 工作树，待提交 | passed | unit/test_correction_evidence.py::test_budget_atomicity_and_deterministic_conflict_notice | verified-uncommitted |
| F-03 | High | REQ-007/009 | accepted | v2 post-scoring injection | 工作树，待提交 | passed | e2e/test_correction_generation.py（PER_DOC_SCORING_ENABLED=true；真实graph/HTTP全部模式，score=None） | verified-uncommitted |
| F-04 | High | REQ-011 | accepted | v2 PII identity exclusion | 工作树，待提交 | passed | unit/test_feedback_corrections.py::test_matching_scope_version_and_pii | verified-uncommitted |
| F-05 | High | REQ-012 | accepted | v2 autouse isolation | 工作树，待提交 | 全矩阵通过 | tests/conftest.py::_isolated_corrections；tests/e2e_ui/_fakes.py 路径重定向 | verified-uncommitted |
| F-06 | Medium | REQ-002/003/008 | accepted | v2 action/profile/scope/version identity | 工作树，待提交 | passed | unit/test_feedback_corrections.py::test_publish_namespace_does_not_replay_pending | verified-uncommitted |
| I-01 | High | REQ-011 | accepted | v3 clean and validate before write | 工作树，待提交 | passed；critic独立复核 | e2e/test_feedback_correction_api.py::test_legacy_canonical_origin_limits_checked_before_writing；test_legacy_correction_sanitized_before_persistence | verified-uncommitted |
| I-03 | High | REQ-004/005 | accepted | v3 independent exact SQL | 工作树，待提交 | passed；504条不同版本复现 | unit/test_feedback_corrections.py::test_exact_not_starved_by_newer_inapplicable_versions | verified-uncommitted |
| I-04 | High | REQ-004/005 | accepted | v3 raw query version boundary | 工作树，待提交 | passed；critic独立复核 | unit/test_feedback_corrections.py::test_english_and_multiword_version_boundaries | verified-uncommitted |
| D-I-01 | High | REQ-005/007 | accepted | v3 filtered accept remains weak | 工作树，待提交 | passed；defender独立复核 | unit/test_correction_evidence.py::test_filtered_accept_cannot_be_replaced_by_similar_example | verified-uncommitted |
| D-I-02 | Medium | REQ-008/010 | accepted | v3 editor revision pinned | 工作树，待提交 | 浏览器通过，含错误截图 | e2e_ui/corrections.spec.ts：refresh does not allow an old editor to overwrite a newer revision | verified-uncommitted |
| D-I-03 | High | REQ-007 | accepted | v3 special tools final selection | 工作树，待提交 | sync/async×dense/sparse passed | unit/test_correction_evidence.py::test_special_thinking_tools_still_use_original_question | verified-uncommitted |

测试路径均相对于 `tests/`。设计审查、实现审查与最终复核保留原始时间线，不以最终通过覆盖曾经发现的问题。

## Additional Regression Contracts

- 原问题由 harness 四入口独占重置，工具改写不能使另一条纠错变为 exact。
- 纠错生成结果不进入无范围 FACT；旧 CORRECTION 记忆不再注入。
- 正确版本优先于通用精确记录；精确命中只选一个最具体示例，避免多个相互矛盾的精确答案。
- 新接口保留负反馈统计/评测候选回流，重复请求只触发一次；辅助故障不丢已保存纠错。
- 投票与纠错独立去重；修复经过 critic 增量复核，23 passed。

## Operational Review Note

实现 defender 一次非 pytest 的早期探查误接触本地模型/存储初始化，已记录在其原报告：未新增纠错记录，但可能初始化了空纠错 schema。随后复现和最终验证均使用临时路径/测试服务；没有删除或重置用户数据，也未重启原有 8000 服务。
