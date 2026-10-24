# Review Tracking

## Decision

2026-10-03：设计与实现分别由独立 critic / defender 评审。已解决本轮确认的实现问题并固化回归；最终后端矩阵通过。没有创建 Git commit 或 PR，因此下表正式状态保留 `open (implemented / verified; commit pending)`，不冒称达到提交闭环或合并门禁。

设计记录见 [critic](critic.md) / [defender](defender.md)，实现记录见 [implementation critic](implementation-critic.md) / [implementation defender](implementation-defender.md)，执行结果见 [validation](../validation.md)。

## Traceability Matrix

| Finding | Severity | Requirement | Defender decision | Design revision | Fix commit | Verification | Permanent regression | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AP-C01 整图显式阻断 | High | REQ-AP-006/007 | accepted | v2 AP-D01 / v5 AP-D09 | pending | 实际图四入口与 API；最终矩阵通过 | `tests/unit/test_answer_publication_harness.py::test_sync_policy_block_stops_successor_and_preserves_stream_shape`；`tests/e2e/test_answer_publication_api.py::test_explicit_block_stops_graph_and_returns_safe_terminal` | open; implemented / independently verified |
| AP-C02 原始框架流绕过发布边界 | High | REQ-AP-001/002 | accepted | v2 AP-D02/03 | pending | 非法流模式在模型前拒绝；API token/done/history 一致 | `tests/unit/test_answer_publication_harness.py::test_public_stream_rejects_internal_modes_before_model_runs`；`tests/e2e/test_answer_publication_api.py::test_json_sse_and_history_share_checked_answer` | open; implemented / independently verified |
| AP-C03 输出检查不能依赖可选钩子 | Critical | REQ-AP-001/002 | accepted | v4 AP-D05 | pending | 缺少 receipt / 检查故障时在持久化前安全替换 | `tests/unit/test_answer_publication_harness.py::test_missing_receipt_is_replaced_before_persistence`；`tests/e2e/test_answer_publication_api.py::test_output_checker_failure_prevents_unchecked_persistence` | open; implemented / independently verified |
| AP-C04 升级记录使用本次请求身份 | High | REQ-AP-003/007 | accepted | v3 AP-D06 | pending | 并发不同会话记录归属、原消息属性不变 | `tests/unit/test_answer_publication_harness.py::test_concurrent_escalations_use_runtime_session_and_preserve_fields` | open; implemented / independently verified |
| AP-C05 引用原文旁路日志/元数据泄漏 | High | REQ-AP-002/004 | accepted | v4 AP-D07 | pending | 合成 PII 不出现在日志、receipt 和升级 reason | `tests/unit/test_answer_publication.py::test_source_mismatch_does_not_leak_citation_in_logs_or_metadata` | open; implemented / independently verified |
| AP-IC01 阻断后的检查点未终结 | High | REQ-AP-006/007 | accepted | v5 AP-D09 | pending | Critic 实际 AgentSkill 四入口 × retrieve/grade 8/8；Defender 四入口写失败/恢复、并发探针；临时真实 SQLite 四入口通过 | `tests/unit/test_answer_publication_checkpoint.py`：终态/下一轮、恢复失败、SQLite、同会话并发，共 15 项 | open; implemented / independently verified |
| AP-ID01 护栏构造异常未降级 | High | REQ-AP-002/005/006 | accepted | v5 AP-D08 | pending | Thinking 四入口零技能调用；Fast 三入口一次生成、零 judge | `tests/unit/test_answer_publication_harness.py::test_guardrail_construction_failure_blocks_before_model_or_tools`；`tests/unit/test_answer_publication.py::test_fast_checks_locally_without_judge` | open; implemented / independently verified |
| AP-ID02 无图 runtime 的 wrapper 调用 | Medium | REQ-AP-007 | accepted | v5 AP-D10 | pending | sync/async 两项 KeyError 红→绿；Defender 独立 2 passed；仅可选 writer 获取捕获异常 | `tests/unit/test_answer_publication_harness.py::test_generate_wrapper_without_graph_runtime_returns_checked_answer` | open; implemented / independently verified |

## Merge Boundary

正式合并前仍需按仓库规范补齐修复 commit 链接，将 Critical/High 四向记录完整后再更新为 `closed`。此要求不阻止交付当前可审查的工作树修复，也不意味着应把用户原有未提交修改一起提交。未生成 PR，未运行远程 CI，未部署。
