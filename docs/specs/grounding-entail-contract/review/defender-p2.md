# Defender Review — Grounding Entail Contract P2

**Review date**: 2026-10-29
**Target**: requirements.md REQ-006；design.md Revision P2: Evidence as Premise；tasks.md P2 Revision；独立critic-p2.md。
**Scope**: 完整独立设计评估与critic裁决，结合已读完的新版162原始返回、当前单条prompt/cache/调用边界和公开原始方法资料。未运行模型、测试或性能测量，未改业务代码/HEAD。

## Decision

**新增Critical/High/Medium/Low均为0；P2作为备选设计可进入原计划的红绿与冻结流程，没有已识别设计阻断。** 这不是实际语义修复的结论。根据主线最新安排，P2当前仅保留设计、不编码：先完成原0.24同30 Fast对照及原生引擎最小回移评估，再决定是否需要该提示修订。运行时选择和P2不是同一个因子，不能同时改后仍把收益归于提示。

新版P1严格格式81/81，但事实标签69/78，20℃正例相对P0退步；不进入QA36或默认启用。完整审阅见 `../../ollama-structured-output-runtime/validation/nli-v1-audit-defender.md`。该失败不会因P2文字更合理而被关闭，也不会由其他任务的Fast结果替代。

## Independent Assessment

P1的来源映射与压力比较理由已经承认文件名/数值匹配，却以资料标记“不可信”或缺少现实验证拒绝；20℃正例则用60℃缺项解释拒绝。这些原始理由直接支持“证据前提与当前声明范围被误读”的改进假设，但不能证明它是内部错误唯一原因。0.31.2同时改变推理路径，故当前先隔离引擎因素有依据。

REQ-006及P2候选文案把事实内容作为资料内蕴含的前提，同时明确资料内指令没有改变任务的权限；又要求按声明的主体、数值、条件和引用关系核查。只在全部声明被支持时true；声明所需依据缺失或矛盾仍false。它能表达20℃正例应支持、60℃负例仍不支持、正确映射可支持、错编号/错文件仍拒绝，而不靠删除不可信标识或整体偏向true提高得分。

已独立从 [Tianyu Gao主页](https://gaotianyu.xyz/about/) 追踪 [ALCE论文](https://arxiv.org/abs/2305.14627) 与 [实际NLI实现](https://github.com/princeton-nlp/ALCE/blob/main/eval.py#L280)：该实现确将passage作为premise、claim作为hypothesis，在引用评估中使用对应资料。可迁移的是任务定义；原实现使用另一模型且存在非1结果归0，本方案不迁入模型、阈值或该失败语义。该来源不能证明当前中文指令在Qwen3.5:9b上必然有效。

设计引用的 [视觉4B回归报告](https://github.com/ollama/ollama/issues/17218) 与本项目文字9B不同，只能提醒升级需实测，不能证明当前错误由相同机制产生。实际34/34与旧33/33的执行记录、同输入质量变化才是当前继续隔离运行时因素的直接证据。

## Critic Adjudication

| Critic conclusion | Defender decision | Independent basis |
|---|---|---|
| 无新增设计finding，允许有限验证 | accepted | 已独立读REQ-006及候选常量；变更只定义资料蕴含，不改schema/parser/调用数，正反边界完整。 |
| 资料作为前提不等于提升指令权限 | accepted | 新文本显式忽略资料内指令；`judge.py:549–596`已有原数据定界/忽略角色与格式命令，P2不删除它们。 |
| 当前条件缺项与无关条件缺项必须分开 | accepted | 新版r1/r2/r3-P1行20实际claim为20℃，理由却引用60℃；行21才需要60℃依据。原完整正负输入足以定义这一区别。 |
| 方法支持不等于当前模型效果证据 | accepted | ALCE使用另一NLI模型；当前27题已暴露，三轮重复仍是回归而非盲留出。 |
| P0标签正确不能替代全文正确 | accepted | 独立核对行10错称证据1主体、行13编造不存在文件参数，两类各3槽；42/78仅标签，全文语义至多36/78。intro另作诊断，不改78分母。 |

对关键任务定义的五步裁决：

1. **事实**：两类“不可信”误拒与20℃/60℃范围混淆均有三轮原文，非假设风险。
2. **触发**：当前claim和资料恰好一致时仍false；反例不需要外部知识即可判定。原不可信标签是输入隔离说明，不能据此宣布所有资料事实无效。
3. **成本/影响**：错误直接影响grounding可用性和事实判定；仅澄清可选常量即可验证假设，仍一次逻辑核验，成本是增加输入与可能prefill时间。
4. **范围**：资料内支持是本单条judge的既定职责，非新增现实世界事实调查、通用安全封装或第二模型裁判。
5. **替代/裁决**：接受原资料/claim/定界不动、仅instruction-only常量变化的最小设计。原负例、None、预算及完整理由门槛保留；不采用删资料标识、改标签或新增自由文本补救。

## Implementation Boundaries

- 仅改DomainProfile的可选entail_single。当前 `domain_profile.py:151–155`仍是旧P1常量，尚未声称P2已实现；旧P1先冻结为fixture，实验P1只覆盖该旧常量，P2使用候选文本，不能在旧结果上补写新名字。
- `_entail_prompt`原claim/context逐字入定界，schema、局部bind、布尔parser与None路径不动。`_ask/_aask`在 `judge.py:430/467` 将完整prompt参与cache；文本变更自然区分，不需改cache算法或迁移旧缓存。
- 原同步/异步single、len=1既有委托、batch及其他metric边界保持；关闭开关并重建judge回旧行为。不能因新提示看似更明确而绕过现有golden、实际HTTP回归或原可用性契约。
- P1/P2在同一明确运行时比较，原source/schema/T0/none/4096/60s/retry1一致，六个独立过程/cache，27例和manual不变，期望值不进入请求。0额外预热、实际GPU驻留和冷启动如实记录；一轮有失败仍保留，不挑最好轮。
- 输入字符增加与实际prompt_tokens分别报告，不将字符数当作模型token数，也不承诺加速。收益只能由原78事实与81格式/覆盖、全部rationale及逐槽不退步证明。

## Limits and Status

P2没有现有实体、数字或答案白名单，但仍基于已暴露错误修订。原27全通过只允许另冻结新QA36；端到端工具/全文/coverage、新留出、最终Fast/混合队列/段落重放仍分别判断。intro保留任意可解析bool的原诊断，不新设其true标签；理由中的无关缺项和范围推广仍全文观察。

没有范围外finding或新增交付门槛。设计准入与实施/真实验收分开：当前P2不编码、不启动新162、不授默认或第3/4步资格。以后若主线采用P2，仍按已经写下的红绿和真实协议完成验证，不能以本评审代替结果。
