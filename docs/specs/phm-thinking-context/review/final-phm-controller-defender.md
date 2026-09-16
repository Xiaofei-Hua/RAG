# Defender Report — Final PHM Runtime Controller

**Review date**: 2026-09-16

**Scope**: `tests/integration/_phm_final_live.py` 对 `final-phm-runtime.md` 的实施、既有self-test记录及必要的原版Java接口契约。独立静态核验后与critic对齐发现编号；本defender未运行测试、模型、服务或下载，只新增本报告。

## Initial Disposition

初审 **Critical 0；F-06/F-07/F-08/F-09相关High边界尚未闭合，暂不准入正式九案**。设计选用冷控制器的替代仍合理，问题在当前实现不足以兑现该替代。主任务已收到具体位置与最小修订建议；代码正在并行修订，本节不为后续未读回版本提供准入。

主任务初始控制器登记为 `cc8b94535c49dbd2134145f7a60db505f19a554098faebae5dd53f490ba4f91b`；审查期间观察到后续文件SHA `d7536bd5d4f107f9d4e2fd99d76b4144c389eca9e8fbe8d15e77e473a47d35f9`。以下位置按初审函数/控制流定位，不把不同版本混称为单一冻结运行。

## Five-step Adjudication

| Finding | Severity | Decision | Required implementation closure |
|---|---|---|---|
| F-06 | High | accepted | 执行前对预先冻结的控制器、selection、源码、tokenizer、全部case/manifest与配置逐项核SHA；运行时现算登记不能代替对照。 |
| F-07 | High | accepted | 固定实际模型load及RAG资源身份，卸载/删除前复核；采样首尾/失败原件与有效成绩闭环；Web实际网关配置对齐。 |
| F-08 | High | accepted | 精确区分已完成、已派发但失败/未知、未派发；provider完整原件和终态核对后才能续案/清理。 |
| F-09 | High | accepted | 业务键不存在须有明确成功的只读证据；拒绝将HTTP错误或空降级当成数据库空态。 |

### F-06 — Frozen Input Guard

1. **Fact**：`schedule_gate`只比较当前case与当前manifest；`registration`现算源码SHA，`execute`随后写登记，没有读取预先冻结清单或校验已选selection SHA。
2. **Reachability**：源码或case连同其manifest改变后，现算登记仍接受，无法证明执行的是获准候选与语料。
3. **Cost / impact**：影响留出协议有效性，High；复用原生控制器的前置冻结门禁成本有限。
4. **Scope**：属于已审固定协议不变量，不需改评分或生产功能。
5. **Alternative**：执行任何服务启动/入库之前先验证必需清单与SHA，再记录运行状态。self-test必须包含冻结项缺失和改变后无外部动作的负控。接受修订，未提前确认已落实。

### F-07 — Ownership, Shared Sampling and Bundle

1. **Fact**：初审`load_gate`每次重新捕获runner，却未与预热时固定的runner比较；`cleanup`先停止RAG等组件，然后仅按alias名称卸载/删除，缺少当前daemon/runner/digest复核。算法实例也仅按ID DELETE。`ollama_owner`只检查version，base/alias show只保存而未验证冻结二进制、权重与模板语义。
2. **Reachability**：同daemon下runner被替换，或清理前相同alias/实例ID已由另一加载占用，仍可能通过现有检查并被停止。另`render_bundle`将Web的PHM目标默认设为8001，而控制器实际gateway为18080，初稿未覆盖web.env，真实业务工具会走错目标。
3. **Cost / impact**：误归属/误清理及错误运行配置为High；固定预热身份、分离不依赖已停RAG的模型清理核验、逐实例owner验证和冷bundle显式配置即可缓解。
4. **Scope**：完全属于本轮自有资源生命周期与共享实测，不要求修改外部组件。
5. **Alternative**：复核当前boot、daemon、固定runner完整身份/权重、alias digest后才允许卸载/删除；实际实例路由与进程同样须在破坏操作前核验。明确Web指向18080并验证生效。模型层/binary/template必须与已冻结来源比较，不能只把当场观察值登记为真值。

采样还有同项实施边界：`Sampler.finish`先调用sample_gate，`run_matrix`随后才保存，故失败样本会丢失；run_case抛异常时没有finally停止并归档独立采样器。sample_gate只查相邻间隔，未绑定实际案首尾。应先无条件保存样本、异常与起止时间，再判门禁；异常退出也停止并归档。若runner原件已为score=1但外部守卫失败，保留该原件，同时生成本案measurement不可信、effective_score=null的控制器裁决，固定九案汇总不得继续采纳原1分。

### F-08 — Progress and Complete Evidence

1. **Fact**：`execute`的completed只在run_matrix完整返回后赋值；中途异常时外层仍为空，随后把所有九案列为not_executed。run_matrix虽逐案保存partial，但异常分支未使用它。
2. **Reachability**：第一案完成、第二案失败即可触发；已经暴露的第一/第二案被误标未派发，损害后续恢复与固定分母解释。
3. **Cost / impact**：High；使用共享进度或每次派发前后持久事件即可修复，不需重跑模型。
4. **Scope**：属于F-08的整案终态和未执行清单，不是可忽略的日志美化。
5. **Alternative**：在调用run_case前登记attempted，成功后登记completed；外层异常读取该进度，分别保存已完成、已派发但失败/未知、真正未派发。禁止把本案已有raw改写为“未执行”。

provider目录全集及三轮probe/business完成检查是正确方向，abort=true不能单独过case_gate也已体现；但初始self-test只覆盖缺record，不足以证明动态晚到目录、原流/哈希损坏及实际清理路径。最终实施复核需覆盖完整原件与终态，不能只信record中的completed标志。

### F-09 — Database Absence Must Be Proven

1. **Fact**：初审precheck将plane任意HTTP>=400视作不存在；原版`AircraftController.java:104–115`的真实不存在是特定400错误，500为查询异常。控制器检查`csv_synthetic_41`字符串，而`CsvController.java:199–212`输出deviceName时删除一个`csv_`前缀，且异常分支同样返回200空数组。
2. **Reachability**：已有目标表的正常列表可能只包含synthetic_41而被漏判；SQL异常或plane查询500也可被误当空态，随后开始写入。
3. **Cost / impact**：可能污染已有业务数据，High；已有DM只读SQL及精确HTTP契约可提供有限替代。
4. **Scope**：属于协议要求的三seed全键预检，必须在第一条写入前落实。
5. **Alternative**：核明确的plane不存在响应，规范化表名/业务ID，并通过已核验容器上的只读SQL确认目标表、元数据和关联业务键均不存在；SQL或接口错误立即停止，不能接受空降级。三seed先全部预查，再各调用seed_case一次；部分成功不整批重试。

## Existing Self-test Evidence and Next Review

已读 `phm-controller-self-test.log`，SHA独立核对为 `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a`，内容为self-test通过。初版测试包含采样纯gate、case完成/abort负控及provider缺record；它没有覆盖上述实际所有权清理、外部冻结、入库降级及中途进度路径，不能据此宣称这些边界已验证。

下一次仅需对修订差量、明确的新控制器SHA/冻结清单和新增密封证据读回；本报告不要求重新评审全部历史。未知终态必须继续保留服务和证据；已知质量0分允许作为结果，不能通过修改题目、预算或评分取得通过。

## Final Revision Admission

2026-09-16：独立完成上述修订及最后删除守卫的只读复核，**剩余 Critical 0、High 0，允许按冻结清单进入九案执行**。本节取代初审的准入结论，保留初审与中间版本历史；实施接受不等于实际九案通过，亦不提前将 findings 标为 `closed`。

| Frozen object | Independently checked SHA-256 |
|---|---|
| `tests/integration/_phm_final_live.py` | `cc7f8d87c6092cec3c35a3f9150abe79e72e2bd47957732c5f8ed5edad94a72d` |
| `final-holdout-v1/phm-execution-admission.json` | `5d5b27d848b0e278a57e436fd42dee14f149c9e8dcd0d824a4a8f1afdab8174e` |

准入清单包含617项，控制器条目与上表一致；外部 frontend/Entity 分别登记 `e9e2ca6c478a00f1104f5d1375abfb741d92fb05` / `d6f2595ce8a318c628211380efb7ff4dd7cf9bac`。入口要求两仓库HEAD及干净状态匹配。本defender未重新读取大权重和OpenCode大二进制，不把清单计数或日志读回称为独立重哈全部617项；正式入口仍须逐项执行冻结门禁。

### Final Five-step Adjudication

以下位置均指最终控制器。初审F-07中的Web配置问题现按critic正式编号单列F-10。

| Finding | Fact and reachable failure | Cost and scope | Implemented alternative and decision |
|---|---|---|---|
| F-06 / High | 初稿现算登记不能阻止输入被替换；该反例成立。现 `admission_gate:194` / `execute:1541` 在副作用前核外部给定的清单SHA、必需项、逐文件SHA与外仓身份。 | 冻结失效影响High；前置守卫成本有限，属于本轮留出协议。 | **accepted**：冻结对照替代运行时自证；不能以重新登记变动后的文件绕过本次准入。 |
| F-07 / High | 初稿可接受替换runner或同名alias，并丢失失败采样；均可触发。现 `load_gate:947` 固定预热load及共享RAG GPU PID，`sample_gate:1200` 与 `run_matrix:1302` 先存原样本再核首尾、缺测及间隔，失败裁决为有效分数null。 | 误清理和错误共享测量影响High；只补冷控制器身份/采样守卫，成本适当且在范围内。 | **accepted**：卸载前固定load、删除前再次核daemon与alias，实例/进程组/容器分别核身份及退出；原result不改，独立有效成绩不沿用失效的1分。最后删除窗口见下段。 |
| F-08 / High | 初稿中途异常丢失已完成清单、仅局部provider记录不足以证明终态；可直接影响后续恢复。现 `run_matrix:1302` 共享并逐次保存attempted/completed；`provider_gate:1217` / `case_gate:1280` 核三轮完成、原始流、SHA、session、usage和目录全集，idle后再核稳定。 | 固定分母与是否仍在执行属于High；保存进度和完整证据校验不需改模型/评分。 | **accepted**：已完成、已尝试但未获终态、未派发分别保留；abort确认不能替代completed，未知停止且不自动清理。 |
| F-09 / High | plane错误/CSV空降级可冒充空业务键，初稿反例成立。现 `precheck_database:555` 仅接受精确不存在契约、规范化一次表前缀，并调用 `dm_empty_probe:501` 核实际DM业务键、元数据和表全空。 | 误入库影响High；已有只读SQL是有限成本且范围内的替代。 | **accepted**：接口或SQL未知即停止；先查全部三seed，再每seed调用一次既有入库，保留部分成功而不整批重试。 |
| F-10 / High | 旧默认8001与实际18080不同，正常路径可触发错误代理。现 `create_bundle_and_alias:717` 明确覆盖并核配置，`web_route_gate:884` 在正式派发前比较Web与Java/manager原上游只读响应。 | 影响真实链可达性，修复限于冷bundle配置，成本低且范围内。 | **accepted**：显式实际目标加只读正控解决；不修改外部Web源码，不以RAG自身健康代替业务路由证据。 |

### Final F-07 Deletion Guard

中间 `918c9122…` 版本在卸载后的等待期与alias DELETE之间仍缺身份复核，且未知ps可能被当作空态；本defender已独立指出并要求最小修订。最终 `parse_ollama_models:636` 拒绝缺键、null或非对象库存；`cleanup:1421` 在DELETE前调用 `alias_delete_gate:1057` / `validate_alias_delete_state:1030`，重新比较boot、daemon PID/start/argv、unit文件与二进制SHA、严格空驻留，以及唯一目标alias的创建digest。任何未知或变化均在DELETE前停止。这一实现解决最后一个High，不要求停止系统daemon。

当前self-test的新增段包含库存缺键/null/非对象负控、删除状态正控，以及boot、process、binary、非空驻留和alias digest替换负控；静态确认cleanup在守卫返回前没有DELETE。此证据是密封判定函数及其接入，不冒称真实服务替换或所有失败路径均已实机执行。systemd daemon的cwd字段明确为unit默认工作目录推断，未将它记作读取受限的 `/proc/.../cwd` 实测值。

### Evidence and Runtime Limits

以下文件均位于 `data/phm_system_eval/thinking-context-v1/final-holdout-v1/`，已独立读回内容及SHA，未重跑命令：

| Evidence | Observed result | SHA-256 |
|---|---|---|
| `phm-controller-ruff-v3.log` | check与format-check通过 | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v3.log` | self-test passed | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v2.log` | 准入正控及四个密封负控通过 | `d43d10e9198a95a28d90fd8987e26db536d33f268695a13247c48433802d2dc0` |
| `phm-controller-readonly-preflight-v2.log` | 只读预检通过 | `cdbda1c2f83229d2a59282b514e74965470dfc4c481a25868a493d1d5fd52e7e` |

日志的一行通过不能扩大为实际九案、共享GPU或最终资源清理已成功。每案仍须通过当前身份、资源、原始provider与session终态门禁；unknown保留现场，质量0分仍可作为已完成结果。完整九案分母、报告8/9、真实链9/9、末轮事实25/27及每轮180秒均未放宽。提交与tracking四列闭环、实际执行证据由主任务后续补齐。

本轮仅追加本报告，未修改控制器、准入清单、原始数据或外部仓库，未运行测试、模型、服务或下载。现停止读写。

## Setup-only Recovery and Isolated Runtime Admission

2026-09-16：首次setup失败后的有限差量复核，**新增 Critical 0、High 0；接受隔离运行目录替代，允许按新冻结清单重新执行setup**。此前F-06至F-10的实施裁决保留，最终运行绑定更新如下；原失败不计为已执行质量案，也不删除或改写。

| Object | Independently checked SHA-256 |
|---|---|
| Controller | `b6c2d3ccbed2b1a6ebae095c04604dc1ee8e0cb65c969ead203b5d199c4072a1` |
| `phm-execution-admission.json` | `065b788711eb399e18b3ab9ece68997aa72fc815f4873c7a6feffcf7b0d03d92` |
| `phm-execution-attempt-1-setup-failed/setup-failure-recovery.json` | `4f5ab0773b274614c9b70c8cd435ad86a42f1ba3bff28f3f9f91106d67268ad5` |
| `phm-controller-attempt-1-setup-failed.log` | `0a0f8334908131ab50ac238cac562ad4cc56b045ea32f8bd297ef096f139261d` |

五步裁决：

1. **Fact**：原manager日志记录创建子进程时的 `FileNotFoundError`，入口模板使用裸 `uvicorn`；原版 `openarch_algo/config.py:5–13` 又以cwd解析instances/logs/datas等路径。直接复用有历史状态的源码目录确实不等于全新运行环境。
2. **Reachability**：本次实例创建POST实际返回500，留下唯一 `syn-analysis-0041` STOP实例及其模板；`attempt-ledger.json` 的attempted/completed均为空，错误发生在 `seed_database`、alias创建及预热之前。原失败文件列九案全部未派发，与执行顺序一致。
3. **Cost / impact**：启动失败及旧状态干扰可使正式执行不可用；复制小规模冻结源码并固定子进程PATH成本有限，不应借此修改原版算法或评分。
4. **Scope**：属于既有F-06冻结来源及F-07自有运行环境边界；九案、原文、候选、时限、评分与所有权门禁均无需改变。
5. **Alternative**：**defended-with-alternative**。`upstream_source_files:357` / `prepare_upstream_runtime:370` 将冻结源码复制到 `RUN/upstream-runtime`，排除顶层instances/logs/datas及各层 `__pycache__`，新建空运行目录并逐文件比较源/副本SHA。`start_upstream:402` 使用该cwd，manager PATH前置固定 `.venv/bin`；启动后要求实例列表严格为空、gateway规则严格等于两条static。`execute:1597` 在该门禁完成后才创建实例、预检/写DB、创建alias或加载模型。有限替代已落实，无需为原版组件开发功能。

准入清单现为642项。本次独立重哈其中全部162份纳入复制的UPSTREAM文件，与登记逐项一致，未发现符号链接；仅排除上述运行目录，不修改算法源码。自检新增合成旧状态目录覆盖，实际源码副本日志另记162文件通过；这不代表新manager/算法服务已实机启动成功，启动后空态门禁仍须执行。

恢复证据中精确删除STOP实例及其模板，原manager日志两条对应DELETE均200并终止PID41125；gateway日志删除对应route并终止server PID41119，其已登记父进程为41109。recovery保存实例/模板/route不存在及18000、18080关闭的后验记录。本defender仅读归档，不声称重新查询了现场进程或端口；也未把该记录扩大为其他旧资源均已清理。

| Read-back evidence | SHA-256 |
|---|---|
| `phm-controller-ruff-v4.log`：check/format通过 | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v4.log`：当前self-test通过 | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v3.log`：正控及四个密封负控通过 | `fb3bfc2c49d49710464dea9cfac31bdfa2829d6396f152a633be7b22513b9a27` |
| `phm-controller-upstream-isolation-test.log`：实际冻结源码副本162文件通过 | `2a12f2107e5433bbd81c548c3a3164991c4cc4169a5918c51a0963daaba61aeb` |
| `phm-controller-readonly-preflight-v3.log`：恢复及新轮只读预检通过 | `1f2354f7d7e427dadc025ff80b233ee08b50571c23c328a1b01d4dde90aefb16` |

以上均为已有日志读回；没有重跑测试、服务或模型。实际九案及新一轮清理仍待执行，0案setup失败不产生模型分数，不改变固定九案分母。仅追加本文件，现停止读写。

## Attempt-2 Recovery and Attempt-3 Admission

2026-09-16：完成第二次setup失败、恢复记录及三处最小修订的独立只读复核。**F-07新增清理后验缺口已接受并修复，当前剩余 Critical 0、High 0；允许按最终冻结版本进行第三次setup。** 此结论仍不提前认证九案结果或最终清理。

| Object | Independently checked SHA-256 |
|---|---|
| Attempt-2 recovery | `885e1502d45b7d1bdc1442f5b19685164f88d49dba618c57f7fe1ea835b909d0` |
| Attempt-2 controller failure log | `397b878d899aebe84c58221d392a6b344d40587d7f4650046862dac7d0c51212` |
| Final controller | `2ff12e95fa81b52004c686403a20b634683cba69bd0f42cc7f0653a2a1e2ce31` |
| Final admission | `b2c7a6f8fdc5a80d6a5282dc2573691397f54fd167b411ea704eef53850f7412` |
| Runtime protocol | `d6507b91534982e95ede57878e013bfd6dee724665a5341f1471a02b74884d72` |

**Exposure and recovery.** Attempt-2的ledger仍为attempted/completed均空，controller-error明确列九案未派发，异常位于alias身份校验、早于组件启动和预热；归档中没有case/provider/recorder目录。与attempt-1不同，本次已经写入三套DB夹具、启动三个算法实例并创建alias，不能表述为零副作用。生成Modelfile与恢复保存的实际参数均包含 `num_predict=8192`，故旧expected map漏此项导致拒绝有明确证据。

恢复记录保留中途严格断言停止及目录归档后的路径重新绑定，而非伪装为一次无异常清理。三seed的aircraft/table及sortie/item 7、8、9与各自binding文件一致；恢复后保存API空态和DM只读结果0。三个实例的PID/start/argv、端口、源码SHA与原owner逐项一致，记录实例/模板不存在、进程消失及端口关闭。manager/gateway的归档cwd变化有单独说明，其PID/start/argv保持原登记；原日志有精确DELETE和关闭终态。末态保存alias不存在、Ollama空驻留及五个本轮端口关闭；DM/IoTDB/Java容器保留运行。上述是归档证据核对，没有重新查询现场或执行清理。

### Five-step Delta Decision

1. **Fact**：expected map漏8192属于控制器误拒绝；实例owner可能在动态规则仍为占位端口时过早保存；原版 `openarch_algo/asgi.py:204–211` 的模板列表实际含字符串ID。三项均由原文或接口源码支持。
2. **Reachability**：前两项已分别在setup和恢复中触发。初次送审 `d04728a4…` 的 `entity_ids` 又直接忽略字符串，实际 `['phm-final-stat-0041']` 会变空集合，使清理后验失真；本defender立即通知主任务，不认可该中间版本的第三次setup准入。
3. **Cost / impact**：setup误拒绝会留下需恢复的副作用；模板存在被误判消失影响F-07清理证明。修订只涉及固定参数、等待条件和列表解析，成本低于其影响，应接受。
4. **Scope**：均属于冷控制器实施与原接口契约，不要求改变算法、生产RAG、模型候选或评分；属于既有F-07的身份及清理边界。
5. **Alternative**：**accepted，修订已落实**。最终参数map精确纳入8192，仍拒绝其他不一致；`create_instances:469` 等待唯一监听端口和manager模板的动态rewrite_host一致后才保存owner；`entity_ids:736` 保留非空字符串（仅去一次`.json`）和非空dict.id，拒绝未知项，再用于cleanup的存在性检查。原先忽略字符串的替代被撤回，没有通过放宽后验取得准入。

当前self-test包含混合字符串/字典正控，以及 `[None]`、`['']`、`[{}]`、`[{'id':''}]` 拒绝控制；参数解析正控包含8192。独立读回如下日志及SHA，没有重跑测试，也不把一行self-test通过扩大为全部真实恢复过程的自动回归。

| Read-back evidence | SHA-256 |
|---|---|
| `phm-controller-ruff-v6.log` | `989f3a37909cae8cb237e7891db6c3724c6357cf06c64f1670bd6ef15edbe533` |
| `phm-controller-self-test-v6.log` | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v5.log` | `770dddf62e3b364bc2f08c24479bb7addf504a18ba58713936a74dd380891156` |
| `phm-controller-readonly-preflight-v7.log` | `e21509998ac4a28e52109316e46e3086cd0d5197094d29c59ec7cd4108dd6d1f` |

最终642项清单与attempt-2登记比较，只有控制器和runtime协议文档的SHA变化；题目、评分和其余登记文件未变。仍为三seed×三长度九案、报告8/9、真实链9/9、末轮事实25/27、余量768MiB及每轮180秒。两次零案setup失败均保留且不计模型分数；第三次仍须重新通过当前运行门禁，提交/tracking及实际九案不得提前标closed。仅追加本文件，现停止读写。

### Final Attempt-3 Binding

独立读回最终控制器，删除唯一新增行 `assert "phm-final-stat-0041" in entity_ids(["phm-final-stat-0041"])` 后，字节SHA恰为已审 `2ff12e95fa81b52004c686403a20b634683cba69bd0f42cc7f0653a2a1e2ce31`；确认只新增显式目标字符串识别断言，无执行逻辑或生产代码变化。**F-07修订接受，剩余Critical/High仍为0，第三次setup准入继续有效。** 642项清单中的控制器绑定与以下最终身份一致。

| Final object | Independently checked SHA-256 |
|---|---|
| Controller | `ef83edc1aac12747deb3ed7808a28fb3ad8fe48c72f7a39c64b74389c5ca355f` |
| Admission | `e6e0a375c869733cd0383a2c4601b8564f1636de16df8f5f4b588c5aa8af5d9e` |
| `phm-controller-ruff-v7.log` | `989f3a37909cae8cb237e7891db6c3724c6357cf06c64f1670bd6ef15edbe533` |
| `phm-controller-self-test-v7.log` | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v6.log` | `93b1bfc2de36ced86e0ac532b7e15194e2260a4e56cff2b89ef5e619fa98f61b` |
| `phm-controller-readonly-preflight-v8.log` | `1dbf8cf382f6812349783ec9e87f1672c9ad5c7e6a8371d4ba87e8f981c5d37f` |
| `setup-failure-recovery-continuation.json` | `16ec22f2b5c9277397fab352ad0f14aa7a9b2f0b4d6578ef392b6aa4f5bda555` |

continuation说明明确为 `operator_reconstruction` 且 `raw_stderr_preserved=false`：两次恢复helper的原始stderr未落盘，上节的中止过程只能按操作者重建及最终恢复记录理解，不能称为已独立核验原始traceback。权威末态仍引用SHA为 `885e1502…` 的原恢复记录，不改写它。日志仅作只读核对，未重跑测试或服务；实际九案、提交和tracking仍待闭环。现停止所有读写。

## Attempt-3 Recovery and Attempt-4 Node Runtime Admission

2026-09-16：本次只读差量核验 **新增 Critical 0、High 0；接受固定本地Node/npm的环境修订，可按以下冻结身份进行第四次setup**。前三次零案失败保留，不计模型分数；实际九案仍未获本报告认证。

| Object | Independently checked SHA-256 |
|---|---|
| Controller | `4a0eadd31acd1ac546e1fd0cbb7bd76dbd29e21493a5fbba677445de92ec13bf` |
| Admission | `bb4ff7625035fc02884d42bc073ced05548ed6ebdcc21a7b8bdf939473b81e68` |
| Runtime protocol | `250e26f0b472aaf6f4ced24671302307608de42b96e2eb934a1b2818b2ced738` |
| Attempt-3 failure log | `287fb1bab4e5e20ca452fa7b77c39d95281164eceffea537253b98161dc63f03` |
| `phm-recovery-attempt-3.log` | `16feb5f2736bb23f57b1db7294184f0ab3ae631ddaa8c671722cd44759b6b6e0` |
| Attempt-3 recovery record | `0cb0650b1268bc6045c53dc1d09f7b31da56ebc01788656f925a461fe5715472` |

第三次错误为Web启动 `npm` ENOENT。ledger的attempted/completed均空，controller-error列九案未派发；其已启动gateway/manager/entity/rag，且已创建alias、三实例和DB夹具，不能称为零副作用。恢复日志记录一次成功及16事件，引用的恢复SHA一致。独立核对四个被停止服务与原owner相等，三实例before.owner的boot/PID/start/argv、端口与源码身份匹配，DB删除的sortie/item 10、11、12与三份binding对应。终态记录DB只读结果0、目标实例/模板及其进程端口不存在、alias不存在、Ollama空驻留和本轮服务端口关闭；DM/IoTDB/Java容器明确保留运行。以上仅核对归档，不声称重新查询了当前服务。

五步裁决：

1. **Fact**：原堆栈确在 `start_component(web)` 的裸npm执行处失败；现 `start_component:946` 为Web改用冻结绝对npm路径，并将固定Node目录置于PATH首位。
2. **Reachability**：非交互环境缺npm已实机触发。`node_runtime_gate:273` 先检查npm符号链接解析目标、Node/CLI内容SHA及固定版本，未知或不一致停止；无需依赖调用者是否已配置n的PATH。
3. **Cost / impact**：该环境缺口导致setup不可用及需恢复的副作用；复用现有本地运行时、三项外部冻结路径和有限启动改动成本适当，不需要下载或修改上游组件。
4. **Scope / secrets**：属于F-06运行时冻结与F-07环境身份边界。`configure_phm_component.py:258` 的build_launch仍先按allowlist筛选宿主环境；控制器 `process_env:266` 仅加入PATH、LANG、LC_ALL、HOME、TMPDIR、LD_LIBRARY_PATH，再由渲染环境覆盖。没有把整个 `os.environ` 直接交给子进程，也没有新增打印宿主环境值；RAG dotenv禁用及OpenCode隔离配置保持。此结论不扩大为审计所有宿主配置文件。
5. **Alternative**：**defended-with-alternative，实施已接受**。显式本地Node/npm加完整身份门禁替代不确定PATH；保留既有最小环境与渲染配置，不通过继承凭据或放宽服务/模型守卫解决启动失败。失败仍在正式派发前停住并保留已创建资源供精确恢复。

本defender实际读取并重哈Node二进制为 `b2959781cc5a74c357ffa02367efa8a0330cbb1c9cb347732fdfaaaca381cbcd`；npm入口解析到 `/home/outsiderzz/n/lib/node_modules/npm/bin/npm-cli.js`，入口与CLI内容均为 `8e5f6f3429f8cdbe693cdc29904e9d5a7b127a494bd15c804bd54c7403bfcbe7`，三项与准入一致。版本v24.16.0 / 11.13.0由当前门禁及已归档self-test支持，本defender未执行版本命令。清单645项与attempt-3登记相比仅新增三项运行时路径并改变控制器/runtime文档；题目、评分、参数及其他冻结项未改。

| Read-back evidence | SHA-256 |
|---|---|
| `phm-controller-ruff-v9.log` | `989f3a37909cae8cb237e7891db6c3724c6357cf06c64f1670bd6ef15edbe533` |
| `phm-controller-self-test-v9.log` | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v7.log` | `d0365e916d920f248ab82af74ec15bb8db4357ae825bb4756addcd4b5411cefc` |
| `phm-controller-readonly-preflight-v9.log` | `6971ad145d188d4fde5daa69fd302ff5266430a75974632dcd5d0c25add3d660` |

完整九案、报告8/9、链路9/9、末轮事实25/27、余量768MiB和每轮180秒均未放宽。第四次setup仍须重新通过实际门禁，不能从日志读回推断Web或九案已成功。本轮仅追加本报告，未运行测试、服务、模型或下载，现停止读写。

## Attempt-4 Recovery and Isolated RAG Admission

2026-09-16：独立复核第四次setup失败、精确恢复及RAG隔离差量后，**剩余 Critical 0、High 0；允许按最终冻结清单进行第五次setup**。接受专用运行目录的等价替代，不通过删除旧集合或放宽embedding指纹校验继续运行。正式九案仍待执行。

| Final object | Independently checked SHA-256 |
|---|---|
| Controller | `7739ff096a50a2cc0953863a1f231c835f267f016e17403c88b6c49db3fe2fb8` |
| Runtime protocol | `a8d6f04f1ba1cc1bf5aacbd1ed6c7437f3f6b737266bcaaa68dda6541a71b673` |
| Admission, 645 entries | `307b1913507a0de1cba2db2c65a51d9a7c2eeafeeafa81a5cd6ec78708d371d4` |

### Recovery Evidence

原RAG日志明确记录 `Collection embedding fingerprint is incompatible (model_mismatch)`；controller-error停在文档索引等待。ledger的attempted/completed均空，九案全部未派发，provider目录仅有recorder配置，没有请求记录。此为部署存储复用失败，不是模型质量0分。失败日志SHA为 `fce30b83a771ac65b4a56f58bde1f1b16d0d0f235bfa8aa9eee1a24743135ad9`；原恢复记录SHA为 `23460768326aba360f555265539584ccc0575f020935b9c307e959e764b55c96`，恢复日志为 `1ecb7bef2f17d2788996724c946ae4e3a2b63d19b391d86ff6bcb8926498377c`。

独立核对21事件中的八个服务owner、三实例before.owner与原登记一致，三seed DB绑定亦匹配；末态保存相应实例/模板/进程/端口退出、alias删除、Ollama空驻留及DM空业务键。三基础容器的ID、image、started_at及restart_count保持原身份并继续运行。没有将服务退出推断为模型质量通过。

旧文档补证来自删除前原始HTTP响应和停服后只读SQLite清单。独立比较确认：before的15条去掉唯一失败记录 `47c96519` 后，完整list与after的14条严格相等，14个唯一ID的全部字段一致。三份证据SHA分别为：

- `rag-documents-before-delete.json`：`8655ba81f124278796f1977bf118d63a7739556b4266513897f73b680ae11559`。
- `rag-documents-after-delete.json`：`5eb45ae732cd3bbf604bbc0612491ffcbcd3768f3d294efa04092df77f2ac322`。
- `rag-document-cleanup-verification.json`：`db3894d5610af83b29c0c814a1c6417121ae6f57e81d159dc008325460b2c2c1`。

这仅证明document registry条目保持，不能证明其他存储无副作用。critic补查确认Milvus失败前已写入本轮parent行，主任务随后另行精确处理。本defender以只读、immutable SQLite连接独立核对：备份 `b2de020a5747afbc96856cb0f566d02a75fb37443aa0a8be839195053d4bc19a` 中20行，仅移除 `parent_id=9af52c8fda5c3ca9` 与该次上传的完整source匹配的一行后，与after SHA `edde7a9d5b97b5a10523be0c5e49cd5ad04fb8798fa1448c1a7ff215b3378c60` 中19行逐字段完全相等。移除行与补证 `020ffbe1fec5d94c049188df6ca8e19884312db1f3a174d0b5b21d1879b342c0` 一致。该动作明确为post-recovery supplemental cleanup，原 `23460768…` 恢复记录未修改；不声称整个旧Milvus或全部数据库物理文件不变。

### Five-step Adjudication

1. **Fact**：旧控制器以仓库cwd启动RAG，文档和父存储的模块默认路径相对cwd，且旧Milvus/embedding registry已经存在。原失败及parent副作用均有实际记录，不能用健康200或文档清单代替存储隔离。
2. **Reachability**：第四次setup已触发旧fingerprint拒绝，新上传记录失败，parent行却先落盘。现 `start_component:946` 独占创建 `RUN/rag-runtime` 及data目录，已存在即拒绝；Milvus、embedding registry等绝对路径必须原先不存在，子进程cwd改为此新目录，`--project`及`--app-dir`仅指回冻结源码。
3. **Cost / impact**：复用旧状态可污染运行数据并使新链不可用，属既有F-07/F-09边界。独立目录和已有环境参数的有限适配成本适当，无需改生产存储代码或重建旧库。
4. **Scope**：核实 `resolve_milvus_uri` 消费 `MILVUS_DB_URI`，`documents/embedding_registry.py:39` 消费 `EMBEDDING_REGISTRY_DB`；graph、RAPTOR、visual、PDF assets、sessions亦有对应环境入口。documents/parent等相对路径随新cwd隔离，dotenv禁用和原配置保持。该变化不修改题目、工具事实或评分。
5. **Alternative**：**defended-with-alternative，实施已接受**。专用cwd加显式存储路径代替共享旧库；`start_components:1082` 在上传前要求空清单，`expected_rag_documents:1014` / `validate_rag_inventory:1031` / `seed_rag_and_prewarm:1401` 在加载正式LLM前核全部六份冻结文件名与SHA、唯一ID、indexed状态和正整数chunks，拒绝多余、缺失、失败或旧文档。随后真实检索正控仍必须通过，不能仅凭空目录或注册成功宣称检索可用。

同步复核uv父进程与GPU工作进程的区别：`load_gate:1213` 先核已登记RAG owner，再遍历其进程树，`unique_compute_process:1206` 要求恰好一个实际GPU compute进程；预热后保存其完整身份，后续与同一身份比较。零个、多个或被替换均停止，不能用uv包装PID冒充BGE驻留。该替代保留实际共享GPU证据要求，未降低资源门槛。

### Verification Limits

| Read-back evidence | SHA-256 |
|---|---|
| `phm-controller-ruff-v10.log` | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v10.log` | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v9.log` | `b1a5e20df85650cc4ff8197cb8bb0d3f2f5fc6f695445da475cca390131fcf7b` |
| `phm-controller-readonly-preflight-v12.log` | `32f6dcda5eddb171c8880fe2ddd1bb12ad1eea89a6f6c09ad7c1ba117217dd80` |

门禁自检含正确文档清单及额外/缺失/失败记录拒绝、GPU子进程唯一性正负控；日志由主任务执行，本defender只读回。preflight-v10误用直连路径得到404的失败日志 `9a989dc5e8a4bb979f8aaa6bec1e78ce9f515f302637c86f2785419515459473` 保留；v11修正调用路径通过，v12再核最终清单与parent补充清理，不把v10称作通过。

最终645项清单相对attempt-4仅控制器及runtime协议SHA改变。九案、原文、模型参数、报告8/9、链9/9、末轮事实25/27、余量768MiB及每轮180秒保持。实际新路径索引、共享驻留和九案结果仍须运行门禁确认；提交/tracking不得提前closed。本轮仅追加本报告，未运行测试、服务、模型或下载，未修改运行数据，现停止读写。

## Attempt-5 Recovery and Offline Local-model Admission

2026-09-16：独立复核结论为 **remaining Critical 0、High 0，允许按最终冻结版本执行attempt6 setup**。此前旧RAG持久化与parent残留问题按critic正式F-11接受既有隔离及精确恢复；本轮缺失本地模型路径问题按F-12裁决如下。实施接受不提前代表真实索引、九案或最终清理已通过。

| Final object | Independently checked SHA-256 |
|---|---|
| Controller | `14d4dad4905b27e1381cb201936c0ed5de815de1b6720df2d9da11f944daed46` |
| Runtime protocol | `0667b30e08fc3681004b0f96c8ae2ff4dbb8dddbcd9ee20acfeb4989244ecd1d` |
| Admission, 661 entries | `8dfe0f2654c095b16e49b7a0bd6ced530de5c6686ba18465315fe1cddcf17f01` |

此绑定取代初次送审 `a47df7de…` / `acb38cf4…`。最终 `NetworkSampler.start:1340` 使用首个实际snapshot的单调时间作为sampler_started_s，避免先记录时间、后采样造成必然误拒绝；当前self-test另含真实启动/停止采样器的本机检查。该自检由主任务执行，本defender只读源码及持久日志。

### Recovery Read-back

Attempt5 ledger仍为attempted/completed均空，九案未派发；provider只有recorder配置。隔离RAG目录保留一条processing、chunks=0的首文档，失败原件未改写成质量0分。恢复明确承认缺失路径回落Hub并打开外连，不能转述为该次离线成功。

独立核对八个服务owner及三个实例before.owner与原登记一致，三seed DB绑定对应本次16、17、18；RAG的信号过程明确为SIGTERM后SIGKILL，其余服务记录SIGTERM，均有关闭后验。隔离目录整体归档，共享documents.db与parent_store.db的当前物理SHA分别与恢复记录的 `a28bdc13e71c949c03e9c545f4c292ec935d7ce99abf762ce3e77fe9943ebad1`、`edde7a9d5b97b5a10523be0c5e49cd5ad04fb8798fa1448c1a7ff215b3378c60` 一致；不把此范围扩大为Hub缓存或所有宿主文件均未改变。三基础容器保持原ID/image/started_at/restart_count并继续运行。

恢复记录SHA为 `d223c055bc1817dd08ea7b7579346d6a0950d8e649a3817b18044d62822e6c4c`，恢复日志为 `b20337fbd24e7f62fec79b9b7a1c3dc90391cfa6c8952462f4170491d8b2c676`，失败日志为 `40b068237c3f0027a8569269f1845591101c3a97c4564f8936c6ba217b854797`。仅核归档与文件，不重新操作服务。

### F-12 — Five-step Decision

1. **Fact**：`utils/env_utils.py:150–155` 在配置目录不是有效缓存时以模型ID作为model_source；原集成checkout中预期本地目录不存在，实际Hub回落及首文档120秒未索引均已记录。缺失路径不能被当作已冻结本地模型。
2. **Reachability**：attempt5已触发，不是猜测。现 `local_model_gate:341` 核精确文件集合、目录和文件非symlink、非空；`create_bundle_and_alias` 传入现有绝对models_dir，并核渲染的embedding/reranker路径及四个离线/遥测变量。现有embedding与reranker加载器均优先消费有效本地目录。
3. **Cost / impact**：意外外连和部署不可用影响High；利用已存在16份文件、前置SHA及离线开关的成本适当，无需下载、复制权重、延长索引时限或改业务实现。
4. **Scope**：属于冻结部署来源及共享RAG实测边界，修订只在冷控制器及运行协议。BGE-M3 GPU与reranker CPU配置、Qwen候选、六份手册、九案顺序和评分不变。
5. **Alternative**：**defended-with-alternative，已落实**。复用 `/home/outsiderzz/Projects/RAG/models/local_models/` 的实际BGE-M3/reranker资产，绝对路径、HF/Transformers离线与过程网络观察共同替代缺失目录的Hub回落。任何文件缺失/变化、采样失败或观测到非loopback均阻止正式九案，不依赖清理后无连接来补证明。

本defender独立以流式SHA读取16文件，共4,583,514,020字节，全部与准入匹配且均非symlink。清单661项相对attempt5仅新增这16个外部路径，并改变控制器/runtime协议SHA；其余登记内容保持。控制器 `sha:124` 改用 `hashlib.file_digest`，避免把大权重整个读入内存；首行admission仍在副作用前核完整必需清单及逐文件SHA。实际新轮是否完成本地加载仍由六文档indexed、真实检索和GPU身份门禁证明，不能由文件存在直接推断。

### Network Evidence Boundary

`NetworkSampler:1290` 从已验证RAG owner的进程树采集inet远端，先保存首个snapshot、每0.25秒采样；`execute` 在六文档上传/索引及共享预热前启动，并在finally停止、保存原样本。`network_gate:1365` 在run_matrix之前拒绝异常、线程未停、缺首尾、少于两样本、超过2秒间隔或任一观测非loopback。seed/prewarm自身异常同样进入外层停止路径，不派发质量案。新增密封控制覆盖外连、AccessDenied、未停线程、单样本和长间隔。

这是索引与预热期间的高频过程观察，**不是网络防火墙**，不能证明采样间隔内没有短暂连接或证明每个网络包均被捕获，也不覆盖其启动前的全部服务初始化时间。离线配置及完整本地资产负责避免已复现的Hub回落；采样结果只支持其实际可观测范围。所谓fail closed指未通过时不能进入正式九案，不声称采样线程能即时撤销已经发出的网络请求。

| Final read-back evidence | SHA-256 |
|---|---|
| `phm-controller-ruff-v13.log` | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v13.log` | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v11.log` | `456f90a3fe604177db2a06da15e7c59657104d258d6e6a42fb9bc7b26e582bf7` |
| `phm-controller-readonly-preflight-v14.log` | `f3fb1f7cb8ed8091baf6918e3fc3e74155e93d7cca49b63597994b4047f7eb2b` |

已读回准入正控和缺失模型文件、错误模型SHA、错误外仓身份及错误清单SHA四负控记录，未重跑测试。原九案、报告8/9、链9/9、末轮事实25/27、GPU余量768MiB及每轮180秒保持；五次零案setup失败全部保留，实际执行与commit/tracking仍待闭环。本轮仅追加本报告，未启动服务/模型、未下载或修改原始数据，现停止读写。

## Attempt-6 Recovery and Thread-aware Runner Admission

2026-09-16：独立只读差量核验完成，**remaining Critical 0、High 0，准入attempt7 setup**。F-13 Medium（F-07归属门禁的正确性补充）裁决为 **accepted，实施修订已验证**；正式九案及commit/tracking仍待闭环。

| Final object | Independently checked SHA-256 |
|---|---|
| Controller | `f940c9a0d6cde26e3a1f0c351af2cc1bcba576cf7753a5c27b30e821d1c186d4` |
| Runtime protocol | `063fc1d0f5cf1f10c82f2325e00c58fbb0596c0e500146abfad03925a2e29291` |
| Admission, 661 entries | `be09cc86c0501361f1bd18710484d672c332be2c9d159339d2541197a45db859` |

五步裁决：

1. **Fact**：恢复事件 `runner-ownership-correction-for-recovery` 保存主线程children为空、全部直接子进程为 `[77367]`，runner argv使用冻结权重。仅读取leader线程children确实遗漏其他线程创建的直接子进程。
2. **Reachability**：原失败堆栈停在 `seed_rag_and_prewarm → load_gate`，ledger attempted/completed均空，九案全为not_executed，provider仅配置文件。实际后果是setup误拒绝，不是正式质量0分或越权清理。
3. **Cost / impact**：修正枚举来源及一条真实线程子进程回归成本小，能消除已触发的可用性错误，无需降低所有权门槛。
4. **Scope**：`tests/integration/_phm_final_live.py:1259–1273` 合并各线程children并去重排序；仅略过线程退出造成的FileNotFoundError，其他读取失败仍阻断。`load_gate:1416–1437` 和清理门禁仍要求唯一直接runner、完整身份、固定权重及65536实际驻留，没有接纳任意后代或外部GPU进程。
5. **Alternative**：接受完整直接子进程枚举，保留严格身份检查。`self_test:2154–2183` 用Event协调worker thread创建阻塞子进程，断言新枚举能发现，再finally释放回收；另覆盖重复PID去重。已读回通过日志，未重跑，也不将不存在的旧版红日志称为红绿证据。

恢复原件 `c09c576194ced3a86548e641de74f58652515f577a90198c79f89f7cfbba025e` 顶层discovery-runner说法属于早期、未验证且已被后续事件取代的猜测。恢复日志 `ed9d2bfc5faddf639cf9ba02459a77288758f75a980aaf17484a584ec47b8367` 保留两次身份断言停止及最后recovered；原失败日志 `04cb8a8ab4eef506c4a39de571f4983ceb6e9a6498c66c8fb8d37096253ec1be` 亦保留，不改写为首次恢复即成功。

独立核对八服务owner、三实例owner与原件一致，DB IDs19/20/21与三seed原绑定一致；恢复记录保存相应删除和进程/端口退出、目标DM空键、alias absent及模型空态。卸载前daemon与原模型登记相同，alias digest一致，stable_runner与归属更正事件相同。三基础容器完整后验与执行前登记相等并继续运行，隔离RAG目录保留。

六文档均indexed、chunks=1；92个网络样本error=null、线程已停、首尾覆盖，最大相邻间隔约0.262秒，未观察到非loopback远端。这仍是离散观测。RAG日志支持本地模型加载和检索HTTP 200；**shared-prewarm.json未写成，不能据此宣称检索内容门禁或完整共享GPU身份已有持久证明**。attempt7必须重新验证并保存这些证据。

| Read-back evidence | SHA-256 |
|---|---|
| `phm-controller-ruff-v14.log` | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v14.log` | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v12.log` | `04971ee6e8a362f2e26cf9325dc38770bfa79c43253751676691720d1c5c0f57` |
| `phm-controller-readonly-preflight-v15.log` | `fa8c322a195f84f88196e34db89f8970bd0954073c110fb7d2e42fe4e5f0fac8` |

清单与attempt6逐项比较仅controller/runtime两项SHA改变，其余659项及外仓登记保持。候选、九案顺序、评分、报告8/9、链9/9、末轮事实25/27、768MiB余量及每轮180秒未变。本轮仅追加此报告，未执行测试、服务、模型或下载，现停止读写。

## Attempt-7 Recovery and WSL GPU Evidence Alternative

2026-09-16：独立只读复核后，**remaining Critical 0、High 0，准入attempt8 setup**。F-07共享GPU归属边界的本次替代裁决为 **defended-with-alternative，实施已接受**；正式九案与提交闭环尚未完成。

| Final object | Independently checked SHA-256 |
|---|---|
| Controller | `e8969d20b53d1d194d774e63ecff43b64bdda3e90d5ad36d15af86203f7fb62c` |
| Runtime protocol | `7c58f6225e7416adccc5599e16f3bb1e1acdf2086841d9889138b2e86505e211` |
| Admission, 661 entries | `e9f073731e2d9d4fb348dff0f6447f41a033318373c3a74d0adbf4073f45ca9c` |

五步裁决：

1. **Fact**：原堆栈明确为 `int('[N/A]')` 失败。恢复事件保存RAG PID82335、GPU UUID、原始 `[N/A]`、两个`/dev/dxg`句柄和整卡13924/16303MiB；其中整卡数值不能充当该进程的显存数值。
2. **Reachability**：attempt7已触发，ledger attempted/completed均空，九案not_executed、provider仅配置文件。未知进程显存导致合法setup停止，不能算质量0分。
3. **Cost / impact**：调整平台观测字段及有限归属证明成本适当。将未知值改0或仅据整卡显存继续均不接受；无需变更模型、设备配置或资源余量门槛。
4. **Scope**：`parse_compute_apps:1238` 接收PID/UUID/memory三字段，仅将明确的`[N/A]`映射为None并保留raw；字段数量、UUID形状、未知memory文本或重复PID拒绝。`unique_compute_process:1315` 仍要求compute-apps中恰好一个PID属于已核验RAG进程树，零个或多个拒绝。
5. **Alternative**：`load_gate:1425–1490` 联合RAG唯一compute PID、RAG及固定Ollama runner各自的dxg句柄、原daemon/权重/alias/digest/65536驻留和正整数size_vram，并冻结完整进程身份。`sample_gate:1704` 保持整卡768MiB余量及既有采样完整性检查。接受这些证据证明本次部署的共享GPU使用，不据此宣称精确进程显存、全部权重驻留比例或仅凭设备句柄识别任意GPU进程。整卡资源缺测仍不允许正式评分。

已独立核对恢复记录 `228fcdcb5be0ceb5b4928972aa3c147ca79d67d6f418ace136be7975f883f050`：八服务owner、三实例owner与原件一致，DB22/23/24的完整业务绑定匹配；删除后记录实例/模板/进程消失及端口关闭、DM目标空键、alias absent及模型空态。卸载前daemon及alias digest与本轮登记一致，三容器完整记录与执行前相同并保留运行。恢复日志 `edf6362dc2af587815eef1a248bf006483fccb6e89111417e861a849910d173c` 和原失败日志 `895e79427c60b265cbaf3b59c1e9fbde0ca942086d6bfa8c9495f94f6137ebc1` 均保留；隔离RAG目录未删除。

本次网络归档为90样本、无已观测外连，不能与上次92样本混淆。恢复时GPU观察不能追溯替代原案完整时序；`shared-prewarm.json`仍未形成，attempt8须重新保存完整预热、检索内容和共享身份证明。

| Read-back evidence | SHA-256 |
|---|---|
| `phm-controller-ruff-v16.log` | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v16.log` | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v13.log` | `04971ee6e8a362f2e26cf9325dc38770bfa79c43253751676691720d1c5c0f57` |
| `phm-controller-readonly-preflight-v16.log` | `fbbb8234cb051a087e57bd706f06773d6421ce9ff9dced8e55023ae12fbc4b6f` |

自检新增N/A与已知memory正控、未知字段/重复PID/零或多个RAG PID拒绝；本defender只读源码和日志，未执行测试。ruff-v15曾要求格式化，v16通过，不混记。准入逐项比较仅控制器和runtime协议SHA改变，其余659项及外仓登记不变；九案、参数、评分、时限和阈值保持。本轮仅追加此报告，未启动服务、模型或下载，现停止读写。

## Attempt-8 Recovery and Cross-user GPU Evidence

2026-09-16：独立只读差量复核完成，**remaining Critical 0、High 0，准入attempt9 setup**。沿F-07裁决为 **defended-with-alternative，实施已接受**；不提前关闭正式九案和commit/tracking。

| Final object | Independently checked SHA-256 |
|---|---|
| Controller | `b0543d422846e2b247dc619ad5f8a6552dddc44aa59838ffe2e2472f02e6dc31` |
| Runtime protocol | `13cc5b55ae1f2bced8a8e8c966a4a48dba59700d6b266dffcf863b2478625a7c` |
| Admission, 661 entries | `00e9c4bf25ac04b8a7fe86bbac1d7d39a84ef01a202158cad9eea612c8a965c8` |

五步裁决：

1. **Fact**：原堆栈确在读取系统runner `/proc/86856/fd` 时PermissionError。恢复原件保存该错误、RAG PID86407和两个可读dxg句柄、固定runner argv、同alias/digest/65536及正size_vram；不能伪称已读取runner设备句柄。
2. **Reachability**：attempt8已触发，attempted/completed均空，九案not_executed，provider仅配置文件。属于跨用户观测不可用造成的setup失败，不是质量0分。
3. **Cost / impact**：无需提权或更改宿主procfs安全策略。使用已绑定同一daemon和runner的服务驻留记录，是本机受限权限下成本合理的替代；不得捕获所有异常后一律继续。
4. **Scope**：`load_gate:1425–1486` 保留RAG owner树内唯一nvidia compute PID及可读dxg句柄；Ollama侧仍要求冻结daemon、唯一直接runner完整身份、固定权重argv、唯一同alias/digest/65536驻留和正整数size_vram。后续与首次固定身份逐项比较，RAG句柄读取错误仍阻断。
5. **Alternative**：接受上述联合归属证明，明确记录 `ollama_runner_fd_visibility=not_required_cross_user_procfs`，不制造句柄值。size_vram是已归属服务的报告，不是独立硬件测量；不得推断精确进程分配、100%物理驻留或任意平台均适用。整卡采样完整性、资源缺测停止与768MiB余量保持。

恢复记录 `83c7a3083ac2ca6f321d1c9546db7553fca7b1eb821279ddcbed4aedf87430cd` 中八服务owner、三实例owner与原件一致，DB25/26/27完整业务绑定匹配。卸载前daemon及alias digest与原登记相同；后验保存模型空态、alias absent、目标DM空键及实例/模板/进程退出、端口关闭。三基础容器完整记录与执行前相等并保留运行，隔离RAG目录保留。原失败日志 `0c0b37f2d7074ac1515cb65e32fcfe3d69a6d2c6b50368c1786eed9964225f62`、恢复日志 `7ca0a8e90065bf657f2dcb801471fa7d5a45c92c9dc345786479e26defca3ee5` 均未改写。

本轮网络记录为84样本、无已观测外连；恢复时整卡13942/16303MiB和权限诊断仅证明该时点。`shared-prewarm.json`仍未形成，不能替代attempt9完整预热、检索内容及案内共享证据。

| Read-back evidence | SHA-256 |
|---|---|
| `phm-controller-ruff-v17.log` | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v17.log` | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v14.log` | `04971ee6e8a362f2e26cf9325dc38770bfa79c43253751676691720d1c5c0f57` |
| `phm-controller-readonly-preflight-v17.log` | `8809fbc88d7a016df456690a8e5fd60ee5c0c23782c34b200d59b176a43bedef` |

仅controller/runtime两项准入SHA变化，其余659项、外仓登记、候选、九案、参数、评分与阈值未变。以上日志均为只读核验，未重跑测试；本輪仅追加此报告，未启动服务、模型、下载或修改原始数据，现停止读写。
