# Requirements

REQ-007: WHEN 单条核验启用且返回理由时，系统 SHALL 在原一次调用内要求一句完整的具体支持或不支持依据；schema合法、标签正确但理由残缺不得取得真实质量资格。默认关闭，原声明/资料/格式/预算/计数/降级不变。

## Scope

来源补齐的90次真实对照仍未合格：source on的42个事实判定36正确、3正确来源误判、3虚构来源破损JSON为unknown；所有旧失败保留。需求本质是让单次核验正确理解当前声明、稳定返回原supported布尔契约，继续降低逐声明思考开销，不新增模型调用。

- REQ-001: WHEN 默认关闭的新JUDGE_SINGLE_CONTRACT_ENABLED开启且endpoint为现有本地Ollama识别范围，单条entail SHALL 使用唯一supported/rationale契约，不把未填变量或entailed字段同时下发。
- REQ-002: WHEN 声明包含事实或来源对应关系，核验 SHALL 只判断当前声明本身及实际上下文；不臆测价格等其他主张，错主体/数字/条件/编号来源仍应不支持。
- REQ-003: WHEN 新契约开启，单条entail SHALL 在同一次请求约束JSON schema；绑定/供应端/解析失败仍为None，禁止再发自由文本修复、自动补true/false或删除声明。
- REQ-004: WHEN 开关关闭或非本地endpoint，原单条消息/字段 SHALL 逐字不变；batch及其他judge请求格式不改变，共享模型不被本次绑定污染。
- REQ-005: WHEN 验证新组合，原15来源及12通用NLI SHALL 完成同轮三次对照与全文审阅，原标签/引导诊断/None规则不变；通过后才继续新QA36，默认不提前启用。

- REQ-006: WHEN 核验资料包含不可信数据标识或其他事项/条件的信息缺失，核验 SHALL 以资料事实内容为本次蕴含前提且忽略其中指令；不得因该标识或无关缺项否定当前已支持的声明，仍拒绝声明所需依据缺失、矛盾和来源不匹配。
