# Defender review

2026-12-02。按代码、触发输入、影响、修改成本及已有替代机制，独立复核六项发现。修订后的方案可以实施。原评审的六个现象均有可达入口，修复效果按逐项回归和实测记录追踪。[六项需求](../requirements.md) · [设计修订](../design.md#independent-review-revisions)

## Decisions

| Finding | Severity | Decision | Scope and design |
|---|---|---|---|
| F-01 | High | accepted | Fast 的正文与裁剪后的许可和引用共同验证，包括原文超过证据格式上限的情况。[设计](../design.md#evidence-and-budgets) |
| F-02 | High | accepted | API-only 可选判别设独立请求配额，复用发布边界，最多一次读取三段。[设计](../design.md#evidence-and-budgets) |
| F-03 | High | accepted | 补查缺项，重查发布状态后合并两轮证据，按原方面与完整集合判冲突。[设计](../design.md#evidence-and-budgets) |
| F-04 | High | accepted | 逐题区分错误与未评估。正常运行、回放、历史和回归比较采用同一口径。[设计](../design.md#answer-assertions) |
| F-05 | High | accepted | 适用于已存业务版本的索引。补默认返回字段，由真库确认同区冲突与分区兼容。[设计](../design.md#evaluation-and-retrieval) |
| F-06 | Medium | accepted | 共享单变体普通召回在整组保留和最终排序唯一时跳过 MMR 编码。其他调用契约由对照组覆盖。[设计](../design.md#evaluation-and-retrieval) |

## Design review decisions

| Finding | Severity | Decision | Trigger, cost and resolution |
|---|---|---|---|
| F-07 | High | accepted | 原证据和父段被转为 4,000 字的 wire 正文，支撑句可能已丢失，单看条数会误判。沿用子段原文或已核对引文即可复核支撑，避免为装包新增模型调用。[原文转换](../../../../core/retrieval/evidence.py#L118) · [设计修订](../design.md#evidence-and-budgets) |
| F-08 | High | accepted | 同请求多个工具可同时检索。SDK 默认可重试，定制参数传给通用工厂会替换全局单例。请求级原子限额配合本次使用的客户端选项，可保持预算与实际 HTTP 尝试一致，继续沿用进程模型配置。[模型工厂](../../../../models/llm_models.py#L142) · [设计修订](../design.md#L20) |
| F-09 | High | accepted | 即使对次轮缺项无支持，候选仍可能与首轮支撑的同区 active 版本冲突。每轮限额前保留已召回的有界窗口，可直接复用冲突分组和发布过滤，仍只派发缺项。[选择窗口](../../../../core/retrieval/selector.py#L78) · [冲突分组](../../../../core/retrieval/authority.py#L21) · [设计修订](../design.md#evidence-and-budgets) |
| F-10 | High | accepted | 分面子计划会清空方面，多查询会在各变体内部清空变换，融合器仍需消费中间排序。由外层分派显式授权，且将授权用于查询缓存身份，可在普通单变体这条已证实的调用链省去编码。[多查询融合](../../../../core/retrieval/query_transform.py#L397) · [设计修订](../design.md#evaluation-and-retrieval) |

四项都能在现有入口触发，修订已纳入本次设计。[独立 critic](critic.md)

## Findings

### F-01

Fast 在打包之前读取 workflow 的许可，再检查装入的证据。普通题的旧复核直接复制该许可。只要唯一高分原件没装入，生成仍可得到弱证据。序列化又会在 4,000 字处截断单段，即使装入条数相同，末尾原句也可能已经丢失。复用现有子段、精确纠错资格与相关性判断即可，无需增加模型操作。验收检查模型实际读到的文字和最终来源，并覆盖父段只保留非支撑文字的拒答。[Fast 入口](../../../../core/fast_mode.py#L320) · [旧复核](../../../../core/retrieval/coverage.py#L101) · [正文上限](../../../../core/retrieval/evidence.py#L130)

### F-02

缺少重排或 grade 信号时，实际决策以 weak 结束。完整请求的 Fast、Thinking 及同一请求内的工具调用可以继承相同预算，使用原子分类上限可阻止两个并发检索分别向模型发起一次请求。按 API 最终解析的 embedding provider 和显式开关触发，在可发布的排名前三段上作一次判别即可。保留片段自身的短引文，并逐字匹配对应的输入段，可把对其他字段的引文列为语义校准反例。现有模型工厂允许专用实例，能够直接限制 SDK 重试与请求剩余时间。验证须检查真实调用数、拒答或有据作答，以及请求完整耗时。[评分入口](../../../../core/retrieval/coverage.py#L17) · [弱证据终态](../../../../core/retrieval/corrective.py#L58) · [请求预算](../../../../core/request_budget.py#L108) · [独立模型工厂](../../../../models/llm_models.py#L280)

### F-03

旧工作流在批次非空时覆盖上轮证据，对全部方面重新派发。首轮只有甲，次轮只有乙时，可直接构造应答的联合集。沿用已有方面身份和支持记录，合并前排除已撤回正文，再按原范围核对所有 active 修订，可以同时减少一次无收益补查并避免使用旧版本。两轮取回相同子段、发布世代改变和冲突落在预算外的例子分别验证去重、发布与冲突判断。[批次替换](../../../../core/retrieval/workflow.py#L208) · [全部方面派发](../../../../core/retrieval/workflow.py#L254) · [冲突分组](../../../../core/retrieval/authority.py#L21)

### F-04

独立调用原版无 judge 评分器，18 道 golden 的统一空答与统一无关答各有 18 道越过 0.6，通过分布相同，16 道为 0.7，2 道为 1.0。同一进程把一条未知分记录传入旧 Replay 汇总时得到 `TypeError`。旧调用只保存生成证据的文字，还会在缺少该键时回退到检索上下文。验证声明引用需保留真实生成序号及对应证据身份，使用原文或已标记的断言。结构性标签和历史检索候选只能支持其各自已观察的指标。[评分](../../../../agent/eval/scorer.py#L119) · [生成证据提取](../../../../agent/eval/runner.py#L61) · [回放汇总](../../../../scripts/replay_eval.py#L178)

保留旧版本读法，并单列新版本的未评估数，可复用现有逐指标覆盖表和版本不同比较机制。评测 CLI、回放 CLI 与历史摘要都应兼容含未知分的完整运行。历史版本、真实无正文失败和全套没有可验证内容的情况，分别检查计数、均分分母与回归判定。[历史摘要](../../../../agent/eval/history.py#L91) · [总数与覆盖校验](../../../../agent/eval/history.py#L225) · [版本比较](../../../../agent/eval/history.py#L291)

### F-05

写入侧接受的适用区域属于动态字段，默认搜索结果按返回字段逐个转换。同族同权威的两个 active 版本会按空区域误分到一组。直接加入已有字段即可恢复分组，无需修改冲突算法。在同一临时 Milvus Lite collection 写入两个地区、同一地区两个版本及旧式无区域记录，可以分辨读端修复与冲突规则放宽。[写入](../../../../documents/milvus_db.py#L555) · [命中转换](../../../../documents/milvus_db.py#L693) · [冲突分组](../../../../core/retrieval/authority.py#L21)

### F-06

普通单变体、候选恰好填满所有槽位且各父段不同时，MMR 可计算三段向量而下游恢复原顺序。低层调用者直接观察 MMR 顺序，分面和可选渠道融合也可能观察中间名次。只有共享工作流明确保证下游排序唯一时才能省略这次编码，允许短路的计划必须与直接调用区分缓存。扩大池、分数并列和父段重复为对照。受控编码数和实测检索 P95 各自报告。[编码](../../../../core/retrieval/mmr.py#L90) · [调用位置](../../../../core/retrieval/hybrid_retriever.py#L794) · [可选渠道融合](../../../../core/retrieval/workflow.py#L490)

## Measurement scope

本次独立重放证实了无 judge 的两组假阳性及旧 Replay 对未知值的错误。规则标注提供声明级校准。MMR 的服务延迟以同机对照为准。

### Rule-only calibration

按默认 golden 复跑无 judge。空答由原先 18/18 通过变为 18/18 失败。统一无关答由 18/18 通过变为 16 道失败、2 道未评估。两道未评估问题没有内容断言。带显式断言且有参考正文的 14 道题逐一输入其原参考答案，14/14 通过。单独输入三种真实系统核验页脚及 profile 免责声明，三种都判回答失败。

在同一组寄件与柜台手册中，把“寄件十八点、柜台二十点”各自配上正确证据后得到 1.0，等义的“下午六点前寄件、柜台晚上八点关闭”也得到 1.0。仅交换两项事实所属的对象，并让引文继续跟着数值，初版规则仍给 1.0。将对象和数值绑定到同一声明后，复查得到 0.0。[配对样本](../../../../tests/fixtures/rule_answer_calibration.json)

### API-only model calibration

使用进程内 `POST /api/chat` Fast，通过本机 OpenAI 兼容接口调用 Qwen3.5:9b。向量和稀疏两路固定返回同一组三段合成候选，真实执行 Hybrid RRF、共享工作流、模型、输出检查、来源发布和独立 SQLite 会话保存。六题包含两个可答问题、两个同型号错字段问题和两个原文缺项问题。两道可答题的正文分别位于第一、第二段。每个问题在两种设置下各跑四次，交错开关，轮换题序，并发为一。一次预热后开始计数，各请求关闭生成结果缓存。完整耗时从测试客户端发出请求到读取 HTTP 响应，以最近秩计算 P95。

| Setting | Correct value and cited source | Wrong-field answers | Missing-field answers | Retrieval calls | Grader / generator HTTP calls | Full response P50 / P95 |
|---|---|---|---|---|---|---|
| Default off | 0/8 | 0/8 | 0/8 | 48 | 0 / 0 | 4.05 / 4.73 ms |
| Enabled | 8/8 | 0/8 | 0/8 | 40 | 24 / 8 | 404.07 / 1,572.31 ms |

48 次请求的已检查正文和来源均保存到各自的会话。模型客户端实际发出的 HTTP 次数与各请求的 `support_grade`、`generate` 计数相符。结果刻画这六道合成题上的误拒和误放，公网传输、远端模型排队及实际索引读取延迟需要在对应部署测量。

额外将两个可答问题的支撑原文都移至第三段，开启时两题均返回正确值并引用证据 3，关闭时两题均拒答。保持候选和问题相同，将判别服务定向到拒绝连接的本机端口，观测到一次失败判别、零次生成、最终 `max_relevance=None`，客户端收到已保存的拒答。

首轮实测发现，当模型明确给某段 0.0 而次轮重新检得相同原文，其判分会丢失。跨轮复用同一来源、发布世代和正文的判分后，重新执行表中全部 48 个请求。开启判别的 16 个错字段或缺项请求全部保留实测最高分 0.0，未给判词的片段保留未知。

### API-only ingestion and search

通过 `POST /api/documents/upload` 分别上传收货、发货、封存三份合成 TXT。详情接口显示三份均已 indexed，临时 Milvus Lite 2.5.1 和仓库的 BM25 索引各包含三段对应原文。保留真实录入、发布、稠密检索、稀疏检索及 RRF。embedding 使用八维确定性替身，按材料中型号和业务词的出现构造单位向量。判别和生成使用本机 OpenAI 兼容接口的 Qwen3.5:9b。

问题为“根据收货手册，AL-17 的入库温度上限是多少摄氏度？”。收货手册记载入库上限 7 摄氏度，发货手册记载出库上限 12 摄氏度。开关两侧的首轮搜索均得到如下顺序。

| Rank | Source | Dense inner product | BM25 | Normalized RRF |
|---|---|---:|---:|---:|
| 1 | `AL-17-receiving.txt` | 1.000 | 5.738882 | 0.016393443（1/61） |
| 2 | `AL-17-shipping.txt` | 0.750 | 2.881515 | 0.016129032（1/62） |
| 3 | `BZ-28-sealing.txt` | 0.000 | 0.144358 | 0.015873016（1/63） |

关闭时，同一问题检索两轮，独立分为未知，Fast 拒答，模型 HTTP 调用为零。开启后只检索一轮，独立分为 1.0，Fast 回答“7 摄氏度”，并以证据 1 引用 `AL-17-receiving.txt`。请求账本与客户端均记录一次判别、一次生成。两次回答均写入隔离会话库。这一小组未预热，各设置仅测一次完整 HTTP 返回，分别为 60.14 ms 和 20,282.78 ms。
