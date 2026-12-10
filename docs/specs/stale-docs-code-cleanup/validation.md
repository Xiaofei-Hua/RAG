# Validation

## Scope and Environment

2026-11-06，本批只修正当前文档/注释、nightly 执行 flags 和确定无用途的测试残留/系统产物。
未改变检索、生成、提示词正文、阈值、共享状态、依赖版本或锁文件，也未重写历史实验数据。
用户原有 `AGENTS.md` §1.5、并行 review/spec 改动和 integration probes 均保留。

本地环境为 WSL Ubuntu 24.04、Python 3.13.5、pytest 9.0.3、uv 0.12.0。
CI 仍固定 uv 0.11.8；本记录不声称复现了整个 self-hosted runner 环境。
使用既有 venv 的 frozen/no-sync 执行模式；Ruff 使用 pre-commit 固定的 0.6.9 临时工具环境，
没有向项目依赖或锁文件新增工具。

## Red to Green

先仅在既有 `test_workflow_docker_and_installer_contracts` 中增加 nightly 检查，运行：

```bash
cd /home/outsiderzz/Projects/RAG
TMPDIR=/tmp TEMP=/tmp TMP=/tmp EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false \
  uv run --frozen --no-sync python -m pytest \
  tests/unit/test_ci_dependency_routing.py::test_workflow_docker_and_installer_contracts -q
```

结果：**1 failed**，准确命中旧 `uv run python -m pytest ...` 未满足 frozen/no-sync 的契约。
日志：`/tmp/rag-stale-cleanup-red.log`。随后只修正 nightly 的三处执行调用，再执行：

```bash
cd /home/outsiderzz/Projects/RAG
TMPDIR=/tmp TEMP=/tmp TMP=/tmp EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false \
  uv run --frozen --no-sync python -m pytest \
  tests/unit/test_ci_dependency_routing.py::test_workflow_docker_and_installer_contracts \
  tests/unit/test_skills.py tests/unit/test_skill_layout_and_judge_contract.py \
  tests/e2e/test_app_factory.py -q -m 'not requires_ollama and not requires_backend'
```

结果：**15 passed, 2 deselected, 1 warning**。warning 来自 milvus-lite 的 pkg_resources 弃用提示。
日志：`/tmp/rag-stale-cleanup-green.log`。

## Full Matrix

```bash
cd /home/outsiderzz/Projects/RAG
TMPDIR=/tmp TEMP=/tmp TMP=/tmp EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false \
  uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q \
  -m 'not requires_ollama and not requires_backend'
```

结果：**2624 passed, 6 deselected, 3 warnings in 500.74s (0:08:20)**，退出码 0。
日志：`/tmp/rag-stale-cleanup-matrix.log`。warning 为第三方 SWIG 类型和 jieba/pkg_resources
弃用提示；解释器结束时另有 swigvarlink 弃用提示。没有测试失败或 ResourceWarning 错误。
Playwright 不适用（无前端/UI 改动）；本批不运行真实模型、真实 HTTP 后端或模型 benchmark。

## Targeted Checks

| Check | Result |
|---|---|
| `uv run --frozen --no-sync python tests/unit/test_skills.py registry` | 1 passed, 0 failed；文档中的兼容 CLI 目标实际可执行 |
| 修改文档的本地 Markdown 链接与 Python 命令路径 | 均存在；未访问外链，未新增长期检查门禁 |
| Ruff check：四个技能、conftest、两个修改的单测文件 | All checks passed |
| Ruff format --check：同上 | 7 files already formatted |
| `git diff --check` | 通过 |

Ruff 命令前缀：`uv run --frozen --no-sync --with ruff==0.6.9 ruff`。
最初环境没有 ruff 可执行文件，改用仓库已固定的工具版本后检查通过；未为此改依赖配置。

## Review Outcome

两个独立子 Agent 已完成并行设计评审和实现复核。设计无阻塞发现；实现复核发现的 F-01
仅为生成阈值说明不够准确，已同时修正文档和同源注释，并经双方核验。
没有未解决的 Critical/High/Medium/Low。见 `review/{critic,defender,tracking}.md`。

本批收益为恢复正确维护入口与说明、消除无效残留，并让 nightly 执行阶段复用已准备环境。
未测量或宣称检索质量、运行延迟、吞吐或模型调用成本收益。
