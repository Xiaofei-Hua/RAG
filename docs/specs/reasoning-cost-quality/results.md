# Reasoning Cost and Multi-hop Quality

## Outcome

完成三类确定性证据丢失修复，均已提交并通过独立评审。公开基准显示局部质量改善，但**降低调用成本同时维持质量与延迟的推广门槛仍未通过**。`RAG_DIRECT_RETRIEVAL_ENABLED`、`RETRIEVAL_COMPARISON_FACETS_ENABLED` 继续默认关闭。focused 提示候选在真实控制题失败后已移除，未启动G，默认general保持原样。

| Repair | Why it matters | Commit |
|---|---|---|
| Scoped facet evidence survives relative filtering | 不同子问题的强证据不再被混合min-max误删；原绝对门槛仍执行 | `2504ce3` |
| Bounded adjacent plaintext paragraphs | 小TXT标题与事实保留同一父段，避免只检索到人名却取不到日期；同280文档从565片段变为286片段 | `cbd51e5` |
| Best known scoring provenance when merging facets | 同一正文先以低分命中、后以高分命中时，保留正确评分来源及独立方面支持，避免旧低分误触绝对门槛 | `8a283af` |

TXT修复作用于新摄入/重建的索引，本轮只重建隔离评测库。没有部署或重建业务库。性能实验开关保留可复现代码，但不因局部改善默认启用。

## Protocol

2026-10-24，本机Qwen3:14b / BGE-M3 / bge-reranker-v2-m3，RTX5070Ti16GB。既有64题公开bundle中预先固定24 development：18 HotpotQA（9 bridge/9 comparison）、3 CMRC2018、1可答+2不可答SQuAD2；全280文档入库，SQuAD原段落范围不变。温度0、HTTP JSON全响应、并发4、180秒请求预算。grounding batch=1、每回答最多16条、逐条并发2均不变；grade与输出检查不变，未知不填0、不算通过。

每变体使用独立进程/数据库/应用缓存及git archive源码快照，共享Ollama。runner在计时前做同一模型预热。CPU组只将同一重排模型改在CPU运行，未改部署配置；A-CPU与E/F使用同设备才能比较。A-CPU实际源码为`aab4391`，其归档外层git_commit字段可能是当前分支，canonical报告单列source_snapshot_commit，隔离环境覆盖shim见`validation/cpu-protocol.json`。

A-GPU期间有短定向测试，C末尾有2秒红测试；后续D/E/A-CPU/F计时中没有测试或额外模型调用。真实intent控制在C摄入期完成，未与QA计时重叠。focused控制在F结束后进行，与测试矩阵可并行，其耗时不作性能比较。所有失败运行完整保存，没有换题、补0或只挑成功题报告。共享服务波动明显，以下是单轮诊断，不能推断统计显著性或官方排行榜成绩。

## Public benchmark results

HTTP尝试数由实际httpx.send前采集，包含重试；它不等于服务端完成量或token成本。P50/P95使用全部24题，包括180秒未完成请求。

| Variant | Configuration | Scored / planned | Unknown | P50 s | P95 s | HTTP attempts | Logical model operations |
|---|---|---:|---:|---:|---:|---:|---:|
| A-GPU | Baseline aab4391 | 20/24 | 4 | 136.67 | 180.02 | 186 | 187 |
| B-GPU | Direct dispatch only | 24/24 | 0 | 108.05 | 149.13 | 159 | 159 |
| C-GPU | B + natural comparison facets | 15/24 | 9 | 132.83 | 180.03 | 120 | 108 |
| D-GPU | C + scoped relative-filter repair | 8/24 | 16 | 180.02 | 180.03 | 109 | 97 |
| A-CPU | Same baseline, CPU reranker | 21/24 | 3 | 121.36 | 180.02 | 180 | 180 |
| E-CPU | D + plaintext repair, CPU reranker | 22/24 | 2 | 123.49 | 180.02 | 166 | 166 |
| F-CPU | E + scoring-provenance repair | 22/24 | 2 | 120.21 | 180.02 | 170 | 170 |

B-GPU比A-GPU少14.5% HTTP尝试，但共同可评分20题F1从0.17846降至0.16217；Woolf、Chrysalis、Teru、可答Huguenot题从正确回答退为未答/拒答，并新增无据输出。不能单独启用。C/D较低调用数主要受未完成请求影响，不算优化收益。

A-CPU→F-CPU：HTTP尝试180→170（−5.56%），P50只改善0.94%，未达预设10%目标。共同可评分19题原始F1为0.16699→0.16849；其中17题可比较的**文件级**证据recall为76.47%→88.24%。不能将文件召回等同于正文事实完整或答案正确。两个baseline-known→candidate-unknown仍为Bismarck与Aaberg；总unknown少1不能抵消这两项新增不可用。

## Claim verification and manual review

| Variant | Answers with grounding / 24 | Judged / total claims | Unknown claims | Unreported answers |
|---|---:|---:|---:|---:|
| A-CPU | 18 | 65/66 | 1 | 6 |
| E-CPU | 19 | 81/82 | 1 | 5 |
| F-CPU | 20 | 83/84 | 1 | 4 |

未报告assessment的回答不算100%覆盖；失败请求中发出的judge调用也不能算已发表回答完成核验。F的agent HTTP次数25→6（相对A-CPU），judge HTTP次数83→88，说明净调用收益受到更完整回答及重试成本抵消。不能宣称每条核验变快，也没有减少核验上限或跳过流程。

独立人工审查逐题读取实际generation输入、原始文档与发布答案，见`manual-ab-review.json`、`manual-e-review.json`、`manual-cpu-baseline-review.json`、`manual-f-review.json`：

- F的Woolf题恢复两侧出生日期和正确先后结论，4条声明全部核验；E在同题因facet_gap拒答。受控重叠命中回归与真实结果共同支持评分来源修复。
- F的Chrysalis、Teru可正确回答，纽约题恢复中间桥接证据，E的宾州猜测消失。单次输出变化不能全部归因于某一个代码因素。
- F仍有可答Huguenot题错误拒答、Bismarck/Aaberg超时、Sheridan资料外经度、Disney无据集团归属，以及Jon Hume题额外断言Kele未参与Evermore。
- Professor题的字面条件可被多个人满足，gold依赖“扮演教授”的隐含解释，人工标歧义；Sudan的years/decades限定未解决。

人工主答案口径A-CPU=13 correct/9 unknown/1 unsupported/1 ambiguous，F=17/4/2/1；“correct”仍可能带有另列的无据附带说法，**不能用净正确数增加抵消逐题退步，也不能当完整grounded通过率**。API的scored只表示可评分，不代表答对。两实验开关保持关闭。

## Rejected focused-answer experiment

为减少未问背景带来的生成与核验调用，尝试保留原agent查询改写、只聚焦必要答案/证据链的可选profile。真实详细请求控制先于G运行：

1. v1虽保留6个已要求事实，却编造设备敏感性、材料、降温和效率等可能原因。关键词全出现不代表质量通过。
2. v2明确禁止上述猜测后，仍在末段把差异归因于资料未给的设备设计要求；桥接控制通过不能抵消比较控制失败。

按预先声明的止损规则停止候选，不启动G、不继续第三版。候选profile、CLI参数与临时测试均已移除，只保留两轮原始prompt/输入/输出及独立裁决。控制是generation-only，不等同于证明最终在线护栏漏放。

## Validation and decision

最终业务代码/测试为`8a283af`，完整矩阵：

```bash
PATH=/home/outsiderzz/.local/bin:$PATH PYTHON_DOTENV_DISABLED=1 uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ tests/integration/test_document_manifest_milvus.py -q -rs
```

**1971 passed，6 skipped，3 warnings，137.46秒。** 6项skip为显式真实Ollama opt-in；warning为SWIG/jieba既有依赖弃用，退出另有SWIG warning。新Python改动ruff通过。

红绿证据：直接派发与真实默认工具集54项；逗号歧义红1→23通过；强方面相对筛选红2→67通过；TXT为5个helper缺失红+1个真实title-only上传检索红→52通过；重叠facet来源红9→54通过，新增stale-grade测试包含在最终完整矩阵。focused候选曾5语义红→41定向通过及1976全矩阵，但真实控制失败后已撤回，这1976不是最终交付矩阵。

10项实际intent控制：6个计算/换算/混合需求均retrieval_only=false，4个纯检索/比较/桥接均true；只证明这些样本，不证明未知需求零误路由。

原有16 validation与反序重复仅在开发质量/速度门槛通过后执行；本轮候选已失败，未继续使用验证集或将其称新盲测。三类证据处理缺陷已修复；整体成本和质量联合目标尚未达到。下一阶段重点应是把检索查询改写能力保留在更少的规划调用中，以及改进来源约束的实际判定，继续使用同题/同预算的逐项质量门槛。
