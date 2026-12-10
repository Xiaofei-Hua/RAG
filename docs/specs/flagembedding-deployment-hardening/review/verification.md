# FlagEmbedding Deployment Hardening — Red/Green Verification

**日期**: 2026-08-25
**状态**: 红灯已复现，同命令已转绿；完整矩阵的环境相关失败已在 POSIX 临时目录复验通过。

## Red

| Command | Exit | Evidence |
|---|---:|---|
| `uv run --frozen pytest -s tests/unit/test_flagembedding_dependency.py -q` | 1 | 13 failed：`models.flagembedding_dependency` 尚不存在 |
| `uv run --frozen pytest -s tests/unit/test_retrieval_m3_modernization.py::TestEmbeddingDispatch::test_flag_model_uses_public_devices_parameter -q` | 1 | `KeyError: 'devices'`，证明当前 adapter 传入错误的 `device=` |
| `uv run --frozen pytest -s tests/unit/test_retrieval_frontier_workflow.py::test_representation_failure_marks_execution_degraded_without_synthetic_score tests/unit/test_retrieval_frontier_workflow.py::test_execution_degraded_propagates_to_workflow_result -q` | 1 | 2 failed：execution/workflow 都错误返回 `degraded=False` |
| `uv run --frozen pytest -s tests/unit/test_deployment_contract.py::test_uv_lock_is_the_only_flagembedding_dependency_source tests/unit/test_deployment_contract.py::test_flagembedding_verifier_guards_only_local_entry_points tests/unit/test_deployment_contract.py::test_offline_bundle_and_target_use_their_own_venv_for_runtime_smoke tests/unit/test_deployment_contract.py::test_offline_upgrade_backup_is_validated_before_target_mutation tests/unit/test_wsl_deployment_contract.py::test_wsl_rechecks_flagembedding_for_cached_and_new_releases_before_assets tests/unit/test_wsl_deployment_contract.py::test_wsl_skip_downloads_is_honest_about_dependency_network_access -q` | 1 | 6 failed：遗留 requirements、入口/离线/WSL smoke 与文案均未闭合 |

API-only 隔离是应保持不变的回归契约，不要求先红：

| Command | Exit | Baseline |
|---|---:|---|
| `uv run --frozen pytest -s tests/e2e/test_deployment_smoke.py::test_api_only_health_and_fake_retrieval_never_import_flagembedding -q` | 0 | 1 passed；`/live`、fake-backed `/health`、`/api/retrieval` 均未导入 FlagEmbedding |

## Green

| Command | Exit | Result |
|---|---:|---|
| `uv run --frozen pytest -s tests/unit/test_flagembedding_dependency.py -q` | 0 | 14 passed |
| red 阶段同一 `devices=` selector | 0 | 1 passed（并在 `TestEmbeddingDispatch` 4/4 中复验） |
| red 阶段同一两个 degraded selector | 0 | 2 passed |
| red 阶段同一六个 deployment/WSL selector | 0 | 6 passed |
| `uv run --frozen pytest -s --basetemp=<POSIX_TMP> tests/unit/test_deployment_contract.py tests/unit/test_wsl_deployment_contract.py -q` | 0 | 53 passed |
| `uv run --frozen pytest -s tests/e2e/test_deployment_smoke.py::test_api_only_health_and_fake_retrieval_never_import_flagembedding -q` | 0 | 1 passed |
| `uv run --frozen pytest -s tests/unit/test_ci_dependency_routing.py -q` | 0 | 16 passed；local export 含 FlagEmbedding，base/dev/API-only 排除本地栈 |
| `bash -n run.sh deploy.sh deploy_wsl.sh scripts/install_offline.sh` | 0 | shell syntax passed |
| `uv run --frozen python -c "import api.main; print('OK')"` | 0 | quick import passed |
| `uv run --frozen --no-sync python scripts/verify_flagembedding.py --runtime-import` | 0 | 真实锁定 1.4.0 通过；wall 3.54 s，max RSS 988340 KiB |
| metadata verifier | 0 | wall 0.05 s，process max RSS 28160 KiB |
| `git diff --check` + dependency-path audit | 0 | 无 whitespace error、pip/requirements 部署路径或重复依赖事实源 |

完整矩阵：

- `TMPDIR=/tmp TEMP=/tmp TMP=/tmp uv run --frozen pytest -s --basetemp=<POSIX_TMP>
  tests/unit/ tests/e2e/ -q`：1171 passed、6 skipped、3 warnings，115.16 s。
- 首次未统一 `TMPDIR` 的矩阵曾有 1170 passed、1 failed；唯一失败的存量
  `TestAddDocumentsUsesLateChunkDense::test_late_dense_used_instead_of_embed` 直接使用
  `tempfile.mktemp()`，绕过 basetemp 落到 Windows mount，Milvus Unix socket 返回
  `Operation not supported`。该 selector 设置 POSIX `/tmp` 后先单独通过，并已包含在上述最终完整矩阵中。
- 完整矩阵没有访问 Ollama、Hugging Face 或 package registry；网络行为均由 fake/monkeypatch 隔离。
- `ruff` 门禁已尝试，但当前 frozen 环境和 lock 均未提供 `ruff` executable，命令以“Failed to spawn:
  ruff”退出 2；未触发联网安装。Python 文件由 pytest/import 覆盖，shell 与 diff 门禁通过。

## Release-only evidence

真实 cold-cache、GPU `sm_120` 与完整 offline bundle 构建需要匹配的预生产环境，不在禁止访问 registry、
Ollama、Milvus、Hugging Face 的 PR 测试中伪造；交付时明确记录未执行项。
