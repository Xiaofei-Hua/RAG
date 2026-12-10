# Bounded Grounding Pass Results

## Decision
NO-GO，按冻结停止规则不执行新16条留出，不进入产品adapter，也不默认启用。三轮开发51次核验HTTP全部完成（200/完整响应，无SDK重试/Unknown），收益达标但新增实质错误明确；不是因时延门槛太高而失败。旧B4和0.3B失败不改判。

## Calls and Latency
| Arm | Judge HTTP | Complete-group P50 | Complete-group P95 | Cumulative group wall |
| --- | --- | --- | --- | --- |
| A B4 | 27 | 3.634s | 7.899s | 50.480s |
| B One pass | 12 | 3.210s | 5.671s | 41.418s |
| C One pass + arithmetic aid | 12 | 3.395s | 5.501s | 42.895s |
B/C各比A少55.56%核验调用；C的P50减少6.58%，P95减少30.36%，符合开发性能预算。每臂12完整组墙钟（三轮×四组），包括全部子批，不是单HTTP均值。C相对B中位与累计墙钟略慢、P95略快，没有一致的额外提速；附件有输入成本。九次零输出预载与卸载另计，不伪称所有服务HTTP都只有51次。不是完整RAG首段对照或生产SLA。

## Quality
每轮15个硬标签（13真/2假）、11manual-only；三轮同输入重复仅作稳定性观察。三臂所有硬标签的判定均跨三轮稳定。

| Arm | Correct per15 | False accept | False reject | Unknown | Three-round correct/45 |
| --- | --- | --- | --- | --- | --- |
| A | 13 | 1 | 1 | 0 | 39 |
| B | 12 | 2 | 1 | 0 | 36 |
| C | 10 | 2 | 3 | 0 | 30 |
- 表中的正确数仅指冻结布尔标签命中。A对c13虽然给出false，但理由仍错误否定后半合理的同负载推断限制，不能称其理由全部合格。
- A继续错误支持“0毫秒与0秒因原单位不同不能直接视为相同”，同时拒绝正确相等关系。
- B仍有两种零关系错误，新增支持legacy_ih2_06_c13整句；其前半“续航时长与负载功率直接相关”未由当前资料支持，后半同负载不能推断虽正确，不能让局部正确代替完整支持。
- C恢复正确的零等价声明，但仍支持相反的错误零关系；同一批出现逻辑不一致。C还新增拒绝600分钟=10小时的完整事实、实际Outline的同一时长事实，以及明确“从记录数值上看”的10小时>9小时比较。
- C的拒绝理由包含“资料未支持换算”或替原声明推测“隐含相同负载性能优劣”等未声明主张。这不是None/JSON/耗尽预算问题，不能靠忽略解析或只统计正确子集晋级。
11项manual-only原句和模型raw判定完整保留；标题/来源断片/短“不能”不强标真/假。已冻结新留出未运行，不能报告它通过或用它改协议。

## Runtime Validity
全程HEAD 2804847，原0.24.0-format-backport、相同qwen3.5:9b Q4_K_M、4096、full GPU、T0。实际wire均reasoning_effort=none、max_tokens=4096（无max_completion_tokens），max_retries=0。A/B/C最高prompt tokens为603/805/1076，最高total tokens为771/1311/1569，远低于本轮窗口；未观测输入截断或长度终止。每arm-round独立缓存/零输出预载，未改主服务或默认。
本轮只重放原完整证据/声明，不生成新用户答案。程序附件Decimal/跨度等由24项冷测试和双独立设计/输入评审保证；这个事实并不能保证9B正确使用附件。

## Mechanism Learned and Next Boundary
一次整批确实省调用，但当前9B在整批中更容易接受只有部分依据的复合声明；单位等式附件不能可靠约束其语义判断。此结果否定本配置的直接上线，不能泛化成所有批量/程序辅助方法无效。
下一可研究方向是对程序已能完整证明的定量命题直接采用可追溯计算结果与受约束表达，避免再让模型裁决已证明算术。必须保留实体、属性、来源、条件和完整问题覆盖；不能仅凭出现两个相同数字就强贴支持。未经证明的语义仍要真实检查/Unknown，不借此宣称整答已核验或提前发布。此处是由结果导出的方向，尚未实施或取得资格，不继续调本轮提示/参数/留出。

## Artifacts and Tests
analysis-v1.json含逐场/逐条差异、每次token收据与固定分位数；raw-development-v1.tar.gz保存九场原始results/runtime/model-http-responses/worker日志、controller日志和冷测试结果，模型权重/cache不入库。冷工具与依赖及完整prompt golden在probe-source-v1.tar.gz。24项冷测试、ruff通过；本轮未改业务代码，API/前端矩阵N/A，产品质量资格未触发。
