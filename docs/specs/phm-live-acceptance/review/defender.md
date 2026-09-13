# Defender Review — PHM Live Acceptance

**Target**: `review/critic.md` F-01–F-03，以及本轮已补充的 `requirements.md` / `design.md` / `tasks.md`。
**Date**: 2026-09-12。
**Source snapshots**: `data_module` = `5279069552176befa10cb6b4ffedc0fbfff6fc67`；`openarch_algo` = `92cf4bbc56d40d7ea394c45c4ac7fc634784f438`。

## Admission

**本轮修订设计可进入 RAG 内 live 冷路径 contracts/HTTP 适配的红绿实现，无剩余设计 Critical/High 阻断。** 两项 High 与一项 Medium 均有具体、可实施的修订，符合继续整体 PHM 目标且不为关联组件开发功能的边界。这是设计准入；F-01–F-03 仍为 open，尚无实现、永久回归和修复提交证据，不能标 closed，也不表示本案已经完成 live 验收。

Defender 独立读取原版源码与 Docker 官方约束，随后核对 critic 正式报告。只在内存中对原函数做无服务控制流负控；未启动服务、容器、下载镜像、推理或完整测试，未修改代码、旧报告及原始数据。本轮只写本报告。

## Decisions

| Finding | Severity | Decision | Evidence and reason | Design revision |
|---|---|---|---|---|
| F-01 | High | accepted | 原 `asgi.py:435`–`:450` 确实丢弃 infer/wait 失败；完整旧结果可被返回。`framework/server.py:326`–`:329` 只设置 interrupt，不能证明计算已退出 | `design.md:23`–`:29`，直接实例 POST、结果与输入/源码身份、失败隔离及禁自动重启 |
| F-02 | High | accepted | `CsvService.java:175`–`:183` 关联写入失败仍继续成功响应；`:694`–`:695` 查询只按表。必须独立读取实际架次和 mapping | `design.md:17`–`:21`，config-item、唯一实际绑定、真实 sortieId 与单次前缀规范化 |
| F-03 | Medium | accepted | 启动后检查余量不能限制启动期资源；`container:` 网络共享方式不支持自行 publish | `design.md:9`，容器/heap 硬预算、namespace owner 发布、构建串行 |

## F-01 — New Inference and Execution Ownership

- **Step 1 / Fact**：独立核对原 `openarch_algo/asgi.py:435`–`:450`：内部 POST `/infer` 与 GET `/wait` 都只读取正文，未检查 HTTP 状态，随后直接返回 `/state/1`。`algorithms/framework/server.py:307`–`:311` 的直接实例 infer 才返回该次 `c.infer` 的结果。`:193`–`:204` 还会在任务异常后恢复 LOADED，因此仅凭空闲状态不能推定成功。
- **Step 2 / Trigger**：在内存中用 AST 抽取原 `highlevel_infer`，去掉路由 decorator；按所读 InferRequest schema 构造 text_csv、单列、256 行、CPU、整批、shuffle=false、detach=false 请求。fake infer 返回 500，fake wait 返回 200，fake state 保留完整 256 行旧结果。原函数返回旧结果，且 ID 恰为 range(256)；实际 HTTP 调用数为 0，模型运行数为 0。故即使下游 validator 只检查 256 行/完整 ID/LOADED，仍会误认本次成功。该负控是原函数控制流验证，不宣称已运行真实 FastAPI 服务或完成永久 E2E。
- **Step 3 / Cost**：使用现有 gateway 实例代理访问原版实例端点，保存真实 POST 状态、请求与响应、核验原版返回值，成本低至中等。失败实例隔离与进程退出核验成本中等，能避免跨案污染及重叠执行，符合 High 必须修订的条件。
- **Step 4 / Scope**：REQ-004 明确要求新推理；REQ-005/006 冻结串行、deadline 和自有资源生命周期，均在范围内。无需修复原版 manager 的历史包装接口。
- **Step 5 / Alternative**：状态前后比较、结果非空或客户端随机调用 ID 都不能替代实际新 POST 的结果。修订选择直接 `/instance/{owned_instance}/infer`，`detach=false` 并核验 POST 本身，state 仅作辅证；超时/取消后隔离，确认自有进程退出前停止矩阵。这是足够小的既有接口接入方案。
- **Decision**：accepted，最新 `design.md:23`–`:29` 已落地设计修订，可进入实现；tracking open。

### Effective Source and Row Contract

原 `analysis_stat_afd/.algorithm.info.json` 的 version 为空、base_on 为 framework，且忽略自己的 server.py；`entity.py:55`–`:81` 按继承链合并文件。实例实际使用 framework 的 server.py 与 stat 的 base.py。源码 Git SHA 说明选取的上游版本，实例目录有效 `server.py`、`base.py` 哈希说明实际启动内容，两者都需保留；模板完整 algorithm 身份和进程 cwd/argv 将代码关联到自有实例。客户端调用标识用于关联 HTTP，不能命名成上游返回的 run ID。

`framework/server.py:252`–`:262` 区分 InferRequest 和 ProgressResponse；直接 POST 返回 `list[ModelResult]`，GET state 才返回 state/progress/result envelope。固定 `batch_size=256`、`data_cols=[vibration_mm_s]`、`device=cpu`、`shuffle=false`、`detach=false` 与原接口相容。不要按旧 synthetic state 结构解析新 POST。

`data_module/.../utils/DbUtils.java:53` 创建从 1 开始的数据库 ID；`analysis_stat_afd/base.py:55`–`:61` 返回从 0 开始的数据集位置。这两种 ID 不相等。保存上传/读回的有序时间轴，将 range(256) 的算法位置关联到同一序列，并要求结果行数、ID 去重与覆盖均成立，已足以表达本案输入输出绑定。确定性算法重复执行可能得到相同结果，不能强求结果字节必须变化来证明新执行。

原 `base.py:156`–`:178` 使用 DataLoader 后检查 interrupt，再进行一批计算；`framework/server.py:326`–`:329` 的 stop 仅设置标志。因此 HTTP 关闭或 stop=200 不证明线程停止。设计选择停止复用并确认自有进程退出，且 `restart_always=false`，可避免默认 `templates/framework.json` 的自动重启重新引入未知执行。

### Required Permanent Evidence

实现阶段至少固定以下负控：旧 state 完整而本次直接 POST 为 422/500/timeout；POST 输出缺行/重复 ID/非有限值/错误实例；未成功取得本案时序却请求 infer；实例有效代码 hash 不符；取消后假工作仍运行时禁止复用或派发下一案。正控必须证明实际 POST 消费已核验的 Java 读回序列，返回值与输入/source 身份及本次调用记录关联。不可用必须为 null，不能回退旧 state/replay 或记成模型能力 0 分。

## F-02 — Persisted Aircraft, Sortie and CSV Association

- **Step 1 / Fact**：`CsvService.java:82`–`:89` 可以从 sortie 取得机号，但关联插入在 `:175`–`:183` 被 try/catch 包住，失败仅 warn，`:188`–`:204` 仍形成成功响应。`CsvController.java:595`–`:597` 只把 tableName/paralist 传给 service；`CsvService.java:694`–`:695` 执行按 ID 排序的表查询，没有设备/架次过滤。critic 的事实成立。
- **Step 2 / Trigger**：CSV 写入、读回和哈希可以完全正确，同时 config_data_mapping 插入失败或绑定其他业务身份。由于查询不会验证该关系，单有上传参数和数据哈希无法检测。该失效在原版路径可达，无需假设模型拥有任意 SQL 或外部权限。
- **Step 3 / Cost**：原版已提供 config-item、sortie 与 mapping 读写接口。增加确定的 GET 和字段比较成本低，能把“真实数据”与“本案业务数据”关联起来，符合 High 必须修订条件。
- **Step 4 / Scope**：REQ-003 的身份/时间/单位/行数/hash 与 REQ-004 的本案输入，以及 REQ-005 全链路，均要求这种关联；属于本设计范围。
- **Step 5 / Alternative**：仅使用 trusted context 复制上传参数，足以说明请求意图，不能等价证明实际持久绑定。采用原版 GET 读回唯一 mapping 与 sortie 是最小充分方案，无需更改 Java 事务或给原接口补字段。
- **Decision**：accepted，最新 `design.md:17`–`:21` 已明确准备后及每案验证，tracking open。

### Existing API Details

`AircraftController.java:350`–`:354` 创建架次只返回成功消息，真实 sortieId 需经 `/aircraft/sorties?aircraftNumber=...` 列表按 aircraftNumber 与 sortieNumber 唯一匹配；`/aircraft/sorties/{id}` 返回该实体。mapping 由 `/aircraft/mappings?sortieId=...` 读取，见 `:288`–`:301`。这里的路径还需拼接当前应用的 `/api` context，与 Web 实际请求一致。

`CsvService.java:155` 将 full tableName 去掉一个 `csv_` 前缀生成 deviceName，`:177`–`:179` 把它作为 mapping.csvTableName 写入；不是直接存 full tableName。只做该明确的单次规范化并拒绝重复/歧义即可，不能泛化为无限去前缀或忽略任意字符。config-item、sortie、aircraft 和表都必须与自有准备记录一致。

`DbUtils.java:57` 将 CSV 列建为 VARCHAR(2000)，`CsvService.java:690`–`:715` 会得到大写列名和字符串数值。因此受限的大小写/数值字符串规范化是接口适配所必需；原始 HTTP 数据仍需完整保留。规范化应在声明 schema 内拒绝布尔、空值、非有限和重复列，canonical hash 与上传输入独立对比，不可直接信任响应宣称的 originalDataHash。

必需回归包括：上传成功、读回 hash 正确，但 mapping 缺失、错 item、错 sortie、错 aircraft 或重复；任何一种都不能开放 full gate，也不能把未认证数据交给新 infer。正控需要取到真实 GET 字段，避免测试只回显上传请求而覆盖不到原失效边界。

## F-03 — Provisioning Budget and Network Namespace

- **Step 1 / Fact**：初稿只有启动后的 3 GiB RAM 门槛，没有给数据库/JVM 的启动前上限。Docker 默认没有 CPU/RAM 硬约束；memory-swap 与 memory 相等才禁用容器 swap。[Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)。原版 `IoTDBConfig.java:25` 固定 loopback JDBC，两个容器需要共享同一网络命名空间才能按该地址互通。
- **Step 2 / Trigger**：数据库/构建启动先耗尽内存，事后检查无法补救；`--network container:...` 不能同时自行 publish，若把端口发布放在 Java 容器会阻止既定拓扑启动。[Docker container networks](https://docs.docker.com/engine/network/#container-networks)。这些是部署约束，尚未运行完整负载时不能把具体 OOM 概率或实际稳定性当成已测事实。
- **Step 3 / Cost**：给启动配置补 memory/swap/CPU/JVM heap 并明确 namespace owner 成本低，不需要容器提权或修改应用源码。
- **Step 4 / Scope**：REQ-002/005/006 要求隔离、资源预算和失败归属，该定义在范围内。
- **Step 5 / Alternative**：单看启动后 free RAM 或已有 Docker daemon 不能替代事前限制。最新设计在 IoTDB owner 发布 Java 的宿主 loopback 18001，Java 共享其 namespace；构建与评测串行，启动后仍做整机余量检查，方案可实施。
- **Decision**：accepted，`design.md:9` 已给 DM/IoTDB 各 2 GiB、Java 1 GiB/heap 512 MiB、构建 2 GiB/heap 768 MiB、每容器 2 CPU 和 memory-swap=memory；tracking open。具体预算足够与否仍以真实启动和负载证据为准。

实现回归应断言生成参数及不含 secret 的实际 inspect/socket：数据库无宿主端口、owner 发布 literal loopback、禁止 privileged、正确标签/完整 ID、内存/CPU 限制生效。配置正确不等同模型资源门槛通过。

## Minimal Scope and Preserved Invariants

| Area | Defended design boundary |
|---|---|
| DM and IoTDB | 当前 CSV 链实际是 `CsvService → DbUtils → DM`。IoTDB 仅启动健康时单列旁路服务，不能称本案读写了 IoTDB；无需为证明现有 DM 链而改 Java 路由 |
| Algorithm meaning | `analysis_stat_afd/base.py:89`–`:100` 计算批内归一化的 exp(-0.5×Mahalanobis²)，离群行通常趋近 0；常值输入可全 0。该业务数值不是评测器“不可用=0”，也不是模型原生 fault_code |
| Manual rule | 故障代码若沿用报告字段，应来自明确合成手册阈值规则并标来源；原版算法未返回发布版本或故障代码。live 派生 manifest/手册规则应在首案前冻结，不依据模型输出改变真值 |
| Input isolation | 同 seed 的历史、256 行数据与新必要身份变换有源 manifest/hash；oracle 保持在模型目录外。原 `asgi.py:43` 会把 manager cwd 挂到 static，故该目录不能包含 oracle 或凭据 |
| Deadline | 三轮、六次 prompt、每轮 probe+business 共用 180 秒不改。新算法调用、HTTP 等待与错误处理不产生额外能力预算；无法确认自有执行终止时停止后续案 |
| Resource gates | 768 MiB GPU 余量及 3 GiB 实际 RAM 起始门槛保持。新增服务使门槛失败时记录资源不可行；不卸载用户服务或降低阈值 |
| Scope of full gate | full_system_verified=true 仅表示选定业务链各必需节点和关联证据真实成立，不等价全部 PHM 功能、诊断有效性、模型业务正确率或生产可用性通过 |
| Existing results | live/replay 单列，旧 canonical 与既有模型统计不改写；必需服务缺失保持 null/full gate=false，不以回放补齐后改称 live |
| Repository boundary | RAG 内原码快照、独立构建/配置/数据路径；原 clone 不编辑，不修改 RAG 热路径/shared_state/生产权限。实现测试只进 tests 并隔离持久路径 |

## Out-of-Scope Issues

没有以范围外为由拒绝或延期 finding，因此没有新增待转 backlog 的范围外项。所读原版 wrapper 与关联插入的边界，均已由现有接口与 RAG 适配方案在本次范围内缓解。

## Finite Boundaries and Next Gate

本轮只有设计与原函数控制流证据，没有算法模型运行、数据库读写或新 live 案。主 Agent 报告 DM 已 OPEN、许可截至 2026-09-26、约 467 MiB、无 privileged/数据库宿主发布；这些属于其准备阶段观察，Defender 未重复启动或独立复测，也不据此代替完整链路验收。许可日期和镜像实际身份必须在可复现运行记录中保留，失效时仍停止，不绕过许可。

下一步依次为有限 contracts/HTTP 层红绿测试、原版组件正控、最小 live 案、固定 seed/长度矩阵。F-01/F-02 必须有永久负控、实现提交与真实链路证据后再按 tracking 门禁闭环。当前准入只允许开始这些验证工作，没有提前填入 live 成绩。
