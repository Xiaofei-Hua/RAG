# Tasks

- [x] [REQ-001][REQ-003][REQ-007] 确认仅第1、2步和质量不退步优先级，读取规范及既有实验。
- [x] [REQ-001–008] 完成requirements/design/tasks初版。
- [x] [REQ-001–008] 独立并行critic/defender设计评审、修订v2和tracking归档，最终实现与测量复核闭环。
- [x] [REQ-003–005] 用途策略红测试、实现、green，验证实际参数和回退隔离。
- [x] [REQ-001][REQ-002][REQ-006] 联合规划golden/单元/JSON-SSE E2E红测试、实现、green。
- [x] [REQ-007] 冻结真实控制、公开对照题与评测协议，逐项运行真实模型质量/成本对照。
- [x] [REQ-007] 执行推广条件判断：P/C/F未通过，T证据不足，全部默认关闭并记录逐题差异；无获放行因素，按协议不运行条件性组合/反序重复。
- [x] [REQ-008] 完整后端矩阵2046 passed、6 skipped；最后新增门禁所在文件定向64/5 passed，ruff通过；独立实现评审与闭环归档。
- [x] [REQ-006][REQ-008] 更新键所有权、配置说明、CHANGELOG，分片本地提交。
- [x] [REQ-007][REQ-008] 交付results与可复现测量/测试证据，全部默认off；补充相关研究与未实施的下一步建议，不实施第3、4步。

## Requalification v2
- [x] [REQ-003][REQ-007] 根据D2已观察关键路径与分层决策方法，保留旧结果，新建默认关闭的控制单因子协议。
- [x] [REQ-007][REQ-008] 独立并行critic/defender评审新协议，归档新增评审，不覆盖历史。
- [x] [REQ-003–005][REQ-007] 冻结协议/源码/runner，执行36条真实SSE配对请求，审阅所有实际控制判断及用户质量。
- [x] [REQ-007][REQ-008] 归档完整结果与独立复核，决定进入封存留出/混合负载或保持因子关闭；不追溯改判旧实验。

## Supported Comparison Relevance
- [x] [REQ-009/010] 用U4实际HTTP/路由定位明确缺测被判无关的180s循环，补三段式。
- [x] [REQ-009/010] 独立并行critic/defender设计复核与处置。
- [x] [REQ-009/010] 红绿unit/golden/进程内API，最小grade调用复用及代码复核。
- [ ] [REQ-007/009/010] 冻结U5实际Thinking12题及新独立8题两模式多轮对照，未通过保持关闭。

- [x] [REQ-011] 同轮独立评审后接入既有完整ComparisonPlan，红绿/API及U5开发12题已完成；新独立多轮资格仍由REQ007/009/010待办跟踪。

## Independent Control Release
- [x] [REQ-012/013] 独立critic/defender决定精确证据边界，不以失败组合整体阻断CONTROL。
- [x] [REQ-012] 检查fresh实际同输入控制收据；全量50输出记录，分类/相关性正确，副分析不改整体FAIL。
- [ ] [REQ-012/013] 核legacy置信/路由边界，执行冻结两个现有题的CONTROL-only API smoke，独立审阅全部结果。
- [ ] [REQ-012] 只在精确runtime/配置证据充分时晋级，完成对应红绿合同检查与回滚；否则保留关闭并说明具体原因。
