# Main integration validation

2026-12-10，WSL2 Ubuntu 24.04，Python 3.13，RTX 5070 Ti 16 GB，Ollama 0.24.0-format-backport，Qwen3.5:9b，本地 BGE-M3 与 bge-reranker-v2-m3。测试在隔离目录进行。生成测量固定检索输入，检索测量使用真实模型与临时 Milvus Lite，分别报告，不能把两个 P95 相加。没有改动生产服务、索引或外部仓库。

## Integration

本地 `main` 起点 `44d2748`，落后 `origin/main` 的 `ad07591` 34 个提交。原仓库共 69 个本地和远程跟踪分支引用，原本有 44 个尚未并入本地 `main`。以远端主线为起点后，还剩 21 个引用，归为以下 7 个独立分支头。两处远端在复核时各有 21 和 6 个分支。

| Tip | Integration | Resolution |
|---|---|---|
| `14c6011` | `28cd153` | 合并共享检索、六项修复、纠错与个人策略，保留主线模型调度、过程生成、输出检查及界面状态 |
| `0026eb9` | `4f61f24` | 保留迭代精简和对照实验。另以 `b63d614` 纳入原工作区尚未存在于分支头的 25 项清理 |
| `20f64c8`、`447525b` | `6176b81` | 对比重放后的提交，比较题约束与前端锁文件变更已存在，保留历史关系 |
| `da92515`、`1231fc4` | `3971681` | MCP 迁移已有 `1d377a2` 等价实现。CI 通过冻结依赖安装 loguru。沿用现行锁文件和模型资产管理。发布时复用已合入的 MCP 迁移，另一个远端的旧会话库与模型副本不随重复祖先发布 |
| `98526e9` | `c3d8e3b` | 合并 PHM 组件、测试与评测归档，协调提供方参数、Milvus 连接生命周期与反馈审核 |

在隔离克隆中按祖先关系逐一检查，再快进原仓库本地 `main`。原工作区仍在 `perf/rag-readiness-foundations`，保留原先 318 项工作区状态与其他工作树，未删分支。见[设计](design.md)、[评审与回归](review/tracking.md)及[原六项修复](../retained-evidence/validation.md)。

原本地整合基线 `18e4e025` 与发布基线 `67f3e79f` 的 Git 文件树相同。首次整合在本地保留了另一个远端的重复祖先，后续发布排除该历史，未改变任一整合步骤的文件内容。表中及追踪矩阵使用发布链提交。详见[发布验证](../thinking-retrieval-progress/validation.md#publication)。

## Generation cost

[测量入口](../../../tests/integration/run_main_latency.py)通过进程内 HTTP/SSE 请求使用真实本地模型，关闭模型响应缓存。校准周期、寄件截止时间和冷藏温度各一题，固定一段完整高分证据，单并发，每种模式各预热一次，再各测 7 轮共 21 个样本。计时从发起请求到首个非空正文的 ASGI 发送和完整响应返回，不含公网传输或浏览器绘制。统计实际 chat completions 请求。每组 21/21 的数值、单位与来源检查通过，SSE 正文拼接与最终文本一致。剔除与其他模型测试争用的预演，表内是串行独占测量。P95 取最近秩。详见[逐题正文、调用数与耗时](sse-samples.jsonl)。

| Mode | Revision | Calls per request | First P50 / P95 (ms) | Full P50 / P95 (ms) |
|---|---|---:|---:|---:|
| Fast | `ad07591` | 1 | 1,272 / 1,459 | 1,273 / 1,460 |
| Fast | `14c6011` | 1 | 447 / 491 | 452 / 495 |
| Fast | Integrated, off | 1 | 1,322 / 1,595 | 1,327 / 1,600 |
| Fast | Integrated, on | 1 | 304 / 319 | 310 / 325 |
| Thinking | `ad07591` | 4 | 3,391 / 3,638 | 3,396 / 3,644 |
| Thinking | `14c6011` | 3 | 2,062 / 2,285 | 2,067 / 2,289 |
| Thinking | Integrated, off | 3 | 2,965 / 3,256 | 2,969 / 3,261 |
| Thinking | Integrated, on | 3 | 1,961 / 2,057 | 1,967 / 2,063 |

同版开关只改变 `LOCAL_RAG_SINGLE_PASSAGE`。原合成会在依据和结论中重复事实，关闭选择时部分样本慢于两条基线。开启后仅对符合条件的短量值问题做原句选择。样本为三种问题的重复测量，不能推断长文、多来源、并发排队或任意问法的时延。

## Holdout and abstention

另取座位容量、租用期限、单件费用三个属性及对应的错主体、错属性、错季节问题。原文保持强相关分，以免靠低分提前拒答。每题每模式测一次，可答 6/6 正确且带来源，缺项 6/6 明确说明无法确认，错答 0。检查区分错误绑定与解释相邻事实，例如可以说明“租用期限为 6 周”，不能说“保修期限为 6 周”。初次断言只认固定拒答句，之后又错误屏蔽了其他已知事实中的数值。按分句加上反例后重跑，保留正确引用要求。单段拒答状态另由 HTTP 与 SSE 测试覆盖，历史沿用原有终态保存路径。

Fast 六题均走单段路径，每题一次请求。Thinking 三道可答题走单段路径，各三次请求。其余三题触发评估、两次改写和完整回答，每题共 10 次请求，完整耗时 6.55 至 7.13 秒，正文说明缺项，未走单段拒答分支。该次尚未改变改写停止条件，后续见[保守早停独立对照](../thinking-retrieval-progress/validation.md)。API-only 支撑判别继续默认关闭，未以远程服务的费用或延迟抵消本地开销。

## Retrieval and MMR

[原始汇总](retrieval-samples.jsonl)采用 `builtin_general.yaml` 的 8 题、top-k 4、真实双路召回与交叉编码器。每个版本使用独立临时存储和进程，每轮清空上层结果缓存。先用 4 个顺序交错对比三版，每个进程重复 3 轮。`control` 为 `ad07591`，`personal` 为 `14c6011`，`checkout` 为新增 MMR 批次复用前的整合版。各组命中率、召回率、MRR、nDCG 均为 1.0，精确率为 0.25，无纠正重试、降级或拒答。四次热检索 P95 中位数依次为 73.98、79.51、74.79 ms，说明整合版本有必要继续压缩重复计算。

在相同整合版本中，仅开关 `RETRIEVAL_MMR_BATCH_CACHE_ENABLED`。两次正反顺序都实际进入 MMR 24 次，只有 8 种不同的有序批次。启用后命中 16 次，文档模型前向从 24 次降到 8 次，编码段数从 96 降到 32，逐题最终排序一致。仅跑一轮时没有重复，两边均编码 8 批。缓存不共享排序，最多保存 32 批共 2 MiB 的向量净载荷。

独立进程的前几次加载和系统负载会影响尾部。两轮分进程实验中，关闭时热检索 P95 为 95.63、108.68 ms，开启时为 110.55、128.92 ms。为检查这一差异，同一进程固定模型、索引和并发 1，首轮 8 题预热，此后按关、开、开、关循环 4 次。每组各 64 次，窗口内不含首次加载。每次都验证逐题排名与预热轮相同。另用相同顺序在每次请求前清空 MMR 向量，单独观察未命中成本。

| Workload | Cache | P50 (ms) | P95 (ms) | Queries/s |
|---|---|---:|---:|---:|
| Repeat | Off | 79.67 | 87.40 | 12.56 |
| Repeat | On | 60.00 | 66.02 | 16.55 |
| Forced miss | Off | 75.10 | 84.27 | 13.19 |
| Forced miss | On | 73.71 | 80.34 | 13.47 |

整批命中时能节省一次模型编码。强制未命中时两组均执行全部前向，小幅时延差异不视为确定收益。独立进程尾部回退未在同进程复测中重现。首次查询、低重复率及其他部署仍需按实际负载观察，必要时独立关闭复用。

## Test matrix

| Stage | Red | Green |
|---|---|---|
| Main and shared retrieval | 旧实现交叉验证 96 失败 | 251 通过 |
| PHM boundaries | 62 失败 | 129 通过，包含临时 Milvus |
| Probability | 已标明的 0.001 通过了 0.35 阈值 | 保留 0.001，强证据仍为 0.98，缺分仍是未知 |
| Single passage | 缺少选择入口，随后发现拒答未标记 | 84 项相关测试通过，涵盖两种模式、两种响应、拒答、输出失败和完整回退 |
| Judge | 空判词三例越界，实机正反两例失败 | 空串和纯空白为未知，恢复实机自身策略后 6 项实机测试通过 |
| MMR batch | 6 例失败 | 45 项定向通过，包含不完整向量、模型失败、缓存读写异常与非本地隔离 |
| Final matrix | 合并前交叉用例、旧断言和实机依赖见上 | 3,873 通过，6 项实机另跑通过。分支覆盖综合 86%，3 条外部依赖警告。Ruff 548 个 Python 文件通过 |
| Browser | 普通套件按配置跳过代理前缀 | 构建通过，Chromium 37 通过，真实 Nginx `/rag` 前缀 1 通过 |

隔离测试使用 configured 与 legacy 默认夹具，显式选择的策略仍可覆盖。自动策略由专用夹具和实机复验覆盖。OpenCode 使用本机固定版 1.18.30 和 ripgrep，冷启动正对照曾花 83 秒，运行时权限未放宽。后端分开运行离线和实机组，实机需要已安装本地模型并让模型路径指向已有权重。

## Reproduction

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false \
  uv run --frozen --no-sync coverage run --branch -m pytest -q -rs \
  tests/unit tests/perf tests/e2e tests/integration/test_document_manifest_milvus.py \
  -m "not requires_ollama and not requires_backend"
uv run --frozen --no-sync coverage report --fail-under=60
uv run --frozen --no-sync ruff check agent api core documents models scripts tests utils
uv run --frozen --no-sync ruff format --check agent api core documents models scripts tests utils
npm ci --prefer-offline --no-audit --no-fund
npm run build
npm run test:e2e
```

Ruff 使用仓库 pre-commit 固定的 0.6.9，本次在 `uv run --frozen --no-sync` 后使用本机已有的该版本可执行文件。前缀用例使用 [Nginx 配置](../../../tests/e2e_ui/nginx-prefix.conf) 与 `VITE_BASE_PATH=/rag` 构建，服务只绑定本地回环地址。

```bash
export PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=local
export LLM_MODEL=qwen3.5:9b OPENAI_BASE_URL=http://127.0.0.1:11434/v1
export RAG_ARCHITECTURE=personal LOCAL_RAG_POLICY=auto OLLAMA_FULL_TESTS=1
uv run --frozen --no-sync python -m pytest -q -m requires_ollama \
  tests/unit/test_checkpoint_serde_compat.py tests/unit/test_skills.py tests/e2e/test_flywheel_real_judge.py
RAG_PROBE_ROUNDS=7 RAG_PROBE_RESULTS=/tmp/rag-main-sse.json \
  uv run --frozen --no-sync python -m pytest -q tests/integration/run_main_latency.py
RAG_PROBE_HOLDOUT=1 RAG_PROBE_ROUNDS=1 RAG_PROBE_RESULTS=/tmp/rag-main-holdout.json \
  uv run --frozen --no-sync python -m pytest -q tests/integration/run_main_latency.py
```

同版关闭选择时仅加 `LOCAL_RAG_SINGLE_PASSAGE=false`。跨版本时将同一测量入口复制至各自隔离目录。检索测量使用下列入口，按需加 `RAG_MMR_FORCE_MISSES=1` 复验未命中。单次或三轮独立实验去掉 `RAG_MMR_PAIRED`，并把 repeats 分别设为 1 或 3。与历史版本比较时在该版本中运行 `scripts/run_benchmark.py`。

```bash
RAG_MMR_PAIRED=1 uv run --frozen --no-sync python - <<'PY'
import os, subprocess, tempfile
from pathlib import Path
from scripts.acceptance_runtime import runtime_environment

repo = Path.cwd()
root = Path(tempfile.mkdtemp(prefix="rag-mmr-"))
env = runtime_environment(root, "qwen3.5:9b",
    repo / "models/local_models/bge-m3",
    repo / "models/local_models/reranker/bge-reranker-v2-m3")
env.update(PYTHONPATH=str(repo), RAG_ARCHITECTURE="personal", RERANKER_ENABLED="true",
           DOMAIN_PROFILES_DIR=str(repo / "data/profiles"))
for key in ("RAG_MMR_PAIRED", "RAG_MMR_FORCE_MISSES", "RETRIEVAL_MMR_BATCH_CACHE_ENABLED"):
    if key in os.environ:
        env[key] = os.environ[key]
subprocess.run(["uv", "run", "--project", str(repo), "--frozen", "--no-sync", "python",
    str(repo / "tests/integration/run_mmr_benchmark.py"), "--top-k", "4", "--repeats", "17",
    "--dataset", str(repo / "data/benchmark/builtin_general.yaml"),
    "--output-json", str(root / "metrics.json")], cwd=root, env=env, check=True)
PY
```
