# Tracking

[Critic](critic.md) 与 [Defender](defender.md) 于 2026-12-10 分别完成设计复核。无 Critical、High 或其他待裁决项。

| Requirement | Scope | Verification |
|---|---|---|
| REQ-001 | dev extra 与锁 | 冻结导出差异，干净环境的单元、性能和进程内 E2E |
| REQ-002 | Web 根锁 | 生产审计、构建、恶意 HTML、异常转义及反代前缀回归 |
| REQ-003 | main | [验证记录](../validation.md) 和发布提交的 GitHub Actions |
