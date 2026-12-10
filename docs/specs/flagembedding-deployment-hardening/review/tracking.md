# FlagEmbedding Deployment Hardening — Finding Tracking

**评审对象**: `design.md` v2 与后续实现
**日期**: 2026-08-25
**门禁状态**: 通过；全部 Critical/High 已实现、验证并关闭。

## Tracking Matrix

| ID | Severity | Decision | Design resolution | Fix commit | Verification test | Regression test | Status |
|---|---|---|---|---|---|---|---|
| F-01 | Critical | accepted | v2 §1.1/§3.3/§5/§10 区分 bare-metal 原地更新，不承诺原子回滚 | working tree (uncommitted): `deploy.sh`, bare-metal docs | `test_flagembedding_verifier_guards_only_local_entry_points` | `test_deployment_contract.py` 全文件 | closed |
| F-02 | Critical | accepted | v2 §1.1/§3.3/§5/§10 明确 offline backup + 人工恢复 | working tree (uncommitted): `install_offline.sh`, offline docs | `test_offline_upgrade_smoke_failure_keeps_validated_backup_and_never_claims_success` | `test_offline_upgrade_backup_is_validated_before_target_mutation` | closed |
| F-03 | Critical | accepted | v2 §3.1/§3.2/§3.4 精确 lock/version/signature 与 `devices=` | working tree (uncommitted): dependency probe + BGE adapter | version/signature tests；真实 runtime smoke | `test_flag_model_uses_public_devices_parameter` | closed |
| F-04 | High | accepted | v2 §3.3 cached/new WSL release 统一 pre-activation smoke | working tree (uncommitted): `deploy_wsl.sh` | `test_wsl_rechecks_flagembedding_for_cached_and_new_releases_before_assets` | `test_wsl_deployment_contract.py` 全文件 | closed |
| F-05 | High | accepted | v2 §3.4 outer/direct factories + `_ensure_flag_model` 防线 | working tree (uncommitted): both model factories | `TestEmbeddingDispatch` outer/direct factory tests | native sparse/BM25 fallback + M3 modernization file | closed |
| F-06 | High | accepted | v2 §3.1 穷举 metadata/files/version/path 稳定状态 | working tree (uncommitted): `flagembedding_dependency.py` | files=None/UnicodeError/OSError/payload tests | sanitized require + verifier CLI tests | closed |
| F-07 | High | accepted | v2 §3.3 builder cache venv + target offline venv 双 smoke | working tree (uncommitted): builder/installer | `test_offline_bundle_and_target_use_their_own_venv_for_runtime_smoke` | hermetic build→install→upgrade round-trip | closed |
| F-08 | High | accepted | v2 §3.5 representation→execution→workflow degraded 传播 | working tree (uncommitted): hybrid/workflow | `test_representation_failure_marks_execution_degraded_without_synthetic_score` | `test_execution_degraded_propagates_to_workflow_result` | closed |

## Closure Rule

- Critical 只有在 fix、定向验证和永久回归三列都有真实证据后才能标为 `closed`。
- High 只有在同等证据齐备后标为 `closed`；本次没有 `defended-with-alternative`。
- 仓库未要求自动创建 commit，因此 `Fix commit` 在交付前可记录为 `working tree (uncommitted)`；不得
  虚构 commit hash。
