# Review Tracking

## Design Gate

A/B v3 已分别通过独立critic与defender评审；Stage C独立spec仍未批准编码。无Critical，实施红绿/真实结果待验证，不能把设计批准写成质量验收。

| ID | Severity | REQ | Decision | Revision | Implementation | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001/004 | accepted | v2保留显式高优先级路由 | pending | 中英图表/总结路线不变 | test_ambiguous_or_higher_priority_routes_unchanged | design resolved, implementation pending |
| F-02/D-02 | Medium | REQ-007 | accepted | v2只用同轮9F量化门槛 | docs | 14A仅历史参照 | frozen protocol | design resolved |
| F-03 | Medium | REQ-007 | accepted | v2冻结19题152次及旧预算 | docs | prompt-development.json | manifest及运行记录 | design resolved |
| D-01 | High | REQ-002/004 | accepted | v3主体+属性归属，unknown保守 | pending | 三联/兼容对象/第三方标题继承负控 | test_attributed_attribute_witness | design resolved, implementation pending |
