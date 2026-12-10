# Tasks

- [x] [REQ-001] 用户确认范围并创建 feat/feedback-answer-correction。
- [x] [REQ-001] 编写 requirements/design/tasks 三段式。
- [x] [REQ-007][REQ-011] 独立 critic/defender 并行评审，处理 Critical/High 并归档 tracking。
- [x] [REQ-001][REQ-002][REQ-003][REQ-008] Stage A：先红后绿实现纠错存储、审核/修订/去重与 API。
- [x] [REQ-004][REQ-005][REQ-006][REQ-007][REQ-009] Stage B：统一匹配、证据和降级，隔离 legacy correction memory。
- [x] [REQ-007][REQ-011] prompt golden、安全回归和同步/异步/流式路径验证。
- [x] [REQ-010] Stage C：聊天纠错表单、状态、管理列表/审核/编辑/停用和来源。
- [x] [REQ-012] 更新两个测试环境路径与 fake，完成 Playwright 正常/错误截图。
- [x] [REQ-012] 运行测试矩阵、构建、lint，归档红绿证据和实际限制。
- [x] [REQ-001][REQ-007] 更新 API/MCP/AGENTS/CHANGELOG 与验证记录；完成实现独立评审。

## Delivery Notes

验证结果与红绿证据见 validation.md；发现的实现问题已修复并通过永久回归。用户未要求commit/PR，tracking保持verified-uncommitted，未来合并前须补真实SHA。

- [x] [REQ-010][REQ-012] 按用户要求启动真实服务，完成真实模型+隔离数据的15步Playwright截图演示，修正来源换行并保存互动图集/下载包。
