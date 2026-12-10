# Implementation Defender Review — Grounding Source Mapping

**Date**: 2026-10-29
**Target**: 当前未提交的source_mapping、GroundingGuardrail、Generate、P1恢复、单元/JSON/SSE及临时NLI/QA观察器。
**Mode**: 先独立读实际diff、完整新增测试和红绿日志，再裁决critic。本轮未运行测试、模型或改变业务代码/HEAD。

## Independent Decision

当前独立评审为Critical 0、High 0、Medium 0、Low 0。实现遵守已审窄身份关系范围，没有把来源名称相等扩成事实蕴含。**可继续原稳定矩阵、冻结与M0/M1实验准备；尚不等于162通过或QA36已准入。** 当前只读证据为相关206通过及探针24通过，不将其称为全矩阵完成。

| Finding | Severity | Decision | Evidence |
|---|---|---|---|
| 无独立新增finding | — | 无需扩大实现范围 | 以下代码/实际HTTP mock及原协议逐项核对。critic最终实施裁决待后续追加。 |

## Production Review

`agent/guardrails/source_mapping.py:7`的fullmatch覆盖整条窄语法；`:22`逐项要求本次列表所有source为非空字符串、未经显示转义改变，按原位置核对。空/缺失/异常返回None；编号明确越界、已知名称不一致才返回false。正文、标题和自带编号均不参与，重复来源不去重。混合事实、追加引用、路径/引号/含空格文件名继续模型。理由提供具体编号的完整身份依据，不复述原名或伪装成模型输出。

`grounding_guardrail.py:102`先截断，`:106`仅在构造时冻结开关且batch_size=1时试helper。`:139`原contexts和judge.available前置检查保持，`:156`仍接同序verdict计算完整total/judged/unknown/coverage。同步追加一个真实本地verdict、异步返回单项列表，均不增加截断外声明。None/异常落回原单次entail；模型不可用仍未知，不补false或0。原semaphore、gather、取消传播及batch2/4未重组。

Generate同步/异步只在开关on时传本次generation_evidence；off仍原两参数调用。没有实例级当前证据、共享键、新缓存或额外模型请求。OutputGuardrail无assessment的旧路径不变；有assessment继续复用，不二次判断。环境示例默认false，新增控制旗标未改变其他因子默认值。

生产entail_single常量经只读AST提取，与已冻结P1文本完整相等；本轮协议baseline/candidate两条指令也与P1相等。diff只撤销P3两行并恢复golden，不改schema、parser、none或max_tokens预算。旧P3探针现在从原冻结协议恢复其历史指令，避免将恢复P1后的生产常量冒充旧P3。

## Validation Evidence

| Evidence | Observed result | What it establishes |
|---|---|---|
| source-mapping-red.log | 22 failed | helper不存在/新evidence接口未接入时单元为红。 |
| source-mapping-e2e-red.log | 4 failed | JSON/SSE中旧路径仍两次judge调用，未得到映射收益。 |
| source-mapping-green-final.log | 206 passed / 18.14s | 本轮相关单元/E2E组合通过；不是全矩阵声明。 |
| qa-observer-positional-red/green.log | 1 failed → 1 passed / 2.06s | 原七个位置参数调用会TypeError；现按真实measure_scenario契约执行到预热500分支。 |
| source-mapping-probe-red/green.log | 2 failed → 24 passed / 3.02s | 两臂政策、27行保留、27/23实际模型请求及确定性格式N/A分账。 |

单元覆盖四类黄金来源行、重排/重复名称、元数据/显示身份缺失、混合事实退回模型、构造冻结开关、截断/批量、部分未知及judge不可用、并发请求证据隔离、helper异常回原judge和同步Generate传递。原批量/取消逻辑未改，本轮不因可设想异常再扩防御分支。

`tests/e2e/test_answer_publication_api.py:703`的四个JSON/SSE正负控走真实Generate与LLMJudge/ChatOpenAI到MockTransport。正文伪造forged来源不会覆盖manual.txt元数据；两条声明仍total=judged=2、unknown=0，真假分别得到1.0/0.5。事实句的原上下文/schema仍进入唯一HTTP请求，request_cost只计1次judge；输出复用assessment没有补第二轮。该测试验证路径/分账，不声称mock给true代表模型已理解数值。

## QA Observer Contract

`run_thinking_qa_probe.py:31`现完整接收并转发cases/corpus，与`run_acceptance.py:399`的真实位置调用一致。真实measure_scenario的warmup500 mock分支产生三个未执行样本，归一后返回对象与保存result.json相等；legacy_raw保留原值，status_code/latency/ttft/token_events/answer置None，status标未执行准备失败，quality仍None。已执行的500样本不被该归一改写。没有生产改动或新增模型请求。

本次检查时旧QA控制器仍仅启用judge预算及对照none，尚未配置设计要求的两臂共同source context/P1 single/mapping。这是后续另行冻结QA36的准备范围，不能直接拿旧控制器声称运行了新组合；不构成本轮生产实现的新finding。

## NLI Evidence Granularity and Admission

独立深比较nli-protocol-v1.json的全部27个case对象与原P3协议，完全相等；原15来源/12通用的实际上下文构造、标签和顺序未改。M0/M1只差mapping，原P1是共同底座。当前四条纯来源适用集固定，M1每轮4确定性＋23模型，三轮12＋69；M0为81模型，合计162逻辑槽、无重试时150模型请求、0预热。SDK重试仍须由实际attempt如实计数。

临时runner在原完整claim上调用生产helper，非None才标deterministic_source_mapping，否则原aentail。确定性行保留完整claim/context、真实bool/理由、本地与逻辑耗时、零物理调用；raw_json_parse_status=not_applicable、strict_schema_valid及模型耗时均None。模型行按完整原始返回计算strict并保存全部实际payload/attempt，不把本地结果串成JSON。每臂仍81逻辑覆盖，候选事实仍78、intro仍3；69/69模型格式合格不能写成81/81模型格式合格。

该证据粒度与现有集成回归相称，**若完整162逐槽审阅满足冻结的事实/具体理由/覆盖/无退步及实际模型strict门槛，足以授下一轮QA36实验资格**，无需新增一次真实guardrail探针来重复这些27题。它不证明真实生成会输出多少可分流来源行，也不证明其他事实和intro都能通过在线核验；这些正是后续QA36完整正文、实际kept、全部claims/收据/工具往返与调用时延要回答的问题。

现阶段没有真实M0/M1结果，未授QA或默认启用。原P1/P3失败不重写，已暴露27题三轮重复不算留出。Fast新12/正式504及第3/4步保持独立资格，默认OFF。

## Final Implementation Adjudication

独立结论形成后完整复读[implementation-critic.md](implementation-critic.md)：双方对helper适用域、实际元数据、原预算/分母/取消、Generate与输出复用及位置参数修复的事实判断一致；critic没有新增finding。无Critical/High/Medium/Low遗留实施阻断。

随后只读新增稳定日志：unit＋进程内E2E为2453 passed、6 skipped、3 warnings / 343.18s；Ruff check通过。完整临时transport回归已扩至26 passed / 3.34s，包含两份新协议选项2红→绿。历史206相关结果仍保留，不混成同一次执行。矩阵中既有测试触及宿主模型的记录不算正式/预热；按原计划与计时实验互斥并处理驻留。

QA控制器现已改为读取协议configuration的common_flags与arm overrides，全部其余FLAGS显式false；上文“旧控制器尚未接通”是独立初审时状态，已被新实现及26项transport证据解除。详见[首调用前裁决](../validation/pre-call-defender.md)。**完成本轮归档并冻结最终版本后，可以执行既定M0/M1 162逻辑实验；QA36仍须其真实完整质量通过。**
