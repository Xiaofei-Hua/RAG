# Remediation Tracking

## Status Contract

用户已明确授权全部修复。AUD-01..25 均为 **implemented / verified**，对应 REQ-001..025 与 [Design v2](../design.md)。独立设计评审与实现交叉复核完成；最终完整矩阵为 1371 passed，浏览器 25 passed / 1 prefix-only skipped，完整 npm audit 0。详细命令、限制和首轮失败处理见 [Validation](../validation.md)。

尚未创建 commit/PR，故 formal status 保持 `open (verified, commit pending)`，不伪造 `closed` 或已合并。表中 Fix commit 明确 pending；Verification 和永久回归已经填写，提交后可补真实 commit 完成四列闭环。真实模型/远端 CI 验收没有执行。全仓覆盖率为 76.52%，现有 CI 60% 门槛通过，但未达到 AGENTS 的 80% 目标；未降低阈值或新增覆盖排除。

## Traceability Matrix

| Audit / Requirement | Severity | Scope | Fix commit | Verification | Permanent regression | Formal status |
| --- | --- | --- | --- | --- | --- | --- |
| AUD-01 / REQ-001 | Critical | HTTP peer/response bounds | pending | [HTTP state machine + chat API: request-before-peer impossible](../tool-validation.md) | `tests/unit/test_audit_tool_evidence_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-02 / REQ-002 | High | Document deletion and parent lifecycle | pending | [Required cleanup failure returns 503; retry, alias cleanup and rebuild cannot resurrect deleted content](../parent-lifecycle-validation.md) | `tests/unit/test_audit_lifecycle_repairs.py; test_audit_parent_lifecycle.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-03 / REQ-003 | High | Session deletion | pending | [Both delete APIs propagate failure; retry locator persists](../review/defender.md) | `tests/unit/test_audit_lifecycle_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-04 / REQ-004 | High | Chat request isolation | pending | [Late token/done/error/finally and older history cannot replace the active session](../review/defender.md) | `tests/e2e_ui/audit-repairs.spec.ts`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-05 / REQ-005 | High | Evidence budget | pending | [Parent falls back to child; generation and sources use the same kept set](../tool-validation.md) | `tests/unit/test_audit_tool_evidence_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-06 / REQ-006 | High | Tool dispatch | pending | [Ordinary/mixed calls, sync/async, scoped filters, budgets, duplicate IDs and numeric timeout](../tool-validation.md) | `tests/unit/test_audit_tool_evidence_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-07 / REQ-007 | High | Evaluation evidence | pending | [Retrieval identity and generation kept-set separated; explicit empty kept-set authoritative](../review/critic.md) | `tests/unit/test_audit_evaluation_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-08 / REQ-008 | High | Regression integrity | pending | [Missing cases/metrics/errors/baseline reject; export cannot overwrite baseline](../review/critic.md) | `tests/unit/test_audit_evaluation_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-09 / REQ-009 | High | Cache value isolation | pending | [Cold/warm nested mutation cannot affect later hits](../runtime-validation.md) | `tests/unit/test_audit_runtime_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-10 / REQ-010 | High | Cache identity | pending | [Collection/model/head/URI isolation, unknown identity bypass, API ingestion consistency](../runtime-validation.md) | `tests/unit/test_audit_runtime_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-11 / REQ-011 | High | Execution diagnostics | pending | [Per-call outcomes aggregate and restore context; unknown coverage cannot claim full cache hit](../runtime-validation.md) | `tests/unit/test_audit_runtime_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-12 / REQ-012 | High | Async transform | pending | [Event-controlled transform leaves event loop runnable and safely falls back](../runtime-validation.md) | `tests/unit/test_audit_runtime_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-13 / REQ-013 | High | Session registry union | pending | [Deduplicated paged registry; partial/unavailable and Redis construction failure retain unknown count](../review/defender.md) | `tests/unit/test_audit_lifecycle_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-14 / REQ-014 | High | Grounding coverage | pending | [Six golden scenarios cross Generate/Manager/output; partial faithfulness None and no double judge](../review/critic.md) | `tests/unit/test_audit_evaluation_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-15 / REQ-015 | High | Persistence default binding | pending | [Constructors and getters respect redirected module paths; real API uses temporary DB](../review/critic.md) | `tests/unit/test_audit_evaluation_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-16 / REQ-016 | High | RAPTOR retry switch | pending | [Disabled retry never creates RAPTOR store; enabled control passes](../runtime-validation.md) | `tests/unit/test_audit_runtime_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-17 / REQ-017 | High | Sync plan context | pending | [Sync/async graph PPR receives the same explicit plan](../runtime-validation.md) | `tests/unit/test_audit_runtime_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-18 / REQ-018 | High | BGE initialization | pending | [Concurrent loading waits for complete result; sticky real failure and unavailable vectors remain None](../runtime-validation.md) | `tests/unit/test_audit_runtime_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-19 / REQ-019 | Medium | Upload retry ownership | pending | [Atomic stable identity claim and cross-process lease; active work not reclaimed](../review/defender.md) | `tests/unit/test_audit_lifecycle_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-20 / REQ-020 | Medium | Admin feedback and credentials | pending | [Memory-only key; failed POST preserves mode and exposes error](../review/defender.md) | `tests/e2e_ui/audit-repairs.spec.ts`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-21 / REQ-021 | Medium | Explicit model selection | pending | [Explicit LLMConfig/custom model wins over defaults](../runtime-validation.md) | `tests/unit/test_audit_runtime_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-22 / REQ-022 | High | MCP evidence metadata | pending | [White-listed primitive identity, relevance, version gate fields; missing score stays None](../tool-validation.md) | `tests/unit/test_audit_tool_evidence_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-23 / REQ-023 | Medium | Real evaluation prerequisites | pending | [Prepared runner, readiness and trusted baseline contracts; remote run not executed](../review/critic.md) | `tests/unit/test_audit_evaluation_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-24 / REQ-024 | Medium | Warning filter | pending | [Real pytest filter promotes ResourceWarning to error](../review/critic.md) | `tests/unit/test_audit_evaluation_repairs.py`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |
| AUD-25 / REQ-025 | Medium | Dependency advisories | pending | [Production and development audits zero; safe Markdown and build pass](../validation.md) | `tests/e2e_ui/chat.spec.ts; npm audit`; related API regressions in `tests/e2e/` where applicable | open / verified / commit pending |

## Additional Confirmed Review Boundaries

| Review | Parent requirement | Resolution | Independent evidence | Status |
| --- | --- | --- | --- | --- |
| Design DCR-01..04 | REQ-002/006/011/014 | v2 明确派生删除、工具安全证据、任务 diagnostics 与 partial grounding 下游合同 | [Critic](critic.md), [Defender](defender.md) | design resolved |
| TIR-01..06 | REQ-006/022 | 工具错误、重复 ID、过滤回填、旧 diagnostics、跨调用冲突、MCP实际版本字段 | [Tools review](tools-implementation.md) | independently verified / commit pending |
| RIR-01 | REQ-011 | 已知部分 cache-hit 不再误报完整命中；每调用保留未知槽位 | [Runtime review](runtime-implementation.md) | independently verified / commit pending |
| LIF-01 | REQ-002 | 父全文/旧来源清理与迁移防复活，失败保留定位 | [Lifecycle review](lifecycle-implementation.md), [parent evidence](../parent-lifecycle-validation.md) | independently verified / commit pending |
| LIF-02 | REQ-013 | Redis 构造失败时 history partial，message_count=None；缺可选包仍为 SQLite-only | [Lifecycle review](lifecycle-implementation.md) | independently verified / commit pending |
| Numeric callable schema | REQ-001/006 | future annotations 正确解析数字 timeout | [Tool red/green](../tool-validation.md) + final matrix | verified / commit pending |
| Development dependency advisories | REQ-025 | brace-expansion/js-yaml 兼容补丁锁更新 | full npm audit exit 0 | verified / commit pending |

## Merge Gate

代码修复验证已完成；合并前仍需真实 commit、按仓库大小限制拆分 PR，并在 PR 填入 spec/test/review 链接。80% 覆盖率目标及真实模型验收不得标为已通过。没有生产部署、数据库迁移执行或真实数据清理。
