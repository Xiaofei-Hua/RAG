# Defender review

评审版本 a46877f。七个业务目录使用固定行数口径，检索保持不可用信号、通道顺序和各入口的原生同步或异步所有权。可选通道和旧数据兼容都在应用现有路径下验证。

| Finding | Severity | Decision | Evidence |
|---|---|---|---|
| C-01 | Medium | accepted | 既有 count.py 在 count_file 对实现、docstring 和独立注释分别计数。仅删注释不会缩短执行路径，逐轮记录实际行为变化。 |
| C-02 | Medium | accepted | GenerateSkill._prepare_evidence_unchecked 对空证据列表与旧消息分别处理，AgentHarness._skill_runnable 还承载条件边返回值。这两处若变更，复用已有状态和发布测试，对照真实输入输出。 |

## Scope

本轮可在保留兼容入口的条件下替换图路径搜索和证据多样化步骤。案例含有平分、空集合、禁用以及无法获得评分的退化路径。真实回答耗时同时包含模型与队列耗时，微基准只能归因到所测阶段。

## Implementation review

本次验证从 `4e0f033` 起算，计数沿用七个业务目录的 `count_file`。以下七个提交合计减少 242 个业务非空行，其中实现 134 行、独立注释 39 行、docstring 69 行。各项定向测试有交集。

| Commit | Mechanism | Nonblank delta | Verification |
|---|---|---:|---|
| `5d492e4` | 多源图遍历共享扩展，MMR 增量维护已选证据的最大相似度 | −78 | 三项旧版失败，43 项通过。720 组图与向量样本的排序一致。64 取 16 的 MMR P95 从 1.250 降至 0.097 ms，24 节点 12 种子的路径从 0.122 降至 0.031 ms，PPR 从 0.310 降至 0.158 ms。 |
| `12d00ae` | 流式输出在原文偏移上解析嵌套推理标签 | −73 | 20,000 个切块流逐前缀及缓冲长度一致，覆盖畸形标签和截断。新增回归保护 Unicode 字符导致的偏移错误，API 和流等 118 项通过。 |
| `cdcd03b` | SQLite 会话消息使用同一事务前插，兼容旧库的索引顺序 | +1 | 旧版重现唯一约束失败，34 项通过，覆盖旧消息、单条/成对写入、重放和截断。 |
| `a8272a6` | RAPTOR 和视觉索引复用进程内索引的首次构造和关闭 | −4 | 索引与存储 109 项通过，另验证关闭期间的重入。七类单例共用装饰器的试验出现 155 通过、1 失败，运行中替换的重排器锁未被采用，已放弃扩大合并。 |
| `ef65c00` | Markdown 按来源位置生成章节，复用加载器已有文档 ID | −27 | 420 组文档的内容、元数据、顺序、祖先及计数一致。127 项通过。额外已有 ID 测试旧版失败、候选通过。1,800 个元素的 P95 为 2.456 和 2.407 ms。 |
| `38a346b` | BM25 按来源先过滤，同一请求复用相同词频、文长的贡献，并清除空索引的旧统计 | −59 | 删除最后一个来源的旧版断言失败。71 项通过。3,600 段上 140 组查询与来源的排名及得分逐项相同。单来源 P95 从 1.592 降至 0.677 ms，全 90 来源为 2.581 和 2.598 ms，无过滤从 2.425 降至 1.974 ms。 |
| `b826dbf` | BGE-M3 的 dense 和文档 ColBERT 入口只执行各自读取的表示头 | −2 | 旧版两个多算表示头用例失败，候选 83 项通过。对同一个随机单层 CPU 编码器调用安装版 FlagEmbedding 的原生前向，单独取头和一起取头的 96 对张量逐位相同。 |

上述时间均为指定组件的 CPU 微基准，端到端真实回答和合格率由冻结交付版本单独测量。BM25 的词频缓存只存活于一次查询，最坏情况下与本次命中的不同词频和文长组合数成正比。

## Consecutive replacement trials

**Round 1. SQLite FTS5.** 在内存 SQLite 上构造全文索引，沿用项目的中英文分词，对 token 做一一映射以排除 SQLite 再分词的影响。第一版使用原生 `bm25()`，第二版从 `fts5vocab(instance)` 读取词频后应用现有 IDF、文长参数和确定性的平分顺序。SQLite 的原生公式固定 `k1=1.2` 和 `b=0.75`，当前项目允许配置这两个值。[SQLite FTS5](https://www.sqlite.org/fts5.html#the_bm25_function)

| Corpus | Chunks / queries | Native ordered top-4 changed | Recall@4, current / native | P95 ms, current / native / compatible |
|---|---:|---:|---:|---:|
| Builtin general | 8 / 8 | 4 | 0.875 / 0.875 | 0.041 / 0.244 / 0.066 |
| CMRC2018 | 64 / 30 | 0 | 0.833 / 0.833 | 0.094 / 0.088 / 0.186 |
| HotpotQA | 300 / 30 | 15 | 0.583 / 0.583 | 0.462 / 0.516 / 1.746 |
| MS MARCO | 300 / 20 | 7 | 0.700 / 0.600 | 0.337 / 0.259 / 0.888 |

原生版本改变 26/88 个有序检索结果。MS MARCO 的相关段召回下降 10 个百分点。按旧公式实现的版本在 88 个问题上逐项保留精确浮点分数和排名，需要保存文长和逐词处理 SQL 分组结果，四个小语料上的 P95 均高于现有倒排表。该轮保留当前实现。实验脚本和原始测量位于隔离缓存的 `defender-fts-corpus.py` 与 `defender-fts-corpus.json`。

**Round 2. LangChain Markdown splitters.** 对五份真实仓库文件和八个短输入分别运行 `MarkdownHeaderTextSplitter` 和 `ExperimentalMarkdownSyntaxTextSplitter`，将层级元数据与正文映射回项目的标题路径。前者在 13 例中有 9 例改变内容或分段，后者有 7 例。README 的 54 段变为 39 或 127 段，API 文档的 131 段变为 123 或 156 段。常规切分器的 `strip_headers`、`return_each_line` 四种组合都会把两段内部空白不同的正文转换为相同输出，项目在相同来源下保留不同内容和文档 ID。实验性切分器保留空白，但会独立输出围栏代码块。若要保留当前证据边界，需要恢复原文位置并重做章节合并。本轮保留当前解析器。实验脚本和原始测量位于隔离缓存的 `defender-native-markdown.py` 与 `defender-native-markdown.json`。[LangChain Markdown splitters](https://docs.langchain.com/oss/python/integrations/splitters/markdown_header_metadata_splitter)

同时核验了旧图检索辅助函数。对 `year >= 2020 and source == 'a.md'`，旧函数能提取来源，而生产 `GraphRetriever.retrieve` 经 `FilterScope.parse` 判定只有 Milvus 能处理完整表达式，图通道按既有契约降级；对带空格的来源值，两者也保留不同的值。直接替换会改变已有的测试和调用语义。以上两轮均在隔离临时目录完成，业务版本冻结于团队随后记录的同一组提交。
