# Defender Audit — 2026-10-03

## Scope and Status

本报告针对当前工作树（基准提交 `cfeb8c0`，包含审计开始前已有的未提交修改），不是实现方案批准、发布批准或修复完成声明。审计遵循 `docs/specs/prompts/defender.md` 五步决策树。根任务授权只读审查及新增本档案；没有修改业务代码、测试代码、依赖或用户已有文件。

`accepted / open` 表示事实与触发已接受、修复仍待需求确认和正式 Spec-Gate。没有伪造修复 commit、外部 issue、永久回归测试或 `closed` 状态。下列建议均属本次全项目审计范围；尚未落地的替代方案不标为 `defended-with-alternative`。

独立重点覆盖：API 文档生命周期、Redis/SQLite 会话、前端会话和流式状态、管理凭据、部署和 CI 声明；随后交叉复核 Critic 的检索、工具、grounding 与根 Agent 的评测候选。

## Verification Method

- Python 探针经 WSL 执行 `uv run --frozen --no-sync python -`，设置 `PYTHONDONTWRITEBYTECODE=1`。只使用 inline 探针、内存 SQLite、mock Redis/Milvus/模型及网络 socket；没有调用真实模型、真实外网端点或生产数据库。
- 前端探针用已有 TypeScript 编译器在内存中转换实际源文件。chat store 使用最小 `ref`/`defineStore` mock 与受控 Promise reader；管理函数使用 fake `fetch`。这些探针验证状态逻辑，不冒充真实浏览器测试。
- 并发探针用 Event/Promise 和有界超时，不用 sleep。完整后端、构建和 Playwright 矩阵由根 Agent 在隔离副本负责；本报告不把其结果冒充本 Agent 的执行结果。
- SSRF 探针使用真实 Python `HTTPConnection`/`HTTPResponse` 状态机和 fake socket，不访问内网。依赖审计复核根 Agent 保存的 npm 官方 registry JSON，没有重复下载安装。

## Decision Matrix

| ID | Severity | Condition | Decision | Independent Evidence |
|---|---|---|---|---|
| DEF-01 | High | Redis 正常可写 | accepted / open | 保存成功且历史 2 条，列表为 `([], 0)` |
| DEF-02 | High | 删除时 Redis 故障 | accepted / open | `clear_session=True`，随后仍读到 2 条消息 |
| DEF-03 | High | 删除时 Milvus 故障 | accepted / open | API 返回 success，注册表记录被移除 |
| DEF-04 | Medium | 处理超时或已失败的上传 | accepted / open | stale 行变 failed，重复上传仍被拒绝 |
| DEF-05 | High | 流未结束时打开另一会话 | accepted / open | 新会话消息被旧流 done 覆盖 |
| DEF-06 | Medium | 配置管理 key 的生产 UI | accepted / open | fake 401 后 UI 仍改模式，请求无凭据 |
| DEF-07 | Critical | 外部 HTTP 工具实际被调用 | accepted / open | HTTP/1.0 连接关闭后绕过 peer 校验 |
| DEF-08 | High | 默认父文档展开且父段超过预算 | accepted / open | 检索 1 条、2334 tokens，保留 0 条并误报空库 |
| DEF-09 | High | 默认 graph 选择非检索工具 | accepted / open | calculator 调用 0 次，检索收到计算问题 |
| DEF-10 | High | 同进程多个 collection 的检索器 | accepted / open | collection B 命中 collection A 的结果 |
| DEF-11 | High | 热缓存命中结果被下游修改 | accepted / open | 第三次读取保留第二次调用的篡改内容 |
| DEF-12 | High | 默认异步检索 workflow | accepted / open | accept 结果却缺 channel status 和 identity |
| DEF-13 | High | 可选 Graph PPR，同步并行路径 | accepted / open | 同一 plan 的 sync/async `use_ppr=[False, True]` |
| DEF-14 | High | summary 问题纠正重试 | accepted / open | `RAPTOR_ENABLED=false` 仍调用 store getter |
| DEF-15 | High | 本地 BGE 首次加载并发 | accepted / open | 首请求最终成功，第二请求误判此前加载失败 |
| DEF-16 | High | grounding 部分 claim 不可评估 | accepted / open | 2 个 claim 只判 1 个却返回 1.0、未降级 |
| DEF-17 | High | 测试重定向持久化路径 | accepted / open | 两构造器仍使用定义时生产相对路径 |
| DEF-18 | High | 异步 weak 纠正使用 multi-query | accepted / open | 同步 transform 在活动事件循环上执行 |
| DEF-19 | High | 显式使用 MCP retrieval 往返 | accepted / open | relevance `.9933 → None`，chunk ID 丢失 |
| DEF-20 | High | Thinking 评测提取证据 | accepted / open | 2 chunks 变 1 context，保留已裁掉的证据 |
| DEF-21 | High | 评测样本或 judge 可用性下降 | accepted / open | error 增加或指标消失时回归门禁仍通过 |
| DEF-22 | High | 回归运行没有历史 baseline | accepted / open | 全部 case 失败，CLI 退出码仍为 0 |
| DEF-23 | Medium | 当前手动评测 workflow 配置 | accepted / open | 静态证据：runner、模型与 baseline 前置未闭合 |
| DEF-24 | Medium | pytest ResourceWarning 门禁 | accepted / open | pytest 自身过滤器下 warning 不抛错 |
| DEF-25 | Medium | npm production audit 门禁 | accepted / open | 官方审计 JSON 命中锁版本；应用攻击可达性未证明 |
| DEF-26 | Medium | 显式设置自定义 LLM model_name | accepted / open | custom-model 被配置默认值覆盖 |

## Critic Cross-reference

以下候选均已逐条读源码并由 Defender 独立重跑无外部依赖探针；所有裁决为 accepted，修复状态仍 open。裁决没有依赖 Critic 的身份或权威。

| Critic ID | Defender ID | Ruling Qualification |
|---|---|---|
| CRI-01 | DEF-08 | 默认父展开路径；有效证据超预算后全部丢弃 |
| CRI-02 | DEF-09 | 默认 graph 实测，非只测工具注册 |
| CRI-03 | DEF-07 | 保留外部工具启用、实际分派、allowlist 与 DNS 变化条件 |
| CRI-04 | DEF-10 | 实测 collection 碰撞；模型/head 缺项为静态证据 |
| CRI-05 | DEF-11 | 专指 warm hit；写时拷贝对 cold 路径有效 |
| CRI-06 | DEF-12 | 子 task 的 ContextVar set 不回传父 task |
| CRI-07 | DEF-17 | mock connect 证明路径错误，未接触真实库 |
| CRI-08 | DEF-16 | 部分未审查被遗漏，不描述成 None 变 0 |
| CRI-09 | DEF-14 | RAPTOR=false 下实际 getter 仍被调用 |
| CRI-10 | DEF-18 | 确认同步调用在 loop 上；未冒充真实模型延迟测试 |
| CRI-11 | DEF-15 | Event 屏障证明 loading 被误判 failed |
| CRI-12 | DEF-13 | Graph/PPR 启用条件，sync/async 对照 |
| CRI-13 | DEF-26 | 冷路径配置契约；默认模型调用不受此项影响 |
| CRI-14 | DEF-19 | 显式 MCP 路径，不夸大为全部默认 Thinking 请求 |

## Findings and Five-step Rulings

### DEF-01 — Healthy Redis Sessions Disappear from the List

- **Location / Fact:** `core/memory/redis_memory.py:193-213` 的成功分支只写 Redis；`249-260` 只更新 Redis 的 registry/title。`371-377` 的列表却只读 SQLite。`api/routers/chat.py:468-477` 保存后没有另行注册 SQLite。
- **Trigger / Probe:** 内存 `_SQLiteStore(':memory:')` 加可写 fake Redis，执行真实 `save_exchange`、`read_messages`、`list_sessions`。输出 `persisted=True, history_count=2, listing=([], 0)`。无需服务故障，只需正常启用 Redis。
- **Impact / Cost:** 会话已持久化却在会话列表中消失；曾降级后恢复的会话计数和活动时间也会陈旧。成本中等，需明确 authoritative registry 和跨存储合并契约，不能只补一个空 SQLite metadata 行而忽略计数。
- **Scope / Alternative:** 属当前会话功能；没有等价且已落地的列表合并机制。裁决 `accepted / open`。
- **Regression Gap:** 增加真实 memory 类 + fake Redis 的成功保存→API 列表测试，涵盖从 fallback 恢复和分页；现有原子保存测试只验证持久化结果与消息读取。

### DEF-02 — Session Deletion Reports Success while Redis Data Remains

- **Location / Fact:** `core/memory/redis_memory.py:383-395` 先删 SQLite，再吞 Redis 删除异常并返回 True。`api/routers/sessions.py:150-153` 与 `api/routers/chat.py:1057-1060` 连 False 返回值也不检查。
- **Trigger / Probe:** fake Redis 可读原两条消息，但 delete 抛 ConnectionError；真实 `clear_session` 输出 True，随后真实 dual-read 仍返回两条消息。
- **Impact / Cost:** 用户认为删除完成，旧内容仍存在并在服务恢复后再次可见。成本中等，需要未完成删除状态或 tombstone/重试协议；仅记录日志不足以满足删除语义。
- **Scope / Alternative:** 属现有删除承诺；没有等价缓解。裁决 `accepted / open`。不把“故障时返回可用回答”的热路径降级规则套成“删除操作可以虚报成功”。
- **Regression Gap:** 验证两种后端分别失败，以及失败→恢复后的内容不可重新出现；覆盖两条删除 API。

### DEF-03 — Failed Milvus Deletion Removes the Recovery Handle

- **Location / Fact:** `api/routers/documents.py:726-741` 吞 Milvus 删除异常，`743-760` 继续清其他索引，`762-763` 删除 registry 并返回 success。
- **Trigger / Probe:** 内存真实 DocumentRegistry 含 indexed 文档，fake manager.delete_by_filter 抛 ConnectionError；真实 route 返回 `status=success` 且 `registry.get(id) is None`。
- **Impact / Cost:** 向量内容仍可检索但 UI 已隐藏该文档，失去原 doc_id 的重试入口，重传又可能被 Milvus duplicate check 拦截。成本中等，应保留可恢复的删除状态/记录，完成 authoritative 删除后才宣告成功。
- **Scope / Alternative:** 属文档生命周期一致性；没有已落地补偿。裁决 `accepted / open`。
- **Regression Gap:** 单元与进程内 API 测试同时断言响应、registry、dense/BM25 可见性及失败后的安全重试。

### DEF-04 — Stale Upload Recovery Still Rejects Re-upload

- **Location / Fact:** `api/routers/documents.py:267-269` 把 stale processing 改成 failed；`293-299` 对查询到的任何状态仍拒绝。`documents/document_registry.py:78-90` 未按状态筛选。
- **Trigger / Probe:** 内存 registry 放入 600 秒前的 processing 行，调用真实 `_check_duplicate`；行变为 failed，返回“文件已上传过”的拒绝信息。
- **Impact / Cost:** 页面无法直接重试失败摄入。冷路径且人工删除可恢复，定为 Medium；修复需界定 failed 行替换/复用和真实索引残留的处理，不能盲目忽略所有 failed 行。
- **Scope / Alternative / Decision:** 属现有恢复机制，人工删除不是所宣称自动恢复的等价实现；`accepted / open`。
- **Regression Gap:** 测 stale→failed→重传，以及 failed 但主索引已有部分内容的情形。

### DEF-05 — An Old Stream Writes into the Newly Opened Session

- **Location / Fact:** `web/src/stores/chat.ts:163` 固定数组索引；`277-281` 把 done 写入当前数组；`306-320` 切换历史会替换该数组，但未取消或隔离旧请求。`web/src/views/SessionsView.vue:125` 可打开会话，`web/src/views/ChatView.vue:42` 新建按钮也未阻止此操作。
- **Trigger / Probe:** 编译实际 store，旧流等待 reader→`loadHistory('new-session')` 返回新问答→释放旧流 done。前后输出：`{session:new-session,answer:NEW_ANSWER}` → `{session:new-session,answer:OLD_SESSION_ANSWER}`。
- **Impact / Cost:** 不同会话显示错误回答、来源及反馈关联。成本中等：会话切换取消请求，并以请求代次/消息稳定 ID 丢弃迟到事件，包含旧 finally 对新 loading 状态的影响。
- **Scope / Alternative:** 默认流式 UI 可达；没有已落地隔离。裁决 `accepted / open`。
- **Regression Gap:** 新增有受控流屏障的 Playwright 测试，切换会话后释放旧 token/done/error；必须截图并核对消息及元数据。

### DEF-06 — Production Admin Actions Omit Credentials and Fake Success

- **Location / Fact:** `web/src/views/AdminView.vue:331,340` POST 无 `X-Admin-Key`，`341` 无条件更改本地模式。生产启动要求 key（`api/main.py:148-149`），`api/routers/admin.py:53-60` 拒绝缺 key 请求。`web/src/utils/api.ts:2-5` 只拼 URL，无鉴权注入。
- **Trigger / Probe:** 编译真实 `setDegradationMode`，fake fetch 返回 401；输出 `{server_status:401,ui_mode:minimal,request:{method:POST}}`。
- **Impact / Cost:** 生产模式切换显示成功但实际失败，熔断重置静默失败。冷路径 Medium；中等成本提供安全凭据入口并检查 response.ok，成功后才更新 UI，不能削弱后端鉴权。
- **Scope / Alternative / Decision:** `accepted / open`。全量检索 web/src 未发现全局 fetch 包装或凭据注入。
- **Boundary:** documents 上传/删除/reindex 后端没有 require_admin，因此不能扩报为同类 401 缺陷；feedback stats/pending/resolve 有鉴权，但当前 UI 没有调用这些管理端点。没有据此推定产品原本承诺多租户权限模型。
- **Regression Gap:** 带管理 key 的生产式 fake 配置下，UI 缺凭据/错误凭据/正确凭据三路测试及失败态截图。

### DEF-07 — External HTTP Peer Validation Runs Too Late and Can Be Skipped

- **Location / Fact:** `agent/mcp/tools_registry.py:407-427` 先发送 GET、读取完整响应，再取 `conn.sock`；socket 为 None 或 getpeername 失败时继续返回 body。
- **Trigger / Probe:** 真实 stdlib HTTPConnection/HTTPResponse；DNS fake 为公网 `93.184.216.34`，连接 fake socket peer 为 `127.0.0.1`，响应 HTTP/1.0。结果返回 `INTERNAL_FIXTURE`；轨迹只有 `connected_private, request_sent, socket_closed`，没有 peer_checked。
- **Impact / Cost:** SSRF 基线不可降级，按仓库量表 Critical。即便 keep-alive 能检测，GET 也已先发送。中等成本应连接后、请求前验证，缺 peer fail closed，或把连接目标绑定到已验证地址，同时保持 HTTPS 主机校验；响应读取还需长度上限。
- **Scope / Alternative:** 属现有安全边界，没有等价已落地缓解；`accepted / open`。
- **Exposure Boundary:** 外部工具默认关闭；攻击域名必须未被 allowlist 排除且工具实际被执行。DEF-09 说明默认 graph 目前不会执行该工具，因此不能声称默认聊天可直接利用；直接 MCP 调用或已接通的扩展调度可达。调度缺陷不能作为安全修复。
- **Regression Gap:** HTTP/1.0、Connection: close、getpeername 异常、IPv6 peer、请求发送前断言、限定响应体，全部使用 fake socket 无真实内网访问。

### DEF-08 — Parent Expansion Can Drop Every Relevant Chunk

- **Location / Fact:** 默认父展开 `agent/skills/retrieve/skill.py:144,654-665`，`documents/parent_store.py:208-216` 用父段替换 child；生成默认预算 `agent/skills/generate/skill.py:51` 为 2048；`core/retrieval/evidence.py:260-264` 整条跳过超预算证据；生成 `170-182` 据空 kept-set 返回空库提示。
- **Trigger / Probe:** 真实 RetrieveSkill→GenerateSkill；高相关 child 只有“limit 99 MPa”，fake parent 为 3500 汉字。得到 `retrieved=1,retrieved_tokens=2334,kept=0`，回答“当前知识库中暂无相关文档”。无模型调用。
- **Impact / Cost:** 正常已有高质量命中被错报为空库。中等成本保留 child fallback 或可溯源的预算内片段，必须区分无召回与预算裁剪为空。
- **Scope / Alternative:** 默认热路径；无等价已落地回退，`accepted / open`。
- **Regression Gap:** 父段大于预算、多个大父段、历史压缩预算、中文和英文混合，断言保留有效 child 且 citation/judge 使用相同 kept-set。

### DEF-09 — Default Graph Routes Every Tool Call to Retrieval

- **Location / Fact:** `agent/harness/orchestrator.py:301-308` 给 AgentSkill 注册 MCP 工具但总是注册 RetrieveSkill；`379-383` 仅缺 RetrieveSkill 时才用 ToolNode；`395-407` 全部 tools 路由到 retrieve。`agent/skills/retrieve/skill.py:623-634` 只取 query 或回退原问题，`741-754` 把检索 ToolMessage 绑定首个工具调用 ID。
- **Trigger / Probe:** 真实默认 harness（use_memory=False），模型 fake 返回 calculator(expression=2+2)，workflow fake 返回空；真实 graph 得 `calculator_calls=0,retrieval_queries=['calculate 2+2'],tool_messages=[('calc-1','')]`，最终拒答。
- **Impact / Cost:** 默认暴露的工具不可执行，工具响应归属错误；不能据工具注册成功声称 MCP 扩展已接通。中等成本按名称分派并处理多工具调用，保持检索专用状态契约。
- **Scope / Alternative:** 属默认功能；没有等价替代，`accepted / open`。
- **Regression Gap:** 真实 graph + fake 模型覆盖 calculator、检索和同一消息多个不同工具，断言调用次数、tool_call_id 和后续路由。

### DEF-10 — Retrieval Cache Does Not Separate Collections

- **Location / Fact:** `core/retrieval/hybrid_retriever.py:659-680` 的 key 含 query/filter/budget/policy/plan/version，但未带 dense manager collection/model/head 身份。
- **Trigger / Probe:** 同进程两个真实 HybridRetriever，唯一区别 manager.config.collection_name=A/B，fake dense 各返回 A/B 文本。A 预热后 B 同 query 返回 A。
- **Impact / Cost:** 同进程多 collection、替换 retriever 时读错库。实测限定 collection；model/head 方面属于 key 缺项的静态证据，未冒充实跑模型切换。小到中等成本将实际检索后端身份纳入 cache key。
- **Scope / Alternative:** 可配置检索场景，跨组件缓存契约；`accepted / open`。固定单 collection 的现有进程不必然触发此项。
- **Regression Gap:** 在同一 cache、同一进程交错 A/B 请求，禁止靠进程隔离掩盖 key 缺项。

### DEF-11 — Cache-hit Documents Escape as Mutable References

- **Location / Fact:** `_cache_put` 在 `core/retrieval/hybrid_retriever.py:697-707` 深拷贝，但 `_cache_get:683-691` 与 sync `762-772`、async `967-977` 直接返回缓存对象。
- **Trigger / Probe:** cold retrieval→warm retrieval 修改返回 Document.page_content→第三次 retrieval 读出 `MUTATED`。
- **Impact / Cost:** 下游标注/内容改动污染后续请求。小成本对读取返回值也做隔离，或采用不可变缓存记录。
- **Scope / Alternative:** 默认缓存热路径，写时拷贝只保护 cold 返回值，不是等价缓解；`accepted / open`。
- **Regression Gap:** 回归必须修改第二次热命中的内容和嵌套 metadata，再检查第三次读取；只测 cold mutation 不足。

### DEF-12 — Async Workflow Loses Execution Diagnostics Across Tasks

- **Location / Fact:** `core/retrieval/workflow.py:359-377` 用 gather 创建子 task；Hybrid 在 `core/retrieval/hybrid_retriever.py:521` 设置 ContextVar，workflow 在父 task 的 `531-554` 读取。
- **Trigger / Probe:** 清空当前 execution context，真实 Hybrid async + Workflow async，fake dense 高相关；输出 `{state:accept,primary_channel_status:{},retrieval_identity:None}`。
- **Impact / Cost:** 通道失败、降级与身份信息可能丢失或读取旧父上下文。中等成本以显式返回值聚合请求级 execution，明确多 query/facet 的状态合成。
- **Scope / Alternative:** 默认 async 热路径；ContextVar 只自动向子 task 复制、不把 set 回传，不能以 context 隔离机制代替结果传递；`accepted / open`。
- **Regression Gap:** sync/async 对齐、单 query/multi-query/facet、并发请求不同失败状态，断言 identity 和 degraded 的真实性。

### DEF-13 — Sync Graph Retrieval Drops Request-level PPR Controls

- **Location / Fact:** `core/retrieval/hybrid_retriever.py:1606-1612` 的 ThreadPoolExecutor.submit 未复制 context；graph 在 `1258-1261` 读 `_request_plan`。async 分支 `1278-1284` 用 to_thread 会传播 context。
- **Trigger / Probe:** 真实并行方法，graph getter fake 记录 kwargs，同一 use_ppr=True/facets plan；sync/async 捕获 `[False, True]`。
- **Impact / Cost:** 启用可选 Graph/PPR 后 sync 与 async 算法不一致。小到中等成本显式传 plan/参数或按任务 copy_context。
- **Scope / Alternative:** 条件性热路径；没有等价控制，`accepted / open`。不声称默认关闭的 Graph 在每次请求都受影响。
- **Regression Gap:** 同一请求计划同步/异步一致，含两线程交错与 facets 值。

### DEF-14 — Corrective Retry Overrides the RAPTOR Off Switch

- **Location / Fact:** `core/retrieval/planner.py:105-107` 的 enable_raptor 无条件置 True；`core/retrieval/workflow.py:433-441` 仅按 plan 调 store，没有再次保护配置边界。
- **Trigger / Probe:** `RAPTOR_ENABLED=false`，EmptyRetriever，summary 问题，store getter fake；输出 `getter_calls=1,plan_use_raptor=True,retry=enable_raptor`。
- **Impact / Cost:** 关闭的可选索引仍可能被初始化或读取，破坏部署开关和性能预算。小到中等成本在纠正动作可用性选择处约束 feature capability。
- **Scope / Alternative:** summary 默认纠正路径可达；store 自身失败后返回空不能等价于尊重禁用设置；`accepted / open`。
- **Regression Gap:** 所有可选通道 off 时，首次与重试都断言 getter/模型/数据库初始化零次。

### DEF-15 — A Concurrent BGE First Load Is Mistaken for Prior Failure

- **Location / Fact:** `models/bge_m3_embeddings.py:169-180` 在加载完成前置 `_flag_load_attempted=True`，没有 loading 状态/互斥；第二调用在 `171-172` 抛 previously failed。
- **Trigger / Probe:** 初始状态真实类方法、fake FlagEmbedding 构造器由 Event 阻塞；第二调用报错，释放 Event 后首调用成功。没有加载实际权重。
- **Impact / Cost:** 本地 BGE 冷启动并发时可降级/失败，错误记录不真实。中等成本区分未开始、加载中、失败，等待同一加载结果。
- **Scope / Alternative:** 本地模型条件性热路径；没有等价已落地的 lazy-load 锁，`accepted / open`。
- **Regression Gap:** 有界 Event 控制两个首次请求，成功与失败两种构造器结果，不能用 sleep 或只测串行 sticky failure。

### DEF-16 — Partial Grounding Failure Is Reported as Fully Available

- **Location / Fact:** `agent/guardrails/grounding_guardrail.py:132-155` 和 `214-236` 跳过 None/异常；只在 judged=0 时降级，其余用 supported/judged 并保留 degraded=False。
- **Trigger / Probe:** “压力为99 MPa。重量为300 kg。”两个 hard claims，judge 第一个 True、第二个 None；真实 sync/async 均得 `calls=2,faithfulness=1.0,total=1,degraded=False`。
- **Impact / Cost:** 未完成核查被显示为完整高置信核查；不是“None 被当成 0”。小到中等成本保存未判定计数/coverage，标 degraded，调用方依据完整性处理。
- **Scope / Alternative:** grounding 热路径；单独子集比例可以保留，但不能隐瞒缺失覆盖。`accepted / open`。
- **Regression Gap:** 混合 supported/unsupported/None/exception，与总 claim 数和置信度降级联动。

### DEF-17 — Two Persistence Constructors Defeat Test Path Redirection

- **Location / Fact:** `agent/memory/store.py:19`、`agent/feedback/escalation.py:18` 把 DEFAULT_DB_PATH 绑定为默认参数；`tests/conftest.py:140-148` 和 `tests/e2e_ui/_fakes.py:511-513` 只替换模块变量。
- **Trigger / Probe:** 模块 DEFAULT_DB_PATH 改为 `/tmp/isolated-probe.db`，mock sqlite3.connect 和 makedirs 后构造；两者传入的实际路径仍为 `./data/agent_memory.db`。
- **Impact / Cost:** 新建默认实例的测试可能读写仓库运行数据。探针本身没有打开真实数据库，也没有证明此前每一次测试都污染了数据。小成本用 None 哨兵在构造时解析模块路径。
- **Scope / Alternative:** 明确违反持久化密封性契约；`accepted / open`。
- **Regression Gap:** patch 模块路径后从公开默认 getter 创建，检查连接路径，覆盖单元和浏览器 fake 注入。

### DEF-18 — Async Corrective Query Transformation Blocks the Event Loop

- **Location / Fact:** `core/retrieval/workflow.py:359,475-487` 在 async 路径同步调用 transform；`core/retrieval/query_transform.py:80-93` 最终调用同步 llm.invoke。
- **Trigger / Probe:** fake async weak retriever 触发 multi_query；在同步 expand 函数中调用 get_running_loop，结果 True，retry_action=multi_query。没有调用真实模型或测量推断延迟。
- **Impact / Cost:** 未命中缓存的真实 transform 调用会占用事件循环，影响并发/SSE。中等成本使用已有 async transform 或受控线程，传播超时和请求状态。
- **Scope / Alternative:** 默认 weak retry 可达；同步函数内部异常回退不解决阻塞，`accepted / open`。
- **Regression Gap:** 用 Event/并发心跳证明 transform 等待期间其他请求仍能推进，不以 wall-clock sleep 断言。

### DEF-19 — MCP Retrieval Serialization Drops Relevance Provenance

- **Location / Fact:** `agent/mcp/retrieval_server.py:276-293` 仅序列化 content/source/title/score/parent_id；`agent/skills/retrieve/skill.py:772-785` 重建也只保留少数字段，丢 rerank_applied、rerank_score、chunk_id 等。
- **Trigger / Probe:** Document 带 rerank_score=5、applied=True、chunk-A，经过真实 MCP formatter→raw_to_documents；documents_to_evidence 的 score 从 `.993307149...` 变 None，chunk_id 消失。
- **Impact / Cost:** MCP 与直接检索的证据/置信度/身份契约不一致。中等成本定义并验证安全白名单 metadata wire schema，不透传任意对象。
- **Scope / Alternative:** 明确限定显式 MCP retrieval 模式；默认 harness 的 RetrieveSkill 没接 MCP client（DEF-09）。无等价缓解，`accepted / open`。
- **Regression Gap:** 直接/MCP round-trip 对照，含 None score、真实 rerank 信号、chunk identity 和 strict serialization。

### DEF-20 — Evaluation Treats a Formatted ToolMessage as a Chunk

- **Location / Fact:** `agent/eval/runner.py:45-69,144-162` 从 ToolMessage 提取整串文本并计数/hash；`agent/skills/retrieve/skill.py:749-754,758-769` 将多个文档合并成一条 ToolMessage。没有读取 generation_evidence kept-set。
- **Trigger / Probe:** 两个真实 Document 经真实 formatter，shared_state.generation_evidence 仅保留第一个；runner 得 `input_chunks=2,source_count=1,contexts=1,raw_hash_matches=0,includes_dropped=True`。
- **Impact / Cost:** context precision/recall ID、来源数与 judge 证据和真实生成不一致。中等成本以结构化 kept evidence 为事实来源，明确原始召回指标和实际生成指标的区别。
- **Scope / Alternative:** Thinking 评测默认路径；没有等价结构化提取，`accepted / open`。
- **Regression Gap:** 多文档、重写轮次、预算丢弃文档、fast/thinking 对齐，用原始 chunk ID 和模型实际看到的证据集断言。

### DEF-21 — Regression Comparison Ignores Lost Samples and Missing Judge Metrics

- **Location / Fact:** `agent/eval/runner.py:299-306` 从 averages 排除 error；`agent/eval/history.py:237-245` 将 None 比较标为非回归；`274-285` 不比较 failed/total/coverage/judge_used。
- **Trigger / Probe:** 两个 .8 成功 → 一个 .8 成功加一个 error，average 同为 .8，gate_passed=True；再把 baseline faithfulness=.95、judge_used=True，而 current=None/False，仍 True。
- **Impact / Cost:** 质量或可用性明显下降但门禁为绿。中等成本独立门禁覆盖率、失败率和评测模式可比性；不建议把 None/error 人为记为 0。
- **Scope / Alternative:** 评测核心契约；没有等价覆盖率门禁，`accepted / open`。
- **Regression Gap:** case ID 集合变化、失败样本比例、judge 全/部分不可用、合法无此指标的对照组分别测试。

### DEF-22 — Missing Baseline Lets an All-failed Evaluation Exit Successfully

- **Location / Fact:** `scripts/run_eval.py:119-137` 找不到历史时直接 return 0，未先检查本轮失败或质量下界。
- **Trigger / Probe:** 调用真实 `_run`，fake runner report 所有 case error、history=[]，mock save_run 防写盘；输出 `NO_BASELINE_ALL_FAILED_EXIT 0`。
- **Impact / Cost:** fresh CI 或历史遗失时 `--fail-on-regression` 不能识别完全不可用。小到中等成本显式区分 baseline 初始化与强制 gate，并给本轮可用性门槛。
- **Scope / Alternative:** 工具已有门禁语义；没有等价保护，`accepted / open`。
- **Regression Gap:** 无 baseline + 全失败/部分失败/正常，显式不存在的 baseline，以及初始化模式退出码。

### DEF-23 — Manual Evaluation Workflows Lack Complete Preconditions

- **Location / Fact:** `.github/workflows/eval-regression.yml:17,33,53,58-60` 当前是手动触发、ubuntu-latest、只装 dev，LLM 默认 localhost；整个 workflow 只上传 artifact（`82`），无 baseline 恢复。`.github/workflows/benchmark-regression.yml:20,29,35,51` 当前也是 ubuntu-latest，指向本地 BGE 权重目录，安装依赖并不准备权重。
- **Trigger / Evidence:** 静态逐步骤复核；本 Agent 没有启动 GitHub workflow，也没有假定真实 secrets 的值。配置远程可达 LLM secret 可改变 eval 生成前置，但不能自动补 baseline。
- **Impact / Cost:** 文档宣称的有效质量门禁与当前 job 不一致。Medium；中等成本选择可运行 runner、明确模型/数据准备、持久化受信 baseline，保留失败原因区别。
- **Scope / Alternative / Decision:** `accepted / open`。这些 workflow 当前不是 PR trigger，不将其描述为已经保护每个 PR。
- **Regression Gap:** fresh checkout 的 canary、baseline 下载校验、模型缺失 fail-fast，与人工初始化流程。

### DEF-24 — The Generic Warning Rule Overrides ResourceWarning Errors

- **Location / Fact:** `pyproject.toml:113-115` 为 `['error::ResourceWarning', 'default']`。
- **Trigger / Probe:** 读取真实配置，调用 pytest 的 `apply_warning_filters(filters, [])`；warnings.warn(ResourceWarning) 输出 `raised=False,recorded=1`。
- **Impact / Cost:** 注释所称资源泄漏错误门禁未生效。Medium，小成本按实际过滤优先级修正并检验；不据这一结果宣称当前已有某个资源泄漏。
- **Scope / Alternative / Decision:** 测试可信性范围，`accepted / open`。
- **Regression Gap:** 使用 pytest 自有过滤器或隔离子进程验证 ResourceWarning 确实失败，避免只比对配置文本。

### DEF-25 — Locked Production Dependencies Fail the Existing Audit Gate

- **Location / Fact:** `package-lock.json:1733-1735` 锁 DOMPurify 3.4.12，`2351-2353` 锁 nanoid 3.3.16；`.github/workflows/e2e-ui.yml:75` 运行 npm production audit。
- **Evidence:** 根 Agent 在隔离副本保存的官方 npm registry `audit-npm-production.json`：DOMPurify moderate，GHSA-55q2-fjhq-7xh7，range <=3.4.12；nanoid high，GHSA-2v37-7h3g-55p8，range <3.3.18。两者 fixAvailable=True。本 Agent读取并核对该原始输出及 lock。
- **Reachability Ruling:** `web/src/views/ChatView.vue:326-334` 以字符串调用 sanitize，没有 IN_PLACE/removal hook；web/src 没有 nanoid 调用。因此接受“当前 audit gate 失败”，拒绝把此证据扩写成“已证实应用 XSS/DoS”。未做真实利用验证。
- **Impact / Cost / Scope:** Medium 的门禁与依赖维护问题；兼容 lock 更新成本低。遵守根 AGENTS §9：不因 CVE 单独抬依赖下限。`accepted / open`。
- **Regression Gap:** 更新 lock 后重跑 production audit、构建、Markdown 展示与相关浏览器测试；如果未来引入对应调用模式，再单独评估攻击可达性。

### DEF-26 — An Explicit Model Selection Is Overwritten

- **Location / Fact:** `models/llm_models.py:62` 的 default_factory 已给默认值，但 `72-78` 的 post-init 再用全局 LLM_MODEL 覆盖显式 model_name；`194-220` 的 create_custom_llm 也经过此对象。
- **Trigger / Probe:** 模块 LLM_MODEL patch 为 configured-default，构造 `LLMConfig(model_name='custom-model')`，输出 actual_model=configured-default。未打印其他配置字段、未创建或调用真实模型。
- **Impact / Cost:** 公开自定义参数失效，默认模型调用不受此项影响。Medium；低成本明确未指定/空值/显式值优先级，仅在未指定时应用默认。
- **Scope / Alternative / Decision:** 当前配置 API 契约，未发现等价机制；`accepted / open`。
- **Regression Gap:** 默认值、显式值和 factory 向 fake ChatOpenAI 的传参验证；无须模型网络请求。

## Accepted Existing Controls

- `api/main.py:55-77,137-155` 已校验 origin 格式、禁止 credential 与 wildcard 组合，并对生产管理 key 作 fail-closed 校验；不能因前端未传 key 而削弱这里。
- `web/src/views/ChatView.vue:326-334` 的实际 Markdown 渲染有 DOMPurify 和标签/属性白名单；审计依赖公告不能替代应用触发证明。
- `core/memory/redis_memory.py:325-351` 已用结构化 available/complete/degraded 区分历史分片不可用，`api/routers/chat.py:1007-1042` 会把状态暴露给读取方。上述删除与列表问题不等于该 dual-read 机制完全失效。
- `core/retrieval/hybrid_retriever.py:697-707` 的写缓存深拷贝确实保护 cold 返回对象；DEF-11 专指未保护的 hot-hit 路径。
- `agent/guardrails/grounding_guardrail.py:142-146,223-227` 对全部无法评估时确实返回 None 和 degraded；DEF-16 专指部分失败。
- 一个额外怀疑未纳入 finding：内存 SQLite 连续保存多轮，包含非顺序 exchange ID，实际均成功；没有以一般性 UNIQUE 冲突猜测上报 `_save_exchange_sync`。

## Remaining Boundaries

- 没有对运行中的 production services、真实 Redis/Milvus、Ollama、GPU/模型权重、反向代理、外部 HTTP 端点做操作或可用性结论。
- 前端状态探针不验证视觉布局和浏览器取消行为；需要永久 Playwright 回归闭环，完整 UI 矩阵由根 Agent 汇总。
- 没有创建多租户认证需求，未把公开文档/会话 API 自动定性为越权漏洞；是否需要租户级隔离属于需求确认项。
- 没有将临时 inline 探针视为已提交的 regression tests。所有 accepted findings 仍 open，没有满足实现修复后的单元 + 进程内 E2E + 前端 Playwright 闭环。
- 风险优先级应结合使用方式：默认父文档/流式/评测与缓存问题可以先处理；SSRF 必须在启用或接通外部工具前关闭；Graph/PPR、MCP、BGE 等应保留明确条件。不能让可选问题掩盖默认用户路径。
