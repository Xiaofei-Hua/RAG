# Tracking

## Design Gate

2026-10-25：critic与defender在独立上下文并行审查v1；defender复现合法编号被当作来源名的问题，critic另行复现确认。v2加入最小编号处理，v3限定Fast与成对方括号，并明确prompt实际应用结果作为将来自动默认的前提。两方接受该设计；默认值在真实质量门槛前保持false。

| Finding | Severity | Requirements | Decision | Design | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 / D-01 合法编号在来源段被误报 | High | REQ-001/003/006 | accepted with Fast-only boundary | v3 Review Revision | pending | 真实类纯函数已复现；实现后待验证 | pending | design-accepted |

此表仅代表设计门禁，尚未关闭实现发现。最终需填修复commit、验证与永久回归；真实模型推广门槛独立于代码正确性门槛。
