# Defender Review — Rerank Quality and Performance

## Scope and Decision

**Date:** 2026-10-03  
**Role:** 独立 Defender，与 Critic 并行；按五步树核对源码与触发条件。  
**Objects:** `requirements.md`、`design.md` v1→v4、`tasks.md`，以及 Critic 的 RQP-C01/C02。  
**Design Decision:** 接受 v4 及后续 v5/v6 最小修订。  
**Implementation Decision:** 本轮范围独立复验通过，无剩余 Critical/High/Medium 实现阻塞；正式提交和主 Agent 全量矩阵门禁仍待完成，所有 finding 保持 formal open / commit pending。详细证据及测量边界见文末。

本次只新增本报告。未修改业务或测试，未调用真实模型、GPU、生产数据库。探针在 `/tmp/rag-rerank-study-20261003-uhyykmbx` 执行，使用真实 Reranker、HybridRetriever、Document 与评分消费者，模型/检索数据为 fake；并发由 Event 控制，无 sleep。独立日志：`/tmp/rag-rqp-defender-design.log`。

## Evidence

- 当前 `core/retrieval/reranker.py:117` 构造 CrossEncoder 未固定激活；已安装 5.4.1 的 `sentence_transformers/cross_encoder/model.py:166`、`:202`、`:419`、`:667`、`:682` 表明显式 `activation_fn` 覆盖保存配置，而默认单标签使用 Sigmoid。`core/retrieval/corrective.py:126`、`core/retrieval/evidence.py:116`、`agent/skills/grade/per_doc_scoring.py:101` 再按 raw logit 转换，分数语义偏差真实存在。
- 独立核对 [v3.0.0 官方源码](https://github.com/UKPLab/sentence-transformers/blob/v3.0.0/sentence_transformers/cross_encoder/CrossEncoder.py#L49)：构造参数为 `default_activation_function`，显式传值优先于保存激活；因此按签名选择关键字并传 Identity 可以兼容依赖下限，不必提升版本下限。
- 主 Agent 的真实 CPU 记录 `baseline-score-contract.json` 显示局部不相关例从二次转换的约 0.500004/accept 变为 raw -11.020348 对应约 0.000016365/weak。本审查核验记录与转换代码，未再次运行真实模型；不把单例视为整个数据集的质量结论。
- 独立 probe 的四组断言全部成立：完整结果缓存遮蔽模型替换；失败回退仍携旧高分；输出 id 丢失且嵌套 metadata 反向污染输入；首次加载时第二请求误降级。详见下文。

## Decision Matrix

| Finding | Severity | Decision | Evidence and Minimal Resolution | Design Revision |
|---------|----------|----------|---------------------------------|-----------------|
| RQP-C01 | High | accepted | Hybrid 完整 cache 在 rerank 前返回，key 无重排器身份；纳入无加载的实例/代际/契约身份，无法识别时跳过 cache | v2，`design.md:31` |
| RQP-C02 | High | accepted | fallback 标记 false 却保留旧分数，evidence/grade 仍消费；清理本 producer 的三个旧 rerank 字段 | v2，`design.md:15`、`:32` |
| RQD-01 | High | accepted | 首加载锁外的 attempted 判定把正在加载视作失败；锁内判定并复用首个加载结果 | v4，`design.md:41` |
| RQD-02 | High | accepted | 成功/失败克隆丢 id、共享嵌套 metadata；从本次 Document 深拷贝，异常元数据安全降级 | v4，`design.md:42` |

上述 High 均属于 `critic.md` §2 的热路径边界/并发/缓存失效项；不是宣称所有普通查询必然失败。未发现本轮设计新增的 Critical。

## Five-Step Adjudication

### RQP-C01 — Outer Result Cache Identity

1. **Fact:** `core/retrieval/hybrid_retriever.py:675` 的 key 只有 backend、query、filter、预算、通道策略和版本；`:812` 命中即返回。重排调用到 `:1348` 才读取当前 singleton。Critic 事实成立。
2. **Reachability:** 独立实际 Hybrid probe 用 A 给 alpha=8、beta=-8，预热后替换为逆序 B；第二次仍返回 alpha/beta，清完整 cache 后才返回 beta/alpha。内层 score cache 即使清空也没有执行机会。默认完整缓存开启，触发需模型替换或显式重排缓存失效。
3. **Cost and Impact:** 错排名可使纠正状态和证据集合陈旧；在现有 key 加一段惰性身份即可，成本小于影响。
4. **Scope:** 属于 REQ-RQP-004 模型代际失效及 REQ-RQP-005 缓存安全回退，不能仅以局部 Reranker 缓存正确为由排除。
5. **Alternative:** 全局清完整 cache 也能修复但会无差别使其他模型/请求失效；v2 的身份命名空间更局部。接受该设计，未知身份安全 bypass；身份读取不得加载模型。并发旧任务只能写它开始时的旧完整 key/旧 score 代际。

**Regression:** 实际 Hybrid 的 sync/async 路径分别预热→换模型/clear→再次读取；新模型被调用且排名更新。首次惰性加载不产生永久 miss；未知身份禁用完整缓存而正常检索。

### RQP-C02 — Stale Failure Scores

1. **Fact:** `core/retrieval/reranker.py:165` 复制全部 metadata，`:166` 只设 applied=false；`core/retrieval/evidence.py:114` 与 `agent/skills/grade/per_doc_scoring.py:98` 优先使用残留概率/分数，不检查 applied。
2. **Reachability:** 将真实公开 rerank 成功输出用于新 query，再使 predict 抛错，独立 probe 得到 applied=false，但 evidence 与 grade 均为 0.9996646499。明确限定“已评分输入重用 + 本次失败”，并非声称新摄入原始片段必然带旧分。
3. **Cost and Impact:** 把本次未知显示成已知高相关，违反安全降级语义；清 producer 字段成本小。
4. **Scope:** REQ-RQP-002 的无效批次整体降级，以及本轮缓存命中/失败必须语义一致。
5. **Alternative:** 改所有消费者统一检查 applied 可作更广防御，但本轮更小等价修复是在 producer 输出边界清 `rerank_score/rerank_prob/rerank_probability`，保留独立 grade/检索信号。接受 v2；不得用 0 替代缺失值。

**Regression:** 成功输出→新 query 的预测异常/坏长度/NaN/Inf，两个消费者均不读旧 rerank 分；独立 grade 保留，原候选顺序与 top_k 不变，失败批次不入 score cache。

### RQD-01 — Concurrent Cold Loading

1. **Fact:** `core/retrieval/reranker.py:105` 在 `_load_lock` 之前检查 `_load_attempted`，首线程到 `:113` 就置 true；此时模型可能尚未构造完成。
2. **Reachability:** Event 阻塞 fake CrossEncoder 构造后，第二次 rerank 立即 fallback，第一请求释放后成功。第二结果 applied=false 且无 rerank_error，最终 status.degraded=false。现有 `arerank` 的线程卸载同样可触发。
3. **Cost and Impact:** 部署首次并发请求无实际加载故障却丢重排，输出依赖竞争时机。把失败判定留在现有锁内即可；无须单飞预测或新线程池。
4. **Scope:** 本轮直接修改 load 且承诺 sync/async 并发一致，属于 REQ-RQP-001/005；修复不改变模型失败后的 sticky fallback。
5. **Alternative:** “正在加载时立即降级”也可作为单独延迟策略，但当前未暴露这种策略与状态；接受 v4 的等待同一加载结果。额外等待仅发生冷加载，不把模型 predict 放进缓存锁。

**Regression:** Event 成功/失败构造 × sync/async 并发；构造一次，等待方成功时正常评分，失败时一致降级，无未知=0。测试等待必须有超时。

### RQD-02 — Current Document Identity and Isolation

1. **Fact:** `core/retrieval/reranker.py:169`、`:214` 仅以正文和浅 metadata 字典构造新 Document，既不传 id，也不隔离嵌套对象。
2. **Reachability:** 独立 probe 输入 id=current-document-id、nested.version=2；成功及 fallback 输出 id 均为 None；修改成功输出 nested.version=999 后，输入也变为 999。仅缓存 scalar 无法自动修复该输出构造。
3. **Cost and Impact:** 本轮承诺保留本次文档属性，丢 identity 会破坏有 id 的直接 caller；共享 metadata 使后续修改回写当前候选。两条输出路径使用同一安全复制方法即可。
4. **Scope:** REQ-RQP-003 及 design 的本次 metadata/对象隔离测试，不要求重构其他 Document producer。
5. **Alternative:** 单加 id 仍留下嵌套共享；接受 v4 的当前 Document 深拷贝。非标准不可复制 metadata 必须按已落盘策略安全复制/降级，而不能让成功后的复制异常再击穿 fallback。

**Regression:** 成功、cache warm 与失败路径都保留本次 id/source/content；同 text 不同 id/source 的新候选不取旧属性；修改输出嵌套 metadata 不影响输入/其他调用；不可复制字段不使热路径外抛。

## Accepted Tradeoffs and Implementation Checks

- 明确 Identity 比根据分数范围猜测归一化方式可靠；有限 raw 0.0 是有效值，对应概率 0.5，不能把它当 cache miss 或不可用。
- v3 将默认容量设 0、2048 留作实验候选，且 0 禁批内去重，使 control 可解释。只缓存有限 float，SHA-256 key 来自无歧义序列化；不储存问题正文或 Document。现有 LRU 的锁足够，不要求新增依赖或 single-flight。
- 容量小于批次时用本地映射回填全部原候选，不能回读已淘汰项。缓存读错重算，写错仍返回已经算出的分；缓存错误不得升级为模型评分失败。
- 模型替换/clear 的代际锁必须保护身份与写回资格；每次评分持有本地模型引用。旧请求允许完成，禁止污染新代际。模型仍按设计视为加载后不可变；原地改权重、tokenizer 或激活的 caller 须 clear/rebuild。
- 候选集、filter 权限边界、预算、阈值不变。批内去重只减少相同输入的 predict 工作量，输出必须映射回每个原候选且同分稳定排序。
- 接受 v3 数值最大绝对差 ≤1e-4、完整排名/决策/候选/metadata 不变、模型暖但评分缓存冷的 median 退化 ≤5% 的推广门槛。组件研究绕过完整缓存，另用完整缓存开启场景证明跨 filter/索引更新的有效复用；避免把已有完整 cache 的收益重复归因。
- 缓存默认是否推广由 Stage C 实测决定。当前只有设计和负向 probe，尚无本实现吞吐、尾延迟或端到端收益证明；质量修复可独立保留。

## Limits and Tracking

无已接受但转移到其他范围的问题，因此没有虚构外部 issue。未重新验证外部论文的效果，未进行真实 CPU 推理、GPU 对照或性能测量；仅核验当前/v3 CrossEncoder 契约、主 Agent 提供的局部 CPU 证据与本地确定性故障探针。

所有接受项在修复代码、永久回归、独立实现复验与提交证据齐全前保持 `open`。v4 设计阻塞已消除，允许进入红测试；此结论不替代后续 unit/E2E/golden、完整后端矩阵和研究门槛。

## Implementation Review

初次实现复评在相同隔离副本执行，先核对业务和三个新增测试文件的 SHA-256 与当前工作树完全一致。独立运行两个 unit 文件及 `tests/e2e/test_reranker_quality_boundary.py`：**47 passed in 2.13s**，日志 `/tmp/rag-rqp-defender-implementation-tests-green.log`。主 Agent 的 45 unit 红测、2 E2E 红测及 113 邻近回归日志已读取，但不冒称由本 reviewer 执行。

本 reviewer 首次运行设置 API embedding profile，却未同步关闭副本原有 native sparse 开关，在 collection 阶段触发配置校验；随后显式关闭该开关并重跑以上 47 项通过。该环境组合错误日志单独保留，不计入业务红绿证据。

### Verified Boundaries

| Boundary | Independent Evidence | Assessment |
|----------|----------------------|------------|
| 单个实例的首次加载并发 | 永久 Event 测试 sync/async × 构造成功/失败，4 项通过 | 锁内 attempted 判断正确；等待方复用同次成功/失败结果 |
| 当前与 v3 激活参数 | 两构造签名 golden 通过，raw→sigmoid/纠正状态相符 | 无需提升依赖下限 |
| 未知构造签名 | 额外 fake constructor 无激活参数，实际构造调用 0 次；安全 fallback、score=None、id 保留 | 不猜测激活；身份查询不加载，失败后身份稳定 |
| 严格标量/整体批次 | 长度错误、NaN/Inf、bool、字符串、二维数组、None 的永久回归通过 | 整批保留顺序，清旧 rerank 分，未把未知填 0 |
| 本次 Document | 成功、warm、失败 id/source/嵌套隔离及不可复制 metadata 回归通过 | 只复用 scalar，属性来自本次对象 |
| 成功后的旧概率 | 新 raw=-8 配旧 rerank_prob/rerank_probability，消费者得到低分 | 成功与失败均清 producer 旧字段；独立 grade 保留 |
| 缓存错误 | get/put/clear 抛错、非法命中、失败批次、容量小于候选数回归通过 | 有效预测不因 cache 故障被丢弃 |
| 缓存容量 0 | 额外 probe 对 get/put 装抛错哨兵，sync/async 两轮各 2 个重复文本，共实际预测 4 对 | 完整禁用 pair cache 与批内去重；合法 0.0 logit 被保留 |
| 模型代际 | 替换/clear/换实例的 sync/async 完整 cache 回归，以及旧在途评分回归通过 | identity 查询不加载；旧分不能进入新 score 代际 |

额外 probe 的日志为 `/tmp/rag-rqp-defender-implementation-probe.log`。同时独立确认下面两条恢复/发布边界。二者修复与永久回归验收前，本轮**实现门禁暂未通过**；这不撤销已接受的设计方向。

### RQP-IC01 — Transient Failure Admission

**Severity:** High，热路径失败恢复边界，按 Critic §2 High(a)。  
**Decision:** accepted；初次复评 `open / implementation pending`。

1. **Fact:** 当前 `core/retrieval/hybrid_retriever.py:755` 的 `_cache_put` 无重排失败准入条件；sync `:928` 与 async 成功返回前均保存本次 documents。pair cache 没存失败批次，不能阻止完整结果缓存存 fallback。
2. **Reachability:** 独立实际 Hybrid/Reranker，模型第一次 predict 抛错、后续可成功；sync/async 两个 probe 第二请求均命中旧完整结果，applied=false、predict_calls=1。清完整 cache 后第三次才 applied=true、predict_calls=2。无需更换模型/权重，容量 0 也能触发。
3. **Cost and Impact:** 一次暂时故障让相同请求持续降级，直到无关淘汰/索引变化/人工清理；在共享完整缓存写入处拒收显式 rerank 失败，成本小。
4. **Scope:** REQ-RQP-002/005 的失败批次与恢复边界；默认完整缓存会短路本轮评分优化，属于同一链路。
5. **Alternative:** 用短 TTL 只缩短错误持续时间、额外推进全局版本会影响无关请求；接受 Critic 的最小 admission 条件。本次 fallback 照常返回，不删候选、不补 0；重排关闭与成功结果仍可缓存。

**Required Regression:** sync/async 首次失败→同模型第二次恢复→第三次 warm；验证 None/候选原序、第二次真调用模型、第三次复用成功结果；HTTP/纠正状态从 degraded weak 恢复 accept。

### RQP-ID01 — Concurrent Singleton Publication

- **id:** RQP-ID01
- **severity:** High — `issue (blocking, must-fix)`；Critic §2 High(a)，同进程线程并发的冷启动边界，触及重排加载热路径。
- **location:** `core/retrieval/reranker.py:354` 的 `get_reranker` 无初始化锁；实例内加载锁在 `:135`，只能保护同一个已发布实例。对应 RQD-01 和 REQ-RQP-005 并发一致性。
- **symptom:** Event 只暂停真实 `Reranker.__init__` 的 `uuid4()` 步骤，第二线程同时调用真实 getter；两个调用者得到不同 Reranker，并各自成功加载 fake CrossEncoder。独立输出为 same_instance=false、model_loads=2。
- **impact:** 公开同步/多线程入口冷启动可重复加载模型、持有独立 score cache 和身份，增加内存与首次推理成本；若真实模型资源紧张，可引发其中一份加载失败。未运行真实 GPU，因此不宣称已实测 OOM。
- **root_cause:** singleton 的检查与构造/发布无互斥；实例内 `_load_lock` 无法覆盖先产生两个实例的情形。
- **recommendation:** 模块级初始化锁配 double check，只在首次构造/发布时持有；不锁住热路径 predict、不改接口和候选策略。
- **verification:** Event 暂停真实构造，让第二公共 getter 到达初始化锁；断言返回同一实例、构造/模型加载一次；同时保持已有同实例失败/成功回归。
- **status:** open — 已告主 Agent 与 Critic，等待最小修复、永久测试与独立复验。

**Five-Step Decision:** 事实由无锁 getter 源码支持；两实际线程的 Event probe 可达；重复模型加载成本大于一个冷路径发布锁；属于本轮已修的首次加载并发契约；单例实例内锁不是等价替代，因此接受补模块级双检锁。范围明确限同进程并发线程/同步 caller：单一 asyncio 事件循环内的 getter 本身没有 await，不能仅凭两个 coroutine 声称这段构造会交叠。Critic 已源级确认此限定，未冒称重复运行该 probe。

## Revision v5 and v6 Verification

v5 已在 `core/retrieval/hybrid_retriever.py:754` 的共享 `_cache_put` 排除启用重排但 applied 不为 true 的结果，并在 `core/retrieval/reranker.py:363` 增加 singleton 发布锁/双检。独立复验两项修复，不仅读取作者绿测：

- `/tmp/rag-rqp-defender-repair-green.log`：sync/async × 预测异常/坏 shape 共 4 组。第一次 degraded weak、相关性 None、完整缓存 size=0；第二次同模型恢复 accept；第三次成功 warm，预测总数为 2。
- 同一日志中的公共 getter 原 uuid4/Event 构造探针：第二线程确实到达发布锁并等待，最终实例数=1、真实 fake CrossEncoder 加载数=1、两请求均正常评分。
- `/tmp/rag-rqp-defender-implementation-final-tests.log`：包括新增 study 门禁测试的 4 文件 **57 passed in 5.17s**。该次验证使用已同步格式化的副本。

因此 **RQP-IC01 / RQP-ID01 = implemented, independently verified, commit pending**。初次复评的两个 High 实现阻塞解除；formal status 仍为 open，不能在提交证据缺失时记 closed。

v6 补完整链路属性检查时，主 Agent 红测暴露 RRF 构造 Document 丢 id。独立读取 `hybrid_retriever.py:1777`，确认其构造只带正文/metadata；接受仅传 `id=result.document.id` 的修正，不改变 `_get_doc_id`、fold 选择、去重或排序。修正后独立运行新增 sync/async filter/index-update 两项：**2 passed in 1.61s**，日志 `/tmp/rag-rqp-defender-filter-green.log`。验证同 query 不同过滤来源的本次属性，以及索引文本仅变一条时只重算一 pair；没有扩大到其他 Document producer。

## Study Measurement Review

研究脚本使用独立进程 AB/BA、显式 CPU 两线程，模型加载与首批单列；组件调用直接进入 Reranker，完整结果缓存没有参与其速度计时。predict wrapper 在实际调用处累计 pair 数；降级或返回候选数不全直接终止 worker；父进程 `check=True` 后才聚合。因此失败预测不能被当作快速成功样本。

`_document_fingerprint` 排除单独比较的 rerank_score，但覆盖 id、正文和其余 metadata；完整排名、状态、质量均逐行比较。score 容差与 cold median 门槛按 v3 执行，不能用耗时改善抵消排名/决策变化。

### Independent Recalculation

读取已完成的 `component-study` 四份原始 JSON，独立计算而未调用脚本的 `summarize`，也未运行模型。对照冻结的 dataset/corpus 验证预期 case/phase、唯一性、各阶段候选集合、全部有效耗时/分数；重新计算 Recall/MRR/nDCG、p50/p95、pair 总数、逐行输出一致性与最大 logit 差。数据和冻结源码 SHA-256 均与 provenance 相符；未重新读取大模型权重计算其 hash。

| Observation | Independent Result |
|-------------|--------------------|
| Coverage | 8 cases、8 chunks、4 processes、196 条预期观测全部存在 |
| Output agreement | 全部逐行排名、Document 指纹、weak/accept 状态与质量值一致 |
| Maximum absolute raw-logit delta | 0.0000095367431640625，小于 0.0001 |
| Cold median ratio | 0.9945105858654459，小于 1.05 |
| Warm predict pairs | control 128 → reuse 0 |
| Overlap predict pairs | control 128 → reuse 64 |
| Summary arithmetic | p50/p95、预测数量、质量逐项重算一致 |

证据 `/tmp/rag-rqp-defender-study-recomputed.log`。此结果支持这组 CPU 组件输入上的精确复用；全部候选已直接交给 reranker，不能视为真实检索召回率、无答案拒答率或生产端到端收益。默认完整结果缓存原本已覆盖相同请求，故不可把这里的 pure warm 数字宣称为新增整体收益。样本小且同一主机，支持主 Agent 继续默认容量 0、2048 仅作为显式实验选项。

### Gate Boundary

额外纯数据 probe 证实：直接向 `summarize` 传入“两边对称缺少 text_update”的人为截断记录，当前比较仍可通过，因为它只知道两边 row key 而没有独立预期 manifest。这不等价于当前 `main` 会把中断 worker 当成功：worker 逐固定 phase 遍历全部 case，任何中途异常使 subprocess 失败，当前冻结实测也已独立证明 196 行齐全。与 Critic 交叉核验后，不将不可达的半成品输入夸大成现有运行路径 High。该 helper 应限定用于本脚本完整 worker 产物；若未来开放任意历史报告导入/恢复合并，须先加入预期 manifest 校验。

### RQP-ID02 — Isolated Study Environment

- **id:** RQP-ID02
- **severity:** Medium — `suggestion (blocking)`；仅影响离线研究 CLI 的环境可执行性，不在在线检索热路径，故不适用热路径至少 High。
- **location:** `scripts/run_reranker_study.py:256` 的隔离环境强制 API embedding，但未重置继承的 native sparse 开关；`utils/env_utils.py:156` 明确拒绝该矛盾组合。
- **symptom:** 使用本地 BGE-M3/native sparse 部署配置启动脚本，强制 API 后 worker 的配置导入抛 ValueError；尚未到模型推理。独立依赖导入探针日志 `/tmp/rag-rqp-defender-study-profile.log`，inference_calls=0。
- **impact:** 同一可复现命令在常见本地部署配置下无法运行；显式已关闭该开关的冻结实验及其数值不受影响。
- **root_cause:** 为避免 embedding 加载而替换 provider 时，遗漏同时关闭组件实验不使用的 native sparse。
- **recommendation:** 仅在 study 进程的环境准备中设置 `MILVUS_SPARSE_INDEX=false`，不改生产 `.env` 或项目默认值。
- **verification:** 从 native sparse=true 的合成环境调用环境准备逻辑，断言强制 API 后该开关为 false，且配置导入通过；不加载模型/GPU。
- **status:** open — 已报主 Agent，待最小脚本修订与独立复验。

**Five-Step Decision:** 配置互斥事实成立；只需继承合法的本地 sparse 配置即可触发，不是恶意输入；影响局限于研究运行，但一项进程内覆盖即可解决；属于 REQ-RQP-006 可复现实验；要求用户每次额外记住环境开关不如脚本自行隔离，故接受修复。

## Final Independent Verdict

RQP-ID02 已修为 `scripts/run_reranker_study.py:227` 的 `study_environment`，返回独立环境映射，明确关闭无关 native sparse；`main` 在启动 worker 前应用。独立新增 cold-subprocess 回归 **1 passed in 1.92s**，另从继承 native sparse 的实际配置导入重跑原边界，确认导入通过、helper 不修改调用方环境、model_calls=0。日志 `/tmp/rag-rqp-defender-study-profile-green-test.log` 与 `/tmp/rag-rqp-defender-study-profile-green-probe.log`。本项为 **implemented, independently verified, commit pending**。

该修订仅改变实验环境准备。独立对冻结脚本与当前脚本做 AST 比较，`quality_metrics`、`summarize`、`_document_fingerprint`、`run_worker` 的函数体完全相同；当前 reranker SHA-256 仍与已完成实验 manifest 相符。无需把环境修复后的源码冒充为当时执行脚本，原始实验 provenance 保留其真实版本。证据 `/tmp/rag-rqp-defender-study-gate-boundary.log`。

独立验证分三轮覆盖本轮最终 60 项：先 57 项、v6 的 2 项跨 filter/更新集成、环境修复的 1 项；并非冒称单次执行了最终 60 项。额外 Event/故障/配置探针与真实实验原始记录重算均通过。本 reviewer 未运行主 Agent 负责的全量 coverage 矩阵，未调用真实模型、GPU、生成器或生产数据库。

### Withheld Evidence Analysis

独立读取已归档 `experiments/withheld-evidence.json`，校验输入 raw-logit 报告 hash、对应 gold IDs 和剩余候选；使用实际 `evaluate_evidence` 重新计算 16 条后验场景。

- 完整证据：新/旧语义均 8 accept。
- 从已保存排序中移除标注证据：新语义为 8 weak；对同一保存 raw logit 做旧双 sigmoid 代数重现，为 8 accept。
- 概率、最大分数、状态与归档值逐条一致；证据 `/tmp/rag-rqp-defender-withheld-recomputed.log`。

此项是已保存真实 CPU 分数的控制器后验分析，既未重新运行检索/重排，也未生成答案。它支持评分语义修正能恢复本组反例中的 weak 判定，不能表述为端到端幻觉率、生产无答案准确率或重新开展的模型实验。

### Final Tracking State

| Finding / Boundary | Independent Result | Formal State |
|--------------------|--------------------|--------------|
| RQP-C01 / C02 | 模型代际与成功/失败旧字段清理已验 | implemented / independently verified / commit pending |
| RQD-01 / RQD-02 | 共享加载结果、本次 id/嵌套属性隔离及 v6 RRF 传递已验 | implemented / independently verified / commit pending |
| RQP-IC01 | 瞬时失败不入完整缓存，恢复及成功 warm 已验 | implemented / independently verified / commit pending |
| RQP-ID01 | 公共线程并发 getter 只发布/加载一份实例已验 | implemented / independently verified / commit pending |
| RQP-ID02 | 研究进程配置隔离及真实 cold import 已验 | implemented / independently verified / commit pending |

最终结论：本轮运行时、集成与研究脚本修复可进入主 Agent 的全量验证收尾。小规模 CPU 组件证据不构成默认推广或端到端性能承诺；继续默认 score cache=0 的取舍接受。未伪造修复 commit，也未将任何 formal finding 标记 closed。
