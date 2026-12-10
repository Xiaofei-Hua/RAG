# Retrieve Skill

通过共享 `RetrievalWorkflow` 获取、筛选并判定可用于生成的证据。默认本地路径使用
BGE-M3 Dense + 原生 Sparse，非 M3/API 配置可回退 BM25；随后执行 RRF、可选
Cross-Encoder、authority 排序与证据选择。

## 输入

- 用户查询（从 HumanMessage 或 tool_call 提取）
- `shared_state.filter_expr`（可选，所有不支持该过滤能力的通道必须 fail closed）
- legacy 路径可读取 `query_transform` / `expand_parents`

## 输出

- ToolMessage：包含检索到的文档
- `shared_state.retrieval_evidence` / `retrieval_relevance` / `sources`
- `shared_state.retrieval_diagnostics`：plan、`accept|weak|conflict|empty`、纠正动作、降级和通道计数

Thinking 单路检索符合[可比条件](../../../docs/deployment/BOUNDED_LOCAL_RAG.md#thinking-retries)时，在诊断中写入内部 `thinking_progress`。整批工具、工作流原始数量和首次封装的降级位在合并前后分别检查。只比较同请求相邻两轮。首次补检在同一单段、同一版本和范围内仅重排实测分上升时，写入可选的 `reranked_only`。此时 `stalled=false`，由 Grade 在明确否定后检查是否已取全用户指定的唯一原件。新证据或其他支持信号变化仍保留补检机会。

只有 `accept` 进入正常生成。`weak`、`conflict`、`empty` 由 Generate Skill 输出安全终止文案；
不可用评分保留为 `None`，不会伪造为 0。

## Workflow

```text
query
  -> deterministic plan（问题类型、通道、预算、最多一次重试）
  -> request-local query representation reuse
  -> hybrid/optional channels
  -> authority ranking + facet/parent-aware selection
  -> evidence state
  -> accept: generate
     weak/conflict/empty: safe terminal response
```

`RETRIEVAL_WORKFLOW_ENABLED=false` 可回滚 legacy list-only 检索。ColBERT、RAPTOR、
Graph PPR 与 ColPali 均默认关闭；不可用或 OOM 时保留更弱但安全的检索顺序。

## 配置

| 参数 | 默认值 | 说明 |
|------|--------|------|
| top_k | 4 | 返回文档数 |
| use_hybrid | true | 启用混合检索 |
| max_context_length | 2500 | 最大上下文长度 |
| return_as_tool_message | true | 以 ToolMessage 格式返回 |

运行时 feature flags 与回滚说明见项目根 `README.md`；MCP 返回契约见
`../../../docs/MCP.md`。

## Evidence and scores

同一范围的比较问题只补检缺项，首轮仍可发布的证据与第二轮候选一起检查版本冲突和分面覆盖。仅在候选数等于槽位数、父段各异、分数不并列且后续顺序已确定的路径跳过 MMR 编码。

`RETRIEVAL_MMR_BATCH_CACHE_ENABLED=true` 允许本地 BGE-M3 的 MMR 入口复用相同顺序和原文的文档向量。每个模型实例最多保留 32 批，每批最多 16 段。索引版本、模型或编码配置变化会使旧键失效。查询、过滤和多样性选择照常执行，摄入与远程 embedding 不进入缓存。无重复批次时没有编码节省，设为 `false` 可单独关闭。

`rerank_output_space=probability` 直接保留合法概率。内置交叉编码器的原始 logit 只做一次 sigmoid。RRF 负责排名，缺少独立分不自动转换为低分。API embedding 可选 `RETRIEVAL_SUPPORT_GRADE_ENABLED=true`，默认关闭，最多一次批量判别三段，超时或无有效判词仍是未知。[范围、实测和回退](../../../docs/specs/retained-evidence/validation.md)

## Generation Boundary

检索结果和kept evidence的来源边界不因本地调度/分段发布而改变；weak/conflict/empty继续安全终止。生成完成性由generate拥有的generation_outcome提供，不能把未调用生成当成成功答案。详见[生成策略](../generate/README.md)。
