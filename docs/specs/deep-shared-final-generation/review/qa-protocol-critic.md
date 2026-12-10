# QA Protocol Critic Review

2026-10-29，独立只读复核 `validation/qa-protocol-v1.json` 与实际临时 controller/observer。0 Critical、0 High、0 Medium、0 Low；无协议阻断。完整矩阵与冻结提交完成后，可按原计划执行本轮 36 QA 请求及 6 次独立预热。此结论不授实验结果或默认资格。

## Evidence

- JSON 无重复键。原 Thinking 19 文档与 `judge-intro-rationale/validation/thinking-qa-protocol-v1.json` 全对象相等；fact/comparison/holdout_multisource 三个完整 case 保持，另外三题是已曝光的采购价格缺项、八参数和潮湿环境否定题。manual 保留数值、单位、双方关系、条件、否定、建议属性及来源范围，不读取未揭 12。
- 六场顺序 D0/D1、D1/D0、D0/D1；每场 c1、同六题同序、独立进程和存储。36 个 `(round, arm, case)` 槽唯一，各臂 18，六次原生 16-token 预热单列。准备失败保留整场六个未执行槽为 None，主动中止也不能判全轮通过。
- 两臂合并配置仅 `DEEP_EVIDENCE_LED_GENERATION_ENABLED` 不同。`options_for_entry` 从 common/arm 合并后按 `FLAGS` 映射，新增 `deep_shared_generation` 正确进入 `policy_environment`；未列的 compact/comparison_plan 仍显式 false。实际 runtime 对 workflow/T/检索控制/请求观测的设置与协议一致。
- D0/D1 不命中 `configure_frozen_arm` 的 I1/P1 override，因此同用当前 P4、来源上下文/映射与 judge none/scoped budget。API 走异步最终生成，原 `max_completion_tokens=4096` 保持；SDK 6144 只作为另一入口说明，不混成本。
- `measure_scenario` 将协议完整 cases/corpus 传入，上传后原生预热，再仅发送 query；manual/expected_tools 不作为模型提示。controller 复用实际 HTTP/SSE 观察，物理重试、实际生成、逻辑 claim 与确定性映射分别核算。36 是 QA 请求数，不是整图物理模型调用数。
- 质量门槛先要求 D1 全 18 完整、无配对退步、额外事实与全部实际 judge 理由可证；生成答案须完整核验，合法原终态的 None 不冒充 NLI 通过。工具调用/同 ID 结果、实际 kept 引用、PII 与检查后发布均保留。
- 性能使用全部 18 槽的客户端受检首正文/总耗时线性分位，保留失败和缺测 None，不选成功子集。P50 ≤ 0.75、P95 ≤ 1.05 仅在质量通过后判定；原始生成耗时不能替代受检发布收益。

**praise (non-blocking):** 此对照只切换最终生成的已定义组合，同时保留前置检索与后置核验，因此能直接检验小样本原始生成收益是否转化为实际完整回答收益。

未运行任何模型、测试或业务 helper；未重复 NLI192，未改协议、生产或 HEAD。冻结后仍须按完整原始返回独立审计，Fast 正式门槛及未揭留出资格不变。

最终补充：已只读确认完整矩阵 2542 passed/6 skipped/3 warnings 及实现提交 `5bd13f8`，上述实现前置已满足；可冻结并启动 36+6，无新增预检要求。
