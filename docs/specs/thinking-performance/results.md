# Results

## Decision

本轮完成旧工作归档、公开评测、真实耗时拆分和一个受控优化实验。批量核验减少调用，但没有改善完整控制样本的耗时，**拒绝启用，`GROUNDING_BATCH_SIZE` 默认仍为 1**。实验代码保留用于显式研究，不能将其宣传为已获得线上性能收益。

公开测量还定位并修复了英文词内 `hi` 被误认作寒暄的实际问题（`19cdc69b9e`）：定向 9/9 题恢复检索，共同可评分的 7 题文档召回从 0 提升到 85.7%，仍保留 1 题超时的事实。详细质量与成本见 [routing results](../english-intent-boundaries/results.md)。

此前混合工作已经按依赖保存为 27 个归档提交，组合基线 `1f293a5051` 经 1842 项测试通过；归属限制、恢复点与旧评审闭环见 [delivery](../trust-performance-closure/delivery.md)。新一轮实验相对 `7faddf7` 开始，未部署或修改共享 Ollama 服务。

## Dataset and Conditions

从官方公开开发集固定 64 题：CMRC2018 24、HotpotQA 24、SQuAD2 16；开发 48、留出 16，文章组不重用。280 份完整材料全部进入隔离语料，留出问题及答案不参与调优。来源、许可和指标定义见 [dataset README](../../../data/benchmark/public_qa/README.md)。这是采样小语料 RAG 诊断，不是官方全量 leaderboard 或业务准确率。

真实请求：Qwen3:14b、Ollama 0.24.0、BGE-M3、BGE reranker v2-m3、四并发、生成温度 0、候选漏斗关闭、请求限时 180 秒。每次评测重建隔离应用存储并上传相同完整语料；一次短模型预热后测应用首轮。提供方 prompt cache 未清空，未提供 cached tokens，因此不能声称完全冷缓存。测量的是 JSON 完整响应耗时，不是流式首字时间。没有与评测同时运行其他本任务模型工作负载。

这些实验在本轮工作树中执行，原始报告 `git_commit=7faddf7` 仅为当时 HEAD，不是全部实验源码的不可变版本。开发基线进程先加载原有逐条核验，再于独立实验实现批量代码；留出加载新实现但仍显式 B1。两组都在英文边界修复前完成。最终源码与实验归档按本轮提交链保存，不能把两个公开分组之差当成受控源码 A/B。

GPU 快照显示 Qwen 全部驻留 GPU（约 10.14 GB），全卡显存约 15,680/16,303 MiB、利用率 94%。该快照不支持“模型 CPU 卸载导致延迟”的推断。见 [provider snapshot](validation/baseline-provider-snapshot.json)。

## Development Baseline

48/48 题都有 HTTP 响应，但只有 34 题可评分：13 题请求预算/服务限额未完成，1 题绕过了指定文档范围。HTTP 200 不等于回答可用。所有 48 题保留在计划分母，未知分数保留 `None`。

| Dataset | Planned | Scored | Unknown | P50 seconds | Answer F1 | Answer inclusion | Generation document recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| CMRC2018 | 18 | 17 | 1 | 105.33 | 0.109 (17) | 0.824 (17) | 0.941 (17) |
| HotpotQA | 18 | 9 | 9 | 118.24 | 0.047 (9) | 0.333 (9) | 0.000 (9) |
| SQuAD2 | 12 | 8 | 4 | 151.81 | 0.294 (8) | 0.500 (4) | 0.500 (4) |
| All | 48 | 34 | 14 | 107.26 | 0.136 (34) | 0.633 (30) | 0.600 (30) |

括号为该指标的实际可评分数量；质量均值只对可评分样本成立，不是全体成功率。无答案题不进入答案包含率及证据 recall。P95 为 180.02 秒，包含达到请求期限的 HTTP 响应。共 238 次模型操作、82 次 judge、judge 应用缓存命中 0。完整回答、失败原因、最终引用与生成证据分开保存在 [baseline](validation/public-baseline-dev.json)。

只有 20/48 个回答带完整声明计数记录，其 56/56 条声明完成判定；其余 28 个没有可汇总核验记录。报告中的 coverage=1 仅描述这 56 条已报告声明，不能解读为全体 48 题核验率 100%。缺记录保留未知，不填零或补成已核验。

自由长答案及中文翻译会受英文 EM/F1 惩罚，因此同时报告答案包含率和证据召回；这些补充指标也不能替代人工业务验收。9 个问题走普通聊天，其中 `Which`、`Chicago`、`Shinoda`、`Hampshire` 内的 `hi` 触发了确定性的错误寒暄捷径。该复现单独进入 [English intent repair](../english-intent-boundaries/design.md)，不混入 batch 实验。

最终规范报告统一离线重算为 `public-qa-v3-multilingual-inclusion`，修复补充包含率对中文邻接英文答案的漏计；开发与留出两组的汇总数值没有变化。官方 EM/F1、证据指标、原始回答和耗时均未改变。英文修复后的定向九题报告采用同一 v3 口径，细节见 [routing results](../english-intent-boundaries/results.md)。

## Where Time Goes

下表是“包含该操作的请求”的操作墙钟中位数，阶段可能并发，不能相加为总延迟，也不能把缺少该操作的请求当成零。

| Operation | Requests | Median seconds |
|---|---:|---:|
| Intent | 39 | 36.83 |
| Grade | 34 | 31.52 |
| Judge | 29 | 22.72 |
| Generate | 39 | 22.38 |
| Agent | 39 | 22.12 |
| Retrieval | 37 | 0.61 |
| Transform | 5 | 24.42 |

主要问题是多轮模型决策在并发时累积的耗时，不能据此只优化向量检索或只认定 judge 是主瓶颈。[原始阶段汇总](validation/baseline-operation-summary.json)来自请求级区间并集；trace 默认关闭，无正文和凭据。

对每类首个及最长模型输入各重放两次，共 24 次本地原生调用：intent 墙钟中位 7.02 秒，grade 3.19 秒，judge 2.91 秒。原生重放期间应用检索进程已退出，资源条件与四并发 HTTP 不同，不能把差值全部解释为排队，也不能当作优化收益。intent 与 grade 分别仍有约 5.61/2.98 秒未被 load/prefill/decode 解释；原因未被本实验确定。完整结果见 [native replay](validation/native-replay.json)，计时语义依据 [Ollama chat API](https://docs.ollama.com/api/chat) 及安装版本 [v0.24.0 adapter](https://github.com/ollama/ollama/blob/v0.24.0/openai/openai.go)。

捕获的 LangChain 请求使用 `max_completion_tokens`，该安装版本转换读取的是 `max_tokens`；重放遵照实际转换，没有额外补入原生产调用未生效的 token 上限。该兼容差异的成本影响未作独立实验，本轮没有混改适配器或提供方配置。

## Grounding Ablation

8 段开发材料、32 条唯一控制声明，支持/矛盾/未提及标签由原文直接核对，各跑两次。每种策略共 16 次测量、64 次声明判定；64 不是独立真值样本数。声明正反位置均衡，B=2 覆盖同类及混合配对；模型策略使用轮换和逆序降低顺序偏差。应用缓存每次隔离，provider cache 仍共享。

| Batch size | Judge calls | False support / reject / unknown | P50 seconds | P95 seconds |
|---|---:|---:|---:|---:|
| 1 | 64 | 0 / 0 / 0 | 10.27 | 12.52 |
| 2 | 32 | 0 / 0 / 0 | 14.27 | 30.26 |
| 4 | 16 | 0 / 0 / 0 | 10.63 | 31.19 |

B=4 调用减少 75%，但 P50 增加 3.5%、P95 增加约 149%。B=2 也未达目标。预先声明的受控 P50 至少改善 15% 门槛不成立，因此停止失败候选的完整开发集 A/B，保留 B=1 后仅用它完成留出集测量。没有批量端到端改善结论。部分材料更快不能覆盖整体不达标的事实。

批量协议同时移除了逐条 rationale 输出，因此实验比较整个批量协议，而非完全隔离输出长度后的纯 batch size 因子。32 条直接可核对声明也不足以证明困难语义场景普遍可靠。见 [controls and measurements](validation/grounding-ab.json)。

## Holdout

锁定保留 B=1 后，16/16 题工程留出集完成，15 题可评分，1 题因未进入原段落范围而 unknown；没有未测题或请求超时。P50 89.08 秒、P95 154.32 秒。该组仍使用英文边界修复前的路由：11 个 rag、5 个 general_chat，不能把绕过检索的短耗时宣传为系统优势。

| Dataset | Planned / scored / unknown | F1 | Answer inclusion | Generation document recall |
|---|---|---:|---:|---:|
| CMRC2018 | 6 / 6 / 0 | 0.153 (6) | 1.000 (6) | 1.000 (6) |
| HotpotQA | 6 / 6 / 0 | 0.041 (6) | 0.167 (6) | 0.167 (6) |
| SQuAD2 | 4 / 3 / 1 | 0.082 (3) | 1.000 (2) | 1.000 (2) |
| All | 16 / 15 / 1 | 0.094 (15) | 0.643 (14) | 0.643 (14) |

括号仍是指标分母。11 个回答有核验记录，30/30 条声明已判定，另 5 个缺记录；共 79 次模型操作、30 次 judge、0 次 judge 应用缓存命中。答案 EM 为 0/15，自由长答案限制仍适用。唯一可评分无答案题未被结构化标记为拒答，不能将无超时等同质量达标。完整结果见 [holdout](validation/public-holdout.json)。

该组仅用于评价被冻结保留的策略，未重调 batch 或路由方案；未与开发组差值进行因果比较。64 题合计 49 可评分、15 unknown，不能当作 64 题全部正确或全部核验。英文路由修复在留出测量完全结束后才应用，并在开发问题上单独回归。

## Remaining Core Gaps

真实评测暴露的优先差距是：多轮模型调用的并发延迟；英文实质问题进入检索的可靠性；多跳问题的证据召回；请求限额内的可用回答率。单纯增加可选检索组件或减少一个阶段的调用数都不能证明解决这些问题。当前样本不足以声称达到顶尖 RAG 项目或给出可信排行榜比较。

## Validation and Reproduction

运行工作目录为 `/home/outsiderzz/Projects/RAG`，只使用冻结依赖。评测原始大缓存及隔离数据库位于被 Git 忽略的 `data/performance-runs/`，可审查结果归档在本目录 `validation/`。

```bash
uv run --frozen --no-sync python scripts/run_public_qa.py --output data/performance-runs/public-base-dev-v2 --split development --concurrency 4 --batch-size 1
uv run --frozen --no-sync python scripts/run_public_qa.py --rescore data/performance-runs/public-base-dev-v2/report.json --output docs/specs/thinking-performance/validation/public-baseline-dev.json
uv run --frozen --no-sync python scripts/ollama_profile.py --inputs data/performance-runs/public-base-dev-v2/runtime/public-model-inputs.jsonl --output data/performance-runs/native-replay-v1.json --passes 2
uv run --frozen --no-sync python scripts/run_grounding_ab.py --output data/performance-runs/grounding-ab-v1 --repeats 2
uv run --frozen --no-sync python scripts/run_public_qa.py --output data/performance-runs/public-b1-holdout-v1 --split holdout --concurrency 4 --batch-size 1
```

以上输出目录为原始执行记录，重跑必须选新目录以保持独立存储。

最终离线矩阵（先修复测试启动环境 PATH，再完整重跑）：

```bash
PATH=/home/outsiderzz/.local/bin:$PATH PYTHON_DOTENV_DISABLED=1 uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ tests/integration/test_document_manifest_milvus.py -q -rs
```

**1886 passed / 6 skipped / 3 warnings，147.42 秒**。六项是需显式开启真实 Ollama 的测试，三条是与原组合基线相同的依赖弃用警告，另有退出时 SWIG 提示。本轮另有公开真实模型测量，不能将它与被跳过测试的覆盖等同。首次 7 项环境失败及最终绿日志均保留，见 [validation index](validation/README.md)。本轮 21 个新增/修改 Python 文件经 ruff 0.16.6 format/check 通过，无新前端变化；复用此前交付的 UI 验证，不宣称本轮重跑了 Playwright。

新增评测及性能实验源码已分阶段提交：`803d4426b6` 规格、`6ac60c86f2` profiling、`60b5b83730` 数据/指标、`56d357cd0a` 范围 runtime、`ab9b3684a4` 运行与统计、`9fadefbd53` 可选批量、`7b9704e311` 控制实验、`1ff68af1d7` 中英混合补充指标修复。已解决的 High finding 对应实际实现和永久回归提交，见 [tracking](review/tracking.md)。这些提交的最终组合经矩阵验证，没有逐个运行中间版本的声明。

默认保持 B1；显式试验过 B2/B4 的部署设置 `GROUNDING_BATCH_SIZE=1` 并重新加载 guardrail 即可退回逐条；`REQUEST_PROFILE_ENABLED=false` 关闭可选区间采样。没有部署、推送或新建 PR。
