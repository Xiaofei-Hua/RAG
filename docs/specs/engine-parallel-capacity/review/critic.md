# Critic Report — Engine Parallel Capacity

**对象**：requirements/design/tasks、validation/protocol-v1.json、独立范围报告及官方 v0.40.15 源码。  
**模式/日期**：独立轻量 critic；仅冷路径试验设计 / 2026-11-06。

## Summary

Critical 0；High 0；Medium 0；Low 0。**可进入限定冷工具实现与独立实施复核，无新增设计阻断。** 三项精确容量/质量解释已反馈并获主线程采纳，见下。未调用模型、GPU或测试；仅写本未跟踪评审，不修改当前冻结诊断的已跟踪文件或 HEAD。

## Findings

无。

## Attribution and Feasibility

- **praise (non-blocking)**：N1/N2 使用同一官方版本与模型，应用 concurrency 均为2，只改变引擎 parallel=1/2。协议四场 N1/N2/N2/N1，17 corpus、两题 query/manual 与已完成 mixed 协议完全相同，两个应用策略臂也相同。旧0.24仅作动机，不进入并发收益分母；原K0/K1结果不临时混入本试验。
- 官方发行说明给出 recurrent/vision GGUF 多请求支持，足以支持能力实验，不能替代本机实测。[v0.40.15 release](https://github.com/ollama/ollama/releases/tag/v0.40.15)。该版调度读取 NumParallel，普通生成不再走旧qwen35强制单槽；GGUF统一进入llama-server，故与旧版不是纯槽数变化。[sched.go](https://github.com/ollama/ollama/blob/v0.40.15/server/sched.go#L509)，[server.go](https://github.com/ollama/ollama/blob/v0.40.15/llm/server.go#L96)。
- **praise (non-blocking)**：协议不假定两槽一定服务Fast。一个Deep可同时提交两个NLI，因此两槽也可能被同一请求占满；同GPU执行资源分享还可能延长单次服务。保持原judge并发2正是在测这个真实负载的容量效果，而非偷改准入策略。

## Precise Boundaries Accepted Before Implementation

1. **上下文口径**：源码启动 `-c=num_ctx×parallel` 与 `-np=parallel`，ContextLength 返回每请求 NumCtx。N2应确认实际总8192、np2、每槽4096；不能把总8192当作每请求扩窗，或降每槽到2048以保总量。[llama_server.go](https://github.com/ollama/ollama/blob/v0.40.15/llm/llama_server.go#L337)。
2. **完整GPU证据**：新版 MemorySize 在缺少已解析日志时会回退 total=vram=file_size，所以仅 ps 相等不足以证明实际完整offload。使用设计已要求的同场完整 offloaded X/X 日志与 ps 一并确认，保留实际尺寸，不沿用旧字节/层数常量；不可确认、部分CPU或OOM则停止并保留None，不降量化/窗口补跑。[MemorySize](https://github.com/ollama/ollama/blob/v0.40.15/llm/llama_server.go#L2619)。
3. **Deep可用性**：只能将同新版N1/N2共享的预算阻断保留为共同缺陷；若N1有有效Deep而N2变block/不可用，这是新增用户损失，不能援引旧0.24四次block予以豁免。Fast加速也不能由提前取消或丢弃Deep工作换取。

这三项是对本次既定实验变量与质量边界的精确落实，不是扩大安全门禁。主线程已明确采纳，故不留未处置 finding。

## Observation and Decision

固定Deep先发、Fast从Deep请求启动后30秒到达，保留scheduled/released/http_start；四场相同预热、新应用存储与实际引擎重载。只改环境而继续用旧loaded runner不能算N2。只运行任务拥有的隔离服务，先回收本场任务/引擎再切下一场；当前contract-only完成并释放GPU前不启动。

全部逻辑槽、SDK物理重试、length/503/取消与None保留；预算通知不算有效首段，内部正确草稿不算交付。原max_completion_tokens字段与同新版两臂wire保持，不能借旧4096字段推断新版有效输出cap已相同于旧引擎。启动日志若显示自动batch/KV等随parallel配置变化，应描述“该parallel配置的整体效果”，不声称单独kernel因果。

两轮Fast方向一致且中位数下降至少20%只是另行资格验证的准入，不是业务P95或默认收益承诺。缺失有效时间不能补0或删除后按成功子集计算比例；基线不可用时单列可用性变化。完整公开事实、条件、引用、语言及Deep终态共同裁决，保留已有共有问题，不要求逐token或全部内部评分更优。

失败后本精确N2候选关闭、固定8API收束，不自动搜索更多槽数。成功仍需独立新题/孤立行为验证；无需先把U5所有生成问题修成全优才能完成这次容量诊断。现有版本/容量/每槽context/full-GPU/None保留的定向红绿范围充分，不扩生产全矩阵。
