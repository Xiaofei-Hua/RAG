# Stage 3 Detailed Design

## Scope

落实 REQ-005：共享一个请求的检索、改写、评分、生成与核验工作预算；已知检索终态直接进入安全生成分支，不再触发 grade/rewrite/agent 循环。此处限制应用调用工作量，不把 SDK 内部重试、embedding 批次或模型服务器队列冒称为已逐次计数。

## Request Lifetime and Ownership

- `core/request_budget.py` 提供独立 `RequestBudget`，ContextVar 只持当前请求对象。计数用 threading.Lock 原子保护，跨 `asyncio.to_thread` 共享同请求；不同请求绝不复用计数。
- HTTP 以纯 ASGI middleware 在请求入口到响应体完成期间持有 scope；CLI harness 的 invoke/ainvoke/stream/astream、Fast 三入口与独立 MCP workflow 入口用支持函数/协程/生成器的 scope wrapper。嵌套入口复用外层，只有创建者关闭；不将预算对象放进 shared_state 或 messages。
- 生成器由 iterator 持有预算，每次 next/anext/close/aclose 单独绑定 ContextVar，向消费者 yield 前恢复；关闭也在调用关闭操作的当前 task 中取得/恢复 token，避免交错流或跨 task 清理串扰。
- iterator 在 wrapper 调用时固定所属预算，未推进不扣 operation；未消费即 close/aclose 也仅关闭自己创建的 owner。之后 next 不重新选消费者当前预算。
- deadline 从最外层 scope 创建时以 monotonic 计时，包含会话锁等待。默认 180 秒，`REQUEST_WORK_TIMEOUT_SECONDS` 可调，非法值回落默认且不打印 env。构造参数注入 clock/小限额以确定性测试。
- sync/async 会话锁 acquire 使用剩余期限；未取得锁时不 release、不执行 checkpoint 清理。锁等待耗尽直接返回安全终态。
- scope 关闭或取消后禁止开始新工作。所有计数只保存工作类别、次数、持续时间和标准原因，不保存 query、prompt、模型原文或密钥。

## Work Units and Limits

| Kind | Default limit | Charge point |
|---|---:|---|
| retrieval | 8 | workflow 真正调用一个基础 retriever 前；facet 和 multi-query 各次分别扣，不为 wrapper/fallback 重复扣 |
| agent | 4 | AgentSkill 的每次模型调用，包括 nudge |
| rewrite | 2 | RewriteSkill 每次模型调用 |
| transform | 2 | query_transform 的实际 LLM 调用 |
| grade | 2 | GradeSkill 每次模型调用 |
| per_doc_grade | 16 | 可选逐文档 LLM 评分每次调用 |
| generate | 2 | 生成模型每次调用；同步截断再生成和 SDK 路径失败后的 chain fallback 都单独扣 |
| judge | 16 | judge 缓存未命中后的模型调用；缓存命中单独计数 |
| intent | 2 | 意图识别实际模型调用；拒绝时保守走知识库，不能因为低置信度退回无检索聊天 |
| history | 1 | 历史摘要实际模型调用；拒绝时保留最近历史 |
| model_operations | 32 | 上述除 retrieval 外的调用共享总额度 |

这是保守默认，不宣称基准最优。Stage 1 的每回答 16 声明、活跃判定 2 并发仍生效；总预算跨重试和图重写保留。Stage 6 用真实成本评估这些默认值，只有证据支持才调整。

## Execution and Failure

- `run/await_run` 在调度前原子扣费，记录 started/completed/failed/timed_out/cancelled/denied；deadline 已过或额度耗尽不调用底层。异步调用以剩余 deadline 等待；缓存命中不扣模型操作但遵守关闭状态。
- 流式模型调用按一次 operation 包住整个迭代消费，而非只包 iterator 构造；每次 anext 受剩余期限约束，提前关闭/取消会关闭底层迭代器且不得计为 completed。调用者检查 typed 预算拒绝，优先于 generic Exception，绝不为预算拒绝 sleep/retry/fallback。
- 同步工作无法强制终止：依赖原 provider timeout，并在返回后检查 deadline，超时结果不可被当成本次成功。取消等待线程不意味着线程已停止；仍在运行的调用记录为在途，禁止从已关闭请求继续调度。此处不承诺硬实时 180 秒释放 GPU 或中断驱动。
- snapshot 将应用在途调用与远端是否已停止未知分开：同步 worker 完成前仍保留在途；异步超时/取消后的 provider 物理完成状态记为未知，不能由 cancelled 计数推断 GPU 已空闲。
- `await_remaining` 对已有 worker 内扣费的检索/转换设置等待期限，避免重复扣费；独立 MCP 检索 handler 卸载到线程，普通有副作用的工具保留既有执行语义。关闭只由真正创建 scope 的 owner 执行，包含嵌套 ASGI 的情况。
- judge 拒绝/超时返回 None 并计入 unknown；不记录成 circuit-breaker provider 故障。检索拒绝走空/weak degraded，终态不能升级为 accept。grade 读到 should_generate=False 时不调用模型，直接路由 generate 的既有拒答；grade 自身预算耗尽不再 rewrite，安全进入受检索终态约束的生成分支。
- agent/rewrite/generate 耗尽时返回明确的安全终态，不继续 backoff/retry，不发布未完成的草稿。Fast 保持先完整输出检查后发布正文；请求超时/取消不能产生部分成功回答。
- rewrite→agent 改为显式条件边，预算终态导向 generate 的安全分支；图级测试证明 agent 不再被调用，不能仅依赖 SkillResult.next_action。
- 可选逐文档评分不可用保持原候选，不补 0；query transform 不可用保留原问题。普通工具仍受现有 MAX_TOOL_CALLS 与权限约束，本阶段不改外部工具执行模型。

## Observability

原始调用计数、完成/取消/拒绝及耗时经 primitive snapshot 暴露：harness 唯一写 `request_cost` shared_state，每新请求重置，Fast/HTTP metadata 提供同格式；workflow diagnostics 可包含检索时刻 snapshot。每个 snapshot 显式标注 phase（at_snapshot/pre_publish/closed）与观察时刻，HTTP 预发布快照不得冒称响应体完成后的最终成本；最终 scope close 单独记录。输出正文不展示预算实现细节。请求完成与首个经过完整检查的正文时延分开记录；不得用 status/SSE 心跳冒充首字延迟。

`first_checked_body_ms` 是幂等记录的服务端正文就绪时间，`body_measurement=server_ready`；没有正文时为 None。它不包含网络传输、客户端渲染，不能冒充客户端 TTFT；Stage 6 从客户端另行测量。`rewrite_route` 由 harness 从技能结果派生，独占整键写入，新请求清空；budget 路由要求 generate 返回固定安全结果。意图预算拒绝为 confidence=None + 显式 force_rag，不能用满分驱动路由。

## Call-site Coverage

- workflow 的基础 retriever、RetrieveSkill dense/sparse 专用路径、MCP 直接 dense/sparse 及 workflow 回滚时的 legacy hybrid 均计 retrieval；独立 MCP 各入口也创建 root scope。嵌套包装不得重复计数；to_thread 的同步底层由 worker 记录完整生命周期。
- AgentSkill、RewriteSkill、GradeSkill、逐文档评分、query transform、GenerateSkill（含 SDK 再生成和 chain fallback）、Fast、judge、intent 与 history summary 均接入对应类别。
- API 普通聊天直接调用（包括 sentinel 接管）共享 generate 额度。两个 SSE 入口完整消费并清理思考标签后，统一执行已有适用的输出安全检查，再发布正文；不凭无检索聊天虚构 grounding 分数。普通聊天失败的部分草稿不得进入 token/done/history。

## Test Matrix and Rollback

- 确定性单元：额度/总额度、同请求嵌套与线程继承、不同请求隔离、重写后不复位、过期不调度、异步取消/超时、缓存不扣模型操作、同步迟到结果被拒。
- 交错 sync/async 流、跨 task 提前 close、锁等待超时不清理其他请求、生成器中途失败没有正文、非 workflow 入口/意图/摘要也计数；新请求清除 generation_coverage 与 request_cost。
- 进程内图与 JSON/SSE：weak/conflict/empty 不调用 grade/rewrite；预算耗尽固定安全结果且历史一致；未完成草稿不能进 token/done；snapshot 不含 query/凭据。
- 回归现有 retry、publication、corrections、per-doc score 与 workflow 测试。无前端行为变更，无单独 Playwright。
- 调高预算只能改变资源上限；不得用回滚把 unknown 转成 0 或跳过完整输出检查。后续若移除预算，需显式回滚本阶段调用包装与新字段，其他阶段证据判定保持。

## Review and Delivery Units

独立 critic/defender 复评后编码。实现边界进一步拆分为 3a（计数与 deadline 核心）、3b（scope/锁/终态路由）、3c（模型和检索接入）、3d（完整普通聊天发布与观测）；对应永久回归随各单元交付，避免把整个阶段混成超限 PR。当前共享工作区尚未提交，分离提交与最终矩阵仍待完成。
