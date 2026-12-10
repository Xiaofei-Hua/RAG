# Validation

2026-12-02 至 12-03，在 WSL2 Ubuntu 24.04 上验证 F-01 至 F-06。本地分支 `fix/retrieval-retained-evidence` 以 `ecdc150` 为基线，按发现编号分别提交修复。[提交与永久回归](review/tracking.md)

## Generation and retrieval

| Case | Before | After |
|---|---|---|
| Fast，寄件截止时间，2,048 token | 只有两段无关材料被装入，裁前的生成许可依然有效 | 可装入时为“十八点”原文留位。父段过大时可用其有支撑的子段。连子段也装不下时，HTTP 普通及流式入口均拒答，生成调用数为 0 |
| Fast，支撑事实出现在 4,000 字预裁剪之后 | 丢失事实的片段仍带裁前独立分 | 最终正文缺少可核实的支撑时分数为 `None`，阻止生成。完整装入时维持原证据顺序 |
| A、B 比较，首轮只支持 A | 查询 A、B、A、B，最后只覆盖 B | 查询 A、B、B，合并同范围内的原文后覆盖 2/2。若 A 被撤回则只覆盖 B，若联合窗口存在有效修订冲突则拒答 |
| Milvus 默认向量搜索 | 不同地区的两个 active 修订误报冲突 | 在同一临时库写入和读取后，北区与南区的修订兼容，北区的两个修订仍冲突，旧式记录可正常读取 |

### Optional API support grade

`RETRIEVAL_SUPPORT_GRADE_ENABLED` 默认关闭。设为 `true` 后，普通 API embedding 请求有候选且缺少独立分时，可用已配置模型判别排名靠前的最多三段。问题上限为 2,000 字符，每段取前 1,600 字符。每个请求最多一次，计入模型总额，超时取 15 秒与请求剩余时间的较小值。明确支持的判词要能在对应片段中找到原文引句。明确否定可记 0.0，无效判词、传输失败及预算不足保留未知。

本机 Qwen3.5:9b，进程内 Fast 聊天 HTTP 入口，两个检索通道固定返回三段候选，后续真实执行 RRF、判别、生成、来源发布及会话保存。两道可答、两道同对象错字段、两道原文缺项，每题每种设置各测四次，开关交错、并发一、关闭答案缓存。P95 覆盖完整响应。

| Setting | Correct answer and citation | Wrong answers on wrong/missing field | Retrieval operations | Grader / generator HTTP calls | Full P50 / P95 |
|---|---:|---:|---:|---:|---:|
| Off | 0/8 | 0/16 | 48 | 0 / 0 | 4.05 / 4.73 ms |
| On | 8/8 | 0/16 | 40 | 24 / 8 | 404.07 / 1,572.31 ms |

额外把支撑原文移到第三位，两道可答题均给出正确值并引用第 3 段。模拟服务拒绝连接时，客户端只尝试一次，最终分数为未知，拒答成功保存。在线供应商的网络与排队延迟需在对应部署测量。[逐项观测](review/defender.md#api-only-model-calibration)

另从上传入口写入三份合成 TXT，在临时 Milvus Lite 与实际 BM25 索引上复查双路第一的例子。embedding 使用八维确定性替身，判别和生成使用本机 Qwen。收货手册在两路均排名第一，RRF 为 1/61。关闭判别时检索两轮后拒答，开启后仅检索一轮，答出入库上限 7 摄氏度并引用收货手册。该组单次冷请求不计入上表 P95。[两路原始得分与答复](review/defender.md#api-only-ingestion-and-search)

## Rule-only evaluation

保持意图正确、来源数达标，把同一份 18 道 golden 的回答替换为固定正文。v3 分别汇报内容通过数、失败数、未评估数，以及意图准确率和来源数达标率。

| Input | Old passes | New passes | New failures | Unevaluated |
|---|---:|---:|---:|---:|
| 空正文 | 18 | 0 | 18 | 0 |
| 相同的无关文字 | 18 | 0 | 16 | 2 |

两道未评估题仅有结构标注。对同时具有断言及参考正文的 14 道题逐一输入参考答案，14 道均通过。成对校准覆盖了正确改写、数值反转、交换对象、交换来源、缺失引文及只含系统页脚。回放缺少实际生成证据顺序时，逐声明引用保持未知。新旧历史按评分版本分别比较。[校准数据](../../../tests/fixtures/rule_answer_calibration.json) · [规则与回放回归](../../../tests/unit/test_answer_content_eval.py)

## MMR paired measurement

同一台 RTX 5070 Ti 使用本地 BGE-M3、bge-reranker-v2-m3 及真实临时 Milvus Lite。两臂均启用 MMR 和相同检索配置，关闭结果及重排缓存。参考臂强制执行 MMR，生产臂使用实际短路条件。每臂、每组预热 3 次后交错测量 24 次。P95 取每组第 23 个有序观测，计时自共享检索入口至其返回。

| Corpus | Extra passages encoded per request | MMR stage P95 | Retrieval P95 | Final source order |
|---|---:|---:|---:|---|
| 内容重叠 | 3 → 0 | 18.407 → 0.007 ms | 50.671 → 31.899 ms | A、C、B |
| 内容互补 | 3 → 0 | 18.623 → 0.007 ms | 49.556 → 31.334 ms | A、B、C |

96 次检索全部首轮通过，两个分支的最终来源、原文、独立分和顺序逐次对应。低层直接检索、同分、同父段、更宽候选池与多变体仍可执行 MMR。结果缓存按顺序契约隔离。[真实模型与缓存对照](review/critic.md#implemented-shortcut)

## Regression matrix

- 红阶段首批检索和装包回归出现 24 个失败。评分、Milvus 和 MMR 的首批测试出现 5 个失败。追加回归复现了跨轮遗失明确否定分、相同 chunk ID 跨来源串用、数值与对象互换、系统页脚被计作正文。对应修复通过相同用例。
- 当前工作树和独立检出的交付分支分别执行下列完整矩阵，均为 3,108 项通过，6 项跳过。33 个涉及的 Python 文件通过仓库固定版本的 Ruff 检查及格式检查。六个修复提交还分别检出并执行相关回归，按提交顺序通过数为 8、25、142、47、2、7。
- 随后显式开启 `OLLAMA_FULL_TESTS=1`，用本机 Qwen3.5:9b 单独运行矩阵跳过的六项，6 项全部通过，包括同步与异步图调用、Fast 和 Thinking 的完整入口及真实 judge。
- 在交付分支执行六项修复的小矩阵，48 项通过。2026-12-10 在当前工作树复跑，48 项全部通过。在原评审报告给定的用例上，自动与显式 `configured` 两种设置均为 64 项通过，含新增的两个策略对照。
- 本机自动启用个人策略，包括以逐项配置行为编写的旧夹具。对完整试跑涉及失败的测试文件，以相同环境分别在 `ecdc150` 和修后工作树复查。失败从 93 项降至 91 项，按 pytest 用例 ID 比对没有新增失败。减少的两项为已显式区分策略的分面计划夹具。

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false \
  uv run --frozen --no-sync python -m pytest --tb=line -q \
  tests/unit/ tests/perf/ tests/e2e/ tests/integration/test_document_manifest_milvus.py
```

真实模型用例用以下命令复跑。

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=local \
  OPENAI_BASE_URL=http://127.0.0.1:11434/v1 LLM_MODEL=qwen3.5:9b OLLAMA_FULL_TESTS=1 \
  uv run --frozen --no-sync python -m pytest -q -m requires_ollama \
  tests/unit/test_checkpoint_serde_compat.py tests/unit/test_skills.py tests/e2e/test_flywheel_real_judge.py
```

六项修复的小矩阵可用下列命令复跑。

```bash
PYTHON_DOTENV_DISABLED=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false \
  uv run --frozen --no-sync python -m pytest -q \
  tests/unit/test_retained_evidence.py tests/unit/test_answer_content_eval.py \
  tests/unit/test_mmr_retained_order.py tests/e2e/test_retained_evidence_chat.py \
  tests/integration/test_document_manifest_milvus.py
```
