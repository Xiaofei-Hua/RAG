# Validation and Research

## Outcome

2026-10-03，按用户确认的「质量与速度平衡」推进。本轮先修正 CrossEncoder 分数契约，再实现默认关闭的精确评分复用。未修改候选预算、纠正阈值、模型权重或检索通道默认值；未提交、未部署。

- 当前与 v3 Sentence Transformers 构造参数均显式使用 Identity；`rerank_score` 恢复有限 raw logit，消费者只做一次 sigmoid。
- 坏长度、非有限数或预测故障整体按原顺序降级，清除本 producer 的旧分数；不会丢候选或把未知补成 0。成功输出也清旧概率字段，保留独立 grade。
- 模型首次加载和单例首次发布均有并发保护；模型更换或显式清理同时使评分缓存和完整结果缓存失效。完整缓存不保留重排失败，使瞬时预测故障可在下一请求恢复。
- 输出保留本次 id、正文和独立嵌套 metadata；RRF 重建同步保留所选文档 id。跨 filter、索引更新与旧在途请求均有永久回归。
- `RERANKER_SCORE_CACHE_SIZE=0` 默认同时关闭跨请求复用和批内去重；2048 是已实验的可选容量，上限 16384。缓存仅保存摘要和有限 scalar，不保存旧候选对象。

## Quality Evidence

真实 CPU 模型使用已安装的 `bge-reranker-v2-m3`，无下载或远程 API。原实现将默认 Sigmoid 输出再次转换，造成低相关片段仍超过 0.35 阈值。Git 合并问题配水沸点材料的实际复现：旧有效相关性 `0.5000040913` → accept；显式 Identity 后 raw `-11.0203475952`，转换一次得到 `0.0000163650` → weak。[原始记录](experiments/baseline-score-contract.json)

用本轮保存的真实 cold logits 做后验控制器分析：8 条种子问题保留全部证据时，前后均 8/8 accept；移除每题标注的正确片段后，旧双 sigmoid 代数复现为 8/8 accept，新语义为 8/8 weak。该分析复用现有 `evaluate_evidence`，没有重新检索、生成答案或校准阈值，**不能解释成业务无答案准确率或端到端幻觉率**。[逐例记录](experiments/withheld-evidence.json)

精确复用对照共 4 个独立进程、196 条观测。每一行的完整排序、候选/属性指纹、weak/accept 与质量指标保持一致；raw logit 最大绝对差 `9.5367431640625e-6`，小于预设 `1e-4`。全部 8 候选场景的 Recall@4、MRR@4、nDCG@4 均为 1.0。用于预填缓存的半候选 seed 阶段各为 0.5，两个变体相同；该阶段不支持削减默认候选的决策。

## Performance Experiment

本地 BGE 重排权重、CPU 两线程、batch=4、top-k=4，8 个通用种子问题 × 8 个固定候选。按 A(0)/B(2048)、B/A 顺序，各进程独立加载模型。源码冻结于 `/tmp/rag-rerank-experiment-20261003-zj03udnl`，模型文件、数据及实际执行代码的 SHA-256 均保存于汇总 provenance。Python 3.13.5、torch 2.12.1+cu132、sentence-transformers 5.4.1；实际只使用 CPU。

| Scenario | Control P50 / P95 ms | Reuse P50 / P95 ms | Predicted pairs, control → reuse |
| --- | ---: | ---: | ---: |
| Model warm, score cache cold | 2035.16 / 2643.38 | 2023.99 / 2147.14 | 128 → 128 |
| Same question and candidates | 1998.54 / 2278.66 | 0.126 / 0.346 | 128 → 0 |
| Half of candidates already scored | 1965.73 / 2319.19 | 1220.43 / 1301.45 | 128 → 64 |
| One input text updated | 2078.58 / 2384.31 | 245.44 / 272.82 | 128 → 16 |
| Different question | 2153.84 / 2487.76 | 2196.96 / 2583.16 | 128 → 128 |

每个表格单元来自 16 次观测，P95 使用 nearest-rank。模型加载独立耗时 3.35–4.30 秒；模型刚加载后的首次批次另列在原始报告中，每变体仅 2 次，不据此宣称冷启动加速。cache-cold 的 P50 比为 `0.9945105859`，没有超过允许的 5% 退化；warm/overlap 的预测工作量下降，预设组件门槛通过。[完整汇总](experiments/summary.json)

该实验绕过上层完整结果缓存，因此重复查询的 0.126 ms **不是整条 RAG 的延迟或新增端到端收益**。普通完全相同请求原本已有完整结果缓存。新增复用更有价值的情形是相同问题的候选重叠、过滤条件变化及局部索引更新；完整缓存开启时的跨筛选/索引更新路径另有 sync/async 回归。

小种子集不足以支持生产默认推广，继续保持容量 0。需在领域真实问题、并发负载、完整问答延迟及不同机器上复验；首次请求和新问题不会因为精确复用省掉必要的模型计算。本机开始研究时 GPU 忙且显存接近占满，本轮未增加 GPU 负载。

冻结实验执行后，研究脚本只补充了明确关闭 native sparse 的 CPU 环境准备，避免从本地部署继承不兼容设置；测量/汇总逻辑没有改变。归档保留实际执行版本的哈希，没有改写成后续版本。[原始 A0](experiments/round-0-cache-0.json)、[B0](experiments/round-0-cache-2048.json)、[B1](experiments/round-1-cache-2048.json)、[A1](experiments/round-1-cache-0.json)

## Reproduction

在准备好本地模型和本地模型依赖的环境中运行；输出目录必须不存在：

```bash
cd /home/outsiderzz/Projects/RAG
uv run --frozen --no-sync python scripts/run_reranker_study.py \
  --model /home/outsiderzz/Projects/RAG/models/local_models/reranker/bge-reranker-v2-m3 \
  --dataset /home/outsiderzz/Projects/RAG/data/benchmark/builtin_general.yaml \
  --output /tmp/rag-reranker-study-new --repeats 2 --threads 2 --top-k 4
```

输出包括每进程 JSON/log、summary、实际预测 pair 数和文件指纹。子进程超时、模型失败或部分候选未评分会中止研究，不能作为性能成功记录。关闭优化设 `RERANKER_SCORE_CACHE_SIZE=0`；原地修改已加载模型时调用 `clear_score_cache()` 或重建实例。外部调用方须按 raw logit 读取 `rerank_score`，不可当成概率重复转换；旧质量基线须重新生成。

## Verification

本轮新增 60 项永久回归，均放在 `tests/`。主修复 45 unit + 2 E2E 红→绿；研究工具 7 项、复评 3 项、跨筛选/索引更新 2 项、研究环境 1 项各有独立红绿证据。单元 golden 固定 raw logit→概率→控制器决策；HTTP 使用 `client` fixture、真实 Reranker/Hybrid/Workflow 和替身模型，离线可跑。

| Command | Result | Evidence |
| --- | --- | --- |
| `uv run --frozen --no-sync coverage run --branch -m pytest tests/unit/ tests/e2e/ tests/perf/ -q -m 'not requires_ollama and not requires_backend' -o faulthandler_timeout=45` | 1503 passed，6 deselected，3 warnings；109.33s | `rqp-frozen-final-matrix.log` |
| `uv run --frozen --no-sync coverage report --precision=2` | 综合 branch-enabled 77.71%；当前 60% 门禁通过，80% 目标未达到 | `rqp-coverage-final.log/json` |
| `uv run --frozen --no-sync pytest tests/unit/test_reranker_score_contract.py tests/unit/test_reranker_score_cache.py tests/unit/test_reranker_study.py tests/e2e/test_reranker_quality_boundary.py -q` | 60 passed | `rqp-targeted-final.log` |
| `uv run --frozen --no-sync npm run build --workspace web` | TypeScript + Vite passed | `rqp-web-build.log` |
| `uv run --frozen --no-sync --with ruff==0.6.9 ruff check <7 changed Python files>` | All checks passed | `rqp-ruff-final.log` |
| `uv run --frozen --no-sync --with ruff==0.6.9 ruff format --check <same files>` | 7 files formatted | `rqp-format-final.log` |

完整矩阵第一次为 1502 passed / 1 failed / 6 deselected / 3 warnings：完整基准子进程准确检测到验证副本在运行中收到报告同步并中止。未改测试或放宽漂移检查；最终冻结副本 `/tmp/rag-rerank-final-20261003-tlsbt1py` 的完整矩阵全通过。本轮所有代码/测试与最终副本逐字节一致，依赖清单、锁文件和前端源码未变。主研究证据目录为 `/tmp/rag-rerank-study-20261003-uhyykmbx`；最终哈希索引见 [validation.json](validation.json)。

综合 branch-enabled 覆盖率从本轮前 77.37% 升至 77.71%，仍未达到 AGENTS 的 80% 目标；重排模块 94.16%。未调整覆盖阈值或加忽略注释。提交前 `git diff --check` 通过。

无前端源码改动，未重复 Playwright；本轮执行类型检查和构建以满足后端静态文件契约。测试不访问真实 Ollama/Milvus，数据目录隔离；3 条既有依赖 warning 不隐藏。独立审查见 [critic](review/critic.md)、[defender](review/defender.md)、[tracking](review/tracking.md)。正式 finding 尚未标 closed，因没有创建修复提交。

## Next Research Priority

下一阶段优先建设「证据是否足够回答」的质量门槛：无答案、部分答案、跨文档链、版本冲突及表格数值，并在修正后的分数契约上重新生成公开/领域基线，联合记录正确率、拒答、P95 和每题模型工作量。

[S2G-RAG（ACL 2026）](https://aclanthology.org/2026.acl-long.1185/) 与 [ReflectiveRAG（EACL 2026）](https://aclanthology.org/2026.eacl-industry.27/) 均研究证据充分性及继续检索的控制。本项目已有一次有界纠正流程；本轮推论是先以困难样例检验这个边界，再判断是否值得引入更复杂控制模型。重排相关性不是答案可证性的充分条件，论文收益不能直接迁移成项目收益。

交付拆分建议：A 为分数/降级/并发/文档属性正确性，B 为可选精确评分及完整缓存联动，C 为研究工具和数据。后续提交/PR 按独立 stage 控制规模，本轮没有替用户创建提交或合并。
