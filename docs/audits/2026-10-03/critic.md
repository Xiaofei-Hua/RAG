# Critic Audit — Retrieval, Agent Orchestration and Models

**Review date**: 2026-10-03  
**Review target**: 当前工作树中的 `agent/`、`core/`、`models/`，以及相关 parent store、测试契约。包括已有未提交改动；不是仅审查某个 commit。  
**Review mode**: 完整 Critic + STRIDE；依据根 `AGENTS.md`、`agent/AGENTS.md`、`core/AGENTS.md`、`tests/AGENTS.md`、`docs/specs/prompts/critic.md`。  
**Reviewer**: 独立 Critic 子 Agent；Defender 使用独立上下文核验。  
**Scope boundary**: 本轮只审计，不实施修复、不创建实现 spec、不修改既有文件。本文件为获准新增的审计记录。全部发现保持 `open`；独立复核通过不等于修复关闭。

## Summary

| Severity | Count |
|---|---:|
| Critical | 1 |
| High | 12 |
| Medium | 1 |
| Low | 0 |

共 14 条有受控复现证据的发现。优先处理父文档预算丢证据、默认工具调度、可选 HTTP 工具的 SSRF、检索缓存隔离，以及异步执行诊断丢失。Critical/High 的等级引用 Critic 模板 §2，尤其缓存、并发、失败路径与热路径不变量；不把可选功能的问题描述成默认部署必然遭受的故障。

当前没有满足关闭条件的修复、commit 或永久回归测试。应先由主 Agent 汇总、Defender 裁决并与用户确认修复范围，再进入对应 requirements/design/tasks 与红绿测试流程。本报告不是已完成全量测试或证明不存在其他问题的声明。

## Evidence and Safety

- **E1 — controlled reproduction**：调用实际被审查函数/技能，以内存 fake 替换网络、模型、数据库或耗时依赖，观察真实控制流和返回值。除另有说明，以下发现均达到 E1。
- **E2 — source trace**：可定位到明确调用链的静态证据，用于解释 E1 的原因、可达条件和影响边界。
- **E3 — unverified candidate**：仅有线索、未闭合可达条件或结果的候选，不纳入已确认数量。
- 探针使用 `uv run --frozen --no-sync python -`，不安装/同步依赖、不调用真实模型、不访问生产存储。后续探针在主 Agent 准备的 `/tmp/rag-audit-20261003-dy8ylghh` 工作树快照运行。SQLite 路径探针连 `sqlite3.connect` 也替换为 fake；SSRF 探针使用真实标准库 HTTP 协议解析与内存 FakeSocket，不发网络请求。
- 本 Critic 未运行全量测试；全量 unit/e2e/perf 及其环境限制由主 Agent 单独记录。这里的输出是定向复现结果，不能替代测试矩阵通过记录。
- 路径和行号对应本轮工作树。对测试缺口的描述限定为已检查的相关测试，不声称已逐一执行全部测试。

## Findings

### CRI-01 — Parent expansion can discard all usable evidence

- **id**: CRI-01
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a)：常见检索路径的长度边界未闭合；涉及证据选择与生成热路径，不能降为普通格式问题。
- **location**: `agent/skills/retrieve/skill.py:654-675`；`documents/parent_store.py:208-216`；`core/retrieval/evidence.py:260-265`；`agent/skills/generate/skill.py:455-458`、`:170-182`。关联 `agent/AGENTS.md` §2.1 的 `retrieval_evidence`/`generation_evidence` 契约与 `core/AGENTS.md` §3 的 evidence selector/生成降级。
- **symptom**: 默认情况下，命中带 `parent_id` 的短子块后自动替换成完整父章节。复现：子块内容为 `The limit is 99 MPa`，元数据为 `parent_id=p1`、`rerank_score=5`、`rerank_applied=True`；workflow 返回 `accept/should_generate=True`；内存 parent store 返回 3500 个汉字的父内容；串联实际 `RetrieveSkill.execute()` 与 `GenerateSkill.execute()`。输出 `retrieval_evidence_count=1`、父内容估计 `2334` tokens、实际 kept evidence 为 `0`，最终回答“当前知识库中暂无相关文档。请先上传资料后再提问。”，未调用生成模型。父章节全文在 `documents/markdown_parser.py:930-944` 写入 parent store，长父章节是正常摄入可达形态。
- **impact**: 已成功检索、相关性充分的知识因默认 2048 token 预算被完全丢弃，用户收到虚假的知识库为空提示。对中文长章节尤其直接；旧索引无 `parent_id` 或显式 `expand_parents=False` 不触发该扩展链路。Fast/Thinking 具体表现取决于是否采用此技能与证据打包路径，不把所有 Fast 实现都视为已复现。
- **root_cause**: 父扩展丢掉可用短子块，随后 `prepare_evidence` 只做整条保留/跳过，没有预算内裁剪或回退子块；空打包结果与真实无检索结果合并为同一终态。
- **recommendation**: 在 `parent_store.py:216` 与 `evidence.py:260-265` 的边界保留被命中的短子块或相关 span，按剩余预算选择父片段；父文档超预算时回退该子块。`generate/skill.py:170` 区分检索空与预算不可装载，不能把后者描述为知识库无资料。
- **verification**: E1 + E2。永久回归应串联真实 Retrieve/Generate，覆盖长中文父章节、非空相关子块、默认预算、已有会话历史占预算和多个父章节；断言至少一条相关证据保留且来源一致，或明确预算降级，不能误报 KB 空。相关 parent store 与独立预算测试未覆盖“默认扩展后整条超过预算”的组合。
- **status**: open

### CRI-02 — Advertised non-retrieval tools are routed into retrieval

- **id**: CRI-02
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a) 和热路径附加约束：默认工具契约与实际编排不一致，MCP/生成常见执行分支未闭合。
- **location**: `agent/harness/orchestrator.py:301-308`、`:395-407`；`agent/skills/retrieve/skill.py:623-634`、`:737-754`。关联 `agent/AGENTS.md` §1 MCP 架构及 §2 Skills 契约。
- **symptom**: 默认 AgentSkill 向模型公布 `calculator`、`unit_convert` 等 MCP 工具，但图对任意工具调用都进入 `retrieve`。复现使用实际默认 harness（禁用 checkpoint memory，模型调用替换为固定 AIMessage），令模型返回 `calculator(expression='2+2', id='calc-1')`；workflow fake 返回空、grade 固定进入 generate。观察到 `calculator_calls=0`，检索 query 为用户的 `calculate 2+2`，却生成带 `calc-1` 的空 ToolMessage，最后返回知识库拒答。单工具已可复现，不依赖恶意工具参数。
- **impact**: 用户请求计算/换算时实际工具未执行，检索输出被误标成对应工具的返回。多工具调用还只构造第一条 `tool_call_id` 的结果，存在后续消息协议不完整的静态风险；本轮未用真实模型验证多工具协议报错，因此不把该附带风险记为另一条实证。
- **root_cause**: 默认注册把 MCP client 交给 AgentSkill，但 RetrieveSkill 未接入 dispatcher；图条件只检查是否有工具，不按工具名分派。
- **recommendation**: 在 `orchestrator.py:395-407` 增加真实工具分派：检索工具走共享 workflow，其他已允许工具调用 MCPClient/ToolNode，并为每个 `tool_call_id` 生成对应结果后回到 agent；若暂不支持，停止向模型宣告这些工具。工具权限仍由注册/开关控制，不能为了修复路由绕过权限。
- **verification**: E1 + E2。新增默认 harness 的进程内 E2E：calculator 返回 4、unit_convert 返回换算结果、检索工具仍保留 filter/workflow 契约、两个工具调用各有且只有一条匹配结果。已检查的工具注册/直接计算单元测试不能检出图路由错误。
- **status**: open

### CRI-03 — HTTP peer validation runs after the request and can disappear

- **id**: CRI-03
- **severity**: Critical — `issue (blocking, must-fix)`。符合 Critic §2 Critical(c)：实际触及根 `AGENTS.md` §8 的 SSRF 不可降级基线；评级不代表默认关闭配置已暴露网络攻击面。
- **location**: `agent/mcp/tools_registry.py:407-427`，辅助防护在 `:339-354`、`:377-385`。关联根 `AGENTS.md` §8 SSRF。
- **symptom**: `conn.request()`、`getresponse()` 和完整 `resp.read()` 全在 peer 检查前。E1 使用真实 `http.client.HTTPConnection/HTTPResponse`，只 fake DNS 与 socket：两次预检查解析为公网 `93.184.216.34`，实际连接 FakeSocket 对端为 `127.0.0.1`，返回带 Content-Length 的 HTTP/1.0 响应。标准库在非持久响应后令 `conn.sock=None`，因此完全跳过 peer 检查并返回 `INTERNAL_FIXTURE`。Defender 独立复现的 trace 为 `connected_private → request_sent → socket_closed`，没有 `peer_checked`。
- **impact**: **前提**是启用 `ENABLE_EXTERNAL_API_TOOL=true`，工具被实际调用，攻击域名未被 `HTTP_TOOL_ALLOWED_HOSTS` 排除，并出现连接解析与预检不一致。当前 MCP 是进程内工具；默认 harness 又受 CRI-02 阻断，不能宣称普通默认聊天已可远程利用。对直接 MCP/custom dispatcher 调用者，该防护可被绕过；即便 keepalive 留下 socket，内网 GET 已在拒绝前发出。另 `resp.read()` 先读全部再截 2000 字符，存在同位置的无长度上限资源风险，尚未做负载实测。
- **root_cause**: 安全校验在请求/响应之后，且缺失 socket 或 getpeername 失败时采取放行，而非 fail closed。
- **recommendation**: 在 `tools_registry.py:407` 之前显式 connect 并立即验证 peer；验证缺失/异常应关闭连接并拒绝，验证通过后才发送 GET。更稳妥地将连接绑定到已验证地址并保留正确 Host/SNI；同时对响应读取设置字节上限。保持禁重定向和 host allowlist 防护。
- **verification**: E1 + E2，Defender 已独立确认事实与触发性，但仍未修复。新增真实 stdlib + FakeSocket 测试：HTTP/1.0、Connection: close、keepalive、getpeername 异常、重绑定私网均不得发送请求；公网正常响应通过；大响应受限。`tests/unit/test_ssrf.py` 已有预解析、loopback、metadata 地址与 allowlist 测试，缺少实际连接 peer 与关闭响应时序断言。
- **status**: open

### CRI-04 — Retrieval cache keys omit collection and embedding identity

- **id**: CRI-04
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a/c)：缓存命名空间不完整，违反明确的模型/collection/head identity 不变量。
- **location**: `core/retrieval/hybrid_retriever.py:659-680`；`core/retrieval/cache.py:98-99`。关联 `core/AGENTS.md` §3 “检索结果/查询向量缓存”：模型、collection、head 指纹变化产生新命名空间。
- **symptom**: 构造配置相同、dense manager 的 `config.collection_name` 分别为 A/B 的两个实际 HybridRetriever；仅把检索腿替换成分别返回 A/B 文档的 fake。清空进程缓存后，A 执行同 query/top_k，随后 B 执行同调用。实际输出 `collection-A, collection-A`，B 命中 A 的结果而不执行自己的检索。缓存默认开启；需要同进程不同检索实例、集合或模型配置共存/切换，该前提不同于默认单实例每次请求。
- **impact**: B 得到 A 的文档，造成错误证据与来源。若上层把实例用于隔离不同知识库，可能破坏其隔离假设；本轮没有证据证明项目已部署跨租户场景，故不把该条件风险描述成已发生的租户泄露。
- **root_cause**: 全局 result cache 的 key 包含 query/filter/budget/policy/plan/retry/index version，却不含实际 collection、embedding model 或训练 head identity。
- **recommendation**: 在 `_cache_key_for` 加入稳定、非秘密的检索后端与 embedding/head 指纹；或明确给不同实例隔离命名空间。provider/collection 重配必须获得新 identity；避免只清 query-vector cache 而继续复用旧 result cache。
- **verification**: E1 + E2。回归覆盖相同 query/filter/top_k 下 A/B collection 不串、同集合不同 embedding/head 指纹不串、相同 identity 仍命中，以及上传/删除的 index-version 失效。当前 embedding fingerprint 与版本测试不能替代 result cache 的跨 collection 测试。
- **status**: open

### CRI-05 — Warm cache hits expose mutable cached documents

- **id**: CRI-05
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a)：缓存复用及并发状态污染边界未闭合。
- **location**: `core/retrieval/hybrid_retriever.py:683-691`、`:697-707`；`core/retrieval/cache.py:62-67`；返回点 `hybrid_retriever.py:762-772`、`:967-977`。关联 `core/AGENTS.md` §3 缓存降级/隔离与 `agent/AGENTS.md` §6 并发不变量。
- **symptom**: 第一次检索写入缓存；第二次命中后修改返回的 `Document.page_content`；第三次相同检索得到修改后的内容 `MUTATED_ON_CACHE_HIT`。同步实际 retrieve 路径已复现，异步返回使用同一 `_cache_get`。写入 deep copy 能保护第一次返回后的修改，但保护不了热命中返回值。
- **impact**: 任意下游富化、重排标记或用户代码对热结果的修改会影响后续请求；并发调用可共享同一 list/Document/metadata。这里确认的是对象别名污染，不推断未复现的特定生产调用已经改写文本。
- **root_cause**: 只在 cache put 做 deep copy，在 get 与返回路径直接暴露缓存对象。
- **recommendation**: 在 `_cache_get` 读出时复制整个文档列表及嵌套 metadata，或在缓存中使用不可变表示并按请求构造文档；保持缓存复制失败时实时检索的安全降级。
- **verification**: E1 + E2。`tests/unit/test_stage23.py:171` 现有 `test_cache_is_insulated_from_caller_mutations` 只修改冷结果。新增“预热→热命中→修改正文、list、嵌套 metadata→第三次读取”及并发独立性断言，覆盖同步/异步；断言后续结果仍等于原始证据。
- **status**: open

### CRI-06 — Async retrieval diagnostics are read from the wrong context

- **id**: CRI-06
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a) 与 request-state 不变量：热路径的降级、身份与缓存诊断因异步上下文边界丢失，不能仅作为日志格式问题降级。
- **location**: `core/retrieval/workflow.py:359-377`（facet 分支同样 gather）、`:531-555`；`core/retrieval/hybrid_retriever.py:473-522`。关联 `agent/AGENTS.md` §2.1 `retrieval_diagnostics`、§6 请求隔离与 `core/AGENTS.md` §3 workflow/混合检索降级。
- **symptom**: 使用真实 HybridRetriever + RetrievalWorkflow；fake async 检索腿返回 `rerank_probability=.99` 的一条文档；明确把调用方 `_request_execution_info` 清为 None；执行 `await workflow.aretrieve('simple question', final_k=1)`。文档状态为 `accept`，但返回 `primary_channel_status={}`、`retrieval_identity=None`。Hybrid 实际完成并在自己的任务写过执行信息。
- **impact**: 默认 async workflow 即使只有一个 query，也通过 gather 创建子任务。通道失败、cache hit 和身份在父任务不可见，降级状态可能少报；若父 context 已含旧执行信息，还存在继承旧信息的风险，本轮已复现“丢失”，未独立复现每种陈旧污染组合。
- **root_cause**: ContextVar 的子任务写入不会向父任务反向传播，而 workflow `_result()` 从父任务读取该 side channel。
- **recommendation**: 把执行信息作为 retriever 调用结果的一部分显式返回并聚合，覆盖 facet/多 query/retry；不要依赖子任务向父 ContextVar 回写。兼容 list 返回的旧接口时也应明确诊断不可用，而不是假装未降级。
- **verification**: E1 + E2。新增实际 Hybrid 与 Workflow 组合的 async 测试：成功、单腿失败、全腿失败、cache hit、facet 多任务、重复请求，断言身份属于当前请求、通道状态完整、降级准确。已检查 `test_retrieval_frontier_workflow.py` 的同步降级传播断言不能覆盖 gather 的上下文边界。
- **status**: open

### CRI-07 — Constructor defaults bypass test database redirection

- **id**: CRI-07
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a) 及根 `AGENTS.md` §6/§10 的持久化密封性要求；可能使测试操作落到真实数据，不能视为无影响的测试风格问题。
- **location**: `agent/memory/store.py:19`、`:239-243`；`agent/feedback/escalation.py:18`、`:142-145`；`tests/conftest.py:139-150`。
- **symptom**: 测试 fixture 修改模块 `DEFAULT_DB_PATH` 并重置单例；但两个构造函数的默认参数在 import 时已绑定旧字符串。受控复现先把模块路径改为 `/tmp/audit-redirected.db`，完全 fake `sqlite3.connect` 与目录创建，再无参数实例化，捕获到的两次连接参数仍为 `./data/agent_memory.db`。
- **impact**: 通过默认 singleton 访问 memory/escalation 的测试不能保证存储在 tmp_path；在原工作目录跑该分支可能读取/写入用户运行数据。本轮探针没有访问真实 SQLite，主 Agent 后续矩阵使用隔离副本；不把本发现误写为本次审计已污染生产数据。
- **root_cause**: 模块级可替换路径存在，但默认参数提前求值使 fixture 的属性替换失效。
- **recommendation**: 两个构造函数改为 `db_path: str | None = None`，在函数体内解析当前 `DEFAULT_DB_PATH`；继续保留显式路径覆盖。与已经采用运行时解析的其他 store 保持一致。
- **verification**: E1 + E2。新增 fixture 契约测试：patch 模块路径、重置 singleton、调用 get_memory_store/get_escalation_manager，断言实际连接均在 tmp_path 且原路径未打开。现有显式传 tmp_path 的 store 测试避开了默认构造漏洞。
- **status**: open

### CRI-08 — Partial grounding failures are reported as complete checks

- **id**: CRI-08
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a) 与 `core/AGENTS.md` §3 在线 grounding 的降级标记要求。不是“None 被当成 0”，而是可用子集分数掩盖未审查覆盖；按已证实的部分覆盖错误评级。
- **location**: `agent/guardrails/grounding_guardrail.py:132-155`、`:214-236`。关联 `agent/AGENTS.md` §2.1 `grounding_faithfulness` 与 `core/AGENTS.md` §3 grounding/复合置信度。
- **symptom**: answer 为两条可识别硬断言，如“压力为99 MPa。重量为300 kg。”；fake judge 首条返回 supported=True，次条返回 None。实际 sync/async 都调用两次 judge，却返回 `faithfulness=1.0, supported=1, total=1, degraded=False`。Defender 已独立复现两种路径。
- **impact**: 未评估的第二条断言从 total 消失，下游看到满分且未降级，容易把部分审查当作完整 grounding。可以保留已审查子集的 1.0，但必须携带覆盖度与缺失信息，不能凭该满分宣称全部有依据。
- **root_cause**: None/异常被跳过，仅 judged==0 才标记降级；结果 total 使用 judged 而非全部 hard claims。
- **recommendation**: 在两个聚合分支保留 total/judged/unjudged，任何部分不可用设置 `degraded=True`；明确分数表示已审查子集，并让生成置信度/输出 guardrail 根据覆盖完整性处理。缺失值仍保持 None 语义，不能以 0 补齐。
- **verification**: E1 + E2，Defender 已独立确认。新增全成功、部分 None、部分异常、全部不可用的 sync/async golden；断言 total 不丢 claim、部分失败必降级，并验证生成/guardrail 不把覆盖不全的 1.0 当作完整验证。已有 `test_grounding_guardrail.py` 与 `test_stage23.py` 的全不可用测试不足以覆盖该组合。
- **status**: open

### CRI-09 — Corrective retry overrides the disabled RAPTOR flag

- **id**: CRI-09
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a)：可选通道开关与纠正失败路径不一致，破坏回滚/关闭语义；涉及 workflow/RAPTOR 热路径。
- **location**: `core/retrieval/planner.py:96-113`，尤其 `:105-107`；`core/retrieval/workflow.py:114-126`、`:225-243`、`:433-445`。关联根 `AGENTS.md` §4 可选通道默认关闭与 `core/AGENTS.md` §3 RAPTOR 降级。
- **symptom**: 设置 `RAPTOR_ENABLED=false`，fake 普通 retriever 返回空，输入 `overview of the full document`，patch get_raptor_store 为内存 fake。实际 workflow 的 retry_action 为 `enable_raptor`，最终 plan.use_raptor 为 True，store getter 被调用一次。该复现未访问真实 RAPTOR 存储。
- **impact**: 用户显式关闭 RAPTOR 时，长文概览问题的纠正重试仍访问该通道；如磁盘已有可用索引，关闭后的检索行为可能改变。初始关闭并不阻止 retry 打开。其他可选通道不能仅据相似代码推断同样受影响，本条只确认 RAPTOR。
- **root_cause**: `for_retry` 无条件打开 use_raptor，而 effective_channel_health 不纳入 RAPTOR 开关；augmentation 只相信 plan。
- **recommendation**: 在 retry 规划时与静态能力/用户开关求交，或把 raptor enabled 状态纳入统一 channel health；最终执行通道前仍校验禁用状态。关闭时选择仍被授权的纠正策略或安全终态。
- **verification**: E1 + E2。回归断言 RAPTOR=false 下初次、weak/empty retry、overview 请求均不获取 store；true 且健康时才可访问；通道不可用保留普通 hybrid。扩展其他开关测试前先验证各自可达路径。
- **status**: open

### CRI-10 — Async corrective retrieval invokes a synchronous LLM transform

- **id**: CRI-10
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a) 的并发/失败路径边界，影响共享 workflow 的异步热路径与延迟预算。
- **location**: `core/retrieval/workflow.py:359`、`:475-491`；`core/retrieval/query_transform.py:80-100`，尤其 `:93`；`core/retrieval/planner.py:111-112`。
- **symptom**: `aretrieve` 在当前事件循环同步执行 `_transformed_queries`，multi_query/HyDE 最终调用同步 `llm.invoke`。受控复现使用返回 `rerank_probability=.1` 文档的 fake async retriever，让默认弱证据分支触发 multi_query retry；替换 multi_query_expand 记录运行上下文，得到 `sync_transform_running_in_event_loop=[True]` 和 `retry_action=multi_query`。
- **impact**: 在查询变换缓存未命中且模型调用缓慢时，单请求会阻塞该 worker 的事件循环，拖延同 worker 其他请求与流式响应；不需要启用 RAPTOR 等可选通道。这里确认同步变换处于 event loop 并静态追踪到同步 LLM 调用，未实测真实模型延迟或声称某个吞吐损失比例。
- **root_cause**: async workflow 复用同步变换入口，未使用已有 `_allm_invoke` 异步能力，也未隔离到线程。
- **recommendation**: 新增/使用对应 async HyDE/multi_query API 并 await；如临时使用 `asyncio.to_thread`，保留有界超时、失败回退原 query 与取消语义，避免无界后台工作。
- **verification**: E1（调用上下文）+ E2（下游同步调用）。用 Event 控制 fake 同步模型停留，断言另一个协程仍能推进，失败/超时仍回退原 query，retry 不超过一次。不得用 sleep 或真实模型作为并发测试依赖。
- **status**: open

### CRI-11 — Concurrent BGE initialization treats loading as failure

- **id**: CRI-11
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a)：单例模型冷启动竞态未闭合；涉及请求查询表示与 embedding 并发。
- **location**: `models/bge_m3_embeddings.py:167-190`。同文件 `:192-231` 的 AutoModel 初始化有相似结构，但本条直接实证仅覆盖 FlagEmbedding 分支。
- **symptom**: fake `FlagEmbedding.BGEM3FlagModel` 构造函数用 Event 暂停；第一线程调用 embed_query 正在初始化时，第二线程调用同实例 embed_query，立即报 `BGEM3FlagModel previously failed to load; not retrying`；释放 Event 后第一线程正常返回 `[1.0, 0.0]`。没有真实模型加载或下载。
- **impact**: **条件**为使用本地 BGE-M3、尚未预热且并发查询/摄入。API-only 或已完成初始化的实例不触发。第二个请求把正常加载误当失败，检索可能不必要地降级、摄入调用可能失败；未证明模型实例永久损坏，第一线程成功后可恢复。
- **root_cause**: 设置 `_flag_load_attempted=True` 后执行耗时加载，但没有锁/条件变量区分 loading 与 failed。
- **recommendation**: 用单次初始化锁/共享 future 区分未开始、加载中、成功、失败；并发调用等待同一加载结果，真正失败才保持粘性失败。审查 AutoModel 同构分支时先补独立复现，再作同范围修复。
- **verification**: E1 + E2。使用 Event 与有界 future 等待，断言两个冷请求只构造一次且都成功；构造失败时所有等待者得到一致失败/降级，之后不重复加载。不要用真实 torch 模型或 sleep 构造竞态测试。
- **status**: open

### CRI-12 — Synchronous retrieval drops the PPR request plan in worker threads

- **id**: CRI-12
- **severity**: High — `issue (blocking, must-fix)`。符合 Critic §2 High(a)，违反 Skills 同步/异步对称与请求级 plan 传递契约；是可选 Graph PPR 热路径问题。
- **location**: `core/retrieval/hybrid_retriever.py:1585-1612`、`:1258-1264`；异步对照 `:1269` 起的 `_agraph_retrieve`。
- **symptom**: fake Graph retriever 只记录 use_ppr，使用真实 HybridRetriever，同一显式 plan 设置 use_ppr=True、graph_weight=1，关闭无关检索/重排通道并提供内存 query representation。同步 retrieve 与异步 aretrieve 各调用一次，实际记录 `[False, True]`。同步线程池未获得 `_request_plan`，因此未传递 PPR 参数。
- **impact**: **条件**为 Graph/PPR 已启用且走默认并行同步 retrieve；默认关闭 Graph/PPR 不受该结果差异影响。相同请求规划在同步入口退成非 PPR 检索，异步入口执行 PPR，导致不同结果与错误计划解释。
- **root_cause**: 原生 ThreadPoolExecutor.submit 不自动复制 ContextVar；asyncio.to_thread 路径会复制，产生两种语义。
- **recommendation**: 优先显式传递执行 plan/能力给检索腿，或为每次 submit 创建独立 `contextvars.copy_context().run`；不能跨并发任务复用同一个 Context 实例。
- **verification**: E1 + E2。参数化 sync/async/parallel/serial，断言同一 plan 的 use_ppr/facets 一致；并发不同 plan 不串扰。图检索单元测试和独立 plan 测试无法代替实际线程池传参测试。
- **status**: open

### CRI-13 — Explicit custom model names are overwritten by global config

- **id**: CRI-13
- **severity**: Medium — `suggestion (blocking)`。符合 Critic §2 Medium(a) 的配置参数契约；本条仅确认配置对象构造这一冷路径，不据此声称在线路由已发生某种模型切换失败。
- **location**: `models/llm_models.py:62`、`:72-78`、`:194-220`。
- **symptom**: 将模块 `LLM_MODEL` 设为 `configured-default`，构造 `LLMConfig(model_name='custom-model')`，得到的 model_name 仍是 `configured-default`。`create_custom_llm(model_name=...)` 也通过该配置对象，显式参数会被同一逻辑覆盖。本探针没有创建或调用远端模型。
- **impact**: 调用方不能使用公开参数指定自定义模型，配置行为与函数签名不一致。默认模型调用不受影响。
- **root_cause**: 字段 default_factory 已提供环境默认值，`__post_init__` 又无条件用全局值覆盖显式参数。
- **recommendation**: 在 `llm_models.py:77-78` 仅当 model_name 未指定时应用默认值，保留显式参数；明确空串/None 的配置语义。
- **verification**: E1 + E2。新增纯配置测试：不传参数采用环境默认、显式值优先、factory 向 fake ChatOpenAI 传递显式值；不调用真实模型。
- **status**: open

### CRI-14 — MCP document serialization loses calibrated scores and identity

- **id**: CRI-14
- **severity**: High — `issue (blocking, must-fix)`。属于 MCP 检索热路径，依据 Critic §2 热路径附加约束不低于 High；范围有限，不等于默认 graph 已受影响。
- **location**: `agent/mcp/retrieval_server.py:275-295`；`agent/skills/retrieve/skill.py:772-791`。
- **symptom**: 把含 `rerank_score=5`、`rerank_applied=True`、`retrieval_score=.016`、`chunk_id='chunk-A'` 的 Document 通过实际 `_format_documents` 与 `_raw_to_documents` 往返，再调用 documents_to_evidence。原证据相关性为 `0.9933071490757153`，往返后为 None，chunk-A 身份字段消失；恢复的 metadata 只有 source/title/score 等白名单字段。
- **impact**: **条件**为通过 MCP 文档序列化或自定义 `RetrieveSkill(mcp_client=...)` 路径。默认 harness 的 RetrieveSkill 未接 MCP client（见 CRI-02），所以不能说所有默认 Thinking 请求都丢分。该路径会丢失可用的相关性和稳定 chunk 身份，影响 rerank 过滤、置信度、引用与评测一致性。
- **root_cause**: MCP 文档 schema 只保留旧的通用 score 与少量展示字段，未携带已区分语义的校准分数、状态及证据标识。
- **recommendation**: 在服务端和客户端同时定义最小安全证据 schema，显式保存 chunk identity、相关性分数与其 provenance/available 标记；保留 None 语义。不要不加选择地透传全部 metadata、向量或敏感字段。
- **verification**: E1 + E2。新增带 rerank、无 rerank、不可用评分、parent_id、chunk_id 的 MCP wire round-trip golden，断言证据分数/身份与直连路径一致；加进程内 MCP→Retrieve→Generate 测试。仅验证 content/source/parent_id 或 workflow terminal 不足以发现该损失。
- **status**: open

## Reproduction Notes

关键组合复现在审计快照再次运行，输出如下。模型、检索存储及 parent store 均由内存 fake 替换，但 cache、HybridRetriever、Workflow、RetrieveSkill、GenerateSkill 采用实际实现。

```text
cache_cross_collection collection-A collection-A
cache_third_read MUTATED_ON_CACHE_HIT
async_workflow accept {} None
parent_packing 1 2334 0 当前知识库中暂无相关文档。请先上传资料后再提问。
```

复现最小构造：

- CRI-04/05：HybridRetrieverConfig 仅开启 dense，关闭 sparse/graph/reranker/mmr/time_decay；两个 dense manager 的 config.collection_name 不同；各 `_parallel_retrieve` 返回一条各自来源的 RetrievalResult；query/top_k 相同。
- CRI-06：同配置，`_aparallel_retrieve` 返回一条 `rerank_probability=.99` 的实际 Document；先清 `_request_execution_info`，再在父 task 调用 `RetrievalWorkflow(retriever).aretrieve`。
- CRI-01：RetrieveSkill 的 workflow fake 返回一条高分子块及 `state=accept/should_generate=True`；patch `documents.parent_store.get_parent_store` 返回全文 `"文" * 3500`；把 RetrieveSkill 的 messages/shared_state 交给实际 GenerateSkill，使用默认预算。
- CRI-03：标准库 HTTPConnection/HTTPResponse 不替换；getaddrinfo 恒返回公网地址，connect 安装私网 FakeSocket，makefile 返回 HTTP/1.0 内存响应。断言 peer check 是否发生和结果，而不是直接 mock http_get 的安全决策。
- CRI-07：连接函数完全 fake，只记录接收的 path；不为证明测试密封缺陷而实际打开错误路径。

## Coverage Matrix

| Area | Reviewed boundaries | Result and limits |
|---|---|---|
| Harness and graph | 默认技能注册、工具路由、节点 state 转换、同步/异步入口 | CRI-02；未调用真实模型验证所有 tool protocol 组合 |
| Retrieval workflow | planner、一次 corrective retry、filter、facet、optional channels、sync/async diagnostics | CRI-06/09/10；非法 filter 的 fail-closed 与能力排除为正向控制 |
| Hybrid retriever | active policy、candidate budgets、parallel legs、RRF、rerank/MMR/time-decay 边界、result cache | CRI-04/05/12；未在真实 Milvus/大型语料上测性能 |
| Evidence and generation | rerank 可用性、parent expansion、shared_state evidence、token packing、拒答/空上下文 | CRI-01/14；实际模型生成质量由主报告另评 |
| Grounding and confidence | hard claims、None/异常、judge 聚合、分数缓存/下游接口 | CRI-08；未把不可用重写为 0，也未测真实 judge 准确率 |
| MCP and SSRF | 注册开关、host allowlist、DNS/public IP、HTTP peer、response lifecycle、wire metadata | CRI-03/14；MCP 当前进程内，无独立网络监听 |
| Shared state and concurrency | 请求字段清理、producer 键、ContextVar、缓存别名、模型初始化 | CRI-05/06/11/12；清理字段候选见下节，不把未闭合链路当已确认漏洞 |
| Memory and persistence | memory/escalation singleton、模块路径替换、构造默认参数 | CRI-07；Redis 与 API 会话问题由独立 Defender/主 Agent 审计 |
| Model adapters | BGE-M3 初始化、head 能力、embedding fingerprint、DashScope 参数与 LLM config | CRI-11/13；未下载模型、未访问供应商 API |
| Tests | 相关 unit/conftest、现有 cache/grounding/SSRF/workflow/parent 测试断言 | 识别跨模块、热命中、部分失败、冷并发缺口；本 Critic 未跑全量矩阵 |
| Outside this child scope | 完整 API/web/deployment/eval/research 对比 | 主 Agent 与独立 Defender 负责；不在本文件重复计数 |

## Invariant Checklist

| Invariant | Assessment |
|---|---|
| 不可用分数不是 0 | 正向控制在 corrective、scoring 多处存在；CRI-08 是部分缺失被隐去，不是 None→0 |
| 热路径降级安全且可观测 | CRI-01/06/08/09/10 存在组合缺口 |
| shared_state 唯一 producer 与浅合并 | 关键路径有增量更新；未证明本轮存在 producer 整键覆盖冲突；异步执行 side channel 有 CRI-06 |
| 同步/异步语义对称 | CRI-12 已复现 PPR 不一致；CRI-10 有 async 阻塞 |
| 单例请求状态不串扰 | CRI-05 可变 cache 引用、CRI-11 初始化状态竞态不满足 |
| 缓存 identity 与失效完整 | index-version 失效存在；CRI-04 缺 collection/model/head identity |
| 测试持久化密封 | CRI-07 不满足运行时路径替换 |
| 默认关闭可选通道 | CRI-09 的 RAPTOR retry 不满足 |
| 工具参数和结果对应 | CRI-02 默认 dispatcher 缺失，CRI-14 wire 信息丢失 |

## STRIDE Review

| Category | Evidence | Assessment |
|---|---|---|
| Spoofing | DNS 预检与实际 socket peer 不一致 | CRI-03；攻击域名须通过 allowlist/工具开关条件 |
| Tampering | 热 cache 对象被调用者修改，后续请求复用 | CRI-05；未证明远端用户可直接写 Document 对象 |
| Repudiation | async 执行身份、通道状态与 cache hit 丢失 | CRI-06 降低追踪可信度；没有额外声称审计日志可删除 |
| Information Disclosure | 私网连接响应在 close 分支返回；不同 collection 复用缓存 | CRI-03、CRI-04；均明确部署/实例前提 |
| Denial of Service | async 同步 LLM、先完整读 HTTP body 再截断、冷模型竞态 | CRI-10/11 实证控制流；HTTP 大响应负载影响待量化 |
| Elevation of Privilege | 审阅工具开关与默认 graph 可达性 | 本子审计未复现普通用户→Admin 提权；不把 SSRF 等同于已获取管理权限 |

默认领域为 general，本轮不假定 aviation_phm 部署或安全关键维护用途；因此不凭空给出 FMEA 的事故严重度/发生概率/RPN。若用户确认目标部署属于故障诊断安全场景，CRI-01/08 的错误证据/置信度后果需要在对应设计中重新做领域 FMEA。

## Positive Controls

- **praise (non-blocking)**：FilterScope 对非法表达式采取 filtered-empty，通道能力不足时不无过滤重试，方向符合安全筛选不变量。
- **praise (non-blocking)**：corrective evaluator 对无相关性信号使用 weak/degraded 与 None，并约束一次 changed retry；这比用 RRF 微小分数冒充校准相关性更可验证。
- **praise (non-blocking)**：证据渲染在 `core/retrieval/evidence.py:231-245` 明确不可信边界并处理嵌入边界标记；不能仅因证据来自外部就推断已发生 prompt injection。
- **praise (non-blocking)**：缓存写入复制、index-version 失效、模型指纹查询向量缓存都是有效控制；CRI-04/05 指出的是剩余 result cache 边界，不否定这些已有保护。
- **praise (non-blocking)**：HTTP 工具默认关闭、host allowlist、阻断非公网解析和不跟随重定向有效缩小可达面；CRI-03 仍需修复请求前 peer 校验。
- **praise (non-blocking)**：BGE-M3 对训练 sparse/ColBERT head 不可用显式降级、区分 dense 能力，避免把随机 head 当有效模型输出。

## Deferred Candidates and Limits

- **E3**：请求 shared_state 清理清单似乎未包含全部 retrieval_diagnostics 情形；正常新检索会覆盖，因此未闭合“跨轮残留导致错误终态”的实际可达链，不纳入 findings。
- **E3**：harness 节点 SkillContext 的 session/thread 来源值得与按次传入的 thread_id 再核对；尚未给出错误 escalation/session 记录的实证，未定级。
- **E3**：LLM 输出非法结构、复杂过滤语义、可选图谱/视觉大数据退化仍有未穷尽状态空间；本轮未用不可达的伪造 metadata 或真实模型试错充当安全证据。
- CRI-11 的 AutoModel 相似结构、CRI-03 的大响应资源占用、多工具协议异常均已注明静态附带风险；在独立复现前不新增兄弟字段修复或重复计数。
- 本报告保留工具开关、默认 graph、进程内 MCP、同进程多 collection 等可达前提，供 Defender 逐条反证。修复建议均是最小边界方向，不构成未确认需求下的实现授权。
