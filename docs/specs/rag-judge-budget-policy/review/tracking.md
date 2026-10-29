# Review Tracking

v3用途隔离及临时响应/到达观测均经双独立设计和实施评审。代码默认关闭；真实QA未获资格。

| ID | Severity | Decision | Fix Commit | Verification | Permanent Regression | Status |
|---|---|---|---|---|---|---|
| F-01 | High | 实例冻结模型策略/实际cap，HTTP模型与缓存身份同源 | f2a0686 | scope红6fail→84通过；同judge载荷等价2通过；完整后端2305通过 | test_budget_and_policy_are_frozen_and_separate_cached_unknown；test_judge_only_budget_keeps_other_models_and_frozen_scope；test_global_and_judge_only_budgets_produce_same_judge_request | closed |
| F-02 | Medium | 全局T真实intent截断不放行；改为judge用途隔离，其他工厂保持原预算 | f2a0686 | 真实控制/工具/长答与72NLI已归档；QA36因GPU失效中断并保留 | 同源预算与作用域HTTP；真实完整QA待恢复 | defended-with-alternative; QA pending |
| D-01 | Medium | 原计数length/usage与完整QA协议保留 | frozen protocol | 预算正负控实测；36槽中断记录不填成功 | 协议与原始响应 | implementation verified; QA pending |
| D-02 | Medium | LLMJudge实例会影响全部消费者；未测离线指标不获资格，默认false | f2a0686 | 实际env/代码默认false；只对NLI和QA按协议验证 | disabled/nonlocal payload回归 | defended-with-alternative |
| D-03 / F-03 | Medium | 原unmeasured/准备失败0占位在聚合转None，原0保留legacy_raw，实际已耗时失败不抹除 | temporary aggregation | 原36槽中断ledger已保留；QA native500占位聚合专项仍待验 | 新prompt probe native500全30槽None通过，不能替代QA聚合回归 | accepted; QA aggregation pending |

临时response observer红→10通过，后续prompt warmup失败/stream arrival观察8红→11通过；不改变生产调用/发布行为，不把消费者接收上界视为模型排队或段落可发布时间。源码快照及日志归档，待本任务真实实验结束删除临时脚本。高优先级实现问题closed不代表全局T兼容或E2E质量资格。

## F-03 Observation Implementation

已落实既有窄替代：临时QA包装对cache=unmeasured保留deepcopy legacy_raw并转五未测字段None；原真实measure_scenario warmup500分支直接回归（三槽、无QA请求），已测失败17.2ms保持。红绿与154定向/2424完整矩阵已归档grounding-entail-contract/validation/p3-local-validation。双独立实施复核见critic-p3/defender-p3末尾；implemented / targeted verified，不代表真实QA获准。
