# Defender review

2026-12-02 依据 85001cc 独立核对调用者和既有回归，随后复核 critic 的四项发现。设计采用以下约束。

| ID | Severity | Decision | Evidence and design |
|---|---|---|---|
| F-01 | High | defended-with-alternative | 由各传输入口持有已发送前缀，提取共同终态提交。设计 Review decisions 第 1 项。 |
| F-02 | High | defended-with-alternative | 保留实际迭代期间的原生锁、所属 SQLite saver 和关闭路径。设计 Review decisions 第 2 项。 |
| F-03 | High | accepted | 原件与工具分别核验，再依据最终保留材料决定可以陈述的结论。设计 Review decisions 第 3 项。 |
| F-04 | Medium | accepted | 既有 judge 已合并同一回答的 faithfulness / hallucination entailment；冷路径的共享保持 schema 缓存区分与 None。 |

## Rationale

- F-01。基线 `api/routers/chat.py:1137` 在终态快照与已发前缀冲突时抛公开错误；`api/routers/chat.py:1449` 仅在首个 token 之前允许熔断正文。先发一个 token，再收到另一开头的终态就能触发。前端和历史因而依赖这个接口。保存、采样与终态构造可以共用，前缀由流局部持有；此方案只需原有过滤和已有回归。
- F-02。基线 `agent/harness/orchestrator.py:1074` 的锁覆盖整个同步迭代；`agent/harness/orchestrator.py:1169` 的按 thread 异步锁覆盖异步迭代。用户在第一个事件后暂停可让第二个请求在同一会话尝试取得锁。保留这两个作用域成本低，判定和最终状态可以合并。不同会话独立的保证适用于异步入口，同步全图仍沿用原 SQLite 串行语义。
- F-03。基线 `agent/skills/tools/skill.py:54` 只将成功的工具消息写入 tool_evidence，`agent/skills/generate/skill.py:301` 记录真正进入生成的材料。成功的算术返回与越权、下线或裁剪后的原件可以出现在同一轮。将工具结果当作原件证据会影响用户判断，需保留两类证据及涉及方面的验证，失去的依据按未知处理。
- F-04。基线 `agent/eval/judge.py:483` 区分三个 schema 的缓存，`agent/eval/judge.py:1010` 共享答案级 NLI。不同 schema 下相同 prompt 可命中同一裸字符串缓存，故保留命名空间。继续复用已有聚合足以满足范围。如更改在线评分需另外证明调用数、失败计数和缺失项等价。

## Retrieval review

检索的改变与校验覆盖三个独立接口条件。基线 `core/retrieval/workflow.py:350` 及 `:436` 对单查询的同步/异步子身份和 query_transform 不同；`core/retrieval/hybrid_retriever.py:900` 和 `:994` 的整体异常分别尝试带原过滤的较弱腿或返回 degraded 空。异步 work.await_run 会在子 task 执行，`core/retrieval/workflow.py:496` 在该 task 内读取通道执行信息。合并规划并保留相应的 I/O 差异。

四处 RRF 分别按 chunk id/完整内容、source/parent/内容、内容前 500 字符，以及 entity/source 去重。各自规定原始 rank 或位置、首项/后项载荷、权重分母和并列顺序。可集中双命中累加，在适配层保留各自定义，并用同一组重复、并列、过滤和零结果变体回放。RAPTOR 与视觉索引已有共同的 generation 事务，后者还有资源目录重命名验证；共用来源筛选和激活元数据时保持这两个边界。

## Verification limits

设计评审可验证上述既有语义与可触发性。模型质量、工作池排队和 P95 由固定工作树验证，完整时延应包含失败请求，报告不能据代码减量外推。所有合并门禁在 tracking.md 标注实际状态。

## Retrieval verification

实现按运行边界独立提交。共享执行器为 35ea407，图评分及 RRF 为 9fd5bd2，Hybrid 通道为 74564c6，纠正检索为 b04fc3b，图存储为 7eb9890，摘要及页面索引为 b578bcf，会话工作线程为 aa4e6fd。

基线和候选使用相同的固定种子 80461 与相同输入，逐字段比较 156 次同步/异步工作流、120 组四路 RRF、48 次含 PPR 的图查询。排除墙钟耗时，其余文档、元数据、逐次 I/O、诊断和浮点评分全部相同。中间版本的随机变体发现三通道权重分母在 Python 3.13 的浮点累加舍入差异，已恢复原有累加顺序并重跑。

| Experiment | Baseline P95 ms | Candidate P95 ms | Material |
|---|---|---|---|
| Native optional stages | 0.603 / 0.593 | 0.031 / 0.030 | 并发 4，每次测 560 个调用，关闭 RAPTOR、视觉和 ColBERT |
| Graph retrieval | 0.886 / 0.660 | 0.307 / 0.314 | 单线程 BLAS，1200 个 96 维向量，每次测 100 次 top-20 查询 |

ABBA 重复使用同一固定检索文本与向量，仅测上述阶段。原分层与图/文件包定向回归分别通过 255 与 121 项。原生调度和图评分/批量 SQLite 查询的成本用例先失败后通过。重放、逐条收据和原始计时保存在同机的 `~/.cache/rag-architecture-reduction/retrieval-baseline/` 与 `retrieval-candidate/`。整问模型延迟与质量由正式评测单列。

## Ingestion and publication

ec8c8ca 保留每批发布状态的当前读与旧库按来源/哈希拒绝失效结果的规则。306 批、8,852 个候选逐项比较可见性，覆盖已发布、处理中、撤回、已删、旧记录、空或交叉身份，以及超过 SQLite 单次参数预算的批次。全部与 85001cc 一致。对每轮 120 次测量，32 候选 P95 从 0.181–0.187 ms 降至 0.112–0.115 ms，128 候选从 0.281–0.289 ms 降至 0.201 ms。精确点名读取只有在当前注册表的唯一活动文件、哈希、生成代与完整 manifest 均匹配时成立。

7e0b0e5 将 Milvus 写入前的向量、展示文本和动态标量字段准备从批次提交/失败处理分离。288 组稠密、原生稀疏、不同 late chunk、上下文化、短/零向量及丢失或重复回执的同材回放，286 次写调用及每组整体返回与基线相同。31a954d 让遗留 BM25 逐行消费原生迭代器，不再同时保留整库原始行列表；不能提供迭代器的旧后端仍走原查询。50e400b 使首次水合和稀疏检索使用同一个 worker。定向矩阵共 219 项通过，包含隔离 Milvus Lite 的真实 manifest 与删除流程；冷水合逐行用例先红后绿。

独立实测发现精确点名的首版只比较 ID，55 字符原件与保留同一 ID 的 13 字符存储前缀均被认定完整。14d1d99 后按上传现有算法逐个核对有序 manifest 的文本，两例分别返回 True / False。永久回归包含短前缀、历史 ID 和替换正文；该改动仅影响是否免除第二次相关性评分。

## Calculator answer

受控个人模式可在现有生成入口直接写出确有收据的二元乘法，仍执行依据核验、guard 与公开前复核。实际成功工具调用、参数、回执、最终工具证据需在本轮按 ID 对应；原件短句同时需要确定每一个对象的单位用量。仅凭两个数字出现在用户与原件中，会把“普通每件四枚，加急每件八枚”中的八枚错用于普通物品。存在多种规格、单位换算、多步算式、每多件的用量、冲突纠错，或任一证据已裁掉时，原控制流仍有任务要做。对应结果引用号取最终打包顺序；引用原句保持归属，连接词使用用户语言。

## Second review

F-05 接受。grade 条件边只返回下一节点名称，因此技能对象的 state_updates 不能把核对过的原件写入跨节点 reducer。F-06 接受。用于检索召回的标题包含关系不足以把拒答绑定到唯一文件。需要通过 compiled graph 和相近文件名变体验证源数据从实名节点写到终止生成；原件在两个阶段之间被撤回应失效。

F-05 新的实际图用例在 06ab6af 红，改由 rewrite 节点写入后，持久化跨请求重置、分代发布和近名矩阵独立运行 63 passed。F-06 的中英文单词前后缀及错误扩展名四例现在全部拒绝。独立另建两个仅大小写不同的已发布文件，两者原先均匹配；ddb4b56 后只有请求实际写出的文件匹配。

75c0ad0 的 36 槽完整审读核对持久化、公开回复与原件，实际工具收据除结果外进一步核对 checkpoint 中调用参数。新增独立 9 槽的两次计算同样核实操作数并正确完成。分类统计与逐槽可复算记录存于相应 `quality.json`，可据此区分有收据的工具改进与同时存在的语言/具体缺口问题。
