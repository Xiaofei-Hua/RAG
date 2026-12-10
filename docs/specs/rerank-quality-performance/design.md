# Design

## Evidence and Decisions

已有 2026-07-17 基准显示重排改善 HotpotQA/MS MARCO 质量但增加主要检索耗时；更大的候选漏斗未稳定获益，保持关闭。本轮 2026-10-03 真实 CPU BGE reranker 试跑发现 CrossEncoder 默认输出 Sigmoid，而 `corrective._max_relevance` 与 evidence/grading 按 logit 再转换；原始 readiness 日志位于隔离研究目录。先恢复已声明的 logit 契约，再评价精确复用。

用户当前请求及此前持续优化授权覆盖本轮研究和可逆修复。延续质量/速度平衡：不改变检索候选预算、问题路由和拒答阈值；使用本地已安装权重、CPU 两线程及隔离副本。现有 GPU 100% 忙、显存约 15.7/16.3 GB，因此不添加 GPU 实验。

## Architecture

### Stage A — Raw Scores

在 `Reranker.load` 惰性导入 torch Identity，按 CrossEncoder 构造签名选 `activation_fn`（当前）或 `default_activation_function`（v3），显式覆盖已保存的激活配置。未知签名降级，不能猜测分数范围。现有评分消费者继续使用原 logit→sigmoid 契约，无阈值变更。

所有预测批次在排序前校验分数长度和有限实数标量（拒绝 bool、字符串和多维向量）；无效批次整体保留原顺序，`rerank_applied=False`，剥离本重排器拥有的旧 rerank_score/rerank_prob/rerank_probability。失败不写入缓存，score 不可用不能改报 0；独立 grade/检索信号保留。不对已失败批次仅发布可排序的子集。

### Stage B — Exact Score Reuse

Reranker 实例内复用现有线程安全 `LRUCache`，仅存 SHA-256 key→有限 float。新配置 `score_cache_size` / `RERANKER_SCORE_CACHE_SIZE`，初始默认 0、上界 16384，0 同时关闭跨请求缓存与批内去重；非法设置关闭优化。2048 是实验候选容量，只有 Stage C 达门槛才考虑默认推广。模型输出始终相同语义，禁用缓存也是研究 control。

key 为无歧义序列化的模型代际、query、实际送入模型的文本（合法 index_text 优先，否则 page_content）。不使用 source/id 代替内容，不缓存 Document，跨 filter 的相同文本只复用纯评分；候选来自本次已过滤检索，输出属性仍从本次对象复制。

每次调用持有本地 model 引用。短锁管理 model identity 与单调代际；更换模型实例或显式 `clear_score_cache()` 清缓存且推进代际。旧批次可完成但不得向当前代际写分数。标准已加载模型视为不可变；原地改权重、tokenizer、激活或 adapter 的非标准调用方必须先清缓存或重建 Reranker，文档明确此边界。

调用内使用局部 key→score 映射，收集唯一 miss pairs，一次批量 predict，再映射回所有原候选。对容量小于单批候选数的情形，不能依赖写回后逐个重读缓存，否则会因 LRU 淘汰丢分。稳定排序保留相同分数文档的原顺序。模型计算不持有全局缓存锁；并发相同 cold miss 可以重复计算，不宣称合并未完成的请求或全局限流。

缓存读失败跳过该项缓存，继续真实模型评分；缓存写失败使用已计算局部结果继续。仅异常类型进入日志，不新增原始 query/text。缓存诊断只在 `status.score_cache` 暴露容量/hits/misses/size，不改变检索文档 metadata。

### Review Revision v2

- RQP-C01：HybridRetriever 完整结果缓存也必须包含 reranker 的实例/代际身份，否则其 warm 命中会绕过 score cache 清空/模型更换。Reranker 暴露无模型加载的 `cache_identity`，Hybrid 在 cache lookup 前读取；启用 rerank 但无可信身份则跳过完整结果缓存。首次惰性加载沿用初始代际；真正替换模型或显式 clear 推进代际。返回 identity 只含进程内实例 token、代际和评分契约版本，不含路径/正文。
- RQP-C02：Critic 已用原公开 rerank 输出→另一查询预测失败复现旧分数残留，被 evidence 和 grade 当作有效值；采用 Stage A 所述 producer-owned 字段清理，永久测试贯通两个消费者，独立原有 grade 信号保留。
- 真实分数证据：`baseline-score-contract.json`，sentence-transformers 5.4.1，Git 合并问题配水沸点材料，默认 Sigmoid score=0.000016365，二次转换成为 0.500004→accept；相同模型显式 Identity 后 raw=-11.02035、有效分数=0.000016365→weak。此为受控局部复现，不是业务集拒答准确率。

### Review Revision v3

推广门槛预先固定：cache=0 与 2048 的 raw-logit 最大绝对差不超过 1e-4；完整排序、weak/accept、候选与本次 metadata 不变；相同模型已预热但 score cache 冷时 median 耗时不得恶化超过 5%，warm/重叠候选预测 pair 数减少。任一不满足保留默认 0，质量修复可独立交付。组件收益实验绕过上层完整结果缓存；另保留该缓存开启的真实调用对照，包括相同 query 改变 filter/索引版本，不能把原本完整 cache 已覆盖的重复请求当新增端到端收益。

### Review Revision v4

- RQD-01：首次模型加载期间，其余同步/异步请求应等待同一个加载锁；将 `_load_attempted` 的失败判定留在锁内，成功后复用同一实例，失败后才沿用 sticky fallback。通过 Event 控制构造过程，验证加载仅一次、第二请求不误降级。
- RQD-02：成功与 fallback 都从本次 Document 深拷贝，保留 id 与嵌套元数据对象隔离；缓存仍只存 scalar，不能缓存旧文档。若输入携带不可深拷贝的非标准 metadata，使用本次正文/id 和可安全复制的元数据安全降级，不让异常逃出热路径；不能把未知输出分数补零。永久测试同时验证成功与失败路径的 id/nested metadata 和不可复制 metadata 故障。

### Implementation Review Revision v5

- RQP-IC01：独立 sync/async 复现瞬时预测失败仍被 Hybrid 完整结果缓存持续复用。完整缓存写入排除启用重排且本次 `rerank_applied` 不为 true 的结果，使下一请求可恢复评分；仍返回本次安全降级的候选。
- RQP-ID01：独立 Event 探针确认 `get_reranker()` 首次并发会构造两个实例并重复加载模型；单例 getter 增加短锁和双重检查，不串行化已加载模型的预测。
- 成功评分输入若带旧 `rerank_prob/rerank_probability`，消费者会忽略新 raw score。已先用永久测试复现，在成功与失败两条输出路径统一清理 producer 旧字段；独立 grade 保持。

### Integration Review Revision v6

跨 filter/索引更新的 sync/async 永久回归复现 RRF 重建 Document 丢失 id，Critic/Defender 独立接受最小修订：仅在该构造点传入当前被融合选中的 `result.document.id`，不改变 `_get_doc_id`、融合去重或排序，不扩展其他 producer。

## Research Comparison

研究工具环境补充 RQP-ID02：CPU-only worker 同时显式设置 `EMBEDDING_PROVIDER=api` 与
`MILVUS_SPARSE_INDEX=false`，防继承本地 native sparse 部署组合导致冷导入失败；不修改用户环境文件。

- [Sentence Transformers CrossEncoder 当前官方文档](https://www.sbert.net/docs/package_reference/cross_encoder/model.html) 与 [v3.0.0 官方源码](https://github.com/UKPLab/sentence-transformers/blob/v3.0.0/sentence_transformers/cross_encoder/CrossEncoder.py)：默认单标签激活可为 sigmoid，参数名发生变化；显式固定本项目输出契约，不能仅凭值位于 0..1 猜测 score 类型。
- [S2G-RAG, ACL 2026](https://aclanthology.org/2026.acl-long.1185/) 研究结构化证据缺口与何时继续检索；本项目已有有界 corrective workflow，但相关性不是证据充分性的充分条件，后续应单列跨文档证据链与无答案任务。
- [ReflectiveRAG, EACL 2026](https://aclanthology.org/2026.eacl-industry.27/) 探索证据充分性控制和冗余噪声过滤。推论：先量化现有重复工作，再评估新增控制模型是否值得其成本，不能直接把论文收益套到本仓库。
- [From BM25 to Corrective RAG, 2026 preprint](https://arxiv.org/abs/2604.01733) 的任务特定检索对照提示精确数值问题未必受益于额外扩展；本轮不扩大默认通道或重排预算。

## Experiment Protocol

本轮隔离目录 `/tmp/rag-rerank-study-20261003-uhyykmbx`，保存当前 637 文件基线。真实 CPU model、相同候选集、相同 top_k，对比 cache_size=0/2048。区分模型加载、首批、缓存冷但模型预热、重复 warm、候选扩展、文本更新、不同 query 六种场景。顺序用 AB/BA，保存单次记录并从记录计算 p50/p95，记录预测 pairs 数。

在本地通用语料的全部已有问题上记录 Recall/MRR/nDCG、候选覆盖、cold/warm ranks/logits；当前真实模型和原始分数作为 control，不用旧 sigmoid 错误实现作为质量上限。保持源文档属性与过滤结果，候选文本更新必须重算。纯复用阶段质量不降且重复/重叠预测工作量下降才保留；CPU 耗时只表明本地局部成本。自适应候选截断仅离线比较，不据小样本开启默认值。

## Compatibility, Failure, and Rollback

`rerank_score` 恢复原始 logit 数值，可能改变 weak/accept 决策；CHANGELOG 明确 [breaking]，外部调用方不可再把 rerank_score 当 0..1 概率，旧质量基线必须重测。缓存可 `RERANKER_SCORE_CACHE_SIZE=0` 回滚优化，不回滚必要的分数正确性修复。缓存只驻留进程内，无新增持久化路径、shared_state 或外部权限。

## Test Matrix

先红后绿：当前/v3 模型构造、真实等价 logit golden、坏 shape/NaN/Inf/异常、cold/warm/duplicate、query/text/index_text/模型代际变更、0 关闭、小容量淘汰、本次 metadata 与对象隔离、缓存故障、sync/async 和并发 Event 测试。进程内 E2E 通过 client fixture + 实际 Reranker/workflow/HTTP 接口验证低分 weak 和高分 accept、不可用 None、更新不读旧缓存。无前端变更，不增加 UI 测试。定向通过后执行一次完整 unit/e2e/perf、Ruff 和最终源码指纹核对。
