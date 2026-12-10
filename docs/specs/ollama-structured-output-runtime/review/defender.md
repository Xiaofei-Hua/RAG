# Defender Review — ollama-structured-output-runtime

**Review date**: 2026-10-29
**Review target**: requirements/design/tasks 与本轮独立 critic 的 F-01/F-02。
**Scope**: 先独立核对本地初始化/端点代码、官方固定版本源码和旧162完整原始理由，再按事实裁决；没有运行模型、测试、服务、挂载或业务修改。只写本报告及旧实验的独立全文审阅。

## Decision

允许进入隔离运行时准备与临时 runner 红绿。新增 Critical/High 为0；两项 Medium 的最小修订已写入 `design.md:9,11,28,30`，无剩余设计阻断。此结论不代表0.31.2已在本机成功加载、不授新162的质量通过、新QA36或默认部署资格。正式调用仍须使用已审的固定运行时与原27案例、完整162槽、原格式/语义门槛；不扩大原计划。

## Independent Evidence

旧0.24.0上P1的81次实际请求都携带 schema，但虚构来源的三槽仍返回引号损坏的 JSON。独立逐槽全文审阅已归档于 `../../grounding-entail-contract/validation/nli-v1-audit-defender.md`：P0标签72/78、P1标签75/78，两臂均3个unknown，全部失败保留，P1不合格。

已独立读取 [0.24.0 routes.go](https://github.com/ollama/ollama/blob/v0.24.0/server/routes.go#L2332) 与 [0.31.2 routes.go](https://github.com/ollama/ollama/blob/v0.31.2/server/routes.go#L2589)：前者只有gemma4在think=false时立即保留format；后者依据内建parser的thinking能力判断。[官方PR15901](https://github.com/ollama/ollama/pull/15901)说明该改动覆盖qwen3.5，[固定版本发布说明](https://github.com/ollama/ollama/releases/tag/v0.31.2)列出对应修复。实际旧请求失败与该路由缺陷相符，故隔离验证修复版本有直接依据；不能由源码或发布说明代替本机实际效果。

在现有同一次请求真正执行格式约束，比猜测坏JSON或增加自由文本修复调用更贴近已复现瓶颈。新阶段保持模型权重、提示、none与4096预算、来源和完整分母，只在同一新版服务内部比较P0/P1；旧0.24结果单列，不与新版成绩拼接，也不能把运行时升级的一切变化都归因该单行修复。

## Adjudication Table

| Finding | Severity | Decision | Independent evidence | Design revision |
|---|---|---|---|---|
| F-01 | Medium | defended-with-alternative | `configure:124` 已导入 env_utils；`env_utils:77` import时冻结base URL，`llm_models:28–35,82`再从该常量构造配置。仅configure后改os.environ不能保证切到IPv6。 | design:11/28：父进程业务首导入前设置两个固定loopback URL之一；IPv6 worker用既有local_required=False并保留fresh/dotenv/路径检查；构造与wire核对目的地。 |
| F-02 | Medium | accepted | [0.31.2 Serve](https://github.com/ollama/ollama/blob/v0.31.2/server/routes.go#L1822) 启动即fixBlobs，并默认prune；“不主动pull/create/delete”不能实现旧模型树只读。 | design:9/30：现有ollama用户、实验只读bind模型挂载、显式OLLAMA_MODELS、NOPRUNE=1与NO_CLOUD=1；需写/迁移则退出，不改旧权限。 |

## Five-step Adjudication

### F-01

1. 事实：本 reviewer 在收到critic结论前已独立定位相同import时冻结链路。configure不仅设路径，还导入业务模块和env_utils，旧设计的“首次导入LLM之前”不足以代表“首次读取端点之前”。
2. 可触发：父隔离环境原为127.0.0.1；configure完成后仅改环境字符串，LLMConfig仍能从已冻结的模块常量取127，从而把声称的新版对照发往旧服务。
3. 成本/影响：最小改动在临时worker启动顺序；避免浪费162槽和错归因，不涉及生产检索、judge或endpoint识别逻辑。
4. 范围：实验运行时身份是本设计核心，不是另立通用配置框架。
5. 替代：接受父进程首导入前设置env。`--endpoint`仅两个固定完整loopback URL；IPv6使用既有`configure(local_required=False)`只替代其127字面检查，dotenv-disabled、fresh-process、全部落盘路径检查保留。NLI不消费embedding，环境仍指定local；原127分支仍local_required=True。构造judge后及发请求前核对所选完整URL，并记录实际目的地，可等价保持隔离边界，无需生产module monkeypatch。替代已落盘。

### F-02

1. 事实：官方Serve启动路径无条件执行fixBlobs，且NoPrune关闭时会执行PruneLayers/PruneDirectory，已经超出“只读API调用”的假设。critic另报告当前普通用户不能读取模型树；降权为既有ollama身份可复用原读取权限，无需开放旧目录。
2. 可触发：候选直接指向旧树时，尚未进行NLI请求也可能在启动阶段整理文件；而改owner/mode或root裸启会偏离原“系统安装/权重不变”的约束。
3. 成本/影响：实验别名的只读bind与NOPRUNE是小范围可撤销措施，直接约束实际写边界；不要求全库哈希、签名或重复内容门禁。
4. 范围：新服务复用现有资产，原权重和权限保持是用户已授权隔离方案的组成部分。
5. 裁决：接受修订。仅对实验挂载使用sudo，以ollama身份启动并显式指向只读target；NOPRUNE避免启动清理，fixBlobs若确需写则安全失败，不为启动成功迁移旧树。回滚退出指定新PID并卸载实验target，原127服务保持；该行为是设计要求，不能只凭环境变量名称宣称已经实现。

## Experiment and Resource Boundaries

- 单独[::1]:11434只允许IPv6 loopback；现有`_local_ollama`已覆盖该地址，无需业务新增识别分支。下载/启动/磁盘成本单列，不算单条核验性能收益。
- 正式首槽前无推理卸载旧服务驻留模型并记录资源操作，整轮不再向旧服务推理；不能同时加载两个模型负载造成时延不可比，也不把CPU回退与全GPU结果合并。已有版本、模型、加载状态和实际CUDA层数观察足够，不增加模型预热。
- 新版首次正式请求可能承担加载成本，保留该槽实际等待；零预热不能事后解释为删除首槽。只比较同轮新版两臂，报告失败、token、逻辑/物理调用和P50/P95；旧结果用于根因证据。
- 原27完整case、三轮顺序、6个独立cache与162计划槽保留。None不等于false；格式合格不能替代事实与完整rationale。只对临时endpoint差异做既定红绿，不要求因无生产改动再次全跑2376矩阵。
- 新schema/runtime组合全部通过后才另冻结新QA36；新运行时可能改变其他任务行为，因此没有系统全局迁移、Fast或第3/4步骤默认资格。

## Scope and Remaining Work

没有新增范围外问题。F-01/F-02均已在设计阶段缓解；临时runner实施、挂载/进程/实际endpoint与模型加载证据以及新162结果仍需主线按原任务落实，不在本设计评审冒记完成。旧162拒绝QA的结论不被新版准备工作覆盖，所有默认开关保持关闭。

## Preparation Amendment — Dedicated Loopback Namespace

**Review date**: 2026-10-29。独立复读已修订的 REQ-002、design Strategy/Validation/Rollback/Preparation Record，并裁决 critic 的同名准备补充。未启动/停止服务、创建命名空间/挂载，未运行模型或 pytest。

### Observed Preparation Failure

独立读取 `data/eval/readiness-recovery-20261025/runtime-ollama-v0.31.2/server.log` 的 `listen tcp [::1]:11434: bind: address already in use`，以及 `health-before-inference.json`：127与::1两端都返回 **0.24.0**、models为空。候选并未成功监听，不能将宿主健康响应归给0.31.2。父任务另记录首次home权限失败和宿主通配监听；这两次准备未发生推理。`server-pid.json` 已记录专用/tmp的release/models两个ro挂载及ollama身份，保留失败历史比重新标作启动成功准确。

此前临时IPv6 runner的1失败→17通过日志只证明过候选端点配置路径，不证明候选服务成功；当前替代不再需要该IPv6分支，撤回它不会丢弃失败记录，也不要求新增业务端口能力。

### Adjudication

| Item | Decision | Basis |
|---|---|---|
| F-01 的最终端点替代 | defended-with-alternative；接受已落盘的netns替代，取代本报告前文IPv6候选 | 候选、controller、全部worker和健康观察都位于专用 `rag-contract-0312-20261029` 中，仅lo开启；保持原127 URL及 `configure(root, local_required=True)`，不再存在通过事后改env企图切换已冻结端点的问题。 |
| F-02 旧模型只读边界 | accepted；原缓解保持 | release/models仍是专用/tmp上的ro bind，OLLAMA_MODELS显式指只读target，NOPRUNE/NO_CLOUD与ollama身份保持；不改旧目录权限、内容或系统service。 |
| critic 准备补充 | accepted | 与独立读取的bind失败/双端0.24.0证据一致；namespace不隔离显存，原GPU互斥、零预热与原162门槛不变。 |

五步裁决如下：

1. **事实**：宿主端口冲突是已发生的准备失败；独立健康记录已否定“::1代表新服务”的旧假设。
2. **可触发性**：若仅凭::1可达继续推理，会把旧0.24.0请求错记为候选。新方案让候选与全部请求进程共享另一个loopback网络栈，原127地址在该边界内指向候选；同namespace版本不是0.31.2或启动失败即停止，不回宿主推理。
3. **成本/影响**：新建一个仅lo的专用namespace是可撤销准备成本，保留原应用/模型/端口契约；不用修改宿主通配服务，也不需要真实模型预检。权限仅用于本次隔离资源和降权，候选为ollama、worker仍为原用户。
4. **范围**：直接服务于原REQ-002“独立运行时且旧系统不改”，不扩大为通用容器/服务治理工作。
5. **等价替代**：已落盘的namespace、同边界版本观察、原127与原configure足以替代IPv6隔离目的。actual wire继续记录原完整endpoint，另保存namespace/版本身份。回滚先退出本次server/controller/worker并确认该namespace无存活进程，再删除名称及卸载本次两处bind；单删名称不会替代进程终止。只作用于实验资源。

### Final Preparation Decision

**没有新增Critical/High或未解决的设计阻断，允许继续按namespace修订准备并冻结原162槽。** 该裁决是设计准入，尚未声称namespace中的候选已成功启动或模型已加载；原首调用前的同namespace 0.31.2健康、实际服务身份、模型加载状态及原输入/预算冻结仍需主线落实。网络隔离不提供GPU隔离，原宿主驻留检查/必要时无推理卸载与整轮互斥保留。

原27完整case、两臂三轮162、T0/4096/none/60s/retry1、0warmup、所有失败和完整rationale、81格式/覆盖与78事实门槛保持。没有新模型调用、全矩阵重跑、额外质量门槛或默认迁移资格；旧0.24失败和本次准备失败都不并入新版结果。所有默认开关继续关闭。

**Final read-only confirmation**: 已复核更新后的requirements/design/tasks/tracking；临时runner现在 `ENDPOINT` 仅固定原127（:15），`configure(..., local_required=True)`（:84），实际HTTP及judge配置断言均指同一ENDPOINT（:96/:120），不再有IPv6选项。已读 `runtime-netns-probe-green.log`：**17 passed in 2.14s**。该证据覆盖恢复后的临时probe，不替代尚待主线完成的namespace服务健康与原162结果；上述设计准入结论不变。
