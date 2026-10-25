# Tracking

| ID | Severity | Status | Design Resolution | Implementation | Verification | Regression |
|---|---|---|---|---|---|---|
| D-01 / F-01 | High | defended-with-alternative (design) | REQ-004及design只接受直接“启动输入功率”+值连接/数字；拒绝泛化启动，两独立评审准入 | pending | pending | 实际直接字段正例、已知/未知第三方中间字段及后续缺项负例 |
| Execution manifest | Medium | pending | r1/CR4/c1固定实际输入、缺项捕获调用单列、两遍两臂、E typed on/C off/预算off、新语言不回写旧360 | pending | 首调用前冻结 | 实际完整上下文与全部失败保留 |

独立设计评审准入只授权红绿和冻结实验，不授予默认或第3/4步实现资格。实现、真实质量、成本和新留出仍待验。
