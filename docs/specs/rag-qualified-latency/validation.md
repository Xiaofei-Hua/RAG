# Validation

## Outcome

同机 RTX 5070 Ti、Qwen3.5:9b、BGE-M3、原重排模型。38 份文档、30 道中英文题，两种模式分别按并发 4 运行，各版本共 60 个首次会话请求。7 组共 420 次真实 HTTP 流。普通等待时间从客户端取得并发名额、准备发送请求起，到消费完整 SSE 并离开响应上下文止。完整流错误、提前返回错误、生成超时、预算提示及错误回答均保留实际等待。P95 取排序第 57/60 项，每模式为第 29/30 项。质量按题目在实验前已写下的事实、条件、语言与引用要求读正文与实际来源。[固定语料和要求](../rag-readiness-foundations/validation/formal-corpus-v1.json) · [结构化结果](validation/results.json) · [全部带判定的答案与复测材料](validation/evidence.zip)

原版全部请求 P95 为 **180.0425 秒**，对应 100 倍的目标是 **1.8004 秒**。原版 60 项仅 11 项合格，取不到第 57 个合格耗时。依已确认的验收规则，原版合格 P95 与基于该值的加速倍数均不可计算。各表计算真实等待时保留原失败样本。固定负载的自动关键词检查会漏判同义的正确引文，也会遗漏正文多写的错误结论。本轮由两个独立 AI 评审分别逐题核对 Fast 和 Thinking 的实际正文、题目要求和引用，未进行真人业务盲评。归档同时保留自动判定、逐题审核及运行身份。命令的自动验收退出码单独记载。

实际所有请求 P95 最低的是 G 备用引擎与双对象证据覆盖，为 **99.120 秒**，相对 A 为 **1.82 倍**。达到第 57 个完整合格答案的最低 P95 来自 F 同原引擎，双对象证据覆盖，为 **141.063 秒**。在所有候选中，同一轮最多 **2/60** 在 1.8004 秒内交付了合格答案。

## End-to-end elapsed time

A 为原始工作树和实际部署的控制节点策略。B 开启已有的广义双对象检索和 Fast 直接计算。C 缩小到计算器能识别的问题，单开已有的 Fast 直接计算。其余生成、推理和核验策略在 A–C 相同。D 基于 C 的检索，再改变证据写作、用途专属解码、逐声明核验与来源映射。E 只将 D 接到 Ollama 0.31.2 的 llama-server 及相应端点适配。F 与 D 共用相同源代码、原生引擎和生成/核验策略，启用已有的双方字段检索、具名证据筛选及比较相关性判断。G 将 F 的检索策略与 E 的备用运行时组合。D 的值反映整个策略组合。各因素的独立贡献未从这一组分离。各组依次运行，索引完成后，向该组实际使用的提供方发送相同的 16-token 上限预热请求，各模式数据库独立。每种配置只有一轮，毫秒级尾数差异含运行波动。

| Version | Mode | Qualified | Valid SSE | All P50, s | All P95, s | A/current P95 | Qualified P95, s | Qualified ≤1.8004 s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A 原版 | Fast | 11/30 | 20 | 120.577 | 180.017 | 1.0000× | 未取得 | 0 |
| A 原版 | Thinking | 0/30 | 30 | 180.017 | 180.050 | 1.0000× | 未取得 | 0 |
| A 原版 | 合并 | 11/60 | 50 | 180.009 | 180.042 | 1.0000× | 未取得 | 0 |
| B 广义双对象检索 | Fast | 18/30 | 22 | 120.691 | 180.011 | 1.0000× | 未取得 | 2 |
| B 广义双对象检索 | Thinking | 5/30 | 30 | 180.010 | 180.035 | 1.0001× | 未取得 | 0 |
| B 广义双对象检索 | 合并 | 23/60 | 52 | 148.795 | 180.029 | 1.0001× | 未取得 | 2 |
| C 选择性计算 | Fast | 14/30 | 19 | 120.506 | 180.018 | 1.0000× | 未取得 | 2 |
| C 选择性计算 | Thinking | 0/30 | 30 | 180.019 | 180.056 | 1.0000× | 未取得 | 0 |
| C 选择性计算 | 合并 | 14/60 | 49 | 180.007 | 180.042 | 1.0000× | 未取得 | 2 |
| D 证据驱动生成与核验 | Fast | 28/30 | 30 | 7.886 | 10.300 | 17.4772× | 未取得 | 2 |
| D 证据驱动生成与核验 | Thinking | 27/30 | 30 | 46.979 | 180.008 | 1.0002× | 未取得 | 0 |
| D 证据驱动生成与核验 | 合并 | 55/60 | 60 | 10.811 | 142.952 | 1.2595× | 未取得 | 2 |
| E 同策略，替代推理运行时 | Fast | 29/30 | 30 | 7.309 | 10.250 | 17.5622× | 11.599 | 2 |
| E 同策略，替代推理运行时 | Thinking | 27/30 | 30 | 49.953 | 119.502 | 1.5067× | 未取得 | 0 |
| E 同策略，替代推理运行时 | 合并 | 56/60 | 60 | 11.599 | 106.814 | 1.6856× | 未取得 | 2 |
| F 同原引擎，双对象证据覆盖 | Fast | 30/30 | 30 | 7.022 | 10.100 | 17.8240× | 10.100 | 2 |
| F 同原引擎，双对象证据覆盖 | Thinking | 27/30 | 30 | 42.830 | 165.327 | 1.0891× | 未取得 | 0 |
| F 同原引擎，双对象证据覆盖 | 合并 | 57/60 | 60 | 11.121 | 131.110 | 1.3732× | 141.063 | 2 |
| G 备用引擎与双对象证据覆盖 | Fast | 29/30 | 30 | 7.576 | 11.567 | 15.5635× | 11.831 | 2 |
| G 备用引擎与双对象证据覆盖 | Thinking | 27/30 | 30 | 44.145 | 102.636 | 1.7543× | 未取得 | 0 |
| G 备用引擎与双对象证据覆盖 | 合并 | 56/60 | 60 | 11.831 | 99.120 | 1.8164× | 未取得 | 2 |

## Paired quality and latency

逐题配对 A 与各个候选。最后一列先逐题求 A/current，再对双方均合格的样本取中位数。原版 Thinking 合格数为零，无法给出该模式的共同合格题速度比。完整题名及任何回退原因见逐题文件。

| Version | Mode | Newly qualified | Previously qualified, now failed | Qualified on both | Faster on both | Median paired speedup |
|---|---|---:|---:|---:|---:|---:|
| B 广义双对象检索 | fast | 9 | 2 | 9 | 4 | 0.653× |
| B 广义双对象检索 | thinking | 5 | 0 | 0 | 0 | — |
| C 选择性计算 | fast | 7 | 4 | 7 | 3 | 0.955× |
| C 选择性计算 | thinking | 0 | 0 | 0 | 0 | — |
| D 证据驱动生成与核验 | fast | 18 | 1 | 10 | 10 | 11.866× |
| D 证据驱动生成与核验 | thinking | 27 | 0 | 0 | 0 | — |
| E 同策略，替代推理运行时 | fast | 18 | 0 | 11 | 11 | 11.494× |
| E 同策略，替代推理运行时 | thinking | 27 | 0 | 0 | 0 | — |
| F 同原引擎，双对象证据覆盖 | fast | 19 | 0 | 11 | 11 | 10.269× |
| F 同原引擎，双对象证据覆盖 | thinking | 27 | 0 | 0 | 0 | — |
| G 备用引擎与双对象证据覆盖 | fast | 18 | 0 | 11 | 11 | 10.262× |
| G 备用引擎与双对象证据覆盖 | thinking | 27 | 0 | 0 | 0 | — |

- B Fast 丢失的原版合格题为 `readiness_holdout_comparison_english_boundary`、`readiness_holdout_runtime_advice`。
- C Fast 丢失的原版合格题为 `holdout_comparison_reverse`、`holdout_comparison_negative`、`readiness_holdout_prohibition`、`readiness_holdout_runtime_advice`。
- D Fast 丢失的原版合格题为 `comparison`。

两道风量比较都要求用同一单位比较记录值，又要求解释不同静压是否支持同工况比较。B/C 在来源、字段和条件齐全时各取证两次，生成调用为零，经原有发布检查。固定相同的两条 accept 证据，控制实验中关闭计算会进入一次模型生成，打开后零次，两者均经过一次发布检查。原版中文题因错误拒答也未进入生成，不能把它与 C 的时差归给少一次生成。

| Fast question | A | B | C | D | E | F | G |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 中文 | 1.944 s（refusal） | 0.297 s（合格） | 0.286 s（合格） | 0.309 s（合格） | 0.344 s（合格） | 0.300 s（合格） | 0.322 s（合格） |
| 英文 | 120.629 s（transport） | 0.390 s（合格） | 0.344 s（合格） | 0.270 s（合格） | 0.292 s（合格） | 0.238 s（合格） | 0.236 s（合格） |

## Provider and coverage ablations

D 与 E 的 Fast 30 道题获取的文档及排序逐题相同。E 多答对一道压力比较。D 与 F 使用原引擎，在双方测量数据齐备时筛选支持文档。表内逐题列出同一引擎或同一证据策略下的实测收益及回退。每种配置各测一轮。

| Paired versions | Mode | Recovered cases | Lost cases | All-P95 speedup |
|---|---|---|---|---:|
| D → E | fast | `comparison` | 无 | 1.005× |
| D → E | thinking | `holdout_implicit_missing`、`holdout_partial` | `multi_claim`、`details` | 1.506× |
| D → F | fast | `comparison`、`holdout_comparison_equal` | 无 | 1.020× |
| D → F | thinking | 无 | 无 | 1.089× |
| E → G | fast | `holdout_comparison_equal` | `multi_claim` | 0.886× |
| E → G | thinking | `details` | `holdout_implicit_missing` | 1.164× |
| F → G | fast | 无 | `multi_claim` | 0.873× |
| F → G | thinking | `holdout_partial` | `multi_claim` | 1.611× |

## Where the time went

原版交付了有实质正文的 13 个 Fast 请求。在这些请求中，客户端总耗时中位数为 72.113 秒，生成阶段中位数为 71.194 秒。每题先取生成占比再取中位数为 99.8%。生成计时含提供方等待和解码。表中每格为有回执记录的启动次数 / 超时次数。一题可有多次启动，缺少回执的流错误没有补零。Thinking 异步核验区间可能重叠，两次分项相加不能当作端到端时间。

| Version | Mode | Cost receipts | Retrieval | Generation | Judge |
|---|---|---:|---:|---:|---:|
| A 原版 | fast | 20/30 | 42 / 0 | 17 / 4 | — |
| A 原版 | thinking | 30/30 | 31 / 0 | 40 / 18 | 25 / 21 |
| B 广义双对象检索 | fast | 22/30 | 31 / 0 | 20 / 2 | — |
| B 广义双对象检索 | thinking | 30/30 | 31 / 0 | 42 / 17 | 15 / 9 |
| C 选择性计算 | fast | 19/30 | 25 / 0 | 17 / 4 | — |
| C 选择性计算 | thinking | 30/30 | 31 / 0 | 45 / 22 | 17 / 15 |
| D 证据驱动生成与核验 | fast | 30/30 | 40 / 0 | 28 / 0 | — |
| D 证据驱动生成与核验 | thinking | 30/30 | 35 / 0 | 26 / 0 | 233 / 3 |
| E 同策略，替代推理运行时 | fast | 30/30 | 40 / 0 | 28 / 0 | — |
| E 同策略，替代推理运行时 | thinking | 30/30 | 34 / 0 | 28 / 0 | 286 / 0 |
| F 同原引擎，双对象证据覆盖 | fast | 30/30 | 43 / 0 | 28 / 0 | — |
| F 同原引擎，双对象证据覆盖 | thinking | 30/30 | 35 / 0 | 26 / 0 | 236 / 0 |
| G 备用引擎与双对象证据覆盖 | fast | 30/30 | 43 / 0 | 28 / 0 | — |
| G 备用引擎与双对象证据覆盖 | thinking | 30/30 | 33 / 0 | 27 / 0 | 290 / 0 |

## Retrieval and evidence

- 对可完整解析的比较，按“对象 + 属性”分别取证，保留资料中缺失字段的明示证据。把单纯的“列出数值”留给回答阶段。额外来源、版本、保修和其它事实义务仍参与普通规划。当前源码对 reference voltages / 参考电压与真正来源指令分别做回归。C 的冻结副本与当前源码在正式 30 题、三种策略、三档 top-k 共 270 组的计划字段完全一致。随后合并的同步/异步检索生命周期与 C 经 68 组固定时钟结果和事件次序差分。D、E、F、G 共用本阶段的检索实现。
- 本地 BM25 由全库重新计词改为写入时建立倒排词频，查询只累加命中项。280 篇公开材料、64 问各 5 轮，P95 从 3.084 ms 降到 1.362 ms（2.26 倍），命中顺序与浮点分数相同。4096 篇合成库上的稀有词为 15.106 → 0.225 ms，常见词为 16.013 → 13.702 ms。公开材料索引的 Python 留存分配增加 6.7%，4096 篇时增加 12.9%。正式请求走 Milvus 原生稀疏通道，端到端收益不能归于这个本地后备索引。
- 证据装包只渲染当前候选，沿用原编号和字符预算，超额仍试子证据。20 组真实回答各三段来源，打包 CPU 从 26.20 µs 降到 5.81 µs（4.51 倍）。单独对 280 篇材料估算 token 的批耗时从 2.843 ms 降至 0.130 ms（21.83 倍）。1,054 组和另一组独立的 577 个预算边界对照保留相同提示、来源和字段。性能数字的边界分别止于装包、估算器。
- Adaptive-RAG 与 METIS 按问题调整检索与生成成本。METIS 报告 1.64–2.54 倍生成延迟改善。这里验证了按已取证据选择计算或生成，以及重复上下文处理的成本。TurboRAG 的平均 8.6 倍为首 token 指标。本项目的计时终点包括完整答案与发布检查。[Adaptive-RAG](https://aclanthology.org/2024.naacl-long.389/) · [METIS](https://arxiv.org/abs/2412.10543) · [TurboRAG](https://aclanthology.org/2025.emnlp-main.334/) · [研究及设计](design.md#research-and-lexical-retrieval)

## Inference engine

原版运行时为 Ollama 0.24.0-format-backport，E 使用 0.31.2 自带的 llama-server。相同的 9B Q4_K_M 原始模型清单前后都是 `6488c96fa5faab64bb65cbd30d4289e20e6130ef535a93ef9a49f42eda893ea7`。E 核对 34/34 层装入同一 GPU、4 个客户端并发、有效 1 个执行槽、每槽 4096 token。原版和 E 的 `/api/ps` 分别报告 8,649,499,264 与 5,641,055,763 字节全部驻留显存。两套运行时的分配口径可能不同。由于 runner、其内部调度和采样实现同时变化，本次只评估整套本地提供方。

固定四条取自真实 RAG 的问题与完整证据提示，原生端点关思考，temperature=0、输出最多 160 token，各串行一次再并发一次。旧版并发四条依序返回 0.499、3.817、1.794、2.640 秒，0.31.2 返回 0.953、3.760、2.454、1.725 秒。两边的输出分别为 22/105/111/71 与 63/115/59/59 token，同一输入也可能输出不同长度。原版单条开思考耗时 1.718 秒且触及 160-token 上限。模型单次调用与整题中的检索、生成、逐声明核验和等待分别计量。[Ollama 原生计时定义](https://docs.ollama.com/api/chat)

0.31.2 测通回答、SSE 完整终态、严格 JSON、工具调用 ID 和工具回传后最终作答。通过 OpenAI 入口设置 `max_tokens=2` 时实际截到两个 token。仅发 `max_completion_tokens=2` 时未生效。已将原 Ollama 专用上限序列化用于显式配置的备用本地端点，并区分默认、备用 Ollama 与独立 llama.cpp 的裁决缓存。原部署配置继续工作。启用备用实例时设置 `LLM_INFERENCE_ENGINE=ollama` 及 `OPENAI_BASE_URL=http://127.0.0.1:<port>/v1`。两种运行时的实际验收均通过正常的 RAG HTTP 入口。

独立 llama.cpp b12864 加载原 GGUF 在 mRoPE 段数处停止。按上游转换器补零后又缺少 `blk.0.ssm_dt.bias`。第二次仅对隔离副本更改元数据，883 个张量字节相同。Qwen 的线性注意力还涉及 V 头排列，继续猜测字段不能建立等权重对照。vLLM 和 SGLang 是由模型作者支持的候选，vLLM 的 GGUF 插件处于实验阶段。两者均没有本机此权重下的正式数字。[llama.cpp 固定版本](https://github.com/ggml-org/llama.cpp/blob/b12864/conversion/qwen.py) · [vLLM GGUF](https://docs.vllm.ai/en/latest/features/quantization/gguf/) · [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)

## Source reduction

原版 180 个、当前 181 个前后端业务文件，按同一源码范围统计非空行，从 **39,205** 到 **38,931**，净减 **274** 行（0.70%）。距 **19,602** 的目标尚差 **19,329** 行。生成技能减 125 行、检索技能减 76 行、共享检索工作流减 108 行。新增的证据规则和实际索引逻辑已计入净值。原版重复出现的连续八个非空行，扣掉首次出现后合并覆盖 1,070 行。这里只识别显式相同的文本，不能推断其它架构重写能删多少。

## Verification

- 后端单元、进程内 E2E 与性能矩阵通过 **2,835 项**，另有 **6 项**真实后端标记按默认配置跳过。命令为 `uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q`。加备用端点和计时入口后，相关两个测试文件单跑 100 项全部通过。原生身份版本、原生 2-token 上限和错误端点分别有回归。
- 用实际 Ollama 单独启用全部 6 项标记检查。首轮 5 项通过，另一项对“原文 60 秒、答成 250 秒”的样本把未支持声明比例的方向写反。产品给出 faithfulness=0、hallucination_score=1，按原指标定义将测试预期改为 1.0 后，`OLLAMA_FULL_TESTS=1 uv run --frozen --no-sync python -m pytest tests/e2e/test_flywheel_real_judge.py::test_real_judge_faithfulness_on_unsupported_answer -q` 复跑通过。首次运行另有既存的 LangGraph 协程和依赖告警。
- 前端普通路径 Vite 构建及 32 项 Playwright、Nginx `/rag/` 前缀构建及 1 项 Playwright 均通过。测试采用隔离的开发回环服务和仓库 UI 测试替身。正式 420 个回答采用真实模型、真实 API 和 SSE。
- 另从当前源码的常规 `scripts/run_acceptance.py --ollama-origin` 启动一题冷应用验收。版本 0.31.2、实际模型客户端匹配、真实加载摘要、正文、引用及自动质量检查均通过。此接口冒烟独立于 7 组正式结果。

## Reusing the candidate settings

D 与 E 的 RAG 配置采用下列现有开关。F 在原引擎上另加第二段中的三个开关。G 在备用引擎上启用相同的全部开关。运行实例使用各自的应用数据和本机模型，产品默认配置没有自动改写。

```bash
export CONTROL_LLM_NO_THINK_ENABLED=true FAST_LLM_NO_THINK_ENABLED=true
export FAST_CITATION_PROMPT_ENABLED=true FAST_QUERY_REREAD_ENABLED=true
export FAST_EVIDENCE_LED_ANSWER_ENABLED=true FAST_COMPARISON_PLAN_ENABLED=true
export DEEP_EVIDENCE_LED_GENERATION_ENABLED=true DEEP_COMPARISON_PLAN_ENABLED=true
export JUDGE_LLM_NO_THINK_ENABLED=true JUDGE_TOKEN_LIMIT_COMPAT_ENABLED=true
export GROUNDING_SOURCE_CONTEXT_ENABLED=true GROUNDING_SOURCE_MAPPING_ENABLED=true
export JUDGE_SINGLE_CONTRACT_ENABLED=true
```

```bash
export RETRIEVAL_TYPED_COMPARISON_ENABLED=true RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED=true
export GRADE_SUPPORTED_COMPARISON_ENABLED=true
```

## Reproduction

1. `validation/evidence.zip` 内各方案目录分别有 Fast/Thinking 的全部 30 条请求原文、答案、引用、耗时、服务成本与逐题判定。另有同机模型及代码身份、微基准、独立差分、每个版本的启动脚本和相对于 `53bbbf0` 的业务源码补丁。原始凭据及运行数据库不随包分发。
2. 只核算表格时，解压后执行 `python reproduce/summary.py /absolute/path/to/evidence.zip`。这个计算只需要 Python 标准库。
3. 同机重新测速时，从 `53bbbf0` 分别创建干净 worktree 并应用包内相应 `reproduce/<version>.patch`。在每个 worktree 根目录，以原项目已同步的 venv 启动包内独立驱动，并把新的空闲输出路径作为第一个参数。驱动从原项目路径解析相同本地权重和启动参数。以仓库实际路径为例，`UV_PROJECT_ENVIRONMENT=/home/outsiderzz/Projects/RAG/.venv PYTHON_DOTENV_DISABLED=1 uv run --frozen --no-sync python -u /absolute/path/to/reproduce/selective.py /tmp/rag-selective-new`。为使脚本以文件形式启动也能导入当前检出，先设 `export PYTHONPATH="$PWD"`。正常入口为 `/api/chat/stream`。各版本应串行测量，输出路径须尚不存在。
4. 当前常规 `scripts/run_acceptance.py` 可用 `--ollama-origin http://127.0.0.1:<port>` 指定本地备用 Ollama，应用请求、16-token 控制实验预热、标签、版本和在载模型都跟随该地址，并检查实际模型客户端指向一致。精确复现冻结的 E/G 请使用包内驱动。E/G 需在隔离端口运行 Ollama 0.31.2，并用相同的模型文件。为该实例设 `OLLAMA_MODELS=<模型目录>`、`OLLAMA_NUM_PARALLEL=4`、`OLLAMA_CONTEXT_LENGTH=4096` 以及 `OLLAMA_HOST=127.0.0.1:<port>`。启动驱动前设 `QUALIFIED_ALTERNATE_OLLAMA_ORIGIN=http://127.0.0.1:<port>`。逐题来源、加载状态和模型身份均取自该实例。
5. 重跑本地稀疏检索对照可用 `uv run --frozen --no-sync python tests/perf/benchmark_bm25_postings.py --baseline /path/to/original --output /tmp/bm25-results.json`。原版须是该任务起始工作树。
