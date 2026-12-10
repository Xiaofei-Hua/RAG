# 测试目录

## 目录结构

```
tests/
├── README.md              ← 你在这里
├── conftest.py            # E2E 共享 fixture（fake LLM/retriever/harness/store）
├── unit/                  # 单元测试（纯逻辑，不需要后端/LLM/Milvus）
├── e2e/                   # 进程内端到端（in-process，mock 单例，无需 Ollama/Milvus）
├── perf/                  # 性能基准测试（CI 可跑，无外部依赖）
├── fixtures/              # 单元 golden / planner / graph 等确定性期望
├── e2e_ui/                # 前端浏览器 E2E（Playwright，需 web/dist + 后端）
├── api/                   # 独立运行的 HTTP 脚本（需真实后端 + Ollama）
└── integration/           # 全链路 HTTP 脚本（需真实后端 + Ollama + Milvus）
    └── test_system.py
```

> 子目录专属规范（分层矩阵、conftest 密封性、确定性纪律、热路径测试、Golden test）见 `tests/AGENTS.md`。

## 运行方式

以下命令从仓库根目录执行。先准备测试依赖，再复用已同步环境：

```bash
uv sync --frozen --extra dev --extra benchmark
```

真实本地模型测试还需在同步时加 `--extra local-models`，并准备 Ollama 和模型资产。
下面的 `--no-sync` 命令以依赖准备完成为前提。

### 1. 单元 + 进程内端到端测试（无需后端，CI 可跑）

```bash
# 全部（实时统计用例数）
uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ -q
uv run --frozen --no-sync python -m pytest --collect-only -q tests/unit/ tests/e2e/

# 含性能基准
uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q

# 仅单元 / 仅端到端
uv run --frozen --no-sync python -m pytest tests/unit/ -q
uv run --frozen --no-sync python -m pytest tests/e2e/ -q

# 单个文件 / 单个用例
uv run --frozen --no-sync python -m pytest tests/e2e/test_e2e_flywheel.py -v
uv run --frozen --no-sync python -m pytest tests/unit/test_skills.py::test_registry -v
```

> 测试用例数量随开发动态变化，不要在文档里写死数字；用 `pytest --collect-only -q` 实时统计。

默认 E2E 测试通过 `conftest.py` 用 TestClient 在进程内启动真实 FastAPI app，并用 fake LLM/retriever/harness/session 替换昂贵单例，无需 Ollama 或 Milvus 服务。标记为 `requires_ollama` / `requires_backend` 的少量真实模型用例默认跳过，须显式设置 `OLLAMA_FULL_TESTS=1`。

PR 自动执行单元、perf、进程内 E2E；真实后端 job 通过 `tests.yml` 的 `run_backend_nightly`
手动选择。评测和检索 benchmark workflow 也只手动在模型 runner 上执行，当前未启用定时任务。

### 2. 检索 Workflow 与 Benchmark 定向测试

```bash
# planner/corrective/terminal/filter/optional-channel 单元契约
uv run --frozen --no-sync python -m pytest \
  tests/unit/test_retrieval_frontier_workflow.py \
  tests/unit/test_retrieval_frontier_planner.py \
  tests/unit/test_retrieval_benchmark_channels.py -q

# Fast/Thinking/MCP 一致性与 benchmark child 隔离
uv run --frozen --no-sync python -m pytest \
  tests/e2e/test_retrieval_workflow_e2e.py \
  tests/e2e/test_benchmark_matrix_child_e2e.py -q

# public adapter / ir_measures / matrix runner
uv run --frozen --no-sync python -m pytest \
  tests/unit/test_prepare_ir_benchmark.py \
  tests/unit/test_public_ir_metrics.py \
  tests/unit/test_benchmark_matrix_runner.py -q
```

上述测试固定“不可用不等于 0”、filter fail closed、最多一次 changed retry、独立 store/cache
以及 Fast/Thinking/MCP 证据边界一致性。算法或 feature flag 变更时先跑对应切片，再跑完整矩阵。

### 3. 真实后端测试（需要 Ollama + Milvus）

```bash
DEPLOYMENT_ENV=development uv run --frozen --no-sync uvicorn api.main:app --host 127.0.0.1 --port 8000
```

### 4. Skill Smoke Tests

```bash
# 默认跳过真实模型用例
uv run --frozen --no-sync python -m pytest tests/unit/test_skills.py -q
# 兼容脚本入口的单项名称为 registry
uv run --frozen --no-sync python tests/unit/test_skills.py registry
# 仅在已准备的真实模型环境执行
OLLAMA_FULL_TESTS=1 uv run --frozen --no-sync python -m pytest \
  tests/unit/test_skills.py -m requires_ollama -q
```

### 5. API 接口测试（需要后端运行）

每个测试文件独立运行，互不依赖：

```bash
uv run --frozen --no-sync python tests/api/test_health.py       # 健康检查
uv run --frozen --no-sync python tests/api/test_chat.py         # 对话接口
uv run --frozen --no-sync python tests/api/test_documents.py    # 文档管理
uv run --frozen --no-sync python tests/api/test_sessions.py     # 会话管理
uv run --frozen --no-sync python tests/api/test_retrieval.py    # 知识库检索
uv run --frozen --no-sync python tests/api/test_feedback.py     # 用户反馈
```

### 6. 全链路集成测试

```bash
uv run --frozen --no-sync python tests/integration/test_system.py
```

### 7. 真实检索 Benchmark（本地模型 + 隔离存储）

```bash
# legacy control 与共享 workflow 的 AB/BA promotion gate
uv run --frozen python scripts/run_paired_benchmark.py \
  --dataset data/benchmark/builtin_general.yaml \
  --dataset data/benchmark/benchmark_cmrc2018.yaml \
  --dataset data/benchmark/benchmark_hotpotqa.yaml \
  --dataset data/benchmark/benchmark_msmarco.yaml \
  --output-dir /tmp/rfo-stage2-abba --top-k 4 --repeats 3

# 八变体 balanced matrix
uv run --frozen --extra benchmark python scripts/run_benchmark_matrix.py \
  --matrix data/benchmark/retrieval_baselines.yaml \
  --dataset data/benchmark/builtin_general.yaml \
  --schedule balanced --top-k 4 --repeats 3

# 已缓存公开 IR 数据转换；--offline 禁止运行时下载
uv run --frozen --extra benchmark python scripts/prepare_ir_benchmark.py \
  --dataset nano-beir/scifact \
  --dataset nano-beir/nfcorpus \
  --dataset nano-beir/fiqa \
  --corpus-mode full --offline
```

### 8. Deployment contracts

部署静态契约、生产配置 fail-closed 与进程内 smoke：

```bash
TMPDIR=/tmp TEMP=/tmp TMP=/tmp uv run --frozen --no-sync python -m pytest \
  tests/unit/test_deployment_contract.py tests/e2e/test_deployment_smoke.py -q

# WSL local-only、脚本/unit/env、OpenAPI/MCP drift 与日志 canary
TMPDIR=/tmp TEMP=/tmp TMP=/tmp uv run --frozen --no-sync python -m pytest \
  tests/unit/test_wsl_deployment_contract.py \
  tests/unit/test_mcp_log_redaction.py \
  tests/e2e/test_wsl_local_production.py -q
```

真实 Nginx stripping proxy 下的 `/rag/` 浏览器契约位于
`tests/e2e_ui/deployment-prefix.spec.ts`。Docker/Node 验证方法见
`docs/deployment/api-only-docker.md`；完整运维 smoke 见 `docs/deployment/operations.md`。
WSL 真机的只读 preflight、真实 Ollama generation/VRAM 与 Windows localhost 验收见
`docs/deployment/WSL_DEPLOYMENT.md`；CI fixture 通过不能冒充这些外部真机检查。

真实 benchmark 成本高，不应在每次文档或小改动后重跑。promotion 结论只接受隔离进程、
corpus/store hash 校验、AB/BA 或 balanced schedule 的结果；synthetic microbenchmark 只证明接线，
不能用于默认开启生产通道。

## 注意事项

- API 测试使用 Python 标准库（`urllib` / `http.client`），无需额外依赖
- `test_retrieval.py` 会自动上传测试文档（如知识库为空）
- `test_documents.py` 会在测试结束时清理上传的文档
- 所有测试脚本均可独立运行，无交叉依赖
- OCR 功能测试需要 `paddlepaddle` 和 `paddleocr`；首次运行会下载模型到
  `~/.paddlex/official_models/`

## Local Scheduling and Checked Publication

定向红绿入口：`tests/unit/test_local_model_queue.py`（公平/同步异步/取消/背压）、`test_segmented_generation.py`（完整对象/条件合成/引用/严格stop/比较与改写回退）；真实Graph/router/mock网络E2E为`tests/e2e/test_local_model_admission.py`与`test_segmented_api.py`，覆盖JSON/SSE/PII/部分状态/保存历史。前端为`tests/e2e_ui/segmented.spec.ts`，验证逐步显示、未完成与停止时保留正文。

真实模型验证单独在隔离网络与存储运行，不进CI单元矩阵；每次保留全部请求槽位、实际HTTP调用、首段/总耗时、输入语料及独立全篇评审。比较与非比较分流均计入整体分母，拒答/未完成不能算完成答案。证据与复现记录见[本轮结果](../docs/specs/local-scheduling-streaming/results.md)。
