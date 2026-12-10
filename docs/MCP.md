# RAG MCP 工具契约

本文档描述仓库内的 MCP（Model Context Protocol）检索工具。当前实现是**进程内 MCP**：
`MCPClient` 直接注册并调用 `MCPRetrievalServer`，没有独立网络监听端口，也不是 HTTP API。
HTTP 集成请使用 [API.md](API.md)。

MCP server 与 API 处于同一进程和同一部署安全边界，不需要开放额外端口或单独 systemd unit。
开发、裸机、API-only 容器和气隙操作统一见 [Deployment Guide](deployment/README.md)；MCP
在 WSL 中的工具、日志与实际异常验收见 [WSL Complete Guide](deployment/WSL_DEPLOYMENT.md)。

## 1. Server and lifecycle

- Server name：`rag-retrieval-server`
- 实现：`agent/mcp/retrieval_server.py`
- 客户端：`agent/mcp/client.py`
- Thinking 的 `RetrieveSkill` 可通过 MCP 调用 `rag_retrieve`；调用失败时回退到同一个
  共享 `RetrievalWorkflow`，不会让聊天热路径向外抛异常。
- `MCPClient.call_tool()` 成功时返回工具的实际结果；直接调用
  `InProcessMCPServer.call_tool()` 时，外层是 `MCPToolResult(success, result, error)`。
- 直接使用 `MCPClient` 时，未知 tool/server 抛 `KeyError`，handler failed result 抛
  `RuntimeError`。只有 `RetrieveSkill` 调用链明确捕获并回退；不能把 client 的直接异常误写成
  degraded/empty/`None`，也不能把 unavailable 当成 0 分。

## 2. Tools

| Tool | 输入 | 输出 | 说明 |
|---|---|---|---|
| `rag_retrieve` | `query`、可选 `top_k`/`filter_expr`/`transform` | 默认 `{documents, diagnostics}`；legacy 为文档数组 | 共享自适应/纠正工作流 |
| `rag_search_dense` | `query`、可选 `top_k` | 文档数组 | Milvus dense-only，绕过高层 workflow |
| `rag_search_sparse` | `query`、可选 `top_k` | 文档数组 | 共享 BM25 索引的 sparse-only 检索 |
| `calculator` | `expression` | 字符串 | 内建安全算术工具 |
| `unit_convert` | `value_expr`、`target_unit` | 字符串 | 内建温度/长度/压力换算 |
| `http_get` | `url`、可选 `timeout=10` | 字符串 | 仅 `ENABLE_EXTERNAL_API_TOOL=true` 注册，默认关闭并执行 SSRF 校验 |

`top_k` 默认值为 `4`。`query` 为唯一必填字段。

### 2.1 `rag_retrieve` input

```json
{
  "query": "git 合并冲突如何解决",
  "top_k": 4,
  "filter_expr": "source == \"git_guide.md\"",
  "transform": "multi_query"
}
```

- `filter_expr` 会进入 typed `FilterScope`。非法表达式返回 filtered-empty；无法执行该过滤的
  通道会被排除，系统绝不会删除过滤条件后重试。
- `transform` 是 legacy 兼容字段。默认 workflow 开启时由 planner 自行决定 query transform；
  只有 `RETRIEVAL_WORKFLOW_ENABLED=false` 时才直接采用调用方的 `hyde` / `multi_query`。

### 2.2 Default output (`RETRIEVAL_WORKFLOW_ENABLED=true`)

```json
{
  "documents": [
    {
      "index": 1,
      "content": "相关证据片段",
      "source": "git_guide.md",
      "title": "合并冲突排查",
      "score": 0.87,
      "parent_id": "section-12",
      "schema_version": 2,
      "metadata": {
        "chunk_id": "chunk-12-1",
        "parent_id": "section-12",
        "rerank_applied": true,
        "rerank_prob": 0.87
      }
    }
  ],
  "diagnostics": {
    "plan": {
      "query_type": "procedure",
      "budgets": {
        "candidate_k": 10,
        "rerank_k": 4,
        "selection_k": 4,
        "final_k": 4,
        "retry_budget": 1
      }
    },
    "state": "accept",
    "should_generate": true,
    "retry_action": null,
    "degraded": false,
    "document_count": 1,
    "channel_counts": {},
    "optional_channel_status": {},
    "primary_channel_status": {},
    "retrieval_identity": "...",
    "retrieval_cache_hit": false,
    "uncovered_facets": [],
    "filter_kind": "source_set",
    "filter_fingerprint": "...",
    "elapsed_ms": 42.1
  }
}
```

`diagnostics` 只包含脱敏后的计划、状态、计数、能力和单向 fingerprint；不会包含 query vector、
文档正文副本、原始 filter、绝对资产路径或模型密钥。字段可随 schema 演进增加，调用方应忽略
未知字段。

每条文档的 `schema_version=2` 保留顶层兼容字段，并增加 primitive 白名单 `metadata`：
chunk/doc/parent identity、来源/页码、相关性与 rerank provenance，以及
`document_family/status/revision/applicability/authority/effective_date` 等版本判定字段。
不会透传任意 metadata 或向量。缺失分数仍为 `null`；旧文档 payload 仍可读取。
跨多个检索调用的证据合并后再次执行版本冲突判定。诊断覆盖不完整时不声称所有调用均缓存命中。

终态语义：

| `state` | `should_generate` | 含义 |
|---|---:|---|
| `accept` | `true` | 证据足够，可进入生成 |
| `weak` | `false` | 相关性、评分或 facet 覆盖不足 |
| `conflict` | `false` | 同一文档族存在无法自动消解的结构化版本冲突 |
| `empty` | `false` | 无可用证据、filter 非法或没有健康通道 |

### 2.3 Legacy output (`RETRIEVAL_WORKFLOW_ENABLED=false`)

```json
[
  {
    "index": 1,
    "content": "相关证据片段",
    "source": "git_guide.md",
    "title": "合并冲突排查",
    "score": 0.87,
    "parent_id": "section-12"
  }
]
```

这是旧的 list-only 契约。外部调用方迁移时应优先识别默认对象形态，并在需要支持回滚时兼容数组：

```python
raw = await client.call_tool("rag_retrieve", arguments)
documents = raw.get("documents", []) if isinstance(raw, dict) else raw
diagnostics = raw.get("diagnostics") if isinstance(raw, dict) else None
```

## 3. Dense and sparse outputs

`rag_search_dense` 与 `rag_search_sparse` 始终返回文档数组，元素字段与上面的 `documents[]`
相同。它们是显式低层检索工具，不执行 planner、corrective state 或终止判定。
在 Thinking 工具批次中，如果请求包含过滤范围，因二者没有 filter 接口而拒绝执行，
不会通过无过滤检索或记忆注入绕过范围。普通工具与检索调用每项保留配对的 tool call ID；
失败工具不会成为生成证据。每批最多执行 8 个调用，重复调用 ID 拒绝执行。

## 4. Feature flags and degradation

- `RETRIEVAL_WORKFLOW_ENABLED=true`：默认对象契约与共享终态语义。
- `COLBERT_RERANK_ENABLED=false`、`RAPTOR_ENABLED=false`、`GRAPH_PPR_ENABLED=false`、
  `COLPALI_ENABLED=false`：可选通道默认关闭。
- 可选模型缺失、OOM 或索引不可用时，通道不贡献结果并记录 unavailable/degraded；不会把
  “不可用”伪造成 0 分。
- `RETRIEVAL_WORKFLOW_ENABLED=false`：只回滚检索编排和返回形态，不删除 Milvus、RAPTOR
  或视觉索引。
- MCP server/client 返回形状本次未改为 non-throwing union。直接 client 调用失败仍按 §1 抛错；
  后续 `FIX-MCP-NONTHROWING-DEGRADATION` 独立统一 handler/client/LangChain adapter 合同。

## 5. Logging boundary

MCP server 只记录 tool name、排序后的 argument keys、耗时、计数/状态和 exception class；
`rag_retrieve`、dense、sparse 及其主调用链不记录 query 片段、filter、URL query token 或原始
exception text。`MCPToolResult.error` 也不回显 handler 的原始异常内容。调用方仍不得把 secret 放在
query、URL、filter 或工具参数中。

完整架构、benchmark 与 promotion 依据见：

- [Retrieval frontier design](specs/retrieval-frontier-optimization/design.md)
- [Retrieval frontier benchmark](specs/retrieval-frontier-optimization/benchmark-results.md)
- [Retrieval baseline matrix](specs/retrieval-benchmark-expansion/benchmark-results.md)


## Human Correction Provenance

`rag_retrieve` 新增可选 `include_corrections:boolean=true`。默认在共享 workflow 最终结果上读取
active 人工示例，metadata 允许 `correction_id/correction_revision/correction_match/correction_standalone`，
来源格式为 `correction:<id>@<revision>`，score 始终不可用而非满分。诊断在
`diagnostics.corrections` 中包含 available/degraded/score/matched/ids/standalone。服务不可用
安全回退原 RAG，score 为 null；不会将近似示例转成独立证据。

Thinking 内部调用固定关闭逐工具注入，在最终合并后使用 harness 保存的原始问题选择一次；
即使模型选择 dense/sparse 工具，也会在回答前执行同一范围与证据门禁。外部低层 dense/sparse
检索仍返回原始文档列表；`RETRIEVAL_WORKFLOW_ENABLED=false` 的 legacy 回滚路径不注入示例。

## Retrieval evidence

`rag_retrieve` 与两种问答模式共用检索工作流。RRF 只决定排序，`rerank_output_space` 可标识 `logit` 或 `probability`。显式概率不得再次做 sigmoid。缺测保持未知，结果没有生成许可时保留终止状态。跨轮补检仅合并相同过滤范围内仍可发布的证据。详见[证据契约和测量](specs/retained-evidence/validation.md)。
