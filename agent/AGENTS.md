# agent/AGENTS.md — 编排层专属规范

> 本文件补充根 `AGENTS.md`，仅当工作目录在 `agent/` 子树下时由 Agent 加载。
> 全局纪律（Critical Rules / Git / Commands / Workflow）见根 `AGENTS.md`，此处不重复。

## 1. Harness + Skills + MCP 架构

```
agent/
├── harness/                # 编排层
│   ├── orchestrator.py     # AgentHarness: 构建 & 运行 LangGraph 管线（单例 + 每运行 trace 隔离）
│   ├── planner.py          # ExecutionPlan: thinking vs fast 模式判定
│   ├── lifecycle.py        # before/after/on_error 生命周期钩子（before 钩子可回传 shared_state 增量）
│   └── observability.py    # 每技能 TraceCollector 与计时
├── skills/                 # 模块化能力（目录式布局）
│   ├── base.py             # BaseSkill / SkillContext / SkillResult / SkillStatus
│   ├── registry.py         # SkillRegistry
│   └── <name>/             # 技能目录：skill.py + 可选 prompts.py/config.yaml/README.md
├── context/                # AgentState + Grade + merge_shared_state reducer + 消息工具
├── mcp/                    # MCPServer / MCPClient / retrieval_server / retriever_tools / tools_registry
├── eval/                   # 可信评测 + 反馈回流飞轮（见根 AGENTS.md §飞轮引用）
├── guardrails/             # 输入/输出安全（grounding NLI、PII、注入/话题/长度）
├── feedback/               # 反馈收集与升级
├── memory/                 # 长期记忆抽取与存储
└── metrics/                # 指标与成本
```

## 2. Skills 契约（不变量，不得违反）

| 不变量 | 说明 | 位置 |
|--------|------|------|
| 技能无状态 | 所有状态经 `SkillContext` 进、`SkillResult` 出；**禁止**在技能实例上加请求级属性（会破坏单例 harness 的并发安全） | `agent/skills/base.py`（`BaseSkill` 注释） |
| 对称 sync/async | `execute()` 与 `aexecute()` 均为 abstract；`_timed_execute`/`_timed_aexecute` 统一计时 + 失败归一为 `SkillResult(FAILURE)`，**绝不向外抛未捕获异常** | `base.py` |
| 跨节点数据走 `shared_state` | 生产者写 `state_updates["shared_state"]`，`merge_shared_state` reducer 浅合并；消费者读 `context.shared_state`。**禁止**把机器数据塞进 `messages` | `agent/context/state.py` |
| before 钩子可回传增量 | `fire_before_skill` 收集 `shared_state` 增量，编排器在技能自身写入**之下**合并（技能显式写优先，钩子的未触碰键保留） | `orchestrator.py` `_merge_state_update`、`lifecycle.py` |
| graceful degradation 强制 | 热路径组件失败时**记录并降级为更弱但安全的策略**，绝不向外抛。「不可用」永远不得报告为 0 分 | 降级矩阵见 `core/AGENTS.md` |

### 2.1 shared_state 键所有权契约（写入方 / 读取方）

| 键 | 生产者 | 消费者 | 语义 |
|----|--------|--------|------|
| `retrieval_relevance` | `retrieve` | `generate`（置信度） | 召回文档平均相关性 |
| `relevance_scores` | `retrieve` / `grade` | `generate`（置信度、refuse 判定） | 逐文档相关性分 |
| `retrieved_contexts` | `retrieve` / `generate` | `generate` / output guardrail（grounding NLI） | 扁平化的检索文本；GROUNDING_SOURCE_CONTEXT_ENABLED下包含本次generation_evidence的原编号/来源与不可信定界，不含历史或已裁剪资料；来源现含 graph 命中（`HybridRetriever` 三路 RRF 融合，`GRAPH_RAG_ENABLED` 开启时） |
| `sources` | `retrieve` / `generate` | output guardrail（来源核对） | 来源名列表 |
| `generation_outcome` | `generate` | chat API / history / capture | 整键status/generation_complete/reason/retryable；所有生成终态覆盖，请求入口清None；after-hook只可降级当前generate结果 |
| `model_queue_outcome` | Harness请求边界 | chat API | busy终态，队列full/timeout终止Graph；请求入口清None |
| `thinking_rewrite_round` | `rewrite` / harness 请求边界 | `retrieve` / `grade` / `generate` | 可比检索之后成功完成的非空改写轮号。入口重置为 None，按相邻轮号关联，补检无进展时按原问核验和回答 |
| `retrieval_checked_source` | `rewrite` / harness 请求边界 | `generate` | 单轮无过滤器的检索改写前核对过的具名原件。只在终止拒答中重新验证并引用，每次请求清空。 |
| `retrieval_evidence` | `retrieve` | `grade` / `generate` / eval | sanitizer 后的原始结构化证据；strict-msgpack 基础类型，失败/空召回时写 `[]` 清旧值 |
| `tool_evidence` | `tools` | `generate` | 本轮普通工具成功结果；primitive、score=None、工具名/调用 ID；请求和每轮 tools 整键清空 |
| `generation_evidence` | `generate` | chat API / grounding / 来源展示 | token budget 实际保留并送入模型的 evidence kept-set；终止/拒答路径写 `[]` 清旧值 |
| `request_cost` | harness | API / eval | 请求预算 primitive 快照；新请求清空，调用方不可注入；phase 区分预发布与关闭，server_ready 不是客户端 TTFT |
| `rewrite_route` | harness | rewrite 条件边 / generate | 从 rewrite 结果派生 agent/generate/budget；新请求清空，预算终态不回 agent |
| `relevant_memories` | memory before-hook（agent 前） | `retrieve`（注入记忆文档） | 长期记忆条目 |
| `correction_original_question` | harness 请求边界 | `retrieve` 最终合并后匹配 | 经 PII 脱敏的原始用户问题；整键重置，不接受调用方覆盖，不随工具查询/重写改变 |
| `grounding_faithfulness` | `generate`（计算后缓存） | output guardrail（复用，避免二次 judge） | 完整判定的有效忠实度；部分/全部未知时为 `None` |
| `grounding_assessment` | `generate` | output guardrail / manager | primitive 的 raw_score/total/judged/unknown/coverage/degraded；已有 assessment 不重复 judge；请求/拒答/失败清空 |
| `answer_validation` | mandatory output guardrail / 安全阻断入口；Fast helper 转接本地检查结果 | chat API / after-hooks / 外部消费者 | 整键写入 action/degraded/grounding primitive；每请求清空且拒绝 caller 预填，不含草稿或异常原文；未知分数保留 `None` |
| `intent_confidence` | `intent` | `generate`（置信度） | 意图置信度 |
| `intent_retrieval_only` | chat API（意图结果输入） | `agent` | 可选字面 bool；请求边界重置 None；直接派发开关下仅 True 允许跳过默认计算/换算工具决策，未知保持原路径 |
| `intent_retrieval_query` | chat API（意图结果输入） | `agent` | 可选非空字符串，最多 2000 字符；每请求重置 None；联合规划仅在首轮纯检索且无历史/记忆时复用，未知回原 Agent；不覆盖原问题 |
| `filter_expr` | 调用方（如 chat router） | `retrieve` | Milvus 过滤表达式 |
| `query_transform` | 调用方 | `retrieve` | `hyde` / `multi_query` |
| `expand_parents` | 调用方 | `retrieve` | 是否展开到父文档 |
| `retrieval_diagnostics` | `retrieve`（整键唯一生产者） | `rewrite` / `grade` / `generate` | 可比轮附加内部 `thinking_progress`，包含 round、stalled，首次补检仅重排分上升时可附加 reranked_only，禁止透传外部标记。脱敏后的 plan/state/retry/degradation/counts；请求开始以及 legacy/失败路径显式清为 `None`；Fast/MCP 仅以返回 metadata 暴露，不写 graph state |

> `merge_shared_state` 是**浅合并**。同一键被两个生产者写入时**后者整键覆盖**（不会拼接列表）。
> **违规修复**：新增生产者时，要么用新键，要么确保语义是「整键覆盖」；若出现覆盖冲突，改用带命名空间的独立键。

## 3. Graph 拓扑

### Thinking Mode（完整管线）
```
START -> agent -> [tools_condition]
                      | tools
                      +-> [ordinary only] -> generate -> END
                      +-> [retrieval present] -> retrieve -> grade
                                                              +-> generate -> END
                                                              +-> rewrite -> agent
```
- `agent` 的工具调用进入 `tools`；普通工具执行后生成，混合/检索调用先进入 `retrieve`。
- 每批最多执行 8 个调用，重复 ID 拒绝；每个调用分别配对结果。请求 filter 为权限上界，不能由工具参数放宽；不支持过滤的 dense/sparse 工具在带 scope 时拒绝。
- 普通工具成功不会越过混合检索的 weak/conflict 终态；多次检索合并后再次检查结构化版本冲突。
- `grade` 是**条件边函数（conditional edge）**，只能返回路由键（`generate`/`rewrite`），**不能写状态**。
- `rewrite` 回到 `agent` 形成循环，受 `max_rewrites` 限制。
- `generate` 返回后的输出检查为必经阶段，先于 memory/metrics/escalation 等普通 after-hooks；缺少本次检查结果时使用固定安全回答。生成期间只发布固定进度，最终正文在检查与 after-hooks 完成后发布。
- 显式 `GuardrailBlockError` 终止整图，并为检查点中的未配对工具调用补取消结果、写安全终态；收尾失败标记降级，下一轮恢复成功前不调用模型。普通观测钩子异常仍按既有策略降级。

### Fast Mode（直连）
```
retrieve -> generate  (/no_think)
```
不走 LangGraph，由 `core/fast_mode.fast_generate[_async|_stream]` 调用共享检索工作流后生成。

### Shared Retrieval Workflow（内层检索边界）

- 人工纠错仅从 active 示例库读取；Thinking 内部逐工具检索禁用纠错，在最终合并后按原始用户问题匹配一次；Fast/外部 `rag_retrieve` 在 workflow 边界选择。最多三条、1200 tokens；只允许明确精确匹配的示例单独支撑空库回答。纠错不参与文档概率评分，也不得再抽取为无范围 FACT 记忆。

- Thinking 的 `RetrieveSkill`、Fast sync/async/stream 与 MCP `rag_retrieve` 默认都调用
  `core/retrieval/workflow.py`，保证 plan、纠正重试、authority 排序与终止语义一致。
- 终态为 `accept` / `weak` / `conflict` / `empty`；只有 `accept` 进入正常生成，其余状态返回
  安全的信息缺口、冲突或无证据文案。
- `RetrieveSkill` 把脱敏 diagnostics 写入 `shared_state["retrieval_diagnostics"]`；Fast 返回
  `FastModeResult.retrieval_diagnostics`；MCP 默认返回 `{documents, diagnostics}`。
- 多方面支持以 filter scope + facet 的身份和实际评分片段为依据；每方面都需足够分数且 witness 仍在正文中。召回来源标签不等于支持。父段展开、过滤和 token 裁剪后重检，任何方面丢失则安全终止。
- `generation_coverage` 由 generate 独占整键写入，记录最终 kept-set 的方面覆盖；入口和生成开始时重置，不能由调用方注入。retrieve 继续独占原 `retrieval_diagnostics`，普通工具不能替代缺失的检索方面。
- `RETRIEVAL_WORKFLOW_ENABLED=false` 时恢复 legacy list-only 路径。MCP 调用方必须按
  `../docs/MCP.md` 处理默认对象形态与 legacy 列表形态。

## 4. Entry Points

- **API**：`api/routers/chat.py` → `agent.harness.get_agent_harness()`（单例）。
- **CLI/直接调用**：`agent/harness/orchestrator.py` → `AgentHarness.invoke()`。
- **MCP（当前为进程内）**：`MCPClient` → `MCPRetrievalServer`；无独立网络监听端口，工具契约见 `../docs/MCP.md`。
- **生命周期**：`api/main.py` 的 `lifespan` 启动时 `get_agent_harness().astart()`（初始化异步 SQLite checkpointer，双检锁），关闭时 `aclose()`。
- **公开流模式**：`stream` / `astream` 只接受 `values` / `updates` / `custom` 及其列表组合；不得用底层模型 `messages` / `debug` 流绕过正文检查。无图 runtime 的独立 wrapper 调用仍返回已检查结果。

## 5. Adding a New Skill

1. 新建 `agent/skills/<name>/skill.py`，继承 `BaseSkill`，实现 `execute()` + `aexecute()`。
2. 设置 `name` 与 `description` 类属性；放可选 `prompts.py`（从 `core/prompts/profile_prompts.py` re-export）/`config.yaml`/`README.md`。
3. 在 `AgentHarness.register_defaults()` 注册，或在 `orchestrator.build_graph()` 里接线。
4. 跨节点数据**只能**通过 `shared_state`（遵守 §2.1 键契约）。
5. 热路径失败**必须**降级（降级矩阵见 `core/AGENTS.md`）。
6. 若该技能需作为条件边（如 grade），先确认它**不需要写状态**；否则必须作为普通节点。

> **技能布局事实来源**是目录形式：`agent/skills/<name>/skill.py`。`orchestrator.py` 在 `register_defaults()`
> 只导入目录形式。**扩展技能一律用目录形式，禁止再创建扁平 `*_skill.py` 文件**（遗留 shim 已删除）。

## 6. 单例 harness 并发不变量

- trace 隔离靠 `_run_trace_ctx` contextvar + `_begin_run`/`_end_run`——**禁止**改成实例属性（会串扰）。
- 同步 `invoke()` 用同步 SQLite 连接；生产多 worker 用 `ainvoke`/`astream` + `AsyncSqliteSaver`。
- `SkillContext` 的 session/thread 优先取本次 RunnableConfig；不得修改单例默认配置来传请求身份。
- 同步锁覆盖运行和检查点收尾；异步同 thread 使用弱引用锁索引串行运行和收尾，索引不保存正文，不同 thread 保持并发。该锁只在进程内有效，多 worker 同会话路由须提供额外协调。
- 改动 harness 并发必须有并发测试（根 AGENTS.md §7 测试纪律）。

## Checked Publication

SkillContext.output_checker/checked_output是本次调用的非持久化检查器/receipt，不能从Graph state反序列化。before-hook注入当前GuardrailManager配置；合格中文流程的内部分类JSON不下发用户；组合完整原文并检查后才写custom token，after-hook仅对相同已检查正文避免重复处理；其他问题保留完整生成。比较与rewrite_count>0保留完整生成，不能按改写后的问题漏选比较回退。`PARTIAL`只供技能状态使用，对外完成性必须经shared_state终态传递。最终保存AIMessage.additional_kwargs中的generation_outcome仅是会话持久化，不是Graph通信。
