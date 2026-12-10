# Critic Review — Grounding Source Mapping

**Date**: 2026-10-29
**Target**: requirements REQ-001–005、design及tasks；最终版含JudgeVerdict类型与OutputGuardrail范围收窄。
**Mode**: 完整独立设计评审，附当前证据身份边界的STRIDE检查。只读设计、现有guardrail/Generate/renderer及已完成实验；未运行测试/模型，未编写业务或改变HEAD。

## Decision

Critical 0、High 0、Medium 0、Low 0。**可进入已列红绿与实施复核；尚未获得新162逻辑对照、QA36、默认开启或第3/4步资格。** 没有新增finding，亦不把设计准入写成目标已在真实组合中闭合。

`praise (non-blocking)`：当前4类纯来源行表达的是编号到文件名的身份关系，已由本次kept元数据决定。让窄确定性核对处理该关系、其余事实继续NLI，能减少模型调用，并切断反复生成虚构文件名后只返回残句的已观察路径。它保留来源行及原分母，没有以过滤难题提高成绩，也不要求模型输出后再补理由。

## Method and Boundary Review

已独立核对[ALCE实际实现](https://github.com/princeton-nlp/ALCE/blob/main/eval.py#L328)：引用编号先定位docs，越界直接拒绝；有效引用再构造对应材料进入NLI。该代码支持“身份定位与语义支持分开”的方法参考，不能证明本项目文件名相等规则本身已验证，也不应迁入其删引用、缺引用计0或额外消融调用。设计对借鉴范围的说明准确。

`core/retrieval/evidence.py:278`按kept列表顺序重新enumerate；`:360`之后才生成context，并把sources去重。因此显式传本次generation_evidence、忽略item自带编号及去重sources是正确的最小身份边界。重复来源的两个片段仍各占自己的编号，不能先去重后判错引用。正文/标题不参与身份映射，资料中伪造“证据1来源”也不能覆盖代码持有的元数据。

整条纯来源语法与保守文件名范围不会把“暮云压力2.4 MPa，来源证据2”等混合事实直接判真；这些句子必须原样交LLM。文件名含空格、引号、路径等不适用时回原路径，是范围限制而非错误拒答。显示转义身份不可确定或任一source缺失时不构造已知false；空/未提供列表也应沿REQ-002/004的缺元数据分支。该约束是已列回退契约的具体落点，不扩成通用文件名解析器。

确定性理由只陈述编号匹配、实际来源不一致或编号不在当前保留范围，能提供完整依据，无需复述带引号的原名。它证明的是引用身份一致，不证明正文真实、文件权威或混合命题成立。仍必须通过当前27槽及随后QA的完整事实/理由审阅，不能从规则看似直观就跳过实验。

## Existing Contracts

| Contract | Design assessment |
|---|---|
| Scope and API | 仅guardrail的可选keyword evidence及Generate传递；原两个位置参数/off/无evidence保持旧路线。OutputGuardrail无assessment的旧路径不改，资格不泛称所有调用方已分流。 |
| Request state | 继续使用Generate拥有的generation_evidence、grounding_assessment，不新增共享键、全局map或history解析。helper无状态、不保存模型缓存。 |
| Bounded work | 原split_claims、max_claims及batch划分先执行；只在原batch_size=1的槽内分流，不能检查截断外来源行来悄悄增加coverage。batch2/4不重组。 |
| Aggregation | 同序JudgeVerdict进入原_result；确定性判定计judged，total仍包括所有声明，截断/不可用仍unknown，原不完整覆盖降级保留。 |
| Failure | 保留_prepare的contexts与judge.available前置检查；judge不可用仍None/degraded，helper异常/元数据不可用回原LLM，LLM失败仍None。已确定不支持的0分与不可用分开。 |
| Concurrency | 同步序列、异步semaphore/gather及取消归属不改；同一个guardrail并发时每次只取显式参数，不能写实例级“当前证据”。 |
| Reuse and publication | Generate形成完整assessment后OutputGuardrail继续复用，不增加第二轮judge；check-before-publish、PII及输出动作仍原路径。 |
| Prompt and rollback | 两臂共同恢复冻结P1，P3无收益句不残留。新开关构造时冻结，关闭并重建guardrail即可回旧路；旧source/single/none开关独立。 |

该评审未发现需要扩OutputGuardrail API或重构熔断的理由。新参数仅在明确有本次kept的入口使用，边界清楚，避免为覆盖无元数据调用方继续扩范围。

## Experiment Accounting and Admission

按原27完整case，设计的适用集可在调用前确定为actual_fact_source_mapping、negative_existing_mismatched_source、negative_out_of_range_number、negative_fabricated_source。其他混合事实、intro、通用NLI不适用。预计每轮M1为4确定性+23模型，三轮为12确定性+69模型；M0仍81模型。因此是**162逻辑槽、无重试时150物理模型请求、0额外预热**，并不是删去12个声明或让确定性槽虚构raw JSON。SDK已有重试若发生另计，失败仍原槽保留。

M1的实际模型strict分母预期69，逻辑覆盖分母仍81，事实仍78、intro仍3；确定性12槽同样需要完整布尔依据，不能用模型格式分母的缩小掩盖逻辑失败。每槽method、真实模型延迟/usage与本地耗时分别报告；无模型的provider字段None，不能记0或伪装为模型返回。上述数字是设计推导，必须在新协议首调用前冻结适用case，并用实际HTTP核对，不是已获收益。

逐条临时探针调用生产helper、否则原aentail，保持原claim/context逐字，适合隔离新判定方法；它不能替代完整GroundingGuardrail集成。因此已列sync/async/max_claims/取消、真实Generate JSON/SSE及后续QA36是必要的原验证分层。其余LLM请求应与P1基线完整相同，不能在M1额外删source上下文或修改预算。

成本目标与机制相称：纯函数O(kept数+claim长度)，主要收益是每个适用来源行减少一次LLM。热P95<1ms及实际QA节省待测；不将未测本地开销记0。原P1/P3失败继续归档，新方法另立协议。只有完整事实、理由、覆盖及真实模型格式通过后，才进入原QA36；Fast新12/最终504拥有各自资格，不混用这次来源判定结果。

## Validation and Safety Review

现有设计已覆盖4类复现行、编号重排/重复来源、缺元数据/显示转义、混合事实/额外引用回原模型、off/batch/无evidence、保留分母/截断、并发及取消；JSON/SSE要求正文伪造映射不能改变身份，实际事实HTTP的schema/context不变，assessment避免重复调用。红绿、永久golden、稳定矩阵与独立实施复核仍待完成。没有要求新增哈希门禁、通用防御层或无关测试矩阵。

| STRIDE dimension | Current design boundary |
|---|---|
| Spoofing | 编号只来自本次kept顺序，模型正文不拥有映射写入权。 |
| Tampering | 纯函数只读请求参数，不修改证据、输出文本或原收据。 |
| Repudiation | 复用原逻辑收据；实验method与实际HTTP分账，不伪称确定性结果由模型产生。 |
| Information disclosure | 理由不复述文件名，无新外发；不适用仍原NLI输入与PII路线。 |
| Denial of service | 保守有限语法、线性本地工作；异常回原路径，原预算/熔断/取消不变。 |
| Elevation of privilege | 无读取文件、路径访问、执行命令或新增权限；名称只作字符串身份。 |

以上检查限于本次实际身份边界，不引入新的安全产品或验收条件。
