# Design

## Evidence and Research

复现输入位于thinking-source-mapping-qa-v1-20261029/r1-TjJ-c4/thinking-c4/model-http-responses.jsonl第15行。声明为“根据提供的上下文信息，岚桥采集器 LQ-6 的相关信息如下：”。两份实际检索资料含180天校准和接线端子禁令，但理由声称未提供该对象任何具体信息。这是理由事实错误，原supported=false不改；非命题引导语true/false原门槛均允许。

从[Sewon Min主页](https://www.sewonmin.com/)追踪[FActScore论文](https://aclanthology.org/2023.emnlp-main.741/)和[作者实现](https://github.com/shmsw25/FActScore/blob/main/factscore/atomic_facts.py)。论文按原子事实评估，作者实现区别含事实与部分引导语。可迁移的是明确核查对象的语义区别；该实现过滤或另调模型抽取的做法不适合本轮原claim集合/调用预算，故不引入、不删声明。对本地小模型是否有效仍靠下面实测，不能援引论文宣称已修复。

## Hypothesis and Change

P4只在DomainProfile.prompts.entail_single原P1末追加：
“核查声明实际断言的事实。若仅为‘相关信息如下’等引导语，理由应说明它未陈述可核查的具体属性；这不等于资料没有该对象的信息。引导语中含数字、属性、否定或来源等事实时仍须核查。理由须与资料一致，不得把声明未给出详情写成资料未提供信息。”

不引入新判别器/额外调用/强制标签/理由后处理。此模板仍只受原JUDGE_SINGLE_CONTRACT_ENABLED=false控制，外部API及批量>=2原路径不变。原不可信分隔和忽略指令保持；source-mapping独立规则不改。prompt完整进入缓存key，新旧不混缓存。模型预算4096、T0、一次重试/60s、语义None降级保持。无shared_state、持久化、接口变更。

假设新增短规则足以让理由忠实描述无具体属性的声明，且不放行引导语内的错误事实。静态成本是现有prompt增加少量输入token，实际输出token、重试与时延仍需测量；预定模型调用数不增，不是已证实收益。

## Validation

先独立并行critic/defender归档并处理Critical/High，再写永久golden/单元/进程内API红绿。复用现有真实HTTP mock来证明候选文字、schema和预算实际到服务、一次调用、None与覆盖不变，关闭原flag完全旧路径。保持全部原27条NLI用例，新增本次原实际上下文/claim一条，以及四条同上下文事实正负控：引导语嵌入正确180天、错误90天、错误声称未提供对象信息、资料中不存在对象的具体属性。共32条，P1/P4两臂三轮，顺序P1/P4、P4/P1、P1/P4，共192逻辑核验（每臂12本地映射＋84实际模型，合计24本地＋168模型，无重试时）；来源映射两臂均启用，相同纯来源规则无需HTTP要如实N/A，不能伪造模型JSON。

原27对象逐字复用；新actual完整HTTP prompt经明确分隔提取context与claim，保留原raw。标签、完整理由事实、实际模型严格JSON和None分别审；所有计划槽保留。P4需全32x3质量合格且无逐项回退，不能靠自动bool代替理由审计。报告全逻辑/实际模型/本地规则P50/P95、HTTP次数、失败/重试和token。

NLI合格后原3个QA、c1/c4（三题故有效并发最多3）、三轮P1/P4交叉顺序共36真实API问答，以当前none+mapping P1为基线，只变P4模板；保留完整正文、来源、工具配对、所有claims/理由、raw_score及coverage，未测None。同轮延迟按原线性(N-1)q报告；独立实审需候选18/18完整且无逐项回退。旧Tj基线及原QA36照常归档，不能混成新实验。

后续新留出由独立Agent先编制并冻结，再首调；本次已经公开的缺陷不再称盲测。暂不新增第三方judge、降低原质量/性能资格或引入前端改动。既有完整unit+进程内E2E矩阵及Ruff，稳定后独立实施评审。

## Rollback and Readiness

原flag默认false，任何回退保留P1文本和所有原始失败；本轮无默认/部署切换。第3/4步仍需完整质量及同轮性能门槛、真实混合负载队列证据或段落后置条件重放，不能凭本轮局部通过提前实现。
