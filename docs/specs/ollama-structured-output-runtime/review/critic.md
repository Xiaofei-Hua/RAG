# Critic Review — ollama-structured-output-runtime

**Review date**: 2026-10-29
**Review target**: requirements/design/tasks；临时 NLI runner 与 acceptance runtime 的现有导入/配置路径；官方固定 v0.31.2 源码。
**Review mode**: 完整独立 critic，冷路径实验运行时与共享模型目录边界；附 STRIDE。未运行 pytest、模型、预热或服务，没有改应用实现。

## Decision

- Critical: 0；High: 0；Medium: 2（F-01/F-02 已由设计修订解决）；Low: 0。
- **修订后的设计可以进入临时 runner 红绿与隔离服务准备。** 首调用仍按原任务完成 endpoint 实际 wire 验证及新协议冻结；不提前授予新运行时的质量、耗时、默认启用或新 QA36 资格。
- 必须沿既定27例、两臂三轮完整162槽；旧0.24.0失败保留为根因证据，不拼入新结果，也不把框架升级单独归因为事实准确率收益。

`praise (non-blocking)`：保留同一 qwen3.5:9b 权重、单次NLI、T0/4096/none/60s/retry1，只在隔离运行时内做P0/P1对照，直接针对已复现的schema忽略问题；未增加修复模型调用、解析猜测或全局升级。官方 [issue14645](https://github.com/ollama/ollama/issues/14645)、[修复PR15901](https://github.com/ollama/ollama/pull/15901)、[v0.31.2 release](https://github.com/ollama/ollama/releases/tag/v0.31.2)均已独立阅读，且该固定版本 [routes.go](https://raw.githubusercontent.com/ollama/ollama/v0.31.2/server/routes.go) 的 forceImmediate 现依据 HasThinkingSupport，而非仅gemma4。此证据支持验证路线，不代替本机实验结果。

## Findings

### F-01 — Late environment update leaves the judge on the old service

- **id**: F-01
- **severity**: Medium，critic §2 Medium(a) 冷路径实验端点契约未落实；此时仅评审未执行方案，不改变生产热路径。必须在实验首调用前解决，否则新结果实际仍来自旧服务。
- **label**: suggestion (blocking)
- **location**: 原 `design.md` Strategy and Cost；`scripts/acceptance_runtime.py:103–140`、`utils/env_utils.py` 的 OPENAI_BASE_URL 常量、`models/llm_models.py:26–35,69–79`。
- **symptom**: 原设计要求 configure完成后、首次LLM导入前才改环境。configure本身导入业务模块及env_utils，后者已将127端点读成模块常量；LLMConfig再取该常量，因此事后os.environ修改不能保证请求进入::1。
- **impact**: 可能用0.24.0继续跑全部162槽，却把数据标成0.31.2，浪费调用并使目标缺陷无法验证；也不满足独立服务资源互斥的实际路由前提。
- **root_cause**: 把LLM第一次构造与配置第一次导入混为一谈。
- **recommendation**: 按已接受替代，临时runner只允许固定127/::1两个完整URL，parent在任何业务导入前放入隔离env；IPv6使用现有configure(local_required=False)，保留dotenv/fresh/path检查，127保持原True。NLI不消费embedding，环境仍local；构造配置及每次完整wire目的地均须与所选URL一致。禁止production module monkeypatch或宽泛远端输入。
- **verification**: 临时HTTP mock红绿证明所选IPv6确在LLMConfig和实际请求中出现，127路径不变，schema/none/4096/claims/context/缓存规则不变；错误目的地在发送前阻止。无真实模型验证调用。
- **status**: accepted-by-defender（defended-with-alternative）；root已将等价替代落入design Strategy及Review Repairs，critic独立复读通过，独立defender已明确接受此替代，实施wire验证仍为原任务。

### F-02 — Sharing the model directory needs an actual read-only boundary

- **id**: F-02
- **severity**: Medium，critic §2 Medium(a) 冷路径部署边界欠定义；针对已查到的真实启动写路径，而非假设风险。修订前不得启动候选服务。
- **label**: suggestion (blocking)
- **location**: 原 `design.md` Strategy and Cost；官方 v0.31.2 `server/routes.go:1822–1845`，`envconfig/config.go:211–212`。
- **symptom**: 仅声明不pull/create/delete仍不能保证只读。Serve启动会先fixBlobs，并在未设置NOPRUNE时执行PruneLayers和PruneDirectory。现有outsiderzz身份也无法遍历原模型目录，启动身份/模型可读方式原来尚未落实。
- **impact**: 直接以拥有写权限的服务身份复用旧树时，启动维护可能修改共享模型存储；这违反“原系统保持、实验可撤回”承诺。直接以当前用户启动则会失败。
- **root_cause**: 把没有显式模型写API调用等同于服务启动没有写入。
- **recommendation**: 已接受的最小方案为将原models bind到实验models-ro并remount bind,ro，候选以现有ollama用户运行，显式OLLAMA_MODELS指该挂载且OLLAMA_NOPRUNE=1、OLLAMA_NO_CLOUD=1；不复制权重、不改旧树权限、不root裸启服务。若版本需要写迁移则退出。回滚只终止指定新PID，待runner结束后卸载该实验挂载。
- **verification**: 启动前记录精确挂载目标及ro属性、进程身份和loopback监听；这些是原边界的直接证据，不增加哈希/签名或内容对账门禁。无需对旧树做写入探测；启动需要迁移时不能放宽只读。依据 [Serve源码](https://raw.githubusercontent.com/ollama/ollama/v0.31.2/server/routes.go) 与 [NOPRUNE定义](https://raw.githubusercontent.com/ollama/ollama/v0.31.2/envconfig/config.go)。
- **status**: accepted-by-defender；root已将只读挂载、服务身份、NOPRUNE及退出/卸载落入design Strategy及Review Repairs，critic接受且独立复读通过。

## Cost, Budget and Resource Review

| Boundary | Review |
|---|---|
| Fixed binary | 固定官方v0.31.2 amd64资产、实验目录、无远程安装脚本、不覆盖/usr/local，满足有限验证范围；下载/磁盘/准备时间单列。 |
| Original budget | API请求继续T0/4096/none/60s/retry1、并发1、batch1；源码修复恢复同一请求格式约束，不授权第二次自由文本补救。 |
| GPU mutual exclusion | 修订已明确正式首槽前查看旧驻留，存在则native空请求keep_alive=0无推理卸载并确认释放；整轮不向旧服务发推理。比首次OOM后才卸载更符合原REQ-002。 |
| Cold first slot | 新服务0warmup会包含首槽加载成本，应完整保留；不能事后把慢首槽删为预热。CUDA全层加载与无CPU回退按原设计记录，不改变timeout或补发成功槽。 |
| Isolation / rollback | 新服务只监听[::1]:11434、旧127服务不改配置/停启，退出指定进程并卸载独立只读挂载即可撤回。共享权重无复制成本，也不触及原持久化数据迁移。 |
| Comparison | 只能在0.31.2同轮P0/P1比较组合效果；升级包含其他引擎变化，不能把跨0.24/0.31.2时延或质量差异全归于一个PR。 |
| Gate | P1仍需81/81严格格式与可用覆盖、78/78事实及全文理由、逐项不退步。原27为已暴露回归，不称盲留出；通过后才另冻新QA36。 |

## STRIDE and Scope

- Spoofing / tampering：固定完整loopback URL、构造值及wire目的地对应，模型原权重与资料契约不改；只读挂载落实共享数据边界。
- Repudiation：新运行身份、原始响应、所有物理尝试/失败、加载状态与资源操作保留，旧失败不被新结果覆盖。
- Information disclosure：仅合成公开资料、loopback、NO_CLOUD，不改应用认证或生产外发路径。
- Denial of service：首槽前释放旧驻留，formal期间无其他模型负载；失败保留原槽而非追加推理。固定PID和挂载回滚不作用于旧服务。
- Elevation of privilege：sudo仅完成只读挂载及降权启动；候选服务自身不是root，原目录权限不放宽。

本次没有提出全局依赖升级、通用服务管理框架、额外模型预检、完整矩阵重跑或新增模型副本。修订后的两个Medium均已解决，现无设计阻断；实现和真实门槛必须继续按原任务完成。

## Preparation Amendment — Isolated Loopback Namespace

**Review date**: 2026-10-29；独立critic只读准备证据及主Agent提出的最小替代，未启动服务/namespace或调用模型。

已独立读取 `runtime-ollama-v0.31.2/server.log`：首次私有home路径遍历被拒，转专用/tmp只读挂载后，候选又因`listen tcp [::1]:11434: bind: address already in use`退出。`health-before-inference.json` 的127与::1两端均为 **0.24.0**、models为空；因此该健康回应属于旧服务，不能视为候选0.31.2已成功，亦没有本轮推理结果。原失败记录必须保留。

**接受专用Linux network namespace的最小替代**：namespace只启用lo，新候选和全部实验worker/健康读取均经同一`ip netns exec`路径运行，内部恢复原`127.0.0.1:11434/v1`，继续使用原`configure(local_required=True)`。这解决已复现的宿主通配11434占用，同时保留现有本地识别与预算策略，不需应用新增端口例外；IPv6临时probe变更可撤回，历史失败与红绿记录保留。

该替代沿用两个只读bind、候选ollama身份、worker原用户身份、NO_CLOUD/NOPRUNE，不改宿主旧服务或模型树。namespace只有网络隔离，**不隔离GPU/显存**；原首槽前宿主旧模型无推理卸载、formal期间无其他模型负载仍有效。健康版本与worker实际服务身份都须从同一namespace观察，若创建/启动失败不得落回宿主执行。

回滚先结束本次候选/runner/worker，随后删除专用namespace并卸载本次两个只读挂载；只删除namespace名称不会终止仍持有它的进程，因此不能以此代替进程退出。只操作本次记录的PID/namespace/挂载，不停启旧service。

此为对已复现准备问题的可撤销修订，额外成本只有namespace建立和记录；没有新模型调用、预热、单位/格式/语义门槛或全局升级。允许按该修订更新设计并继续准备；正式162仍需原启动身份/版本/原输入预算及实施首调用条件满足，不能将这次准备成功预先算作真实效果。

### Namespace Design Confirmation — 2026-10-29

已独立复读最终requirements REQ-002及design Strategy/Validation/Rollback/Preparation Record：专用`rag-contract-0312-20261029`仅lo；候选、controller/worker和健康读取同处其中；恢复原127与configure(True)；版本不符/准备失败不回宿主；两处只读bind及GPU互斥保留；回滚先结束本次进程、确认无驻留后再删namespace和卸载挂载。上述已与本critic接受的替代一致，无新增设计阻断。

原F-01的IPv6早期env替代保留为历史，当前有效路线由namespace隔离且沿原127实现，不再需要该IPv6分支。未进行额外模型/测试调用；候选真正可用及正式162的质量结论仍须由隔离环境实际记录支持。

### Frozen Protocol Check — 2026-10-29

独立只读比较本目录 `validation/nli-protocol-v1.json` 与原 grounding-entail-contract 协议：27个完整case对象、arms、schedule、adjudication、metrics_and_gate、raw_format_adjudication、required_observations及其余输入/预算均一致。变化仅为protocol_id、冻结时间/日期，以及固定0.31.2、专用namespace、原127端点、原qwen3.5:9b、0warmup的runtime说明。没有更换题目、放宽门槛、丢弃原失败槽或增加调用。

未发现新增协议阻断；同一namespace版本核实、旧驻留卸载和GPU互斥仍沿已批准设计。当前主线完整矩阵出现失败、尚在定位，正式首调用继续等待原矩阵门禁与稳定版本冻结，不能用本次协议核对替代。此轮未运行测试、模型或性能测量，也未预授新162、QA或默认迁移资格。
