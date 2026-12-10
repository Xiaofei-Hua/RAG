# Thinking attribute validation

2026-12-10，WSL2 Ubuntu 24.04，单张 RTX 5070 Ti 16 GB，Qwen3.5:9b。对照 `9bb8190f`，修复 `57a87c03`。用户确认保守核对、保留原补检机会。通过本地有界与个人自适应合成资格的 Thinking 首轮，在单个完整原件的同对象、同单位、尾词相同但修饰语不同的短量值问句上，用已有的一次生成判定完整含义。明确同义才回引原句。无法确认时标记拒答、置信度未知并引用核对过的原件。

## Transfer

[原 12 题和额外 13 题](holdout.json)按原件分库。每组用独立的隔离进程与 Milvus Lite 重建相同配置的索引，BGE-M3 双路召回和 bge-reranker-v2-m3，预热模型后串行 HTTP/SSE。额外问法在实现前固定。[逐题回答、来源与请求成本](transfer.jsonl)保留自动判定，正文去除统一提示页脚，另逐题复核。复核要求值、条件、主体和引用正确。错字段需明确缺项或拒答，单独复述邻近字段算错。允许数值与单位之间有空格。检索终态无可引用来源时接受安全拒答。

| Set | Automatic before / after | Reviewed before / after | Model calls | Retrievals | Rewrites |
|---|---:|---:|---:|---:|---:|
| Rental + venue | 7/12 → 9/12 | 11/12 → 12/12 | 58 → 58 | 35 → 35 | 7 → 7 |
| Extra questions | 7/13 → 11/13 | 11/13 → 13/13 | 53 → 53 | 21 → 21 | 4 → 4 |

[上次冻结样本](../thinking-retrieval-progress/additional-samples.jsonl)复核为 10/12。本次重跑旧版时，免费试用题有一次已说明证据不足，退换题仍误用 6 周。旧版完整生成温度为 0.7，单次结果有波动。新版本的免费试用、退换、试用和免费寄存均明确缺证并引用原件。租赁与租用、成年人和成人两组同义仍可回答。三种期限同时列出时，试用、退换、租用仍依次为 2、1、6 周。两组逐题来源顺序和模型、检索、改写次数保持一致。自动规则将部分空格写法判错，预算拒绝某次核验时则保留未知。

首批原 12 题的完整 P50/P95 从 3,908/6,734 到 4,745/20,294 ms。最长请求是续租上限，原问经过两次改写和 10 次模型操作，未触发新判定。另起进程复测出借组时该题为 6,335 ms。额外 13 题的完整 P50/P95 从 5,721/11,239 到 5,154/8,007 ms。两次测量时段与 GPU 负载不同，首批数据完整保留。

## Independent repetitions

[4 轮独立实库结果](independent.jsonl)只取每次启动后的两个首次请求，逐项确认没有应用缓存命中。旧版 2/8 正确，5 次把租用期限移作其他期限，1 次只复述租期。修复后 8/8 明确指出所问期限无法确认，引用出借须知，`refused=true`、`confidence=null`。两版每题均为 3 次模型调用、1 次检索、0 次改写。

7 对完整请求变快。完整 P50 从 2,948 到 2,375 ms，P95 从 5,176 到 5,788 ms。首段 P50/P95 从 2,942/5,168 到 2,368/5,778 ms。8 次样本的最近秩 P95 就是最大值，包含首个请求加载开销。分开启动服务无法控制背景作业，下面另外比较同进程交替计时与实库换序复测。

## Paired generation

[固定召回测试](../../../tests/integration/run_main_latency.py)关闭模型回答缓存，在进程内跑真实 Qwen、意图、核验、生成、输出检查、SSE 与会话保存。使用[固定三句原文和问题](../../../tests/fixtures/attribute_choice.json)，逐题交换开关先后顺序，共四轮，每个配置预热一次。只切换 `LOCAL_RAG_SINGLE_PASSAGE`。三句原文无法通过旧的单句规则，故关闭组走旧完整合成。首段按首个非空 ASGI 正文事件计，完整耗时计到请求返回，分位数取最近秩。每次请求实测均为 3 个模型请求、1 次检索和 0 次改写。[全部 24 次测量](paired.jsonl)

| Set | Selection | Correct | First P50 / P95 ms | Full P50 / P95 ms |
|---|---|---:|---:|---:|
| Missing | Off | 2/8 | 3415 / 3871 | 3421 / 3877 |
| Missing | On | 8/8 | 2362 / 2487 | 2367 / 2494 |
| Alias | Off | 4/4 | 3451 / 3536 | 3455 / 3540 |
| Alias | On | 4/4 | 2381 / 2496 | 2386 / 2502 |

缺项的 P50 下降 30.8%，P95 下降 35.7%。12 对请求均更快。样本少且含重复问题，固定召回没有计算真实索引延迟。测量时有其他 GPU 作业，交替次序有助降低时段差异，不能据此推断全量题集或线上部署有同等加速。

## Full service

[正式 30 题](../rag-readiness-foundations/validation/formal-corpus-v1.json)使用 38 份文档，并发 4。[逐题对照](formal.jsonl)包括修复前、修复后及紧接着复跑的旧版 `base_repeat`。三次均完成 30/30，自动通过 28/30。每题的判定、来源顺序、模型调用、检索和改写数都相同。每次共计 92 次模型调用、48 次检索和 4 次改写，52 段引用均能在相应原件中找到。26 道可答题没有误拒，4 道缺证题均未编造所问值。岚桥防护等级题有一次相关性核验被预算拒绝，自动记未知。Harbor 保修题的英文缺项措辞未命中中文规则。复核这两题的正文和引用均符合原件，保留自动结果。

| Run | First P50 / P95 ms | Full P50 / P95 ms | Batch wall ms |
|---|---:|---:|---:|
| Baseline | 14577 / 26253 | 14584 / 26263 | 134836 |
| Candidate | 14011 / 24989 | 14019 / 24998 | 125106 |
| Baseline repeat | 14373 / 24588 | 14387 / 24597 | 125782 |

候选版完整 P95 落在两次旧版之间，比紧邻旧版高 401 ms，整批耗时低 676 ms。回放基准检查点中 30 道题的首轮检索上下文，均未触发新判定。对这些上下文执行入口检查，7 组各遍历 2,000 轮，每题约 0.8 微秒。正式集只验证未命中时的开销和回答质量，不能将全批耗时差归因于新策略。

## Rental crossover

[出借组实库复测](rental-repeats.jsonl)先记录一次单独的新版本复测 `candidate_repeat`。随后按旧、新、新、旧连续启动四个进程，分别独立建库，每次跑同一组 7 题。每版逐题的来源和调用数相同。下表只统计这四个进程。

| Set | Reviewed before / after | Calls before / after | Full P50 before / after ms | Full P95 before / after ms |
|---|---:|---:|---:|---:|
| Trial and return | 0/4 → 4/4 | 12 → 12 | 3468 → 2302 | 3936 → 3121 |
| All seven, twice | 10/14 → 13/14 | 74 → 74 | 4587 → 4657 | 6701 → 13912 |

整组尾延迟出现上升。最慢的是第二次新版本中的续租题，生成前 agent 模型累计 6,853 ms，另三轮为 2,599 至 2,682 ms。生成耗时 4,197 ms，另三轮为 1,574 至 1,881 ms。整体差异不能完全归因于某一个后台作业。两道目标题均较快，真实服务与固定召回未发现可归因于新判定的性能回退。共享设备上的其他请求仍有明显波动，不能保证每轮 P95 都下降。

换序实验的第一次新版本运行中，最长续租期限有一次被误答为 6 周。该题已改写两次，第三次核验被预算拒绝，旧完整合成仍可能错配。重放七个出借库的 49 个生成前检查点，分别在两版执行 `GenerateSkill._generate_steps`，从对应库加载发布信息，截取发给本地模型的 JSON 正文或直接终态。仅免费试用和退换的 14 次请求发生改变。其余 35 次中，14 次模型请求与 21 次直接终态相同。

将相同的续租题生成请求发给本地 Qwen，保留温度 0.7，每对只固定相同的 `seed`，从 0 至 11 逐对交换先后。[12 对单次生成](renewal.jsonl)中两版都是 9/12，错误都出现在 0、5、11。种子为 6 的一对有一个字的措辞差异。此处仅诊断多轮合成的采样波动。当前修复保留用户确认的补检和改写路径，尚未解决多轮后的这类误答。后续的[补检后验证](../thinking-rewrite-support/validation.md)单独复测同一组种子、明确可答题和第三轮才命中的反例。

## Regression checks

- 两份[独立评审](review/tracking.md)的设计问题均已固化回归。首次旧代码 41 项失败，含尚未实现的判定入口以及历史夹具逆序读取的断言错误。修正历史读取后，第一版定向 102 项通过，但实库首次仍为 0/2。父子段虽相同，前置选择器仍将展开记录排除。用真实父子结构和尾文中文数值新增 6 项失败回归，修复后 110 项通过。
- 新增非法和截断判词。首次全量测试中 SDK 比本地解析器更早抛出 `LengthFinishReasonError`，1 项失败。定向复现后按 SDK 行为精确断言，仍要求只调用一次。最终定向 112 项、全量 3,969 项、另跑的 6 项真实 Ollama 用例全部通过。计入分支的总体覆盖率为 86%。6 个 Python 文件通过 Ruff 检查和格式检查。
- 第一次额外语料测量因 Qwen 仅部分驻留 GPU，出现调用超时，中止该批次。等无活动连接后重载本次测试模型，再核实 GPU 驻留和调用记录。表中只比较完整运行。未改 UI、答案评分器或候选预算。Fast 和 API-only 不进入新判定。
- 首批计时中，三道题跨轮并未交换单题的开关顺序。回归先出现 1 项失败，在 `3bfc8119` 修正轮次与题号计算后，3 项离线检查和 1 项真实计时通过。保留[首批测量](paired-initial.jsonl)，缺项 P50/P95 从 3,050/4,071 到 2,342/2,599 ms。固定召回表中使用修正后复测。

## Reproduction

按[前一轮验收环境](../thinking-retrieval-progress/validation.md#reproduction)准备本地模型、开发和基准依赖。用新目录保存结果。在两个检出版本中分别执行前述验收文档的 `bench.measure_scenario` 示例，保留 `ARM=true`，原 30 题并发 4。迁移集将 dataset 换成这里的 `holdout.json` 中相应分组，并发改为 1。对照版也从候选目录读取同一份题集。独立重复仅选择 rental 组的 missing-1 和 missing-5，每轮独立启动服务。固定召回的开关实验在修复版执行。

```bash
export PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1
export EMBEDDING_PROVIDER=local OPENAI_BASE_URL=http://127.0.0.1:11434/v1
export LLM_MODEL=qwen3.5:9b OLLAMA_FULL_TESTS=1 LOCAL_RAG_POLICY=auto RAG_ARCHITECTURE=personal
RAG_PROBE_HOLDOUT=attributes RAG_PROBE_ROUNDS=4 RAG_PROBE_RESULTS=/tmp/attribute-pairs.json \
  uv run --frozen --no-sync python -m pytest -q tests/integration/run_main_latency.py
uv run --frozen --no-sync python -m pytest -q -m requires_ollama \
  tests/unit/test_checkpoint_serde_compat.py tests/unit/test_skills.py tests/e2e/test_flywheel_real_judge.py
```

在新 shell 运行离线回归。

```bash
export PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false
uv run --frozen --no-sync coverage run --branch -m pytest -q --tb=line \
  tests/unit tests/perf tests/e2e tests/integration/test_document_manifest_milvus.py \
  -m "not requires_ollama and not requires_backend"
uv run --frozen --no-sync coverage report --fail-under=60
```
