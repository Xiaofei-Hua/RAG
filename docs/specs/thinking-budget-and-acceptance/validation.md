# Thinking budget and acceptance validation

<!-- RAG_LLM_PR -->

2026-12-11，旧版 `ba9fde99`，路由 `146a6d0a`，离线评分 `bd56899c`。[需求](requirements.md) · [设计](design.md) · [评审闭环](review/tracking.md)

## What changed

- 岚桥的最后一轮能取得可发布证据。前两次核验都触发了有效改写。旧版还会申请第三次核验，模型调用前就被预算拒绝。新路由按实际请求额度和已完成轮数结束控制，保留三次检索、两次改写和最终生成。每次仍有 10 个模型操作。真实拒绝记录未被清除。
- Harbor 的保修期限没有写明。原评分只匹配中文词，漏掉有引用的英文缺项回答。新评分在离线端对照问题主体、属性、缺项陈述和当前引用，区分原件中的逐字引语与有限的缺项推断。对陌生问法、没有可用原件或系统故障保留未知。只靠 `refused`、空正文、虚构量值、属性前缀或其他段落的正确引用均不能通过。规则只覆盖常见单属性问法，不替代复杂语义的人工核验。

## Paired service runs

[正式集](../rag-readiness-foundations/validation/formal-corpus-v1.json)为 38 份原文、30 道题、并发 4。[新增迁移集](transfer.json)为 4 份原文、8 道中英文题、并发 1，显式缺项、隐式缺项和有值对照分别占 2、2、4 题。均使用 WSL2、单张 RTX 5070 Ti 16 GB、Qwen3.5:9b、Ollama 0.24.0-format-backport、BGE-M3 与 bge-reranker-v2-m3。每批重新建库，完整驻留 GPU，预热后计 HTTP/SSE 到正文首段和流结束的时间。分位数取最近秩。迁移基线有两次发现模型部分落在 CPU，均在计量完成前中止，未纳入对照。

[逐题正式集](formal.jsonl)按 `pre` 保存复现批，再按 `a1 → b1 → b2 → a2` 换序。A 为旧版本，B 为修复版。B1 后补测了“基于”开头的同义句和属性前缀反例，调整仅在离线评分。下面两批 B 的运行时相同，原始判定与最终复评逐题一致。[迁移明细](transfer.jsonl)分别记录首轮旧版与新版。正文省去系统页脚，保留原始自动结果、交叉评分、引文和调用次数。

| Set | Run | Auto | Grade denied | First P50 / P95 ms | Full P50 / P95 ms | Batch ms |
|---|---|---:|---:|---:|---:|---:|
| Formal | Pre | 28/30 | 1 | 11553 / 20835 | 11562 / 20842 | 105531 |
| Formal | A1 | 28/30 | 1 | 11872 / 20791 | 11881 / 20799 | 104706 |
| Formal | B1 | 30/30 | 0 | 11896 / 20841 | 11903 / 20850 | 105450 |
| Formal | B2 | 30/30 | 0 | 11900 / 20350 | 11907 / 20357 | 103687 |
| Formal | A2 | 28/30 | 1 | 11946 / 20019 | 11953 / 20025 | 103955 |
| Transfer | A | 5/8 | 2 | 3117 / 6572 | 3123 / 6579 | 33783 |
| Transfer | B | 8/8 | 0 | 3111 / 6174 | 3118 / 6182 | 32055 |

每批正式集均有 92 次模型操作、48 次检索、4 次改写和 19 次实际核验。每题调用数、改写数、检索数、是否拒答、来源顺序与复现批一致。52 个发布片段均能在对应原件定位，26 道可答题没有误拒，4 道缺证题没有编造所问值。每批迁移题均有 38 次模型操作、12 次检索、4 次改写。4 道可答题均命中数值和引用，4 道缺证题均说明缺项。迁移题的基线输出已用于校准英文附带事实的转述，不能视为仍然盲测。

换序实验每版两轮共 60 个请求，分别合并后，完整 P50 为 11953 → 11907 ms，P95 为 20025 → 20357 ms，增加 332 ms，约 1.66%。单轮 P95 分别增加 51、332 ms。两次合计整批耗时为 208661 → 209137 ms，增加 0.23%。四次 P95 均落在 Wren 题，它经过已有 weak 终点，未触发新增控制分支。其模型排队时间分别为 14884 → 14965 ms、14206 → 14493 ms，服务时间分别为 5288 → 5260 ms、5206 → 5242 ms。耗时最长的岚桥为 45121 → 45724 ms 和 44390 → 43567 ms。迁移集仅有 8 题，P95 为最大值，首题耗时受预热影响，不据此宣称稳定加速。

为分离输出采样和排队的影响，追加一组[固定种子对照](fixed-seed.jsonl)。仍为完整 30 题、并发 4，每版 92 次模型操作统一传入种子 42。两边逐题正文、来源顺序、模型操作、检索、改写和拒答情况一致。自动通过 28/30 → 30/30，首段 P50/P95 为 11774/20484 → 11757/20482 ms，完整 P50/P95 为 11786/20489 → 11763/20487 ms，整批 104689 → 104317 ms。岚桥 45118 → 45115 ms，Harbor 12506 → 12509 ms。固定输出下未复现默认采样中完整 P95 的上升。样本有限，不能保证任意负载下每个分位数均不增加。

## Attribution

从服务保留的原始请求及正文对照两版 `quality`。旧评分器使用 `ba9fde99`。技术不可评仍在总分母内。仅对正文重新计算不能消除旧服务的真实预算拒绝。

| Set | Service | Old rule | New rule | Unknown |
|---|---|---:|---:|---:|
| Formal | A1, A2 each | 28/30 | 29/30 | 1 |
| Formal | B1, B2 each | 29/30 | 30/30 | 0 |
| Transfer | A | 5/8 | 6/8 | 2 |
| Transfer | B | 6/8 | 8/8 | 0 |

另在[原 25 道迁移题](../thinking-attribute-support/holdout.json)的既有请求上交叉复评，两版逐题结果相同，21 通过、2 未通过、2 未知。两道含空格的数值仍按原可答题关键词规则处理，两次实际核验拒绝仍是未知。没有调低可答题标准或修改冻结题。

用 A1、B2 和两批新迁移题的真实生成前检查点，在新旧代码下恢复各自的发布库。通过 `GenerateSkill._generate_steps` 截取送往模型的参数或直接返回值。共 76 份状态，70 次模型请求、4 次直接回答、2 次安全终止均一致。没有新增生成调用、修改提示词或更换模型。

**自动评分的边界。** 逐题复查另发现 Lumen P2/P20 比较题的单句引用有波动。数值和大小关系正确，A1、B2 的两条明细引文对调，B1 只引用了 P2。复现批与 A2 正确。固定种子时两版均对调了两条明细引文。此题没有核验和改写，两份检查点发给模型的消息、结构约束与采样参数相同，温度为 0.7。可答题仍按数值关键词和已发布来源评分，不能据自动通过数推断所有比较句的来源归属也已正确。这项原有生成问题独立于本轮两个缺证判定，仍需单独处理。

## Local cost

使用岚桥发布片段和真实 `RequestBudget`，对旧版与新版 `GradeSkill.execute` 交替测量。每个轮数预热 100 对，计 4000 对，模型成功路径返回固定判词，计时不含预算准备。首轮中位数为 16.46 → 16.51 µs，首次改写后为 15.92 → 16.44 µs，第二次改写后的 P50/P95 从 15.11/18.24 降至 8.43/9.83 µs。只节省末轮不再有用的调度，旧版额度拒绝也没有启动模型。在复现批上交替执行 1000 轮离线评分，30 题合计中位耗时 29.75 → 121.38 µs。该成本在所有回答完成后产生，不增加线上调用。

## Regression matrix

路由测试先出现 10 项失败、30 项通过，包含 6 个默认图上限的 JSON/SSE 场景。修复后保留第二次改写，新增证据在第三次检索才出现时仍给出 2 周，空改写、重试占额、停止或过期都不能假装正常完成。[评分测试](../../../tests/unit/test_acceptance_evidence.py)从初始 44 例扩展到 63 例，冻结[实际正文与原件](../../../tests/fixtures/acceptance_missing.json)，覆盖完整页脚、直接引语、弱证据编号、属性前缀、单位及否定反转。在旧版执行最终 63 例，47 失败、16 通过，修复版 63 例通过。

按[实库方法](../thinking-retrieval-progress/validation.md)使用同一个模型、原件和并发，`THINKING_RETRIEVAL_EARLY_STOP_ENABLED=true`，每次运行使用新的隔离存储。迁移题替换输入为本目录 `transfer.json`，并发改为 1。固定种子附测只在测试进程中给本机 `/chat/completions` 的 JSON 追加 `seed=42`，不改变模型温度、服务代码或正式默认配置。

离线定向 359 项通过。单元、性能、进程内 E2E 与临时 Milvus Lite 合计 4121 项通过，6 项按标记分开执行。开启分支计量的总覆盖率 87%，Grade 91%，请求预算 97%。警告来自依赖的 SWIG 类型和 `pkg_resources`。变更的 7 个 Python 文件通过 Ruff 格式与静态检查。未改动前端。

```bash
export PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false
uv run --frozen --no-sync python -m pytest -q \
  tests/unit/test_grade_round_budget.py tests/e2e/test_rewrite_support_api.py \
  tests/unit/test_request_budget.py tests/e2e/test_answer_publication_api.py \
  tests/unit/test_lifecycle_grade_guard.py tests/unit/test_rewrite_support.py \
  tests/unit/test_thinking_progress.py tests/e2e/test_thinking_progress_e2e.py \
  tests/unit/test_acceptance_evidence.py tests/unit/test_acceptance_contracts.py
uv run --frozen --no-sync coverage run --branch -m pytest -q --tb=line \
  tests/unit tests/perf tests/e2e tests/integration/test_document_manifest_milvus.py \
  -m "not requires_ollama and not requires_backend"
uv run --frozen --no-sync coverage report --fail-under=60
```

用已配置本地模型和权重目录的新 shell 单独运行，6 项通过。

```bash
export PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=local OLLAMA_FULL_TESTS=1
export OPENAI_BASE_URL=http://127.0.0.1:11434/v1 LLM_MODEL=qwen3.5:9b
export LOCAL_RAG_POLICY=auto RAG_ARCHITECTURE=personal
uv run --frozen --no-sync python -m pytest -q -m requires_ollama \
  tests/unit/test_checkpoint_serde_compat.py tests/unit/test_skills.py tests/e2e/test_flywheel_real_judge.py
```

## Rollback

`git revert 146a6d0a` 可单独撤回改写终点，重启服务后按旧图调度。撤回离线判定使用 `git revert bd56899c`，恢复旧评分口径。无需修改线上配置、共享状态、索引或已保存请求。历史评测要注明所用评分版本。
