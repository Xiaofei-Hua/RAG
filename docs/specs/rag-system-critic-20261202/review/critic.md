# RAG System Critic Review

2026-12-02。评审对象为 `perf/rag-readiness-foundations` 工作树，基点 `53bbbf0`，包括未提交的共享工作流与个人部署策略。当前结论来自组件探针、临时 Milvus Lite 实库及独立的 critic 和 defender 复核。端到端成绩引用业务快照 `ddb4b56` 的冻结记录。个人预设的适用条件为原装 general profile、本地 Ollama、Qwen3.5:9b 和 BGE-M3。[策略选择](../../../../core/rag_architecture.py#L67) · [冻结范围](../../shared-rag-workflows/validation.md#L59) · [独立裁决](defender.md)

## Decision

优先修复两个方向相反的错误。Fast 可能在裁掉唯一有用的证据后继续生成。API-only 的默认配置则可能在两路均找到正确证据时拒答。生成判定应使用当前保留的片段，记录哪些片段能支撑哪个答案要点，以及判断来自哪个信号。可以复用现有证据和分数，只在支持信息缺失时追加判别。

五项 High 涉及答案正确性、部署可用性或评测误判。另有一项 Medium 性能发现，已验证多付出的编码次数，实际服务耗时收益待测。全部保持 open。[追踪矩阵](tracking.md)

**praise**　现有评测会把超时计入完整请求 P95，核对实际引文，并保留引入回退的题目。一道缺项问题曾从 26.66 秒的具名有据回答退化为 3.58 秒的笼统拒答。这份记录足以说明为什么性能实验要同时看两版共同答对的请求、误拒答率和全部请求耗时。[逐题复验](../../shared-rag-workflows/validation.md#L55)

## Measured baselines

| Pipeline or workload | Qualified | Full-response P95 | Conditions |
|---|---:|---:|---|
| Haystack，BM25、PromptBuilder、Qwen | 25/30 | 9.465 s | 仓库历史同机原型。框架查询入口至完整正文 |
| LlamaIndex，BM25、compact、Qwen | 26/30 | 9.919 s | 同批 38 份文档、同一 Qwen、并发 4 |
| 当时的本项目 Fast，K7 | 30/30 | 7.766 s | 同批题。经实际 HTTP/SSE、引用发布和会话保存 |
| 较新冻结版 Fast / Thinking | 30/30、30/30 | 8.842 s、19.750 s | 两种模式各回答同一组 30 题。合计 60 槽的完整 P95 为 16.556 s |
| 较新冻结版原独立集 / 迁移复验 | 36/36、10/12 | 22.514 s、13.788 s | 迁移集有两道 Thinking 失败 |
| 首轮封存后用于诊断的复验 / 冻结后另出题盲测 | 4/9、9/9 | 11.643 s、13.378 s | 各为 6 道题、9 个模式槽。九槽 P95 即最大值 |

框架原型只进行了 BM25 加单次合成。正式系统额外实现发布世代、纠错、会话和工具，计时边界也不同。表中数值可以回答哪条已测管线在这份语料上交付得好。比较框架本身的开销还需要给两边相同的检索、证据、提示和发布条件。[原型配置与同机实测](../../personal-rag-architecture/validation.md#L62) · [冻结版正式、迁移与盲测](../../shared-rag-workflows/validation.md#L30)

## Findings

### F-01 · Fast retains the decision after losing its only relevant passage

| Field | Evidence |
|---|---|
| Severity / label / status | High · issue (blocking, must-fix) · accepted-by-defender / open。普通查询的生成入口可与当前证据的判定相反。 |
| Location | [按状态、权威、修订、相关性依次排序](../../../../core/retrieval/authority.py#L43) · [按序装入预算](../../../../core/retrieval/evidence.py#L335) · [非分面查询直接沿用原判定](../../../../core/retrieval/coverage.py#L101) · [Fast 生成前分支](../../../../core/fast_mode.py#L320) |
| Symptom | 问“请问寄件截止时间是几点？”。三个各约 1,200 字的片段都可发布，唯一写有“十八点”的原件，其重排 logit 为 3.0。另两篇已标 active 的无关原件为 −3.8、−4.0。裁前为 accept。Fast 的 2,048 token 预算只装入后两篇，仍返回供模型生成的上下文。只对保留片段重新运行原判定，结果为 weak。 |
| Impact | 模型收不到唯一支持答案的原句。控制实验另用一条超预算的强证据及一条短弱证据，在没有状态排序差异时也复现。此实验止于模型输入。 |
| Root cause | 普通题用裁前候选的最高相关性获准生成。裁后复核实现了分面覆盖，却直接复制了普通题的判定。跨文档全局优先排序会进一步挤占预算。 |
| Recommendation | 装包时优先给支持问题的可发布片段留位，过长父段沿用已有子段回退。证据确有裁剪时，在最终片段上复用已有判断，并保留人工精确纠错等独立依据。权威和修订优先比较同一事实、同一适用范围的来源。 |
| Verification | 对照全部可装入、唯一支撑被挤出、支撑子段能装入、分数未知四种输入。检查生成调用次数、最终引用、被保留的答案要点，以及有证据时的误拒答率。 |

### F-02 · API-only can retrieve the answer and still refuse it

| Field | Evidence |
|---|---|
| Severity / label / status | High · issue (blocking, must-fix) · accepted-by-defender / open。影响一个正式支持的部署组合下的普通文档问答。 |
| Location | [Docker 默认关闭重排](../../../../Dockerfile#L65) · [API-only 模板](../../../../deploy/env/api-only.env.example#L18) · [归一化 RRF 的输出](../../../../core/retrieval/hybrid_retriever.py#L1307) · [可用于判定的评分信号](../../../../core/retrieval/coverage.py#L17) · [缺分时的状态](../../../../core/retrieval/corrective.py#L58) |
| Symptom | 令一个普通片段直接写明 RFC-9110 的用途，稠密、稀疏两路都把它排第一。真实 HybridRetriever 的 RRF 输出 1/61，关闭 Cross-Encoder 后没有重排或 grade 分。经共享工作流查询两轮，Fast 仍为 weak、生成耗时为零。对同一份材料提供有效的 0.95 重排信号，工作流首轮即 accept。 |
| Impact | 已找到的普通文档不能支持正常 Fast 作答。Thinking 走同一共享检索时也会遵守终态。低层直接检索、显式旧路径和有独立依据的人工纠错有不同契约。 |
| Root cause | RRF 名次能够排候选。生成判定需要独立的支持信号，API-only 的默认组合关闭了主要信号提供者。Thinking 的可选逐片评分位于共享检索之后。[调用顺序](../../../../agent/skills/retrieve/skill.py#L395) |
| Recommendation | 候选非空、缺乏评分时，在共享边界试验一次小批、限额的支持度判别，只处理最有希望的片段。缺失或调用失败沿用 unknown 和安全终态。RRF 继续只用于排名。 |
| Verification | 同一 API-only 设置回放直接给答案、同名对象但字段错误、原件缺项、评分器不可用四类。分别报告可答题误拒率、缺证题误答率、每题额外调用及完整 P95。 |

### F-03 · A corrective retry discards previously supported facets

| Field | Evidence |
|---|---|
| Severity / label / status | High · issue (blocking, must-fix) · accepted-by-defender / open。两轮互补的有效证据最终不能支持比较作答。 |
| Location | [决策产生缺项和重试动作](../../../../core/retrieval/corrective.py#L69) · [重试计划](../../../../core/retrieval/planner.py#L108) · [批次替换](../../../../core/retrieval/workflow.py#L208) · [重新遍历全部方面](../../../../core/retrieval/workflow.py#L254) |
| Symptom | `Alpha vs Beta` 首轮只得到 Alpha，第二轮只得到 Beta，二者各自命中方面的评分为 0.90。实际子查询为 Alpha、Beta、Alpha、Beta，每方候选预算从 12 增到 24。最终只保留 Beta，覆盖 1/2，返回 weak。相同范围的两个片段合并后可通过现有判定。 |
| Impact | 同时产生一次多余的已覆盖方面查询和一次可答题拒答。这里的四次计数是受控后端查询。 |
| Root cause | 决策已算出缺失方面，重试只把动作名传给规划器。第二批只要非空便整体替换首批。 |
| Recommendation | 保留仍在同一过滤范围、仍可发布的首轮支撑片段，第二轮按缺项取证，复用已有去重、版本冲突和最终覆盖检查。保留一次纠正的上限。 |
| Verification | 对照两轮互补、同一片段支持两方、其中一方在第二轮前撤回、同范围版本冲突。观测双侧覆盖率、实际子查询数和最终引用。在本例中预期两方均有证据，查询由四次降至三次。 |

### F-04 · Rule-only evaluation passes empty and unrelated answers

| Field | Evidence |
|---|---|
| Severity / label / status | High · issue (blocking, must-fix) · accepted-by-defender / open。整套默认 golden 都能在正文完全无效时越过逐题通过线。 |
| Location | [规则权重](../../../../agent/eval/scorer.py#L119) · [无 judge 的合成分](../../../../agent/eval/scorer.py#L173) · [空标签的覆盖分](../../../../agent/eval/scorer.py#L228) · [默认 0.6 通过线](../../../../agent/eval/runner.py#L26) · [实际判分](../../../../agent/eval/runner.py#L296) |
| Symptom | 加载仓库 18 道 golden。固定意图正确、来源数达到该题要求，直接调用真实 `EvalScorer(use_judge=False)`。统一空答与统一回答 `irrelevant cactus` 两组都 18/18 合格，各有 16 题得 0.7、2 题得 1.0。 |
| Impact | 规则评测的通过数无法识别这两种严重内容回退。正式 30 题另有独立语义和引用复核。历史比较还会检查指标覆盖与均分变化。 |
| Root cause | 期望章节为空就得到 0.3，再加正确意图 0.2 和足够来源 0.2，已经越线。空关键词列表还能再得 0.3。 |
| Recommendation | 空正文直接记为回答失败。把路由、来源数量保留为单项指标，缺标注的内容维度保持未评估。有可验证答案断言时单列内容通过，只有结构信号时将“语义正确”记为未知。 |
| Verification | 用正确改写、空答、无关答、关键值反转、引用错位组成配对组，分别测误放与误拒。沿用仓库现有语义评审标定边界。[现有 golden](../../../../data/eval/golden.yaml) |

### F-05 · Milvus search loses the applicability of a revision

| Field | Evidence |
|---|---|
| Severity / label / status | High，限使用版本元数据的结构化知识库 · issue (blocking, must-fix) · accepted-by-defender / open。原本应分别适用的资料可被判为冲突，阻断回答。 |
| Location | [动态字段写入](../../../../documents/milvus_db.py#L555) · [默认返回字段](../../../../documents/milvus_db.py#L63) · [搜索结果转换](../../../../documents/milvus_db.py#L693) · [冲突分组](../../../../core/retrieval/authority.py#L21) |
| Symptom | 临时 Milvus Lite 2.5.1、四维合成向量。用 `add_documents` 写入同族同权威、状态均为 active 的北区修订 1 和南区修订 2。标量查询能读回两地，默认向量检索后两条 `applicability` 均缺失，证据判定变为 conflict。在内存配置里补回该返回字段，重查同一库即消除误报。 |
| Impact | 通过 Python 或既有 collection 提供适用范围的部署会遇到虚假冲突。普通文件上传只接收文件，没有通用业务元数据表单。[上传入口](../../../../api/routers/documents.py#L296) |
| Root cause | 写端保留该标量，读端的字段列表遗漏了它。冲突判定使用 `(document_family, applicability)`，所以不同区域落入同组。 |
| Recommendation | 默认检索返回并传递已存的 `applicability`。已有字段的 collection 可直接读出，保留老记录缺字段的处理。 |
| Verification | 真库写入并查询两组。北区与南区应分组，同为北区且同权威的两个 active 修订仍应报告冲突。 |

### F-06 · MMR can re-encode passages without changing the final output

| Field | Evidence |
|---|---|
| Severity / label / status | Medium · suggestion (non-blocking) · accepted-by-defender / open。已复现额外计算，服务端耗时收益待测。 |
| Location | [普通计划预算](../../../../core/retrieval/planner.py#L297) · [先重排再选多样性](../../../../core/retrieval/hybrid_retriever.py#L794) · [重新编码候选正文](../../../../core/retrieval/mmr.py#L90) · [最终排序](../../../../core/retrieval/workflow.py#L208) |
| Symptom | 普通语义首轮 `rerank_k = selection_k = final_k = 3`，三段来自不同父段且分数无并列。固定候选、重排分和向量，打开最大边际相关性选择（MMR）多编码一批三段，次序从 A、B、C 变为 A、C、B，最终排序又恢复 A、B、C。关闭 MMR 得到相同的最终顺序。 |
| Impact | 在这个分支付出了正文编码成本。候选多于槽位、父段重复或有并列时，MMR 有机会改变结果。 |
| Root cause | 多样性选择工作的候选池已收窄到返回数，后续阶段又取得最终顺序的决定权。 |
| Recommendation | 先对这个分支做开关消融，按实际后端计文档编码数。多样性确有需求时再对照较宽的候选池和保留多样性排序的方案。 |
| Verification | 固定最终 k，分别构造跨来源重复和互补场景，测文档编码数、最终独立来源和事实覆盖、检索 P95。实测前不给出 GPU 提速比例。 |

## What to borrow from peers

| Project or research | Mechanism | Transfer to this repository |
|---|---|---|
| Haystack / LlamaIndex | Haystack 用组件组合检索、融合与回答。LlamaIndex 的 compact 合成在模型窗口内合并证据。 | 保留二者的单次合成作为低成本基线。下一组对照给三者同一批最终证据、相同 Qwen 与输出额度，独立比较“单次合成”和“追加控制与核验”的配对收益。[Haystack DocumentJoiner](https://github.com/deepset-ai/haystack/blob/main/haystack/components/joiners/document_joiner.py) · [LlamaIndex response synthesizers](https://developers.llamaindex.ai/python/framework/module_guides/querying/response_synthesizers/) |
| Vespa | 多阶段排名可分别设置便宜的初排、昂贵复排的候选数及最终特征组合。 | 用同样的思路给 RRF、交叉编码器、权威与 MMR 明确分工。固定输出 k 分别测边际收益，检查后一阶段是否抵消前一阶段。这直接对应 F-01、F-06。[Vespa phased ranking](https://docs.vespa.ai/en/ranking/phased-ranking.html) |
| Sufficient Context / ReflectiveRAG | 前者根据上下文能否支撑答案分析误答与误拒。后者按已有证据充分性决定是否改写，并筛除冗余。 | 对 F-01、F-02 分别记录“召回已找到”和“装包后仍足够”。对 F-03 用缺少的方面决定下一次查询，先用现成的方面、片段和评分。新增判别调用的成本计入本机端到端对照。[Sufficient Context，ICLR 2025](https://research.google/pubs/sufficient-context-a-new-lens-on-retrieval-augmented-generation-systems/) · [ReflectiveRAG，EACL 2026](https://aclanthology.org/2026.eacl-industry.27/) |
| RAGChecker / BERGEN | RAGChecker 以答案声明区分检索和生成的责任。BERGEN 固定检索器、重排器、生成器等实验组件以便复现比较。 | 复用现有逐题证据，记录“必要事实已召回、进入最终上下文、被回答正确引用”三个结果。先给错误答案负例标注，再选方案。这直接对应 F-04。[RAGChecker](https://www.amazon.science/publications/ragchecker-a-fine-grained-framework-for-diagnosing-retrieval-augmented-generation) · [BERGEN](https://aclanthology.org/2024.findings-emnlp.449/) |

## Performance and generalization

**优先测 Thinking 把时间花在哪里。** 从冻结包 `formal/{thinking,fast}-c4/result.json` 的 `passes[0].samples[*].metadata.request_cost` 按 `operations.*.started` 重算。30 次 Thinking 有 48 次检索操作、126 次模型操作，其中意图 30、grade 19、rewrite 4、judge 35、生成 27、agent 10、transform 1。30 次 Fast 为 43 次检索、28 次模型操作。Thinking 的按请求累加阶段耗时中，意图约 121.20 秒、核验 112.47 秒、生成 109.20 秒、检索 15.17 秒。这是并发 4 下各请求发布前记录的等待与运算时间，不能相加当成用户耗时或 GPU 时间。Wren G7 缺项题 7 次检索、2 次改写后正确作答。另一正式题耗时 32.81 秒并触及 grade 上限。[原始请求成本](../../shared-rag-workflows/validation/evidence.zip) · [请求级预算](../../../../core/request_budget.py#L14)

**把预算试验放在证据增量上。** 当前已有请求级总时限、模型操作上限和分阶段配额。固定模型、索引、并发与发布契约，交错运行两版，只改变“是否按新增支撑片段或未覆盖方面决定再次查找”。相同证据足以支持明确缺项说明时可以停止，真的缺另一个方面时仍需补检。分别报告正文及引用合格率、可答题误拒率、每题控制与核验调用、共同答对题的配对时差、全请求 P95。给意图、生成和核验分别计时，这样能识别节省来自哪个阶段。[冻结题的成功与回退](../../shared-rag-workflows/validation.md#L40)

**数值直接回答有清楚的适用范围。** 当前 `comparison_task` 要求风量类属性及特定中英文完整句式。在正式 30 题上逐条运行匹配器，命中 2 题，均为双语风量题。历史相同证据消融中，该路径把生成调用从一次减为零，保留发布检查。要决定是否推广，盲测应留出属性、单位、措辞和工况，含不同条件下不得直接比较的反例。单列快路命中率、误触发率，以及回退到模型后整题答对的比例。[识别语法](../../../../core/retrieval/comparison_plan.py#L13) · [同证据消融](../../rag-qualified-latency/validation.md#L62)

**扩大索引前先选能区分候选方案的题。** 此前的正式短文档静态检索，Dense 与 BGE-M3 MaxSim 都在 top-3 找齐 27/27 个已标注问题的所需来源，CPU 打分 P95 分别为 0.048 ms 和 4.414 ms。决定多向量、图检索或更大候选池的适用条件，需要跨段、多跳、近似型号和长表格。仓库已有 CMRC2018、HotpotQA、SQuAD2 共 64 题的小型公共评测包，其中 16 题留出，可先复用，再补新业务原件。[同权重多向量实验](../../personal-rag-architecture/validation.md#L34) · [仓库公共评测语料](../../../../data/benchmark/public_qa/README.md#L3)

## Suggested sequence

1. 先用 F-04 的内容负例标定评测，同时修 F-01。让“真正有依据地回答”与“正确拒答”都能单独计量。
2. 对使用 API-only 的部署，将 F-02 列为首项上线验证。对本机个人部署，优先 F-03 的缺项补检。结构化版本库的 F-05 可以独立修复、单独用实库验证。
3. 用通过前两步的相同版本做 Thinking 控制调用和 F-06 两组独立消融。先比较质量相当的方案，再按每题模型调用和端到端 P95 做取舍。保留两种模式、各类查询与两种部署的分别结果。

## Checks performed

本次执行了真实 Fast 生成准备和评分器、受控后端的共享 workflow / 混合检索 / MMR、隔离 Milvus Lite 写读，以及冻结包的请求成本复算。模型输入探针在模型调用前结束。端到端 GPU 延迟与同机框架数据引用仓库归档，本轮未重新压测。六项验证的证据范围与建议回归见[追踪矩阵](tracking.md)。

定向用例集如下，执行时使用仓库现有环境并关闭 pytest 结果缓存。

```bash
uv run --frozen --no-sync python -m pytest -p no:cacheprovider -q \
  tests/unit/test_facet_support.py \
  tests/unit/test_eval.py::TestScorer \
  tests/unit/test_rag_core_correctness.py::TestScoreSemantics::test_all_missing_signals_are_unavailable_not_zero \
  tests/e2e/test_comparison_plan_api.py
```

隔离本地 dotenv、自动选择策略时为 **60 passed，2 failed**。相同环境显式设置 `RAG_ARCHITECTURE=configured` 为 **62 passed**。用工作区常规环境单独重跑上述两个失败项也均失败。第一个 golden 断言旧查询“晨星泵”，当前规划会生成“晨星泵 额定压力”。第二个受控后端只对旧形式返回文档。建议让这两条夹具声明所测配置，并分别覆盖个人预设的查询与最终回答。此差异不能直接推断真实模型答题失败。[两个受配置影响的测试](../../../../tests/unit/test_facet_support.py#L17)
