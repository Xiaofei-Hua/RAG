# Critic Review — Rerank Quality and Performance

**Date**: 2026-10-03  
**Reviewer**: 独立 Critic；未参与本轮业务实现。  
**Target**: `requirements.md` / `design.md` / `tasks.md`，初版至 Review Revision v4。  
**Mode**: 完整 Critic + STRIDE；涉及重排、缓存、评分不可用降级。通用领域，不把本轮局部检索实验解释为航空安全验证。  
**Workspace**: `/tmp/rag-rerank-study-20261003-uhyykmbx`，基线 `source-baseline.json`。

## Decision

初版发现 Critical 0、High 2、Medium 0、Low 0。两条 High 均有独立 inline 实证；v2 已接受等价的最小设计修订。原始 logit 修复方向正确，不需要修改拒答阈值或扩大候选数量。

缓存默认推广另作证据门禁：v3 已落盘先默认 0、2048 作为候选，补组件与完整结果缓存分层对照、质量/决策一致性及冷耗时门槛。v4 另纳入 Defender 实证的冷加载并发和 Document 身份/深拷贝边界。该设计批准后进入红测试与实现；本报告不将设计接受记为实现 closed，实际实现验收另列。

**Implementation update**：v5/v6 最小补修后独立回归 **59 passed**，另有 4 个实际恢复探针与 2 个完整缓存代际竞态探针通过；无剩余 Critical/High 实现阻塞。缓存默认保持 0。以下保留设计/首次实现发现的历史证据；最终验收见末节，修复 commit 与正式 tracking closed 仍 pending。

## Findings

### RQP-C01 — The full-result cache bypasses reranker generation changes

- **id**: RQP-C01
- **severity**: High — `issue (blocking, must-fix)`；Critic §2 High(a)，模型替换/缓存失效边界未闭合；触及重排与检索缓存热路径，不低于 High。并非声称普通静态模型的每次请求都会错误。
- **location**: 初版 `design.md:23`；`core/retrieval/hybrid_retriever.py:657`、`:690`、`:812`、`:1017`；REQ-RQP-004/005，core §3 缓存 identity 降级契约。
- **symptom**: 实际 HybridRetriever 与 Reranker，fake 模型 A 对 alpha/beta 给 8/-8；首次 `retrieve` 预热完整结果缓存。将 Reranker 的模型实例替换为反向评分的 B，第二次相同 query/top_k 仍返回 alpha/beta，B 的 predict 次数为 0。清完整结果缓存后才返回 beta/alpha，B 的调用次数变 1。
- **impact**: 新增 pair cache 即使正确识别模型代际，也会被更外层的完整结果缓存短路；公开的 clear/模型替换契约无法使普通检索入口停止消费旧排序和分数。warm/cold 对照也可能误把上层缓存收益记为 pair cache 收益。
- **root_cause**: 完整结果缓存 key 包含存储、embedding、策略与索引版本，但不含 reranker 身份；命中发生在调用 rerank 之前。
- **recommendation**: 在 `Reranker` 暴露不加载模型的进程内实例/单调代际/评分契约身份；`HybridRetriever._cache_key_for` 在完整缓存 lookup 前纳入该身份。启用重排但无法获得可信身份时跳过完整结果缓存。显式 clear/真实模型替换推进代际，旧批次只属于捕获时的代际；不能事后把旧预测放入新代际。首次惰性加载的身份政策需固定并覆盖回归。
- **verification**: 永久 sync/async HybridRetriever 测试先 warm A，再替换 B/clear，断言第二轮实际重新评分、顺序和分数属于 B；Event 控制 A 未完成期间 B 替换并完成，释放 A 后后续请求仍只命中 B。加入启用重排但无可信 identity 的 fake 实现，确认安全跳过结果缓存，且 identity 查询本身不加载模型。
- **status**: verified-by-test-test_outer_cache_observes_reranker_generation — 设计替代及 sync/async 永久回归已独立通过，另有完整缓存 Event 竞态探针；修复 commit pending，tracking 正式状态保持 open。
- **evidence_level**: 独立实际检索/重排代码 + fake provider；`/tmp/rag-rqp-critic-cache-boundaries.log` 的 `model_replace_warm` 与 `full_result_cache_clear`。

### RQP-C02 — Fallback retains a stale score that downstream consumers still trust

- **id**: RQP-C02
- **severity**: High — `issue (blocking, must-fix)`；Critic §2 High(a)，已有评分输入与本轮失败组合的边界未闭合；触及重排降级与置信度信号，必须保持不可用为 None。不是「失败被变成 0」，而是失败仍继承旧的有效分数。
- **location**: 初版 `design.md:15`；`core/retrieval/reranker.py:158`；`core/retrieval/evidence.py:110`；`agent/skills/grade/per_doc_scoring.py:92`；REQ-RQP-002，core §3 重排/评分降级。
- **symptom**: 将公开 `rerank` 返回的已评分 Document 作为新 query 的候选，本轮 fake predict 抛异常。fallback 标记 `rerank_applied=False`，却保留前一轮 `rerank_score=8`。实际 `document_to_evidence` 与 `_get_rerank_score` 均继续输出 0.9996646498695336，而非 None。
- **impact**: 调用方复用已评分候选或接入带重排 metadata 的检索源时，本轮模型失败仍可能为新问题提供接近满分的旧依据；仅断言 `rerank_applied=False` 不能证明降级信号正确。默认普通文档摄入一般不含这些字段，本报告明确限定触发范围。
- **root_cause**: fallback 浅复制全部旧 metadata，仅改 applied 标志；两个消费者优先读取分数字段，没有以 applied=False 清除其效力。
- **recommendation**: 在 `Reranker._fallback_documents` 删除本重排器拥有的 `rerank_score`、`rerank_prob`、`rerank_probability`，保留独立 grade 与检索信号、候选内容及原排序；不要把失败值填 0。模型不可用、异常、长度不符与非法标量均进入同一清理路径。
- **verification**: 永久回归使用实际前一轮 Reranker 输出，再用新 query 触发预测异常/坏 shape；断言下游 evidence 与 grade 的重排信号为 None、候选保留、原对象不被修改、没有失败 cache 写入。另带独立有效 grade_score，确认清理没有删除别的生产者信号。
- **status**: verified-by-test-test_invalid_batch_falls_back_without_stale_scores_or_lost_candidates — 失败与成功 alias 清理、实际 evidence/grade 消费者和独立 grade 保留回归均独立通过；修复 commit pending，tracking 正式状态保持 open。
- **evidence_level**: 独立实际 Reranker → evidence/grade 消费者链；`/tmp/rag-rqp-critic-cache-boundaries.log` 的 `fallback_stale_score`。

## Score Contract Review

`praise (non-blocking)`：显式 Identity 能使返回值符合现有 raw-logit 消费者契约；不根据数值落在 0..1 内推断语义。当前官方文档的参数为 `activation_fn`，v3 源码为 `default_activation_function`；设计按签名选择且无法确认时降级，符合依赖下限。已独立查阅 [当前官方接口](https://www.sbert.net/docs/package_reference/cross_encoder/model.html) 与 [v3.0.0 官方源码](https://github.com/UKPLab/sentence-transformers/blob/v3.0.0/sentence_transformers/cross_encoder/CrossEncoder.py)，并阅读隔离环境当前 `cross_encoder/model.py` 的显式参数覆盖逻辑。

主 Agent 的真实 CPU 证据 `baseline-score-contract.json` 已读取：默认激活返回约 0.000016365，被再次 sigmoid 后变为 0.500004、进入 accept；相同模型显式 Identity 返回约 -11.02035，经一次转换为 0.000016365、进入 weak。此真实模型运行由主 Agent 完成，本 reviewer 不冒称独立运行了模型。

`praise (non-blocking)`：坏 shape、NaN/Inf、bool/字符串、多维向量按全批失效处理，可以避免现有 `zip(documents, scores)` 静默截断。有限性与类型检查必须覆盖最终局部 score 映射中的全部候选；不能只验证 miss 子集而遗漏 cache hit。有限零 logit 是有效值，对应 0.5；缺失值与异常必须为 None。

## Cache and Promotion Review

- `praise (non-blocking)`：只缓存无歧义 hash→float，实际输入文本含合法 index_text，候选和 metadata 来自本次已经过滤的检索，不会由 pair cache 引入别的权限范围中的 Document。测试仍必须用相同正文、不同 source/权限 metadata 的两个调用证明这一点。
- `praise (non-blocking)`：局部完整 key→score 映射解决容量小于候选数时的淘汰缺分；批内去重后再映射回所有候选，不能删掉正文重复但来源不同的候选。稳定排序保留本次原序。
- `praise (non-blocking)`：模型计算不持缓存锁，允许并发 cold miss 重复计算；只保证旧代际不污染新代际，不宣传 request coalescing。
- 推广证据要求：先默认 0，2048 为待验证候选；0 同时关闭跨请求复用与批内去重以保留明确 control。组件实验绕过完整结果缓存；另保留完整缓存 warm 对照和同 query 不同 filter/索引更新的部分复用场景。真实 CPU max-absolute logit 差异不超过 1e-4，排序、weak/accept 决策、候选和 metadata 均不变，冷耗时 median 不恶化超过 5%。不通过则缓存保持 0，原始 logit 正确性修复仍可独立交付。
- 指標解释边界：重复相同请求在默认完整结果缓存中本来就可能不运行重排；不能把这种命中宣传为 pair cache 的额外收益，更不能宣传为 GPU 或全链路提升。当前模型、语料、线程数与 CPU 局部限制必须保留。

## Invariant Checklist

| Invariant | Assessment |
|---|---|
| Failure is unavailable, not zero | Stage A 全批降级；RQP-C02 补旧字段清理。失败状态与合法 0 logit 分开。 |
| Sync / async symmetry | arerank 统一复用同步评分逻辑；永久验证应覆盖同样的 warm/miss/失败断言。 |
| shared_state ownership | 无新增跨节点键；本轮仅修改重排输出 metadata 与缓存身份。 |
| Model identity and concurrency | v2 增加完整结果缓存身份；代际、本地 model 引用、clear 与未完成旧批次仍须 Event 回归。 |
| No candidate pruning | 缓存去重仅作用于待预测 pair，返回全部本次候选再按既有 top_k 选择；不能改变现有预算。 |
| Persistence sealing | 无新持久化；探针用隔离进程内缓存，未访问生产数据。 |
| Red / green / golden | 三段式已有 unit + in-process E2E + golden + 完整后端矩阵计划，正式证据待实现。无前端改动。 |

## STRIDE

| Category | Review |
|---|---|
| Spoofing | hash 不用 source/id 代替实际输入，模型 identity 不能仅靠可变名称；无新身份或权限入口。 |
| Tampering | 模型/文本变更必须失效；RQP-C01 防止外层缓存绕过；缓存读异常与代际竞争须回归。 |
| Repudiation | status 只暴露计数/容量；实验保留模型、数据、cold/warm、预测 pairs 与单次耗时，避免收益归因错误。 |
| Information Disclosure | 缓存不存原始 query/text/Document；跨 filter 仅共享纯浮点评分，输出来自本次输入。日志使用异常类型，不新增原始文本。 |
| Denial of Service | 容量有上界，非法设置关闭；坏 shape/模型/缓存失败降级；不在模型推理期间持全局缓存锁。 |
| Elevation of Privilege | 不改变过滤或管理权限；缓存不能回送旧 Document、补入别的 scope 候选或绕过权限过滤。 |

## Validation Record

- 独立探针通过标准入口运行于隔离副本，命令采用 `uv run --frozen --no-sync python -`，设置离线模式与 CPU，fake provider 不加载任何权重。
- 日志 `/tmp/rag-rqp-critic-cache-boundaries.log` 保存两条发现的结果，只打印合成候选、调用次数和分数，无环境值/用户资料。
- 未写业务或测试源码，未调用 GPU、外部模型或生产数据；未运行全量矩阵。
- 原始真实 CPU 模型证据为主 Agent 提供；本报告区分源码核对、独立 fake 实证和转引实验，不宣称未执行的检查。

## Final Revision Check

已读取并批准 v4：RQP-C01/C02 的最小替代在 v2，缓存推广门槛在 v3，Defender 的 RQD-01 冷加载等待与 RQD-02 Document.id/嵌套 metadata 隔离在 v4。后两条独立实证归 Defender 的 `/tmp/rag-rqp-defender-design.log`，本 reviewer 不冒称已执行该探针。

本报告正式发现仅 RQP-C01 与 RQP-C02；推广门槛作为设计接受条件记录，不再制造重复编号。两条 High 均为 design accepted、implementation open；可开始红测试和实现，之后应按相同触发路径独立复评。

## Implementation Review

初次实现复评独立运行新增 unit/E2E 三文件，47 passed in 1.97s，日志 `/tmp/rag-rqp-critic-implementation-tests.log`。RQP-C01/C02 原触发与 v4 的构造、分数、对象隔离回归通过。源码初始默认容量为 0，未先于研究门槛推广 2048。该轮新增一条 High 恢复边界，当时未批准最终实现门禁；其补修验收记录在末节。

### RQP-IC01 — A transient prediction failure becomes a persistent full-cache fallback

- **id**: RQP-IC01
- **severity**: High — `issue (blocking, must-fix)`；Critic §2 High(a)，常规成功排序与当次安全降级正确，但 transient failure 的恢复边界未闭合；触及重排和检索缓存热路径。没有把未知报告为 0 或声称隐私泄漏，故按可恢复性缺口评 High。
- **location**: `core/retrieval/hybrid_retriever.py` 的 sync/async `retrieve/aretrieve` 最终 `_cache_put`，以及 `_cache_put` 当前无失败准入检查；REQ-RQP-002/005、core §3 重排失败降级与缓存契约。
- **symptom**: 实际 HybridRetriever + Reranker，同一个 fake model 首次 predict 抛暂时异常；pair cache 正确保持空，但完整结果缓存保存 `rerank_applied=False`。恢复模型健康且不更换权重/实例，第二次相同 query 直接命中完整结果缓存，predict 次数仍 1，仍无有效 rerank_score。清完整结果缓存后第三次才成功评分为 8，predict 次数为 2。
- **impact**: 一次 OOM/暂时预测故障可令同一查询持续降级至 LRU 淘汰、索引版本变化或人工清缓存；即使重排器已恢复也不再尝试。默认完整结果缓存开启时可触发，与新增 pair cache 容量是否为 0 无关。
- **root_cause**: “失败批次不缓存”仅落实在 pair cache，外层完整结果缓存仍无条件保存带失败标记的输出。
- **recommendation**: 在完整结果缓存写入准入处排除本轮明确 `rerank_applied=False` 的失败结果，保持本次降级结果原样返回；sync/async 共用准入条件，不能因跳过缓存而删候选、补 0 或抛异常。保留正常禁用重排与成功结果原有缓存行为。
- **verification**: 永久 sync/async 回归：同一模型第一次 predict 失败、第二次恢复、第三次 warm；断言第一次未知 None/原候选保留、完整结果未缓存失败，第二次调用模型并成功，第三次可命中成功结果。失败可以是异常或坏 shape；HTTP/实际 corrective 判定覆盖从 degraded weak 恢复 accept。
- **status**: verified-by-test-test_outer_cache_does_not_preserve_transient_prediction_failure — v5 最小修复与永久 sync/async 回归已独立通过；修复 commit pending，正式 tracking 仍 open。
- **evidence_level**: 独立实际 HybridRetriever/Reranker + fake provider；`/tmp/rag-rqp-critic-transient-predict.log`。首轮/次轮 applied 均 False、predict_calls=1、pair_cache_size=0、result_cache_size=1；清上层缓存后 applied=True、score=8、predict_calls=2。

### Implementation Positive Controls

- `praise (non-blocking)`：原 RQP-C01 的代际已进入完整缓存 key，未知身份跳过；RQP-C02 失败和成功路径均清本重排器的旧 score/probability aliases，保留独立 grade 与检索信号。
- `praise (non-blocking)`：额外独立 Event 探针暂停 A 的实际预测，用 B 完成同 query 再释放 A。sync/async 均允许旧请求返回 A，后续请求始终读取 B 且 B 仅预测一次；pair cache 与完整结果缓存同时启用。证据 `/tmp/rag-rqp-critic-outer-race.log`，2/2 通过。
- `praise (non-blocking)`：cache hit 也校验有限实数；坏命中退回真实预测，失败 miss 不写部分结果；有效 0 logit 可命中，缺失不伪造 0。
- `praise (non-blocking)`：成功/fallback 深拷贝本次 Document，保留 id 与嵌套 metadata 隔离；不可复制 metadata 的降级回归通过。未缓存 Document，也未改变候选预算。

本轮实现复评仅写本报告，未改业务或测试、未运行真实模型/GPU；源码继续由主 Agent 同步，最终独立验收将另记结果与对应快照。

### Related Independent Finding

Defender 另报 RQP-ID01 High：`get_reranker` 首次访问无实例初始化锁，同进程并发线程可各自构造 Reranker，再各自取得 load_lock，造成模型重复加载。其 Event 实证在真实构造的 uuid4 处控制交叠，得到不同实例和两次 fake CrossEncoder load；日志 `/tmp/rag-rqp-defender-implementation-probe.log`。本 reviewer 已核对源码与触发范围，支持 module 级双检锁最小修复；这是 Defender 独立实跑证据，不冒称由本 reviewer 重复运行。单一异步事件循环中的无 await getter 不应被误写成必然交叠场景。

## Repair Verification and Research Review

v5 修复后，本 reviewer 独立执行四文件测试：**57 passed in 3.49s**，日志 `/tmp/rag-rqp-critic-final-tests.log`，含新增两条恢复回归、单例初始化及研究脚本 7 项检查。实际 `_cache_put` 在重排启用时拒绝写入本轮未成功评分的完整结果，正常重排关闭与成功输出仍保留缓存。单例 getter 使用双检锁，已加载实例的调用不串行化预测。

另独立实际 HybridRetriever + Reranker 恢复探针覆盖 sync/async × pair-cache 容量 0/8，共 4/4：首次异常返回原候选、evidence score=None、完整缓存空；下一请求实际预测并成功；第三次命中成功结果，总预测次数 2。日志 `/tmp/rag-rqp-critic-transient-recovery-green.log`。Defender 已另反馈公共 getter 真实构造/Event 回归通过，日志 `/tmp/rag-rqp-defender-repair-green.log`；本报告区分转引和本人执行。

### Study Gate Assessment

独立阅读 `scripts/run_reranker_study.py` 及其 7 项永久测试，未运行真实模型或研究命令。结论仅针对脚本与正常冻结输入的执行路径；真实 CPU 实验结果尚不在本段验收范围。

| Area | Assessment |
|---|---|
| Process / device isolation | 每个 AB/BA worker 由独立 subprocess 执行，明确 CPU、线程数、离线模型；没有 GPU 运行或自动改变默认缓存容量。 |
| Work accounting | 实际 model.predict 的 pairs 数计数；0 关闭批内去重，2048 复用只作为实验 arm；组件实验不经过完整结果缓存。 |
| First / cold / warm | load 单列，first_batch 单列；clear 后 cold 与重复 warm、seed 后 overlap、文本更新和 query_change 分相位记录。不能把 warm 时间称作模型推理时间或全链路延迟。 |
| Candidate / score / metadata / decision | 对比完整排序 ID、正文/本次 metadata 指纹、有限分数及 coverage、weak/accept、Recall/MRR/nDCG；raw-score 差异门槛 1e-4，冷 median 5% 与 warm/overlap 预测工作减少按 v3 检查。 |
| Failure completeness | worker 发生异常、输出候选数不符或降级会失败退出，subprocess check 阻止继续汇总；不是把失败计为 0 或从成功均值中删掉。左右相位/样本键不符与重复键也拒绝通过。 |
| Provenance | 记录模型文件、数据、实现 hash，设备/线程/依赖、AB/BA 日程与单次 worker 结果；本次实验必须使用主 Agent 声明的冻结副本。 |
| Interpretation | 8 个 seed query、固定全部候选、有限 CPU rounds 只能证明该样本上的精确复用一致性与局部计算变化；不证明生产命中率、GPU/端到端收益、复杂失败样本或拒答质量普遍提高。原始 logit 修复的必要性由另一个实际反例证明，不靠把旧错误实现当质量 control。 |

`summarize` 本身没有独立 expected-case/phase manifest；若将其另作接受任意外部报告的回放接口，应补对称缺样本/缺整轮校验。当前 main 在冻结输入上逐个完整执行 worker，任一失败即退出，没有该外部输入接口；本项作为后续稳健性边界记录，不冒称已有可达 High。

### RRF Identity Follow-Up

主 Agent 新增完整结果缓存开启的跨 filter/索引更新回归，确认 RRF 重建 Document 丢 id。已核对 `HybridRetriever._rrf_fusion` 的重建点，接受 v6 仅补 `id=result.document.id` 的最小修订；不改变融合去重 key、排序或别的生产者。两条新增 sync/async 回归已独立通过，完整结果缓存开启时不同 filter 返回各自来源/id，索引版本变化后仅重算变动 pair。57 条记录是该补修前的四文件快照，最终为 59 条。

## Final Implementation Acceptance

- v6 定向独立命令：`HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false RERANKER_DEVICE=cpu /home/outsiderzz/.local/bin/uv run --frozen --no-sync pytest tests/unit/test_reranker_score_contract.py tests/unit/test_reranker_score_cache.py tests/e2e/test_reranker_quality_boundary.py tests/unit/test_reranker_study.py -q`。
- 结果 **59 passed in 2.63s**；日志 `/tmp/rag-rqp-critic-v6-final-tests.log`。四个实际恢复场景、两个实际双层缓存竞态探针的独立证据见上文。
- 本 reviewer 已核对验证时工作树与隔离副本的 reranker、hybrid_retriever、study 脚本与 cache 回归文件字节一致。reranker SHA-256 `503ada1dda3b0c2bbcdf715fd06f9ec160941b21e6997a44607fcdc68dfe1409`；hybrid_retriever SHA-256 `ad186c07335a116ab2cb813630409d3122e2b3c48f9165782ea48f78061b2603`；study 脚本 SHA-256 `50e59da90e1d5d34957225b184da91bf46a87c5dc90d50e84b6d13bdb5464b44`。这些是审查指纹，不是 Git commit。
- 当前范围无剩余 Critical/High 实现阻塞，可进入主 Agent 最终矩阵与结果归档。真实 CPU 实验数值未由本 reviewer 在本段验收；缓存默认 0 不因脚本检查通过而自动推广。
- RQP-C01/C02/IC01 及交叉引用的 RQP-ID01 均已实现并验证；正式 closed 仍须真实修复 commit 与 tracking 四向记录。未伪造提交、未运行真实模型/GPU、未修改业务或测试源码。

## Archived Experiment Verification

已独立读取 `experiments/` 四份 AB/BA worker JSON、summary 与 withheld-evidence，使用保存的数值重算，**没有重新运行模型**。日志 `/tmp/rag-rqp-critic-archived-study-verification.log`。

- 确认 2 rounds × 2 capacities，4 份报告共 **196 行**；逐报告对照原 dataset 明确的 8 case × 6 phase + first_batch 共 49 行，未仅依赖左右集合相等。候选 ID 唯一且完整，分数有限、排序正确；逐行重算质量指标、正文/metadata 指纹和当前 corrective 状态。数据文件 hash 与归档 provenance 一致。
- 用当前纯汇总函数重算结果与保存 summary 完全相同：局部门槛通过，max absolute logit delta **9.5367431640625e-06**，cold median ratio **0.9945105858654459**；warm 实际预测 pairs **128→0**，overlap **128→64**。这些数字证明当前固定样本的评分复用一致性和预测工作减少，不代表生产命中率、GPU 或端到端提速。
- withheld-evidence 的输入 hash、原始 cold 行、被移除的 labeled IDs、每例最大 raw logit、一次/两次 sigmoid 数值及状态均独立核对。8 个完整证据例保持 accept→accept；8 个移除 labeled evidence 例由旧代数逻辑 accept 变为当前 evaluator 的 weak。该材料是**后验、固定候选、保存 logits 的控制器诊断**，没有重新检索、运行模型或生成答案，不能表述成端到端拒答准确率/幻觉率。
- 即使该样本的局部门槛通过，当前实现仍默认 cache=0；2048 仅保留可选开关。复杂失败样本、生产部分复用率和跨硬件收益留给后续研究。

### Environment Compatibility Follow-Up

Defender 的 Medium RQP-ID02 已采用 `study_environment` 显式关闭 native sparse，避免继承部署配置与 CPU/API profile 冲突。独立 diff 确認该补修仅提取/补充环境配置，未改变 `run_worker`、计时、计数或汇总逻辑；真实实验继续归属于冻结副本原 script hash，不冒充为补修后重跑。

独立重跑最新研究脚本回归 **8 passed in 1.75s**，日志 `/tmp/rag-rqp-critic-study-environment-final.log`；涵盖继承 native sparse 配置的冷子进程导入。此前本 reviewer 的 59 项记录仍有效，本次只按变更范围补跑研究文件；主 Agent 报告最新四文件合计 60 项通过。无新增 Critical/High 阻塞，最终完整 coverage 矩阵由主 Agent 负责。
