# Design v2

## Scope and Stages

用户已批准修复全部 25 项审计问题。按可独立合并的子阶段实现，保留已有工作树改动；不自动提交用户原有修改。A 处理生命周期和 UI，B 处理证据/评测，C 处理运行时和配置。每个子阶段应控制在仓库 PR 规模约束内；本工作树可包含多个子阶段，最终交付提供拆分清单。

## Architecture and Data Flow

保留 FastAPI、LangGraph、现有 SQLite/Redis/Milvus 和 shared workflow。不引入服务或新包。修复分为以下边界：

1. **HTTP tool (REQ-001)**：保留 URL/scheme/allowlist/DNS 预检。显式 connect 后、request 前取得 peer，禁止地址或无法获取地址立即拒绝；HTTPS 仍由标准 TLS hostname verification 负责。关闭连接后不再依赖 conn.sock。响应读取最多 1 MiB + 1 byte，超限拒绝而非返回半截内容；全部异常转换为工具错误，默认关闭不变。
2. **Document lifecycle (REQ-002/019)**：Milvus 删除失败立即返回 503，保留 registry 以供重试；主库及适用的 BM25/graph/RAPTOR/visual/parent_store 清理均确认后才删除 registry。现有辅助清理函数不再吞掉失败的确认状态；先以 fake 故障红测固定各路径再修改。缓存版本在主索引改变后立即失效，不依赖 BM25 清理成功。failed/stale 上传复用或替换同 hash 的失败 registry 行；仍查询实际 Milvus 去重，避免重复摄入；同 hash 并发状态转换使用现有 registry 事务/锁，不先无保护删除失败记录。无需新表或不可逆迁移。
3. **Session lifecycle (REQ-003/013)**：先以现有 SQLite session_meta 保留重试定位，两个内容后端的删除都确认后，再删除各自 registry；任一步失败返回 False，调用方可以幂等重试。API 检查 bool，失败返回 503，未成功不承诺数据已删除。列表读取两个 registry，按 session_id 去重、合并更新时间及真实 message_count，排序后分页；每项依赖调用有现有 timeout，上游不能用空成功掩盖全部不可用。保留旧 tuple 调用兼容；需要时为 API 增加 available/complete/degraded 的结构化读取结果，部分可用明确降级，全失败 503。
4. **UI (REQ-004/020)**：chat store 引入请求代次及稳定 assistant ID；切换或新建会话递增代次并 abort。每次 await 后和每个 SSE/异常/finally 写入前核对代次，旧请求不清新 controller/loading。Admin 页面使用 password 输入的内存 ref，不放 URL/localStorage/sessionStorage；就近设置 X-Admin-Key，仅 response.ok 后更新模式，失败显示可读错误。
5. **Evidence (REQ-005/022)**：父展开保留子证据回退，使用只含 primitive 的明确字段，不把原始 Document 放入 shared_state。生成预算选择时父段放不下则尝试可溯源 child，仍整条处理，不任意截断引用。生成的 contexts/sources/grounding/judge 使用同一 kept-set。MCP 文档添加 schema 版本及允许的 primitive metadata（chunk_id、rerank_applied/rerank_score、相关性 provenance 等），老 payload 继续可读，绝不透传任意 metadata。
6. **Tool dispatch (REQ-006)**：新增普通 tools 节点，按名字分派普通和 rag 检索。tools 唯一生产 `tool_evidence`（primitive、score=None、工具名/调用 ID），每轮整键覆盖且请求开始清空。纯普通工具 tools → generate，统一经过 untrusted evidence 边界、grounding 和输出 guardrail；不回到强制检索的 AgentSkill，也不放开未经工具/检索的直接回答。混合调用 tools → retrieve → grade → generate，普通工具结果和生成真正保留的检索证据共同作为上下文；检索 weak/conflict 不因普通工具成功而越过拒答。纯 tools 不读取旧轮 retrieval diagnostics：终态判定限定本轮有 rag 调用。普通工具失败只返回配对的 error ToolMessage，不伪造证据；纯失败返回明确安全错误。每个检索调用独立执行 query/filter/top_k，全部 ToolMessage 按 ID 配对后才能生成；聚合证据只由 retrieve 整键写。请求 filter 是权限上界，tool filter 不可移除它；source-set 取交集、空交集直接空结果，不支持的双表达式组合 fail closed（当前 FilterScope 不是完整 AST，禁止随意拼接）。top_k 钳制到服务端预算。使用请求局部状态，不在 harness/skill 单例上存临时调用。
7. **Evaluation (REQ-007/008)**：结构化 retrieval_evidence 用于检索 source/context ID；generation_evidence（包括显式 []）用于 judge。仅兼容缺少结构化键的旧结果时读 ToolMessages。错误不转换为 0；比较同时校验 case ID 集合、total/failed、可评估覆盖、judge 模式和必需指标缺失。回归模式无 baseline 明确非零；提供显式 baseline 初始化流程，初始化也要求当轮用例成功。普通非门禁评测出现失败亦非零。真实工作流使用已准备模型的 self-hosted runner，显式 baseline 输入/初始化选择并验证数据与模型前置。
8. **Grounding and tests (REQ-014/015/024)**：total 表示全部待判 claim，增加 judged/unknown 或 coverage 字段，任何未知令 degraded=True；可用子集比例保留，全部未知 faithfulness=None。Generate/输出 guardrail 的置信度也消费 degraded/coverage，不能把部分 1.0 当完整支持；原数字不可用不改为 0。默认路径参数改 None，于构造时解析模块属性。ResourceWarning 的更具体 error 规则放在 generic default 之后；修复该规则暴露的本次相关资源泄漏，不屏蔽 warning。
9. **Cache and diagnostics (REQ-009/010/011/017)**：缓存读写深拷贝；key 增加实际 URI/collection/embedding/head 身份，复用已有 embedding_fingerprint 与不触发加载的配置指纹。无法确定/序列化身份时跳过缓存。workflow 优先使用 retrieve_with_info/aretrieve_with_info；兼容旧 retriever 的 wrapper 在同一 task/线程内先清空、再检索和抓取 execution、最后 reset，将 documents+execution 返回父 task，再按 query/facet/retry 聚合。禁止只取最后一个 ContextVar；不依赖子 ContextVar 向父传播。每个同步线程 submit 使用独立 copy_context，跨 query 状态仍隔离。
10. **Runtime and configuration (REQ-012/016/018/021)**：异步 transform 使用已有 async API 或 asyncio.to_thread 包装现有同步安全回退；保留现有变换上限，不另增模型请求。retry plan 对 RAPTOR 与全局开关取交集。BGE 两个初始化状态在锁保护下执行/等待，同一 loading 不提前标 failed；真实失败保持原降级。LLMConfig 只对未指定值应用默认，显式选择优先。
11. **Dependencies (REQ-025)**：在现有 package.json 范围内更新 DOMPurify/nanoid 的兼容锁版本，不抬下限、不使用 @latest。完整开发依赖审计另复现 brace-expansion/js-yaml 两项 High 后，仅更新它们的兼容传递锁版本，不升级其他包。生产和完整 npm audit、构建、Markdown UI 回归验证修复。

## State Contracts and Invariants

retrieval_evidence 仍由 retrieve 唯一写入，generation_evidence 仍由 generate 唯一写入；两者每次整键覆盖，空/拒答清旧值。tool_evidence 由 tools 唯一生产、generate 消费，请求和每轮 tools 清空，agent/AGENTS.md 同步记录所有权。新增 fallback 字段仅为 primitive，可 strict-msgpack。所有运行诊断是本次检索的显式返回值或请求级 context，不加单例请求属性。不可用的相关性/faithfulness 仍 None，单独报告 degraded/coverage。热路径异常按原矩阵降级；删除等写操作不得用“降级成功”掩盖未完成事务。

### Partial Grounding Propagation

GroundingResult 保留已判子集的 raw score；degraded 或 unknown>0 时 Generate 使用 effective_faith=None 计算置信度，既有 grounding_faithfulness 键存 effective，按原降级公式分配权重。Generate 唯一生产新键 grounding_assessment={raw_score,total,judged,unknown,coverage,degraded}，请求、拒答和失败清空。Manager 将 assessment 传给 OutputGuardrail；存在 assessment（包括 raw=None）意味着本轮已检查，不重复调用 judge。部分未知且已判部分未触发原严重不支持阈值时使用现有 SANITIZE，追加“部分声明尚未完成依据核验”，携带完整 metadata；已判子集触发原 escalation 阈值时仍 ESCALATE，区分已判和未知数量。全部未知沿用 regex 弱策略并标 degraded，不宣称完整 grounding；PII 检查保持生效。没有 hard claims（total=0、degraded=False、raw=1）保持原正常行为。metadata 随最终 SANITIZE/ESCALATE/ALLOW 传递。

## Compatibility and Breaking Behavior

删除失败由成功改为 HTTP 503、强制回归缺 baseline/失败样本改非零、grounding total 由已判数改待判总数，均在 CHANGELOG [Unreleased] 标注 [breaking] 并写迁移说明。成功 API 不改；MCP 增加白名单 metadata/schema 字段且可读旧 payload；不删除既有 shared_state 键。用户已批准审计提出的“失败可见/可重试、缺基线不算通过、覆盖率显式”方案。

## Degradation and Performance

HTTP 拒绝请求是安全 fail-closed。缓存失败绕过、transform 失败回原 query、父展开超预算回 child、初始化失败走既有 dense/BM25 退路。grounding 部分失败减弱信任且不合成零分。列表先合并全部轻量 registry 元数据，只有消息读取限定返回页，依赖请求使用现有 timeout；具体扫描成本以现有 registry 数据结构为界，不新增热路径全库向量扫描。线程模型调用不支持强制终止时保留现有模型 timeout，不声称取消能杀掉底层线程。实验通道仍关闭。

### Session Listing Details

两边 registry 按 session_id 去重，created 取最早有效值、updated 取最新、title 取最新非空值并固定同时间时的优先级；排序为 (-updated,id)，合并后分页。total 表示成功读取来源的去重已知总数，partial 时不是完整库大小。结构化 list 结果用于 API，旧 tuple 方法保留；单源失败 complete=false/degraded=true，全失败 HTTP 503。仅当前页读取合并消息数量，内容全不可用时 count=None；SessionsView 显示不可用/部分结果，失败时保留上次列表，不显示空成功。stale/failed 上传需原子 claim，不回收仍活跃任务；以受控并发回归证明，不增加表。

### Parent Lifecycle and Legacy Ownership

实现复核 LIF-01 已复现：父段未清理导致迁移复活删除内容。新上传 parse 完成后，在写主索引之前按 chunks 的确切 parent_id 更新父行 source 为 registry filename，保留原 parent_id 与完整内容。删除在现有上传 lease 下读取 registry 身份，事务清理明确属于目标文档的父行；SQL/提交/归属歧义失败均返回 503 并保留 registry，允许主索引已删后的幂等重试。

既有父段只接受精确 canonical source、仓库既定 md 目录中的完整路径，或绝对上传路径中完整且唯一的 `<registry_id>_<registry_filename>` 文件分量；不按普通 basename、模糊后缀或 LIKE 删除。旧上传目录可以与当前 UPLOAD_TMP_DIR 不同；若这个分量又属于另一条登记文件名，则视为歧义并阻止操作。未知来源不猜测归属。迁移仅重建能明确归属到 indexed registry 的父段，并把新 chunks.source 规范化为该 filename；无 registry/failed/processing 残留排除并报告计数及恢复归属或重新上传的操作提示。无活跃父段、活跃登记缺父段或归属歧义时，在创建目标 collection 前失败，不用空成功或猜测恢复已删资料。正常活跃数据、历史绝对临时路径兼容、删除后迁移、父存储失败重试均加永久红绿回归。

同因复核已用真实 BM25 复现旧 `_reindex_all` 绝对来源删除残留。新 reindex 同步规范 children 和确切 parent_id 的 source；旧数据清理只增加固定 `repo/md/<filename>` 完整别名，适用于 BM25 与无 file_hash 时的 Milvus source 删除。每次已完成的主索引写删除立即失效缓存，后续父段失败不保留旧缓存；任意目录的同 basename 不匹配。

## Security Impact

STRIDE：请求前 peer 校验与 TLS 降低欺骗/信息泄露；缓存身份及独立对象降低篡改；删除失败状态便于审计；响应上限和异步变换减轻 DoS；Admin key 只在内存和同源鉴权头中使用，生产 require_admin 不改变，不扩大工具默认权限。日志不输出 key/token、完整环境值或用户文档。

## Test Matrix and Red/Green Evidence

永久测试全部位于 tests/。每项先固定审计复现并保存红日志，再实现并保存绿日志。单元覆盖 fake socket、故障存储、受控 Event/Promise 并发、真实 graph + fake LLM、strict evidence round-trip、eval None/覆盖率 golden。进程内 E2E 使用 client + 单例 fake，验证删除错误与重试、会话列表、上传写入后混合检索及新工具路径。Playwright 覆盖旧流到达、管理凭据和错误态、正常 Markdown 渲染，关键节点截图。测试在 /tmp/rag-fix-20261003-xjiustm7 隔离副本运行，不触碰真实 DB/模型；依赖复用现有环境，源码按文件同步。最终全量 unit/e2e/perf + build + Playwright + npm audit；对额外暴露的同因回归先复现再修，避免无关重构。

## Rollback and Delivery

按子阶段回退对应 patch；无新 schema 迁移。安全修复不回退到开放 SSRF，紧急情况下关闭外部工具。变更以原工作树快照为界，不覆盖用户既有改动。每项记录需求、测试、实际结果与修复位置；未创建 commit 时诚实标记 implemented/verified、commit pending，不能伪造 closed 或已合并。报告未实跑的真实模型和远端 CI 限制。
