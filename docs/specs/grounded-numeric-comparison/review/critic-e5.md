# Critic Review — E5 Bound Record-value Expression

**Review date**: 2026-10-29
**Target**: requirements REQ-007、design E5: Bound Record-value Expression、tasks E5 Revision。
**Mode**: 完整critic，生成热路径语义及既有数据定界。只读设计、当前helper/renderer与已完成v1原始材料；未编写业务代码、运行测试/模型/性能或改变HEAD。

## Decision

- Critical: 0。
- High: 0。
- Medium: 0。
- Low: 0。
- **可进入原计划红绿及12槽诊断准备。** 没有新增finding；此为可验证的设计准入，不是遗漏已修复、诊断已通过或新留出资格。P2核验提示继续只保留设计。

新版Fast v1完整实审已归档 `validation/development-v1-audit-critic.md`：E3/E4各56/60，E4英文单位题正确1800/2100与100/0 Pa，却未明确记录值关系。原0.24 v2的同类遗漏由主线完整执行记录继续保留。本次评审以该表达失效为目标，不扩大数值解析范围或为新引擎的其他错误修改全部E3。

## Correctness and Method

`praise (non-blocking)`：E5只把同一纯函数已经算出的两个records及relation，绑定成具名的完整比较式。实体、converted_value、unit、source_number和比较符号都有既有计算来源，不再解析证据、不猜条件、不查题号或文件名。模型不必自行将一个孤立符号与数组两个元素重新绑定，方案直接针对本次遗漏。

`praise (non-blocking)`：比较式只表达各自记录值统一单位后的关系；规则继续要求解释原工况与共同工况是否可比，不将不同静压的大小推成同静压或整体优劣。缺方、歧义、多记录、不支持单位及Inexact仍整体None，原F-01/02/03边界没有扩大。

已只读核对 [Wenhu Chen主页](https://wenhuchen.github.io/) 与 [PoT研究/实现说明](https://github.com/TIGER-AI-Lab/Program-of-Thoughts)。PoT支持把计算与语言推理分开的方法思路，原实现依赖生成程序和外部解释器；它没有证明本项目这条绑定字符串必能改善Qwen的最终表达。E5明确没有执行模型代码、引入解释器、扩大单位库或增加模型轮次。效果应由本次原输入诊断决定，不能把文献关联当作已验证收益。

## Invariants and Integration

| Boundary | Review |
|---|---|
| Ownership and source | 两侧均从当前既有records格式化，source_number来自当前kept顺序；正反关系沿原left/right次序，不为显示排序另换主体或引用。 |
| Exactness | 不重新进行浮点计算或格式化舍入，沿用已验证converted_value和relation；零、负数、相等保持数学含义，None不变0。 |
| Scope and conditions | 新字符串不补测试条件或性能判断；原完整context保留给生成模型解释条件，绑定式不是第三份证据。 |
| Prompt trust | 数据仍在原不可信JSON定界内，规则继续忽略数据内指令；要求使用比较式不赋予实体/属性字符串指令权限。 |
| Language and UI | 实体及单位/符号组成数学比较式，原E3语言规则继续控制正文；不输出record_value_relation等内部字段名。固定证据标记沿原语言例外。 |
| Request isolation | 每次调用的primitive结果内新增字符串，不引入缓存数据、shared_state、历史读取或跨请求可变字段。 |
| Failure / off | 只在非None辅助上出现新字段；关闭、非适用或辅助/可选规则失败继续逐字原E3，不留下空段。 |
| Publication | 比较式仅进入原一次模型输入，没有在模型答案后补写、强制替换或绕过最终检查/PII。遗漏仍可真实失败，不能由输出修补掩盖。 |
| Cost | 最多两条记录的一次格式化，有界追加输入和必要输出长度；模型/检索调用、token预算、候选数不增加。真实prefill/正文耗时仍观察，不能预称更快。 |

没有新身份、权限、外发目的地或执行面；原来源/PII/隔离边界保持。无需引入通用解析器、额外安全包装或新发布门禁。

## Baseline and Experiment Review

E5是“完整绑定字段＋更明确的可选规则”的组合候选。实验只能报告组合效果，不把收益分别归因于字段或规则。

设计明确冻结旧E4规则及实际wire；临时probe仅在E4使用旧规则并移除新字段，E5使用生产新实现。原E4已经完成的实际payload是重放基准，mock必须核对完整消息与其相等，不只是检查旧规则仍出现。这样才能避免实现更新后E4也携带绑定式而污染对照。其他模型参数、原问题/context、引用及manual不下发的约束保持。

计划使用原中英两道单位/条件题，E4/E5、E5/E4、E4/E5，六个独立进程，合计12次生成；每臂每轮一次原16token预热，合计6次，和生成分开计数。原0.24、同权重、none/T0/4096/60s/retry1固定，全部实际尝试、失败、到达时序和完整正文保留，不能只留成功轮。每条逻辑生成仍一次，不把实验总调用数误说成只有12而漏掉6次预热。

两个已暴露case重复三轮只适合判断该最小表示是否值得继续。E5必须按原人工要求六槽全过，包括明确记录值关系、原数值/条件/引用、语言及不能推同工况的限制。具名且有明确符号的完整比较式可以表达关系，不要求特定“larger”关键词；只列两个值仍不算完成。不能因为新字段存在或模型复述某些数字就判成功。

诊断六槽全过只允许进入同30题两轮120；原完整60/60、逐题不退步、新独立12留出及最终504仍有效。旧E4失败与v1/v2结果全部保留，不跨运行时拼接。最后选择的回移运行时也须接受最终组合质量验证，原0.24诊断不自动授部署资格。

## Verification Plan and Limits

原设计的golden红绿需核对两侧实体/转换值/单位/符号/引用实际绑定，包含反序证据编号、零/负/相等及None；沿现有三入口、HTTP、缓存交错和最终检查回归即可。首调用前冻结旧E4重放与E5实际变化范围，诊断期间保持代码/HEAD及运行时不变。

本报告没有要求额外模型预检、更多诊断题或修改原门槛。当前实现尚未审过，真实E5也未调用；若仍遗漏或引入工况/事实错误，继续关闭并保留失败，不能事后拼比较句或跳过全量质量流程。

## Implementation Review — 2026-10-29

本节接续并保留上述设计时状态。只读审查实际生产diff、helper/renderer、永久测试、临时probe、冻结payload及主线日志；critic没有执行测试、性能测量或模型调用，没有改业务代码或HEAD。

**裁决：新增Critical/High/Medium/Low均为0；E5实现可冻结进入原定实验。当前仅获得实验资格，真实遗漏修复、逐题不退步、耗时及新留出质量均待证。默认继续关闭。**

### Implementation and Evidence

生产diff只将已有Decimal比较结果保存为relation，并从同一records构造record_value_relation，另更新可选profile规则。未修改数值解析、全篇歧义否决、单位边界、Inexact处理或适用判定。字符串沿原实体顺序使用converted_value、目标单位及本次source_number，保留精确十进制表示；反序证据、零、负数、相等均有永久断言。新增字符串不是新的证据或条件推断，不重新计算，不使None变0。

现有_prompt_values、逐请求render、三入口及最终检查路径没有变化。只有当前kept产生非None结果时，比较式才进入同一不可信JSON数据段；未在模型输出后追加比较结论。关闭、缺资料、异常和不适用沿原E3降级；同chain交错请求仍使用各自输入，没有新增共享状态。规则明确要求比较式及引用，同时保留工况解释、换算与原文的区分，不能从记录大小推出共同工况或整体优劣。真实模型是否遵循这些要求仍由正文实审决定。

主线红绿记录位于data/eval/readiness-recovery-20261025：

| Evidence | Read-only review |
|---|---|
| numeric-e5-red.log | 原实现缺record_value_relation，golden及零/负/相等三例共4失败；不是网络或模型失败。 |
| numeric-e5-green-final.log | 数值单元及实际ChatOpenAI+MockTransport进程内入口测试52通过，3.40s；三入口、JSON/SSE、PII最终处理和None grounding沿原断言。 |
| numeric-e5-probe-red.log / numeric-e5-probe-green.log | E4/E5实际消息断言2失败后，临时probe相关19通过，2.23s。 |
| numeric-e5-full-matrix.log | 最终2428 passed、6 skipped、3 warnings，288.11s；保留日志原警告，不将其写成无警告或真实质量合格。 |

临时E4在独立进程内冻结旧规则，调用同一helper后仅移除新增字段；E5用当前生产结果。实际wire测试对E4完整payload作相等断言，并检查E5保留原system、人类消息前缀和其他参数，只新增绑定表达。critic另以只读JSON比较确认e4-pilot-actual-payloads.json的两条完整对象，分别与已完成0.31.2 v1及原0.24 v2的r1-E4真实请求相等。旧E4基线没有悄悄获得E5字段或新规则；E3/E3T原wire回归继续保留。此结论依赖原计划每臂独立进程，不能将临时E4覆盖留在同进程后再冒充生产E5。

### Final-runtime Pilot Admission

已复读design及expression-pilot-v1.json：本次改为两臂共同使用隔离0.24.0-format-backport、原权重与端点，保持两道原中英题、原manual、E4/E5→E5/E4→E4/E5、12次生成及6次16token预热。沿同一次冻结后的代码/构建身份完成对照，旧原发行版与0.31.2结果分别保留，不能拼接或把编译差异当作E5效果。

该运行时调整合理，不需要先在原发行版再重复一套12槽。协议顶层warmup_calls=1与native_warmups_total=6是probe实际读取的计划；runtime中继承的warmup_calls=0是离线元信息歧义，主线已接受在首调用冻结前移除，未改变调用数或实现。正式运行仍按既有资源互斥和全部尝试观测要求执行，不新增预检推理。

E5只有六槽全部满足原完整正文要求，才可进入原30题两轮120；小诊断不授全60/60、新独立12留出、最终504或默认开启资格。当前没有真实E5输出可用于质量结论；新增字段和mock通过本身不能证明遗漏已修复。
