# Thinking validation

2026-12-10，WSL2 Ubuntu 24.04，RTX 5070 Ti 16 GB，Ollama Qwen3.5:9b。实现提交为 `0ab75ec6`，对照起点为整合后的主线，早停之外的候选预算、生成、输出审核和 API-only 缺分开关保持原配置。延迟按全部计划样本取最近秩，包含模型排队。每组题数较少，重复测量只能说明本机和这批输入的表现。

## Fixed retrieval

[进程内 HTTP/SSE 实验](../../../tests/integration/run_main_latency.py)用真实本地模型，关闭模型响应缓存。固定一个独立评分已知的完整片段，工作流只提供相同计划和证据。分别问座位、租期、单件费用及错对象、错属性、错季节。每种配置预热一次，然后串行交替开关 4 轮，每题的先后次序在下一轮交换。首段取 ASGI 第一个非空正文，完整耗时含最终事件和会话收尾。核对数值绑定、正文引用、返回来源和流式拼接，缺项允许解释相邻事实，不能将其数值绑定到所问条件。调用数取实际 chat completions 请求，检索和改写取外层技能启动数。

| Set | Early stop | Correct | Retrievals | Rewrites | Model calls | First P50 / P95 ms | Full P50 / P95 ms |
|---|---|---:|---:|---:|---:|---:|---:|
| Missing | Off | 12/12 | 36 | 24 | 120 | 6544 / 14149 | 6551 / 14157 |
| Missing | On | 12/12 | 24 | 12 | 84 | 4972 / 9794 | 4978 / 9801 |
| Answerable | Off | 12/12 | 12 | 0 | 36 | 1885 / 2098 | 1890 / 2106 |
| Answerable | On | 12/12 | 12 | 0 | 36 | 1899 / 2114 | 1904 / 2119 |
| All | Off | 24/24 | 48 | 24 | 156 | 2098 / 13387 | 2106 / 13394 |
| All | On | 24/24 | 36 | 12 | 120 | 2114 / 6275 | 2119 / 6282 |

每次符合条件的缺项请求少一次改写、一次外层检索和三次模型请求。可答误拒和缺项误答均为 0/12。缺项完整耗时中位数下降 24.0%，12 对请求全部更快。两边首轮均有慢样本，未剔除，P95 包含这些波动。固定材料排除了检索模型的开销，不能据此推算任意索引的加速比例。[逐题答复与计时](fixed-samples.jsonl)

首组可答题的完整 P95 增加 13 ms。另用相同三道可答题单独交替 10 轮，两个配置均 30/30、各 90 次模型调用、30 次检索、0 次改写。首段 P50 / P95 从 1885 / 2066 ms 变为 1855 / 2029 ms，完整 P50 / P95 从 1890 / 2071 ms 变为 1859 / 2033 ms。小幅变慢未复现。[独立复测](answerable-samples.jsonl)

## Full retrieval

[正式集](../rag-readiness-foundations/validation/formal-corpus-v1.json)用同一批 38 份原文，两个隔离进程分别重建等配置的 Milvus Lite 索引，BGE-M3 双路召回、bge-reranker-v2-m3、Thinking，预热后并发 4。完整经过本地服务的 HTTP/SSE。调用数取 `request_cost`，其中检索含共享工作流内部调用。每个版本每题一次。[正式题逐项比较](formal-samples.jsonl)

| Revision | HTTP | Automated | Model operations | Retrievals | Rewrites | First P50 / P95 ms | Full P50 / P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base | 30/30 | 28/30 | 92 | 48 | 4 | 12864 / 22330 | 12869 / 22337 |
| Candidate | 30/30 | 28/30 | 92 | 48 | 4 | 12660 / 22087 | 12668 / 22092 |

两个版本逐题的自动判定、来源顺序和各类启动次数相同。各有 52 段来源，逐段可在相应原件找到。可答题没有误拒，4 道缺证题均未编造所问值。岚桥防护等级题的第三次 grade 被预算拒绝，自动检查记未知。Harbor 保修题的英文缺项措辞没有命中中文规则。复核两份正文均明确说明缺项并引用对应原件，保留原自动结果。

正式题上没有一次满足早停。岚桥补检从一段变为两段。Wren G7 同一安装记录的最大独立相关分从 0.939 升至 0.988，继续原流程，仍有 7 次底层检索和 2 次改写。正式集的耗时差不能归因于早停。该策略不保证第三次改写绝无新增证据，完整窗口仍有余量也不能证明查遍语料。饱和窗口、证据变化或支持上升时继续补检，单测和 SSE 覆盖了第三轮才能找回答案的情况。

## Extra checks

另用两份单文档索引各跑一组新题，均为单并发。两版在这 12 道题上的来源与逐类调用数一致，均未触发早停。场馆组自动检查均为 4/5，出借组从 3/7 变为 4/7，差异来自正确租期中数字和单位间的空格。逐题核对后，两版场馆组均 5/5，出借组均 5/7。免费试用和退换期限两题首轮被判相关，模型直接套用或复述了租用期限，未正确说明缺项。两版都存在这个问题，改写控制无法纠正首轮已放行的答复。附[题目、原件与逐题结果](additional-samples.jsonl)。后续[首轮属性核对与实库复测](../thinking-attribute-support/validation.md)已单独处理这两道误判，保留此处的原始结果。

这组候选测试期间另有计算任务合用 GPU，部分时段占用超过 15 GiB。场馆组完整 P95 从 6.72 s 到 25.48 s，出借组从 6.29 s 到 24.05 s。对照资源条件不相同，这两组只用于检查回答和路由，不能从中分离策略对延迟的影响。

## Regression matrix

最初 3 项失败，覆盖未停止重复改写、未清空请求轮号和 SSE 第三次检索。父段与子段仅独立分下降时另有 1 项先失败。修复后定向回归 89 项通过。首次全量运行期间更新文档，导致 BM25 子进程检测到工作树变化，3917 项通过、1 项失败。保留原检查，冻结工作树后复跑。

冻结后 3918 项通过，另有单独运行的 6 项真实 Ollama 测试全部通过，分支覆盖率报告总计 86%。新增比较模块覆盖率 98%。Ruff 0.6.9 检查和格式检查覆盖 9 个改动的 Python 文件。未改前端。

## Publication

原本地合并 `18e4e025` 包含另一个远端早期 MCP 迁移的重复祖先，旧提交曾跟踪含有数据的会话库、检查点和模型权重。主线已包含 `1d377a21` 的同等实现。发布链沿用这份实现和原 CI 合并，省略重复祖先。受影响的 9 个本地整合提交逐一核对文件树，原整合基线与新基线 `67f3e79f` 无文件差异。保留原始本地记录于 `refs/archive/rag-main-before-publication-20261210`，远端沿 `ad075913` 快进，不改写已有远端历史。

## Reproduction

在已同步开发、本地模型和基准依赖的环境运行。`EMBEDDING_MODEL_PATH` 与 `RERANKER_MODEL_PATH` 指向本地权重目录。固定召回开关只在测试进程内部交替，关闭时保留原路径。

```bash
export PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1
export EMBEDDING_PROVIDER=local OPENAI_BASE_URL=http://127.0.0.1:11434/v1
export LLM_MODEL=qwen3.5:9b OLLAMA_FULL_TESTS=1 LOCAL_RAG_POLICY=auto RAG_ARCHITECTURE=personal
export RAG_PROBE_PROGRESS=1
RAG_PROBE_HOLDOUT=1 RAG_PROBE_ROUNDS=4 RAG_PROBE_RESULTS=/tmp/paired.json \
  uv run --frozen --no-sync python -m pytest -q tests/integration/run_main_latency.py
RAG_PROBE_HOLDOUT=answerable RAG_PROBE_ROUNDS=10 RAG_PROBE_RESULTS=/tmp/known.json \
  uv run --frozen --no-sync python -m pytest -q tests/integration/run_main_latency.py
uv run --frozen --no-sync python -m pytest -q -m requires_ollama \
  tests/unit/test_checkpoint_serde_compat.py tests/unit/test_skills.py tests/e2e/test_flywheel_real_judge.py
```

正式集通过仓库隔离服务入口运行。对照版位于改动前的同文件树检出目录，候选版位于当前目录。两次使用不同且尚不存在的输出目录，在各自目录运行下列命令。对照使用 `ARM=false`，候选使用 `ARM=true`。

```bash
ARM=true uv run --frozen --no-sync python - <<'PY'
import asyncio, json, os
from pathlib import Path
from types import SimpleNamespace
from scripts import run_acceptance as bench

arm = os.environ["ARM"]
settings, ingest = bench.scenario_environment, bench.ingest
def configure(args, root):
    env = settings(args, root)
    env.update(THINKING_RETRIEVAL_EARLY_STOP_ENABLED=arm, REQUEST_PROFILE_ENABLED="true")
    return env

async def warm(client, base, corpus):
    await ingest(client, base, corpus)
    response = await client.post("http://127.0.0.1:11434/api/chat", json={
        "model": "qwen3.5:9b", "stream": False,
        "messages": [{"role": "user", "content": "只回复OK。/no_think"}],
        "options": {"temperature": 0, "num_predict": 16},
    })
    response.raise_for_status()

bench.scenario_environment, bench.ingest = configure, warm
args = SimpleNamespace(model="qwen3.5:9b", embedding=os.environ["EMBEDDING_MODEL_PATH"],
                       reranker=os.environ["RERANKER_MODEL_PATH"], application_defaults=True,
                       timeout=240, passes=1)
dataset = json.loads(Path("docs/specs/rag-readiness-foundations/validation/formal-corpus-v1.json").read_text())
root = bench.create_run_root(Path("/tmp/think-" + arm))
asyncio.run(bench.measure_scenario(args, root, "thinking", 4, dataset["cases"], dataset["corpus"]))
PY
```

离线矩阵在新 shell 中运行，使用部署验收环境中的 OpenCode、rg、Node 和预先同步的 .venv。运行期间保持工作树不变。

```bash
export PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false
uv run --frozen --no-sync coverage run --branch -m pytest -q --tb=line \
  tests/unit tests/perf tests/e2e tests/integration/test_document_manifest_milvus.py \
  -m "not requires_ollama and not requires_backend"
uv run --frozen --no-sync coverage report --fail-under=60
```
