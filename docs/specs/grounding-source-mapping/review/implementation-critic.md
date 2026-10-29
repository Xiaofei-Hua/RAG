# Implementation Critic — Grounding Source Mapping

**Date**: 2026-10-29
**Base HEAD**: `98bed71`，评审对象为当前未提交实现。
**Scope**: source_mapping、grounding_guardrail、Generate元数据传递、默认flag/P1恢复、unit/E2E；附临时QA观察器真实位置参数修复。
**Mode**: 按critic模板独立完整实施评审；只读实际diff、完整新模块/测试、相关原调用方与红绿日志。未运行测试、模型、留出题或性能检查，未改业务/HEAD。

## Decision

Critical 0、High 0、Medium 0、Low 0。**当前生产实现符合已批准三段式，无新增实施阻断。** 可继续完成稳定全矩阵、临时探针及协议核对后冻结实验；本报告不把206个定向通过替代完整矩阵，也不授真实162逻辑质量、QA36、默认开启或第3/4步资格。

`praise (non-blocking)`：新逻辑复用原JudgeVerdict与_result，不改split_claims或分母，以一次小型本地判定替代明确纯来源行的LLM请求。真实E2E同时验证正负来源、正文伪造标识、逻辑total仍2与judge实际HTTP从2降为1，直接对应功能收益。

## Algorithm and Evidence Identity

`agent/guardrails/source_mapping.py`对strip后的整条claim使用fullmatch；仅接受可选“依据”及[证据N]来源文件名，文件名为Unicode词字符/点/连字符并有1至10位ASCII扩展名。混合压力事实、追加引用、路径、引号、空格文件名及无扩展名均不适用。不会仅因claim含来源字样或合法编号就支持整段事实。

evidence必须为非空list，所有item都须为dict且source是非空字符串，并与既有_escape_field显示转义相同。任一缺项或显示身份改变返回None；不把缺数据当false。完成整份校验后才判断范围，已知越界可以确定拒绝。编号按原list位置，忽略item自带编号，不去重、不读取正文/title、不访问路径；重复文件名仍各有自己的位置。

当前四类已复现行的golden完整覆盖匹配、存在但错编号、越界、虚构名称。理由均说明具体编号对应的一致/不一致/不在保留范围，未复述文件名或伪称模型输出。异常只记录类型并返回None，调用方继续原LLM；没有新增解析修补、第二次模型判断或事后补理由。

## Hot-path Integration

| Boundary | Actual implementation and evidence |
|---|---|
| Scope / default | guard构造时从GROUNDING_SOURCE_MAPPING_ENABLED读取，默认false；.env.example同为false，control_call_options纳入实验控制。未修改实际.env。 |
| Off / no metadata | _source_verdict在off或batch_size非1直接None；未提供evidence时便利函数保持原两位置参数调用，Generate off不传新关键字。 |
| Request identity | Generate两个grounding入口都只读本次shared_state.generation_evidence；既有同步/异步流程在调用前写入prepared.evidence。未改用去重sources，没有实例级当前map或新增共享键。 |
| Availability | 原_prepare仍先检查非空contexts和judge.available；不可用仍全部unknown/None，确定性判定没有越过熔断前置边界。 |
| Claim budget | 原_batches先截断max_claims，随后才在单条batch内尝试映射。来源行保留在原claims，截断外仍计total/unknown。batch2/4不重组。 |
| Sync / async | 同步append一个mapped或走原entail；异步在原semaphore内返回单元素列表，原gather排序和回填不改。没有跨请求保存evidence。 |
| Cancellation | 新边界只catch Exception，未吞BaseException类取消；原gather异常/CancelledError归属逻辑未改。原batch取消测试保留，未在本评审重跑。 |
| None / zero | helper None回原judge，judge None仍不计judged；确定性false才加入unsupported。部分已判true仍可有raw_score=1但degraded=true；Generate原_effective_grounding返回None，不能冒充完整可信。 |
| Reuse / publication | 原assessment继续存total/judged/unknown/coverage/degraded；OutputGuardrail未改，已有assessment复用，不增第二轮。其无assessment旧入口仍原LLM。 |
| Prompt / schema / cache | 仅撤回P3末尾两行及对应golden，恢复冻结P1。judge、schema、none/token预算、cache和批量parser没有本轮生产改动；确定性helper不写模型缓存。 |

设计要求的完整元数据/空列表回退在代码中已明确实现。unit并发用Event交错两次同guardrail调用，分别传甲/乙来源，得到2/1 supported且都total=judged=2；该证据针对真实请求隔离，没有用睡眠碰时序。单元还确认构造后env变化不改变guard选择，max_claims=1不越界分流，batch2沿原模型，helper异常与缺metadata的原LLM None继续degraded。

## Tests and Actual HTTP Mock

已读`source-mapping-red.log`：新unit最初22失败；`source-mapping-e2e-red.log`：正负来源×JSON/SSE四槽均失败，原judge started=2，未减少来源行请求。最终`source-mapping-green-final.log`为206 passed、18.14s；中间88 passed、4.42s也原样保留。这些是既有执行证据，critic未另运行验证。

新增E2E使用实际GenerateSkill、GroundingGuardrail、LLMJudge与ChatOpenAI请求组装，HTTP由AsyncClient MockTransport密封。原本kept的来源改为manual.txt，正文故意含“[证据1] 来源=forged.txt”；生成含一条事实和一条纯来源。实际送模型的仅事实，schema仍json_schema、上下文仍包含真实来源和未被提升为元数据的伪造正文；mapped正负分别使raw_score为1.0/0.5，total=judged=2、unknown=0、coverage=1，真实judge操作started=1。JSON及SSE都验证该收据，后置output没有重复调用。

该mock测试证明分流和管线契约，不证明模型会正确判断其fixture事实。真实模型的事实/rationale/strict质量仍须原27同轮新对照；每次模拟固定true不可作为算法质量成绩。off及旧没有evidence的调用由保留原路径和既有回归覆盖，不把“全部合法文件名都能适用”列为新要求。

本轮无前端、持久化schema或执行权限变化。名称只作身份字符串，原PII、可见性和发布边界不变；正文伪造映射的E2E直接验证当前信任边界。无需增加通用安全包装。

## QA Observer Positional Repair

**接受该窄修复，无新增阻断。** `scripts/run_acceptance.py:212`原measure_scenario签名为`(args, root, mode, concurrency, cases=None, corpus=None)`；`:399`的run实际把cases/corpus作为第五、第六位置参数传入。临时controller通过partial把原measure绑定到measure_observed的首参，所以包装器必须在measure之外接这六个参数。

当前`tests/integration/run_thinking_qa_probe.py:31`显式接cases/corpus并原位转发给measure，既兼容实际位置调用也兼容关键字调用。没有更改原run_acceptance接口、预算、生成调用或模型行为。此前仅接前四参会在原准备分支之前TypeError，不能把旧关键字mock通过当作实际集成通过。

`qa-observer-positional-red.log`明确复现takes 5 positional arguments but 7 were given；green为1 passed、2.06s。回归现在使用与run相同的位置实参，经过原measure_scenario，mock进程/ready/ingest及真实httpx MockTransport的native warmup500。观察到只发一次/api/chat、没有QA请求；三个计划样本保留，未测五字段None且status=unexecuted_preparation_failure，legacy_raw仍有原0，HTTPStatusError及quality未知不丢，保存result与返回对象相等。另已测HTTP500/17.2ms对象完全不变。

本修复只确认观察器能覆盖真实参数路径，不能提前授新QA协议资格。旧临时controller现有arm配置仍属于其原实验；后续新QA须按已审设计共同冻结mapping/P1/source/single/judge用途预算，仅比较judge none，不可直接把旧controller配置当新组合已接通。

## Remaining Qualification

最终冻结前仍需主线完成完整矩阵/Ruff及临时M0/M1探针协议复核；预期162逻辑槽、M0 81模型、M1 12确定性+69模型、无重试时共150真实模型请求。该统计不是已执行结果。未知、失败和确定性method分别保留，strict只按实际模型返回分母；来源行仍在原逻辑及事实分母。

新27对照全部质量通过后才可进入QA36。默认OFF和原P1/P3失败记录继续保留。新Fast留出另行独立评审，本报告不借来源实现通过替代其数据或效果资格。
