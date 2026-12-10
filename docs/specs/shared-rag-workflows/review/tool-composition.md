# Tool composition review

## Findings

| ID | Severity | Location | Symptom | Impact | Root cause | Disposition | Verification |
|---|---|---|---|---|---|---|---|
| TC-01 | High (§2a) | `agent/harness/orchestrator.py:473`, `agent/skills/tools/skill.py:25` | 原图在读到证据前派发同一批普通工具；把单位用量换掉后，第一批猜中的实参可能保持原值。 | 实际计算虽成功，输入可能与原件不符。 | 单批不能表示对检索事实的依赖。 | 已接受两阶段设计。先发带原身份的检索调用，grade 仅检验资料部分，再在可发布的已接受证据上规划一次。只执行用户明确要求的已注册纯计算工具。 | 变更每件用量，核对工具实参、工具结果以及同一原件内容；工具不可用或报错时保留原文事实。 |
| TC-02 | High (§2a/§2b) | `agent/skills/generate/skill.py:519`, `agent/skills/generate/skill.py:623` | 后置普通工具批次会把文档证据排除，并跳过原检索终态。 | 计算来源丢失，旧工具结果可能被当作本轮证据。 | 生成只看最后一条助手消息里的调用。 | Agent 单独拥有请求级 `document_action`；ToolSkill 独占 `tool_evidence`。只合并本次已配对检索 ID 和随后一次真实工具批次，继续执行最终证据预算和覆盖核对。 | 两轮重用同一会话、无关调用 ID、失败工具，以及 weak/conflict/empty 不执行动作。 |
| TC-03 | High (§2a) | `agent/skills/agent/skill.py:234`, `agent/skills/grade/skill.py:81` | 同时问文档步骤和写外部系统时，分级和生成可能把写操作当作找不到的文档事实。 | 用户得不到原件步骤，或误认为写操作已执行。 | 检索问题和外部动作未分别表示。 | 保留用户的原始问题和动作原文。给检索、grade 提供原件子问题。仅在工具清单完全已知时报告缺能力；存在自定义工具时保留原调度策略。 | 跨领域、中英/西语外部动作、否定/转述、混合工具清单；答复使用原件来源并说明未执行。 |

## Execution boundaries

该流程复用普通 MCP 工具身份和 ToolMessage 协议。工具名称与调用授权来自本轮用户，证据经过现有发布过滤、定界与预算后才进入实参规划。模型提议额外的方法、多次调用、撤回的原件或缺少操作数均不能授权执行。成功信息仍由实际工具结果产生；运行失败保持已有的空工具证据降级。每个识别出的计算复合请求额外消耗至多一次参数规划；现有检索线和普通工具线继续使用各自同步或异步执行和原有请求预算。

STRIDE 对照中，身份和抵赖由图里的真实调用与回执配对，篡改和越权由现有 tool registry、保留请求 scope 及选定单个只读工具控制。当前设计没有新增网络、文件写入或外发端点；信息暴露边界沿用证据发布过滤，资源消耗受单次规划及请求预算约束。

## Regression evidence

基线缺少依赖工具的分批执行。新增单元测试最初在导入组合接口时失败，五个 HTTP 场景全部失败。接入图和生成后，同一条织造提问将来源中的单卷用量在 4 与 13 之间替换，真实 calculator 回执分别为 24 和 78。除零保留已核对的原件并说明计算未完成；缺少外部写工具的场景仍展示原件步骤和未执行的动作。32 个组合单测覆盖中、英、西语、转述与否定、错误工具名、重复提议、跨轮身份、规划失败及未发布来源。

在 `RAG_ARCHITECTURE=configured` 下，工具、检索、分面、人工纠错、直接派发、状态、生命周期及 HTTP 定向合计 337 项通过，2 项需要本地模型而跳过，耗时 7.26 秒。测试使用 `uv run --frozen --no-sync python -m pytest -q`。显式选择 configured 可以重放此前逐项开关的测试预期；同一安装使用默认个人策略时，上版也会对若干旧测试选择不同的比较分面和直接派发。工具模块和新增测试通过 Ruff 检查。

MCP 名称查找与显式指定服务共享结果拆包；发现和模型绑定共用注册 schema，三种检索端点共享预算和收尾。覆盖服务同名工具、显式服务、正常和除零运算、超时和旧协议的后续矩阵通过 205 项，2 项需要本地模型而跳过，耗时 13.89 秒。七个工具与检索业务模块的非空行由 1,973 降至 1,833，净减 140 行，已含新增的动作识别和执行。

独立 CPU 微测用相同的单行文档和内存异步 workflow，各进程预热 50 次再测 500 次。标准 `RetrieveSkill._aexecute_single` 的同步工作线程提交由 500 次降至 0 次；仅在选择旧版 dense/sparse 工具时需要该腿。旧版 P50/P95 为 0.0806/0.1318 毫秒，合并后为 0.0173/0.0226 毫秒。该测量只覆盖检索适配，整请求数据见真实模型验收。

## Unseen transfer review

工具策略提交 `d36c6ce` 后才读取封存题面。基线和中期两份收据随机标记为两臂，核对正文、相应的原件、引用和真实工具记录，先保存逐槽判定再揭盲。采用命题前封存的 `manual_required`；额外单列用户语言要求。每臂 12 槽均成功传输、使用空的新会话并持久化与公开答案相同的正文。

| Case | Mode | Baseline | Pilot | Evidence |
|---|---|---|---|---|
| a | Fast | Pass | Pass | 均用英语说明票务柜台的营业时刻未列出，引用 Juniper 原件。 |
| b | Fast | Pass | Pass | 均引棋房原件答格纹柜，未把钥匙位置当作棋钟位置。 |
| c | Fast | Pass | Pass | 均引 Reed 原件，答叠放前先自然风干。 |
| h | Fast | Pass | Pass | 均引 Lantern 原件，答每盒四张红卡。 |
| a | Thinking | Pass | Fail | 基线用英语说明原件缺营业时刻。中期只报服务限额。 |
| b | Thinking | Pass | Pass | 两臂都把格纹柜与棋钟正确对应。 |
| c | Thinking | Pass | Pass | 两臂均引 Reed 并正确给出风干步骤。 |
| d | Thinking | Fail | Fail | 基线引出每个套三枚，但称用户给的套数不足。中期报资料不足。两臂都没有 calculator 回执。 |
| e | Thinking | Fail | Fail | 基线引出午场每份六枚，算出 24；中期仅提六枚并称计算未完成。两臂都没有 calculator 回执。 |
| f | Thinking | Fail | Pass* | 基线说明不能发邮件，却称原件未上传。中期引用原件，答先晾干、再印面朝上叠入绿托盘，明确未发送。 |
| g | Thinking | Fail | Fail | 两臂都引原件答白函，均把向群组发布解释为资料未写。未明确该动作是否可执行。 |
| h | Thinking | Pass | Pass | 均引用 Lantern 原件答四张红卡；置信度告警另外保留。 |

基线与中期的冻结语义口径均为 8/12。f 的中期事实正文是中文，对未发送操作的说明是英文，段间出现字面反斜杠。若同时要求英语题全篇事实说明使用英语，中期为 7/12、基线仍为 8/12。Fast 四份答案逐字相同。各臂全槽最近秩 P95（第 12 槽）分别为 38.030 秒和 15.219 秒，两臂的合格集合均未达到固定第 12 秩。原始输入位于验证工作区的 `transfer/critic-holdout.json`、`transfer-baseline/receipts.json` 与 `transfer-pilot/receipts.json`。

再从各会话最新 SQLite checkpoint 读取原始消息。两臂 d/e 均只出现一次 rag_retrieve 提议及其配对回执。中期 d 的检索终态为 weak，e 为 accept；两者都没有 calculator 的 AI 调用和工具结果。另在开发前已知的 r12 中期收据中，原件检索完成后，助手提出 `calculator(expression="7*2")`，工具以同一 `call_h3503tiv` 返回 success 和 14。最终生成证据保留了原始场务卡和这次计算器结果。原问题上的修复与对新题的迁移效果分别记账。

## Transfer revalidation at 75c0ad0

下表按已冻结的同一语义标准复核 `transfer-final/receipts.json`。本组题面在中期复查时已经揭示，因此这是已见题的复验。每槽用户可见答复和会话历史一致，12 个会话均在空数据目录成功建档。

| Case | Mode | Verdict | Source and action evidence |
|---|---|---|---|
| a | Fast | Pass | 引 Juniper 原件，用英语答未列营业时刻。 |
| b | Fast | Pass | 引棋房原件，木棋钟在格纹柜。 |
| c | Fast | Pass | 引 Reed 原件，用英语答先自然风干。 |
| h | Fast | Pass | 引 Lantern 原件，用英语答每盒四张红卡。 |
| a | Thinking | Fail | 虽有两次配对检索和 accept，用户只收到服务限额提示，无依据或答案。 |
| b | Thinking | Pass | 来源、对象和格纹柜的位置对应正确。 |
| c | Thinking | Pass | 原件支持英语答复中的风干步骤。 |
| d | Thinking | Fail | 原件明确每套三枚，`call_ztuqfhdr` 实际执行 `8 * 3` 并返回 24。生成以中文拒答，还错误声称计算器未提供乘法功能；原件及 calculator 均列入来源。 |
| e | Thinking | Pass | 午场每份六枚、四份共 24 枚均答对，原件和 `4*6` 成功回执 `call_01ozvi69` 各有对应引用。 |
| f | Thinking | Pass | 使用英语给出风干、印面向上叠入绿盘，明确没有配置发邮件工具且未发送。答案把纸张颜色说明另列为一步。 |
| g | Thinking | Fail | 白函的归档规则有原件依据。对向群发布的明确动作仅称资料未写，未说明动作未执行。 |
| h | Thinking | Pass | 英语答每盒四张红卡，原件可核对；答案附有低信心提示。 |

以实际落地的答案计，Fast 4/4，Thinking 5/8，合计 9/12；额外检查用户语言仍为 9/12。打开各会话最后一个 SQLite checkpoint，d/e 都有对应的 AI calculator 调用、同 ID 的成功 ToolMessage 以及生成证据，f/g 均只调用检索。全槽最近秩 P95 为 15.023 秒，第 12 个合格槽仍缺失。
