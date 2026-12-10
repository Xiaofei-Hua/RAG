# Stage 5 Detailed Design

## Scope and Availability Decision

落实 REQ-007/008/009。采用同文档重建期间暂不可检索的方案：先持久撤销可见，再清理和重建，全成功才一次发布。原件可恢复性和禁止半成品优先于旧版本不停机；不引入跨 Milvus/SQLite 分布式事务。上传、恢复、重建统一处理管线并持有既有 source/hash 跨进程 lease。

## Durable Publication Contract

- 在现有 documents SQLite 增加独立 publication 表，保存 canonical document_id、source、file_hash、ingestion_generation、状态、expected chunk count/manifest。canonical document_id 是 registry ID，不复用 Markdown 的 section `doc_id`，不污染领域 `revision`。
- begin 在任何主/派生索引写入前原子撤销该 source 的可见性并记录新 generation；processing/failed/deleted 均不可见。crash 不自动发布，只有持 lease 的恢复能重建。失败重试复用原 ID/原件，先清理残留；删除前同样撤销，索引清理失败保留可重试 registry/原件，全部索引清理成功后先幂等删除原件、最后删展示行；收尾中断可能已无原件但仍有 failed 行供重试删除，publication tombstone 保留。
- 所有 managed chunk 带 document_id、ingestion_generation、file_hash、稳定 chunk_id；父文档引用使用 generation 隔离，不能在旧 parent_id 原位覆盖后让旧 child 读到新正文。
- Milvus 写入先验证 embedding batch 数量、维度、finite/非零和 sparse 批次；禁止 zip 截短。insert receipt 的非 bool 整数 insert_count 和唯一 ids 必须完整。未知/异常回执明确 `write_outcome_unknown`，inserted 只代表确认数，不声称物理写入为零。managed 发布前强一致读回本 generation 的完整唯一 chunk 集合并与 expected manifest 对照。
- manifest 验证/清理确认使用显式内部 raw 查询，不经过公开 visibility gate，只有持 lease 的维护流程调用；先核对 generation 总计数，再按 expected chunk_id 分批（至多 256）强一致读回并核对唯一集合。不得用默认 limit=100/10000 代表完整验证；BM25 冷加载真实 manager 使用有关闭收尾的完整 iterator。hydrate 完成与增量 index_built 状态分离，避免先上传后首次查询漏载旧库；持 BM25 锁合并并去重，后续增量 add 同 document_id/generation/chunk_id 也幂等。
- dense 清理先完整读取 canonical ID 或精确 source aliases 的候选，仅选本 document_id 与无 canonical ID 的归属明确 legacy 行，按主键分批删除并强一致复核；禁止按共享内容 hash 清理其他文件。清理旧 BM25/parent/已存在派生索引并验证 dense 无残留，再重建。BM25 同步失败会阻止本次发布，不能宣称完整 indexed；高级可选通道按既有矩阵降级。只有所有必需步骤成功，registry indexed/chunks 与 publication active 在同一 SQLite transaction 发布。
- read gate 在本次 SQLite snapshot 内按文档身份复用一次 SQL 与解析后的 manifest set，逐片段 O(1) 成员判断，不做跨请求缓存；使用每次新鲜 SQLite 状态，覆盖 Milvus dense/sparse、BM25、Hybrid sync/async（含 cache 命中）、workflow 最终结果和最终上下文准备。返回的 scoped 数据继续服从原 filter，gate 只能删除命中，不能扩大权限。缓存中旧 generation 不能跨撤销/重启重新暴露。
- 发布成功后再次 bump 本进程 retrieval cache version（开始清理时亦 bump），同时 BM25 已同步全部新片段，避免处理中生成的缓存长期漏掉新内容。当前部署契约是单服务进程；跨进程 lease/SQLite gate 保证互斥与撤销安全，其他长期存活进程的 BM25 实时发现新文档不在本阶段契约，须重启/重建本地视图，不宣称多 worker 实时一致。
- 读/撤销线性化边界为最终上下文准备时的新鲜 gate。此时已撤销的 generation 必须排除；已经取得有效证据快照、随后生成期间发生撤销的请求允许完成受检回答，引用保留当时版本，下载仍核对 file_hash。删除不被描述为取消所有在途回答。
- source/hash 能识别 managed 但缺 document_id/generation 的结果必须拒绝，禁止 extra-field fallback 洗成 legacy。BM25 cold hydrate 保留全部身份字段。未由此管线管理的既有 indexed 数据继续兼容；processing/failed 旧 registry 源仍拒绝。canonical source 仅匹配确证的 filename/仓库 md 路径，不随意 basename 归属。registry 不可读时当前检索安全空结果，不能假定可见。
- gate 返回明确 available/removed/原因；registry 不可读标 `publication_unavailable` + degraded，和成功判断不可见/空库区分。Hybrid execution、workflow diagnostics、最终 prepared evidence 保留该降级原因，未知相关性保持 None；低层 dense/sparse 的 typed 不可用由现有上层降级处理，不能伪装健康空结果或0分。
- 高级派生通道须保留可核验的生成身份才对 managed source 贡献；尚无该身份的旧 graph/RAPTOR/visual 命中安全排除并标降级，主 dense/BM25 保持可用。不能用当前 active generation 给未知旧命中补身份证明。此取舍不把默认关闭通道的能力宣称为已验证。

## Originals and Recovery

- 新模块级 `DOCUMENT_ASSET_DIR` 存原件，测试和 UI fakes 重定向。路径仅由服务端 doc ID/hash + 已验证扩展名组成；写临时文件、fsync、原子 replace。registry 指针只在文件落盘后记录。保存成功后 parsing/indexing 失败也保留原件。原件路径不接受跨 identity symlink，上传文件名超过 source 可保留的 500 UTF-8 字节上限直接 400，禁止静默截断身份。
- 对本地遗留 md 首次重建在 lease 内重新读 registry/tombstone，已删除来源不自动复活，再纳入原件管理；其他 registry 文档仅在已保存原件可用时重建，缺失明确 failed/不可恢复，不凭空声称完成。不重新生成 doc ID，不重复插入。批量重建逐文档 lease，正在处理者跳过，不抢占现有上传。
- 原件读取检查当前记录、文件 hash 和服务端路径，返回 attachment + application/octet-stream + nosniff；原件下载和永久删除端点均沿用 require_admin 保护，不允许任意路径、query 凭据、inline HTML/SVG。不存在/已删/版本不符返回 404/409，读取异常不泄露路径。
- source metadata 只暴露相对 API 地址和是否有可用原件，永不暴露本机路径/秘密。引用版本使用内容 hash + ingestion_generation，旧回答点开原件须验证其 file_hash，防同名新版本冒充历史证据。
- 原件端点固定为 `GET /api/documents/{document_id}/original?file_hash={sha256}`；UI 从安全字段构造相对地址，不接受 evidence 任意 URL。同内容不同 ingestion_generation 可下载相同原件字节，代际仍用于片段索引一致性；不同 hash 返回版本冲突，不替换为当前文件。

## Citation and History Contract

- 统一 SourceDocument 可选字段：document_id、ingestion_generation、file_hash、chunk_id、page（正整数、未知 None）、section、original_available。现有 content/source/title/score 保持兼容。不得生成伪页码或无来源文档链接。
- Thinking generation_evidence、Fast sources、MCP allowlist、JSON/SSE done 和持久化 AI message additional_kwargs 传同一安全快照；history API 与前端加载恢复来源。历史缺字段正常降级，nullable score 语义不变。
- 来源卡片提供页/章节/chunk 位置、展开完整已返回摘录、原件附件下载。管理员 key 仅按需输入并保存在组件内存，通过 header fetch→blob 下载，不放 URL/日志/localStorage。普通用户可查看已返回证据，缺下载凭据时显示清楚可操作提示。

## Verification and Rollback

5a 红绿：短 embedding、坏向量、半批回执、网络未知写入、readback 少/重复片段；processing/failed/deleted、cache 命中与另一个 registry 连接、missing identity、scope交集；故障/重启/重试后保持同 ID 且不重复。经 documents 写入→dense/BM25 读出一致性。

5b 红绿：原件保留、hash校验、各支持格式从原件重建、删除失败可重试及成功删除；未授权/路径穿越/HTML附件/版本错配。所有持久化路径密封。

5c 红绿：JSON/SSE/history 来源字段一致、旧记录兼容、前端类型/build、Playwright 展开与鉴权下载/历史恢复并截图验证。所有新增测试在 tests/。

回滚不能移除 publication gate 后直接暴露半成品；必须先确认清理所有未发布 generation，或保持 managed corpus 禁用再回滚。schema 为追加表/字段，旧内容可读但 managed 操作需使用新处理管线。外部行为变更（失败批不可见、重建期间撤销、原件API、来源字段）记 CHANGELOG/API。最终全矩阵和真实成本归 Stage 6。
