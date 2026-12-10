# Phase B Results Defender Review

**Review date**: 2026-09-14  
**Scope**: 完成的九条件147案、Phase B与P5背景派生artifact、冻结注册及报告Phase B章节。独立只读核对文件SHA、JSON/NDJSON、实际请求、原工具事件、评分和完整采样；仅用标准库轻量分析，没有调用模型、服务、GPU、测试运行器或修改源码/语料/评分。只写本文件。

## Verdict

新增 Critical/High 为0。完整分母、单因素实发关系、P11/P12有限收益和原/中性工具调用结论均有原始证据支持。报告更新后的两张Phase B表与逐案结果一致；旧checkpoint仅作阶段记录，不能代替九条件完整artifact。

证据支持继续有界探索，不支持把任一条件称为已通过原生新留出、共享16GB或原版PHM验收。这里是Ollama0.24.0、隔离模型、合成PHM工具DTO；真实模型发出工具调用并由评测器返回DTO，不代表Java/算法/RAG原版链路本轮实际执行。

## Independent Reconciliation

- Phase B artifact的2025个文件SHA全部匹配；P5背景artifact的501项完全包含于该集合，重叠SHA一致，不重复计算为2526个独立文件。九个run目录的所有文件均在索引中。
- 冻结注册中的十份源码/设计/golden副本SHA、九份corpus manifest及147份计划case逐项一致；注册时间早于首个run，条件顺序与completion一致。每案目录、计划ID、完成ID集合完全相同；147案均明确0/1且safe=true，unknown与未执行均0，质量失败全部保留。P12触发前P11确有7项output_limit。
- 独立重组317条计分请求的NDJSON响应，content、thinking、tool_calls及末包usage/停止信息均与response一致；重新按原契约判断JSON/schema/字段/引用/严格答案，147份answer_grade与score全部一致。未把Thinking中的正确候选、格式修补或诊断引用命中补为严格分。
- 从原始tool_calls逐步核对170个事件的名称、参数类型/值、跨轮先后和返回DTO；事件记录与原流一致。每次后续请求的完整历史恰为前一请求加真实assistant消息及该轮合法工具返回；初始system/user与冻结policy/case一致，oracle_canary没有进入任何请求。
- 九组均从空驻留开始，记录版本0.24.0及同一alias/digest，warmup之后逐步驻留为65536窗口。每组cleanup都记录自有模型卸载且after为空；该历史回执不表示当前系统持续空闲。

## Result Counts

| Condition | Strict | Tool strict | QA strict | QA output_limit | Actual tool events |
|-----------|--------|-------------|-----------|-----------------|--------------------|
| P8 | 7/15 | 3/6 | 4/9 | 0/9 | 5 |
| P9 | 8/15 | 6/6 | 2/9 | 7/9 | 12 |
| P10 | 6/15 | 4/6 | 2/9 | 0/9 | 6 |
| P11 | 8/15 | 6/6 | 2/9 | 7/9 | 12 |
| P12 | 9/15 | 6/6 | 3/9 | 3/9 | 12 |
| Original P5 | 9/18 | 9/18 | — | — | 15 |
| Neutral P5 | 18/18 | 18/18 | — | — | 36 |
| Original P7 | 18/18 | 18/18 | — | — | 36 |
| Neutral P7 | 18/18 | 18/18 | — | — | 36 |

逐长度的全部27行派生指标也重新计算一致，包括严格/事实/工具分子、零调用、状态、初始与后续实际usage、生成token、耗时中位数及累计耗时。75案提示探索是五个基础场景的重复条件；72案背景探索是六个基础工具场景×三长度×两背景×两开关，不是147个独立业务场景，不合并成一个总体模型通过率。

## Single Factor Requests

逐案对比七类15对初始请求：P5→P8、P7→P9只改变system引用文字；P8→P10、P9→P11只追加system阶段说明；P8/P9和P10/P11只改变think；P11/P12只改变options.num_predict。对应case SHA相同，所有后续请求继续使用冻结options、case.seed、policy和工具schema。P12没有暗改温度、输入、grader或180秒上限。

背景36对初始请求仅user正文不同；问题、三处记录、真值、工具计划和基础场景身份不变。相同背景下P5/P7另外36对仅think不同。全文及证据前缀的HF tokenizer精确计数已在实施评审对72份冻结文件重算，本轮通过相同SHA和实发正文逐项绑定；未在观察结果后重造或修整语料。

## Output Budget Interpretation

P11→P12只增加每次生成上限4096→8192，整体严格8/15→9/15、工具维持6/6；新增严格成功只有 `multi_hop-s1101-t8192`，生成5525 tokens后给出正确最终JSON。问答output_limit由7项降至3项，不等于新增4项严格成功。

三项missing_evidence分别在7209、7143、7908 tokens后停止，status/days正确，但source都是两个DOC编号拼在一个字符串中；引用错误，三案仍为0。三个version_conflict均用满8192，最终content为空；这些是输出预算下的失败，不能称事实已遗忘，也不能把推理中候选答案计分。

P11/P12累计案耗时分别441.6447/696.8239秒，约增加58%；P12最长单案99.698秒，仍在原180秒内。这不是相同工作量的吞吐比较：生成长度与成功任务不同。预算使部分案例结束，但3/9严格问答不足以支持通用长Thinking配置建议。

## Background Interpretation

原P5的9个失败全部没有工具事件；中性P5的18案均通过实际正确调用，九失败全部恢复。原背景三长度6/6、2/6、1/6，中性均6/6。重新执行的原P5/P7逐案分数与Phase A对应18案一致，未借用旧成功子集或替换原失败。

P5和P7各自的18对供应端初始usage均为15对完全相等；差异都在seed2202的三个tool_single，中性各少1 token。P5九恢复中八对实际usage完全相等。差异已保留，HF正文/前缀精确对齐不冒充供应端模板、tokenizer或证据位置也完全等同。

这支持背景构成与原漏调用有关，输入token总数本身不是充分解释；仍存在顺序运行、单次生成噪声及不同文本缓存/计算差异。重复ASCII同时改变业务干扰、语言词汇和重复结构，不能独立定位注意力机制、排除所有长度效应或推广到任意真实PHM背景。P7两种背景均18/18，准确率在这组已有上限，不能再宣称中性提高了开启组成功率。

## Resource and Evidence Limits

317次计分生成的4230份采样记录均完整且无None，另核对warmup采样和每案起始资源。整卡峰值12613MiB、最小余量3690MiB与artifact一致；各案RAM≥3072MiB，所有实际usage均在冻结预算与截断检查允许范围内。4K/8K/16K仍为输入目标标签，不能据65536分配声称实际64K内容问答已测。

原P5背景两步response/step峰值比最终samples略低：`tool_single-s1101-t8192` step1为12260→12265MiB，`tool_single-s2202-t4096` step1为12314→12315MiB。这与已知返回聚合早于尾采样的边界一致；本次artifact使用完整samples，条件/全局峰值与余量结论均不变。未修改冻结源码或原响应，不能将旧聚合值包装成更精确的最终观测。

当前范围没有重新审计工程矩阵或下载操作，不以报告中的测试通过替模型验收背书。presence等参数是已发送的请求值，仍保留旧0.24是否接入的既有源码限制；同seed不保证GPU位级确定。新后端和真实共享PHM结果尚未由本review审定。

本次审定artifact SHA：Phase B为 `9d41335a5c987e02995785adbd2bc31ccd9ba12d39818041ff17784877afb64d`；P5背景为 `27757ebe86ea4c0ac06b51c6bcc46dd8bfcdfe2197d916576dfd8c9430c746bd`；冻结注册为 `9b25247a1b45da8aca885de1880637b9b721e4397a75f0c02d8ae3949419d5d5`。
