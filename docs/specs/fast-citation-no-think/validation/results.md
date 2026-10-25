# Results

## Decision

**默认不启用。** 引用提示修复在本轮受控开发集上有效，但比较完整性出现可重复退步，未达到用户要求的无质量退步门槛。`FAST_CITATION_PROMPT_ENABLED=false`与`FAST_LLM_NO_THINK_ENABLED=false`保持；P/C/T仍关闭，第3、4步继续暂缓。没有改业务.env、部署或推送。

## Implementation

Fast专用profile规则明确事实与信息缺口的正文引用、原文限定和建议语气；sync/async/SSE共用构造入口，仍只执行一次生成，不加修复调用、不缩减上下文/输出预算。另修复Fast来源段把合法`[证据N]`误判为文件名的问题，越界编号不放行，Thinking默认检查保持。PII与完整受检正文发布保留，未执行语义judge的`None/degraded`不变。

规格、独立设计评审、红测试先于实现；记录见[design](../design.md)、[critic](../review/critic.md)、[defender](../review/defender.md)、[tracking](../review/tracking.md)、[test evidence](test-evidence.md)。

## Experiment Scope

固定本地Qwen3:14b、Ollama 0.24.0、RTX 5070 Ti 16 GB、BGE-M3/reranker、temperature=0；全部旧/新策略均带本轮Fast合法编号检查修复。A表示旧提示/推理参数，不是逐字节旧提交。四臂A/N/P/F分别为旧策略、仅无思考、仅新提示、组合。两版pilot各24次；v2失败后按独立批准的诊断分支，用原6题单/四并发各3对AF/FA/AF，共72次；总计120次实际HTTP生成。

每臂/并发独立进程、存储、索引、会话及应用首轮缓存，相同短预热，测量串行。实际请求均为模型qwen3:14b、temperature=0、max_completion_tokens=4096，无额外max_tokens；只有N/F包含reasoning_effort=none。P/F有新引用规则，其余因子固定关闭。所有120次均成功并有受检正文，每次1次generate；没有请求重试或引用修复轮次；没有减少物理模型调用次数。实际总token及隐藏思考token未记录，不从耗时倒推token节省。保留N/F运行器退出码1：它来自旧关键词评分，并非HTTP失败。

**12题/144次推广实验未运行，6条留出题未调用。** 没有用开发集诊断替代留出验收。

## Quality

主Agent与独立critic/defender按实际来源逐题审阅；这不是外部真人盲评，也不是模型judge得分。原关键词结果保持不变。

| Diagnostic dimension | A (36) | F (36) |
|---|---:|---:|
| 已陈述事实与数值正确 | 36/36 | 36/36 |
| 运行周期、单位、否定、日期等限定 | 36/36 | 36/36 |
| 正文引用定位及支持 | 36/36 | 36/36 |
| 回答完整性含明确比较结论 | 36/36 | **30/36** |
| 缺价拒答语义 | 6/6 | 6/6 |
| 原关键词质量评分 | 36/36 | 30/36 |

F在三轮×两并发的6个comparison中均只列晨星1.8 MPa[证据2]、暮云2.4 MPa[证据1]，遗漏“暮云更高”；对应A均明确给出。其他五类问题每类6/6完整通过，全部36条F引用指向实际相关来源，六次缺价拒答均带[证据1]。原关键词的6个失败却全部是unanswerable措辞假阴性，与语义失败不是同一组；不能把二者相同计数当成评分正确。

v1组合恢复了缺价引用，却漏掉“每运行120小时”的“运行”，因此启用唯一一次通用提示修订；v2保留了运行基准，但仍漏比较结论。复核补记：v1的N/P/F比较题也无明确结论，首次评审未指出该点，原评审与原输出均保留，不再表述为v1其余五题全部满足完整性。v2 P另将更换周期擅加为“每运行360小时”，因此只开新提示也没有通过完整质量门槛。

## Latency

指标为客户端收到首个非空**受检正文**的等待，并非上游首token；本次仍在完整生成和检查后一次发布。分位数沿现有nearest-rank计算，各臂各并发合并18次。

| Concurrency | A P50 / P95 (s) | F P50 / P95 (s) | P50 reduction |
|---|---:|---:|---:|
| 1 | 4.961 / 6.422 | 0.834 / 3.297 | 83.2% |
| 4 | 16.027 / 20.966 | 3.788 / 6.577 | 76.4% |

| Round / order | Concurrency | A P50 / P95 (s) | F P50 / P95 (s) |
|---|---:|---:|---:|
| 1 / AF | 1 | 4.961 / 6.383 | 0.773 / 3.168 |
| 1 / AF | 4 | 16.027 / 19.556 | 3.725 / 6.179 |
| 2 / FA | 1 | 4.886 / 6.394 | 0.778 / 3.048 |
| 2 / FA | 4 | 13.667 / 20.966 | 3.755 / 6.239 |
| 3 / AF | 1 | 4.857 / 6.422 | 0.834 / 3.297 |
| 3 / AF | 4 | 13.432 / 19.815 | 3.795 / 6.577 |

三对两种并发的P50方向均改善，合并P95均下降，36个逐题配对未出现正文等待反向个例；完整响应耗时也无反向配对。72次无失败、缺正文或不可用，无样本被排除。性能方向满足原数值目标，**质量失败仍禁止推广**。

应用首轮缓存受控，模型服务缓存/外部共享负载和GPU绝对冷态未受控；六题重复产生相近答案，不是36条独立未知业务题。P95小样本仅为描述性点估计，不能宣称统计非劣效或通用质量等价。

## Evidence and Reproduction

[逐条原文、来源与原评分](real-model-answers.jsonl)归档120次调用；[指标、逐题差值和实际参数](real-model-metrics.json)保留全部统计。完整acceptance/result/model-inputs与日志仍在`data/performance-runs/fast-citation-{pilot-*,v2-pilot-*,v2-diagnostic-*}/`及本目录忽略的*.log，未覆盖失败输出。

从仓库目录执行，每次使用尚不存在的绝对输出目录。A不加末尾两个flag，F同时加；按AF、FA、AF运行三轮，不并行运行各臂：

```bash
uv run --frozen --no-sync python -m scripts.run_acceptance \
  --output /home/outsiderzz/Projects/RAG/data/performance-runs/NEW_UNIQUE_RUN \
  --modes fast --concurrencies 1 4 --passes 1 --skip-memory \
  --control-call-experiment \
  --corpus /home/outsiderzz/Projects/RAG/docs/specs/fast-citation-no-think/validation/regression.json \
  --fast-no-think --fast-citation-prompt
```

## Follow-up

[研究记录](../design.md#research-after-repeated-quality-failures)区分内容正确性、完整性与引用支持，并记录Qwen官方采样建议和当前temperature=0的差异。后续优先单独验证采样参数与重复随机生成的完整性，不继续针对已见比较题叠提示；这只是待验证方向，本轮没有实施。只有重新完成设计与独立验收后才讨论默认推广。
