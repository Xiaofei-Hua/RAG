# CI dependency validation

2026-12-10，WSL2 Ubuntu 24.04。沿用 [设计](design.md) 和 [独立评审](review/tracking.md)。本次补交只改了开发依赖、生成的锁和文档。Thinking 的调用数及延迟见[配对实测](../thinking-retrieval-progress/validation.md)。

## Before and after

| Check | 9ebc98da | Updated lock |
|---|---|---|
| Python | [CI](https://github.com/Xiaofei-Hua/RAG/actions/runs/48532092790) 因缺少 tokenizers 出现 9 个失败与 11 个初始化错误 | 干净 dev 环境可导入 0.22.2，未安装 torch、transformers、sentence-transformers |
| Web | [CI](https://github.com/Xiaofei-Hua/RAG/actions/runs/48532092832) 与本地生产审计均在 DOMPurify 3.4.17 报 1 项高危 | 3.5.1 审计为 0，默认浏览器 37 项通过，单独的 Nginx 前缀场景 1 项通过 |

使用 CI 同版 uv 0.11.8、Python 3.13、Node 20.20.2 和 npm 10.8.2。两版分别从冻结锁导出。API-only 的依赖和版本保持一致。dev 与 benchmark 仅多出 tokenizers 0.22.2，沿用本地模型已锁版本。Web 的 ^3.3.2 范围不变，仅对应包的版本、地址和完整性记录变化。未修改测试、CI 或生产审计的要求。

## Local reproduction

在全新检出目录中按下列命令运行。前端使用相同的锁和独立检出目录。本地第一次全局导出 `UV_PROJECT_ENVIRONMENT` 时，离线打包夹具把两次普通命令计入临时环境，出现 1 项失败。改用 CI 的默认 `.venv` 位置后，原测试单独和整组复跑。

```bash
unset UV_PROJECT_ENVIRONMENT
export UV_PYTHON=3.13
export UV_DEFAULT_INDEX=https://pypi.org/simple UV_SYNC_TIMEOUT_SECONDS=300
bash scripts/sync_locked_deps.sh dev
export PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false
uv run --frozen --no-sync coverage erase
uv run --frozen --no-sync coverage run --branch -m pytest tests/unit tests/perf -q --tb=line \
  -m "not requires_ollama and not requires_backend"
PYTEST_RUN=1 uv run --frozen --no-sync coverage run --branch --append -m pytest tests/e2e -q --tb=line \
  -m "not requires_backend"
uv run --frozen --no-sync coverage report --fail-under=60
npm ci --prefer-offline --no-audit --no-fund --userconfig=/dev/null --registry=https://registry.npmjs.org/
npm audit --omit=dev --userconfig=/dev/null --registry=https://registry.npmjs.org/
npm run build
PYTEST_RUN=1 RAG_E2E_FAKES=1 npx playwright test --config=web/playwright.config.ts
```

单元和性能 3,245 项通过，进程内 E2E 671 项通过，分支覆盖率报告总计 86%。本轮未启用的 6 项真实 Ollama 测试在 [Thinking 验证](../thinking-retrieval-progress/validation.md#regression-matrix) 中单独通过。`uv lock --check` 和 `npm ci --dry-run --no-audit --no-fund` 均通过。Chromium 默认组跳过的前缀场景另用本机 Nginx 在回环地址剥离 `/rag` 后运行。远端使用 [CI 的容器化代理步骤](../../../.github/workflows/e2e-ui.yml)。主线发布的最新状态由 [GitHub Actions](https://github.com/Xiaofei-Hua/RAG/actions?query=branch%3Amain) 记录。
