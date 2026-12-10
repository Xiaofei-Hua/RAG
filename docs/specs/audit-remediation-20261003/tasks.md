# Tasks

- [x] [REQ-001..025] 用户确认全部修复；保存原工作树源文件快照。
- [x] [REQ-001..025] 完成 requirements/design/tasks。
- [x] [REQ-001..025] 独立并行 critic/defender 设计评审，修订所有 Critical/High。
- [x] [REQ-001] 请求前 peer 校验与响应上限，fake HTTP 回归。
- [x] [REQ-002] 文档删除失败保留定位、API 503 与幂等重试。
- [x] [REQ-003] 会话双存储删除失败不报告成功，覆盖两个 API。
- [x] [REQ-004] 会话切换取消旧流，迟到事件与 finally 回归。
- [x] [REQ-005] 父段预算不足回 child，kept-set golden。
- [x] [REQ-006] 普通/检索/混合 tool calls 分派，sync/async graph 回归。
- [x] [REQ-007] eval 检索与生成分别使用结构化证据。
- [x] [REQ-008] 失败率、样本/指标缺失与无基线门禁。
- [x] [REQ-009] warm cache 读时隔离。
- [x] [REQ-010] collection/model/head cache identity。
- [x] [REQ-011] async diagnostics 显式回传，故障与并发验证。
- [x] [REQ-012] async query transform 移出事件循环。
- [x] [REQ-013] Redis/SQLite 会话列表合并与分页。
- [x] [REQ-014] 部分 grounding 未知时的 coverage/degraded 与 golden。
- [x] [REQ-015] 默认持久化路径调用时绑定与密封性。
- [x] [REQ-016] RAPTOR retry 尊重关闭开关。
- [x] [REQ-017] 同步线程 plan 上下文传播。
- [x] [REQ-018] BGE 冷启动并发初始化。
- [x] [REQ-019] stale/failed upload 安全重试。
- [x] [REQ-020] Admin 内存凭据与真实成功/失败状态。
- [x] [REQ-021] 显式模型参数优先级。
- [x] [REQ-022] MCP 白名单 evidence metadata 往返。
- [x] [REQ-023] 真实评测 runner/readiness/baseline 契约。
- [x] [REQ-024] ResourceWarning 过滤器生效。
- [x] [REQ-025] 兼容依赖锁更新、audit 与安全渲染回归。
- [x] [REQ-001..025] 汇总红绿日志与独立实现复核，更新 tracking。
- [x] [REQ-001..025] 最终完整测试矩阵、CHANGELOG 兼容性说明及交付摘要。

## Delivery Limits

代码修复和上述矩阵已完成；正式 finding 关闭仍待真实 commit/PR。覆盖率 76.52%，现有 CI 60% 通过，AGENTS 80% 目标未达；真实模型与远端 CI 未执行，不能将这些验收标为完成。见 validation.md。
