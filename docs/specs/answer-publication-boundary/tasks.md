# Tasks

- [x] [REQ-AP-001..007] 明确范围与三段式设计。
- [x] [REQ-AP-001..007] 独立并行 critic/defender 审查，解决设计阻塞项，归档 review。
- [x] [REQ-AP-002..006] Stage A：失败回归、护栏判定/降级/阻断/升级修复。
- [x] [REQ-AP-001..004,007] Stage B：Thinking 发布边界、API 元数据、并发与历史一致性。
- [x] [REQ-AP-002,004,005,007] Stage C：Fast 三入口本地检查与发布一致性，零额外 judge。
- [x] [REQ-AP-006/007] 实现复评补修：检查点终结、存储恢复前阻断、同会话串行与跨会话隔离，真实临时 SQLite 回归。
- [x] [REQ-AP-002/005/007] 实现复评补修：护栏构造安全降级、无图 runtime 的独立 wrapper 兼容。
- [x] [REQ-AP-001..007] 独立实现复评、定向与最终矩阵、golden 及红绿证据。后端 1443 passed，浏览器 25 passed / 1 skipped。
- [x] [REQ-AP-001,004,005] 更新契约/CHANGELOG，交付验证结果与真实性限制，见 validation.md。

## Delivery Boundary

本轮工作树实现与可离线矩阵验收完成。未提交、未建 PR、未部署；tracking 的 commit 闭环仍待正式提交。全库综合覆盖率 77.37% 尚未达到文档的 80% 目标；真实模型及跨 worker 同会话竞争未验证，完整限制见 validation.md，不列为已完成。
