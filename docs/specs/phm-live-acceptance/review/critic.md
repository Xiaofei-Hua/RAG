# Critic Review — PHM Live Acceptance

**Target**: `requirements.md` / `design.md` / `tasks.md`，2026-09-12 本轮修订版。
**Mode**: 完整 critic；冷路径数据真实性与生命周期评审，附 FMEA / STRIDE。
**Date**: 2026-09-12
**Source snapshots**: `data_module` = `5279069552176befa10cb6b4ffedc0fbfff6fc67`；`openarch_algo` = `92cf4bbc56d40d7ea394c45c4ac7fc634784f438`。

## Decision

- Critical: 0。
- High: 2，均已在本轮设计修订中采纳；没有剩余设计阻断。
- Medium: 1，已补充明确预算与端口所有者。
- Low: 0。
- **可进入 live 冷路径适配的红绿实现**。这只是设计准入，所有 findings 保持 open，不能将尚无实现、永久测试、提交证据的项标 closed，也不代表完整 PHM live 已验证。

本轮独立读取原版接口与配置，没有启动数据库、容器、算法、LLM 或完整测试；只修改本报告。旧 replay 原始记录未改。主 Agent 后续报告的 DM OPEN、许可截至 2026-09-26 和约 467 MiB 占用属于其准备阶段运行证据，critic 未重复启动或独立复测这些值。

## Findings

### F-01 — Direct Inference and Owned Execution Lifecycle

- **id**: F-01
- **label**: issue (blocking, must-fix; design correction accepted)
- **severity**: High，依据模板 §2 High(a)：常规新推理成功时正确，但内部请求失败、超时和实例残留状态会破坏本轮执行归属。本项仅影响冷路径验收，不修改 RAG 热路径。
- **location**: 初稿 `design.md` Data and Fresh Execution；`../openarch_algo/asgi.py:435`–`:450`、`algorithms/framework/server.py:151`–`:181` / `:193`–`:204` / `:307`–`:329`；对应 REQ-004/005/006。
- **symptom**: 原版 `/highlevel/{id}/infer` 丢弃底层 `/infer` 和 `/wait` 的 HTTP 状态与响应，最后返回 `/state/1`。已有完整成功 state 时，本次新请求在解析 dataset 或执行前返回 500，封装仍能返回旧的 LOADED 结果。单纯要求外层 POST 2xx、状态空闲、完整 256 行不足以证明新执行。另一次 HTTP 超时或 `/stop` 返回也不证明 CPU 工作线程已经停止。
- **impact**: 旧算法结果可能被绑定到本案新输入 hash，错误打开 full gate；失败后复用仍运行的实例会破坏串行资源、deadline 和后续结果归属。
- **root_cause**: highlevel 封装没有传递执行失败；原版 state 没有本轮 run ID，而 stop 仅设置批处理检查的 interrupt 标志。
- **recommendation**: 经固定、自有 gateway 实例路由直接 POST 原实例 `/infer`，固定 `detach=false`，核验该 POST 的 HTTP 状态及 ModelResult 列表，state 只作辅证。保存实际实例的 `framework/server.py` 与 `analysis_stat_afd/base.py` hash、完整 template 身份、输入序列 hash 和客户端调用标识；客户端标识不能冒充上游提供的 run ID。超时、外层取消或状态异常后隔离实例并停止矩阵，按 PID/start_ticks/cwd/argv 确认自有进程退出后才重建继续。
- **verification**: Critic 在不导入服务、不运行模型的条件下，AST 抽取原 `highlevel_infer`，用 fake infer=500、wait=200、state=旧成功结果调用原函数，得到 `wrapper_returns_old_state=true`、`complete_old_ids=256`、`real_http_calls=0`、`model_runs=0`。实现必须将该反例固化为进程内 E2E，覆盖新 POST 422/500/超时且旧 state 完整，断言不可用、score=null、full gate=false；另用 Event 控制未停止的假执行，断言确认退出之前不重用实例或启动下一案。
- **status**: open；最新设计已明确直接 infer、失败隔离、`restart_always=false` 与进程退出核验，设计修正接受，等待实现和永久测试。

有效代码与数据契约已在本轮修订中补齐：stat 的 `.algorithm.info.json:5`–`:8` 继承 framework 且忽略自己的 server.py，因此两份运行文件都要核验。参数固定 `data_cols=[vibration_mm_s]`、`batch_size=256`、`device=cpu`、`shuffle=false`；直接 infer 返回 ModelResult 列表。`DbUtils.java:53` 的数据库 ID 从 1 开始，而 stat `base.py:55`–`:61` 返回从 0 开始的位置；结果 ID 必须恰为 range(256)，通过保存的有序时间轴对应数据库行，不能直接比较这两种 ID。

### F-02 — Verify Persistent Aircraft, Equipment and Sortie Binding

- **id**: F-02
- **label**: issue (blocking, must-fix; design correction accepted)
- **severity**: High，依据模板 §2 High(a)：数据读写的普通成功路径成立，但关联写入失败或身份不匹配时，HTTP 成功仍无法证明业务数据属于本案。
- **location**: 初稿 `design.md` Data and Fresh Execution；`../data_module/src/main/java/com/project/phm/service/CsvService.java:175`–`:203` / `:649`–`:720`；`controller/AircraftController.java:250`–`:256` / `:288`–`:301` / `:323`–`:354`；对应 REQ-003/004/005。
- **symptom**: `createDataMapping` 抛异常只记录 warn，上传仍返回 200、机号和数据成功数；`queryTimeSeries` 仅按 tableName 查询，没有按设备/架次过滤。因而即便回读 256 行且 hash 完全一致，也可能没有所要求的 table→item→sortie→aircraft 绑定。
- **impact**: 将一份真实但未绑定或错绑定的数据称作目标设备本次架次的证据，使完整业务链验收成为若干无业务关系的服务成功调用。
- **root_cause**: 原版上传将关联失败降为日志，直接 CSV 查询响应不携带或验证该业务关系。
- **recommendation**: 用原版 API 建立 config-item，上传显式带 parentItemId、sortieId；准备后及每案取证都读取 `/aircraft/sorties/{id}` 和 `/aircraft/mappings?sortieId=...`，精确核验唯一 table/item/sortie/aircraft 绑定。新增架次响应没有 ID，须从列表按 aircraft+sortieNumber 唯一匹配取得；mapping 的 csvTableName 按上传代码只去掉一个 `csv_` 前缀，采用明确的单次规范化，拒绝重复或歧义。
- **verification**: 永久 E2E 使 fake Java 上传 200、CSV 回读与上传 hash 完全相同，但 mappings 为空、错 item、错 sortie、错 aircraft 或重复映射，均不得开放 full gate，后续算法不得消费未认证时序。正控需从原版 GET 读得正确绑定，而非仅把上传参数复制到 context。大小写与一次前缀规范化用单元用例固定。
- **status**: open；最新设计已明确独立 GET 关联检查、config-item、真实 sortieId 取得方式与前缀规则，设计修正接受，等待实现和永久测试。

### F-03 — Bound Provisioning Resources Before Startup

- **id**: F-03
- **label**: suggestion (blocking; design definition supplied)
- **severity**: Medium，依据模板 §2 Medium(a/b)：初稿声明资源不足时停止，却未定义容器硬预算与共享 network namespace 的发布者，属于部署接口和预算欠定义。
- **location**: `design.md` Provisioning / Full Chain Gate；对应 REQ-002/005/006。
- **symptom**: 仅在容器启动后检查 3 GiB 剩余 RAM，不能约束数据库/JVM 启动期间的资源占用；Java 共享其他容器网络命名空间时，也不能独立追加 publish 作为实现方式。
- **impact**: 容器资源争用可能干扰同机服务和时延结论；错误的端口发布位置阻止既定原版拓扑启动。
- **root_cause**: 初稿只冻结了事后余量，未给出启动前硬上限和网络命名空间所有者。
- **recommendation**: 在启动参数中固定 memory、memory-swap、CPU 和 JVM 堆；将 Java 业务端口发布到共享命名空间的 owner，literal loopback 绑定；启动后仍检查实际整机余量，构建与正式评测串行。
- **verification**: 冷路径生成配置的单元断言覆盖 memory/swap/CPU/heap、禁止 privileged、数据库无宿主发布及 namespace owner 的 loopback 发布。实际启动后保存不含 secret 的 inspect 与 socket 证据；预算不足或进程 OOM 不能被记为有效模型失败或成功。
- **status**: open；最新设计已明确 DM/IoTDB 各 2 GiB、Java 1 GiB/heap 512 MiB、构建 2 GiB/heap 768 MiB、各容器 2 CPU、memory-swap=memory，并将 127.0.0.1:18001 发布放在 IoTDB owner。定义足以进入实现，未宣称这些预算已经通过完整负载验证。

Docker 官方明确默认容器没有 CPU/RAM 硬约束；这里要求事前上限有直接依据，不将“有 Docker”推导为资源隔离已经成立。[Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)

## FMEA

本阶段评估合成场景和证据质量，不产生真实维修决策，因此影响严重度不套用实际航行安全的 S=4/5。

| Component | Failure mode | Effect | Control after revision | S | O | D | RPN | Finding |
|---|---|---|---|---|---|---|---|---|
| Algorithm adapter | 新请求失败而返回旧 state；超时实例仍运行 | 新执行归属错误，后续串行预算失效 | 直接 POST 完整结果，失败隔离，核验进程退出 | 3 | 3 | 3 | 27 | F-01 / High(a) |
| Java CSV binding | 关联写入失败但读数据成功 | 真实数据被赋给错误业务身份 | 每案独立 GET sortie/mapping 及精确唯一绑定 | 3 | 3 | 3 | 27 | F-02 / High(a) |
| Provisioning | 启动期资源无上限 | 同机资源争用、时延不可信 | 启动前硬预算，构建串行，启动后余量检查 | 3 | 2 | 2 | 12 | F-03 / Medium |

## STRIDE and Invariants

| Area | Bounded review conclusion |
|---|---|
| Spoofing | 原始 source 标记不足以证明业务真实性；F-01/F-02 以实际自有实例与持久绑定闭合。客户端调用标识是客户端关联信息。 |
| Tampering | 上游 SHA 固定、RAG 自有快照、运行有效文件 hash；原 clone 与旧 replay 不改。原始响应和规范化数据分别保存。 |
| Repudiation | 记录下载/镜像身份、容器完整 ID+本次 label、进程身份和本次 POST；证据失败保留，不能覆盖旧结果。 |
| Information disclosure | 凭据仅由 0600 文件消费并排除归档；oracle 在模型工作区外，继续已有权限负控。快照及对外 static root 不能包含 oracle 或凭据。 |
| Denial of service | F-03 限制启动资源，F-01 阻止未知执行继续重用；不会重启 Ollama 或清理非自有进程。 |
| Elevation of privilege | 不使用 privileged、数据库不发布宿主端口、业务 loopback，清理仅针对完整身份核验的自有对象。 |
| RAG invariants | 不修改 shared_state、热路径和生产权限；live 必需证据不可用保留 null，不用旧 state/replay 补成功。新增落盘路径与 tests 密封性仍需实现阶段核验。 |

## Accepted Boundaries and Implementation Acceptance

- **praise (non-blocking)**：live/replay 明确分开。full_system_verified=true 仅表示该案选定 CSV→DM→新推理→报告链的节点均真实执行，不表示所有 PHM 功能或所有算法已验收，也不代替业务模型分数。
- **praise (non-blocking)**：IoTDB 如果没有实际参与这条 CSV 查询链，只单列启动健康，不会因部署了 IoTDB 就宣称本案使用它；源码 `CsvService.queryTimeSeries` 确实走 DM。
- **praise (non-blocking)**：CPU/整批/固定列冻结了统计模型的批依赖。实际公式是批内归一化的 exp(-0.5×Mahalanobis²)，较离群行通常偏低；修订已明确方向、常值全零和无原生 fault_code/version，避免把旧 synthetic 字段冒充实际算法输出。
- **suggestion (non-blocking)**：live 派生 manifest 应在首案前冻结，同 seed 跨长度固定 256 行业务输入、手册、算法有效代码和参数。必要实例/源码身份变换单列；不可将 live 与旧 replay 的差异归因为唯一基础设施变量，也不根据模型输出修改 oracle。
- **suggestion (non-blocking)**：官方镜像公开下载不等于已验证许可或运行条件。当前设计保留合法许可/有效期 gate；运行记录应标明当次校验时间、实际版本与到期信息，失败保持不可用。官方 IoTDB 页面含 privileged 示例，本任务仍遵守自己更窄的隔离边界，不直接照搬该示例。[IoTDB Docker deployment](https://iotdb.apache.org/UserGuide/V1.3.x/Deployment-and-Maintenance/Docker-Deployment_apache.html)
- **suggestion (non-blocking)**：新 gateway/manager 的固定目标、loopback listener、RAG 内规则文件和干净环境必须在真实预检中核对；原 `client.py:11`–`:15` 存在 8001 默认管理地址，不能继承未认证的旧环境后向其他实例写规则。容器/进程重名拒绝与启动后实际身份检查沿用 REQ-001/002，不新增关联仓库改动。

真实验收顺序仍为：组件正控 → 最小 live 案 → 固定 seed/长度矩阵。原版路由不可用、许可失效、时序绑定不成立或新推理失败时，归档阻断并保持 full gate=false；不能以回放补齐。上述门禁尚须红绿测试和真实链路记录，critic 的设计准入不提前替代这些证据。
