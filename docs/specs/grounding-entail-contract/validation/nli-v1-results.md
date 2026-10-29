# NLI Contract v1 Results

2026-10-29，HEAD 3413e73，Ollama 0.24.0，qwen3.5:9b，原冻结162槽全部完成，无额外预热或重试。P0旧契约与P1新提示/schema均source on及judge scoped4096/none。

| Arm | Factual correct | Unknown / 81 | Strict schema / 81 | P50 ms | P95 ms |
|---|---|---|---|---|---|
| P0 | 72/78 | 3 | 78 | 627.62 | 758.24 |
| P1 | 75/78 | 3 | 78 | 677.92 | 924.23 |

新语义契约恢复正确来源对应关系，但虚构来源负例三次均返回引号损坏的JSON，原解析仍None，未伪报false。新组合未通过格式/覆盖/全部事实门槛，不进入QA36、不默认启用。intro完整保留，不改分母。独立全文语义复核已归档nli-v1-audit-critic.md及nli-v1-audit-defender.md；156个已解析rationale与6个原始未知均保留，两位结论一致。

## Root-cause Research

[官方问题14645](https://github.com/ollama/ollama/issues/14645)、[官方修复15901](https://github.com/ollama/ollama/pull/15901)和[0.31.2发布说明](https://github.com/ollama/ollama/releases/tag/v0.31.2)提供已修复的对应问题。已核对当前[0.24.0 routes.go](https://github.com/ollama/ollama/blob/v0.24.0/server/routes.go#L2332)：forceImmediate仅针对gemma4；qwen3.5的chat会先清空format，等待实际上被模板预填的思考结束转换。因此请求携带schema不能证明该版本会强制约束。原OpenAI转换正确传递format与think=false，不是本仓库丢字段。

下一步最小路线是隔离验证已修复的0.31.2运行时，沿用相同权重/提示/预算/单调用，不在应用增加JSON猜测或第二次修复。先独立设计评审，现有系统Ollama不覆盖。原失败完整归档nli-v1-raw.tar.gz。
