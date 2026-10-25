# Review Tracking

## Design Gate

A/B v3 已分别通过独立critic与defender评审；Stage C独立spec仍未批准编码。无Critical，实施红绿/真实结果待验证，不能把设计批准写成质量验收。

| ID | Severity | REQ | Decision | Revision | Implementation | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001/004 | accepted | v2保留显式高优先级路由 | pending | 中英图表/总结路线不变 | test_ambiguous_or_higher_priority_routes_unchanged | design resolved, implementation pending |
| F-02/D-02 | Medium | REQ-007 | accepted | v2只用同轮9F量化门槛 | docs | 14A仅历史参照 | frozen protocol | design resolved |
| F-03 | Medium | REQ-007 | accepted | v2冻结19题152次及旧预算 | docs | prompt-development.json | manifest及运行记录 | design resolved |
| D-01 | High | REQ-002/004 | accepted | v3主体+属性归属，unknown保守 | pending | 三联/兼容对象/第三方标题继承负控 | test_attributed_attribute_witness | design resolved, implementation pending |

## Implementation and Development Updates

| ID | Severity | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|
| F-01 | High | 保留VISUAL/GLOBAL_SUMMARY优先级 | fa5840e | 相关目标矩阵通过；真实18题检索诊断 | test_ambiguous_or_higher_priority_routes_unchanged | closed |
| D-01 | High | 主体归属与共同属性、候选池、裁剪后保留支持 | fa5840e | off16/18→修订on18/18进入生成；相关84/76测试记录分别保留 | test_attributed_attribute_witness, test_witness_failure_and_trim_keep_unknown, test_longest_known_subject_owns_its_field | closed |
| F-06 | Medium | 增补实际缓存链与适用分支入口验证 | 56675cc | 81 passed, v7-entry-green.log；完整后端2305通过 | test_generation_chain_cache_keeps_request_selection 与三入口/HTTP E2E适用参数场景 | closed |

v5/v6/v7每轮设计及实施均经独立critic/defender，报告按修订追加。提示开发失败v1/v2/v3全部保留，不记作已合格；CR4只在开发38/38后冻结候选。新留出在冻结后为执行开封，未据其内容改候选。正式360已完成：CR4严格126/180，不获资格。完整后端2305通过，围栏小修后另70通过；QA因GPU故障中断，混合负载/分段语义重放未完成。当前结果详见validation/readiness-status-20261025.md。

Stage C已有独立rag-judge-budget-policy规格及v2/v3独立评审；不再使用本文件开头历史“Stage C未批准编码”作为当前状态。预算全局T实际有质量回归保持off，judge用途隔离与NLI仅允许进入QA，不授默认启用。
