# Tool and Evidence Validation

## Scope

REQ-001/005/006/022，连同独立复核确认的同因边界。外部工具仍默认关闭；没有真实外网请求或真实模型调用。所有 fake、golden 与 regression 位于 tests/，保留工作树已有改动。

## Changes

HTTP connect 后先验证 peer，未知/private/rebinding 对端在发送 GET 前拒绝；保留 TLS 校验，拒绝 redirect 和超过 1 MiB 的响应。实际 HTTP/1.0 fake socket 验证关闭时序、IPv4/IPv6 与资源关闭。

父段展开保留 primitive child evidence，超预算时回原子段；生成、来源、grounding 同取 kept-set，确有召回但超预算时给缩小范围提示。MCP v2 只携带白名单 primitive metadata，并保留现有 top-level 兼容字段。版本判定实际使用的五个字段有永久往返测试。

ToolsSkill 执行每项普通工具、保留 ID、仅发布成功结果；RetrieveSkill 分别执行每项 query/top_k/filter，grade 消费完整结构化批次。最多 8 个调用，重复 ID 拒绝，服务端 filter 是上界；不支持过滤的旧工具不能借记忆回填绕过范围。多 call 合并后再次检查版本冲突。请求和 legacy 分支清旧 diagnostics，普通工具不读取上轮检索状态。工具错误文本按内建工具明确协议转换为 error，自定义工具的合法错误说明文档不会误伤。未来注解经解析后生成正确参数类型，显式数字 timeout 可用。

## Evidence

运行目录 `/tmp/rag-fix-20261003-xjiustm7`；命令前缀 `uv run --frozen --no-sync pytest`，采用 API embedding/offline 环境与假的 LLM/存储。

| Phase | Log | Result |
| --- | --- | --- |
| Initial reproduction | `repair-tool-red.log` | 13 failed / 2 passed；socket 替身先纠正 setsockopt 接口后再形成此红记录 |
| Evidence boundary | `repair-tool-boundaries-red.log` | 3 failed：预算文案及同步/异步 grade 全证据 |
| Error semantics | `repair-tool-errors-red.log` | 2 failed：计算器失败不能成为证据；自定义工具文本保持成功 |
| Duplicate IDs | `repair-tool-duplicate-red.log` | 1 failed：不能利用重复 ID 绕过批次限制 |
| Scoped legacy tools | `repair-tool-filter-red.log` | 2 failed：dense/sparse 不支持过滤时拒绝记忆回填 |
| Cross-call and checkpoint boundaries | `repair-tool-crosscall-red.log` | 6 failed：request reset、sync/async legacy diagnostics、sync/async 合并版本冲突、MCP字段 |
| Numeric callable schema | `repair-tool-schema-red.log` | 2 failed：以原 server 实现运行修正后的真实 timeout 契约，明确 ValidationError/错误 schema |
| Final targeted regression | `repair-tool-final-targeted.log` | 36 passed：32 unit + 4 real API client；无 warning |

最终定向命令：

```bash
uv run --frozen --no-sync pytest tests/unit/test_audit_tool_evidence_repairs.py \
  tests/e2e/test_audit_tool_api.py -q
```

`tests/fixtures/audit_evidence.json` 固化父段预算回退后的 content/source/chunk identity。API 用例经过真实 AgentHarness 与 chat 路由，验证成功/失败工具、SSRF 在发送前阻断、父段回 child 的最终来源。单 harness 并发回归验证两个请求的 tool evidence 分离。

独立复核见 `review/tools-implementation.md`：真实 MemorySaver 的同线程双轮 sync/async 探针、版本冲突与成功计算器混合、MCP版本字段均已独立通过。实现未提交，不宣称 commit/merge closed。完整矩阵及适用限制见 `validation.md`。
