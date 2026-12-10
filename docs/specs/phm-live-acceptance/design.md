# Design

## Provisioning

本阶段仅在 RAG 增加冷路径接入/验证。先对官方 DM8 镜像做可用性验证：下载来源为 download.dameng.com，记录长度/SHA256，docker load 后固定 image ID，检查其运行条件与有效期。Apache IoTDB 固定 1.3.2-standalone，与 data_module JDBC 依赖一致；Java 使用固定 Maven 3.9.9 / Temurin 8 镜像构建未经编辑的上游源码快照。正式运行与构建只挂载 RAG 新目录，原始 clone 不写入。

Docker 使用专用标签、名称、网络和数据目录，启动前拒绝重名资源。DM 不发布数据库端口；IoTDB 与 Java 共享专用 network namespace，使上游固定的 127.0.0.1:6667 生效。仅 Java 业务端口映射到宿主 127.0.0.1。Java 外置 Spring 配置覆盖新建 DM 连接，密码使用新实例实际凭据，通过 0600 文件消费，日志不输出 env。容器不使用 privileged；若原镜像无法在这个边界启动或许可失效，记录真实阻断，不改系统时钟、许可证或换数据库冒称达梦。

容器硬预算：DM 2 GiB、IoTDB 2 GiB、Java 1 GiB（JVM heap 512 MiB），构建进程 2 GiB（Maven JVM heap 768 MiB）；各容器最多 2 CPU，memory-swap 与 memory 相等。业务端口在 network namespace owner（IoTDB 容器）上发布 127.0.0.1:18001，不在 network=container 的 Java 容器上追加 publish。正式测评不与 Maven 构建并行。启动后仍需核验整机 3 GiB 余量，不能以 cgroup 上限替代实际资源证据。

实施正控发现 Docker 29 在仅 internal 网络中不激活已声明的发布端口；因此 namespace owner 另接专用 frontend bridge，DM 仍只接内部网络。每案验证实际 NetworkSettings.Ports 与完整 network name→ID 集合，并冻结前后容器身份。只看 HostConfig 不满足验证要求。

算法 manager 使用原版源码的 RAG 内快照，Config 相对路径因此全部写入 RAG。只创建自有 algorithm template/instance，使用 analysis_stat_afd 原版统计推理，CPU 执行。上游 version 为空时，报告使用明确的 source git SHA 与 base.py hash，不能编造发布版本。需要依赖时使用 uv 固定解析的独立环境，不修改 RAG 锁或关联 requirements。已有 deploy.py 会打印 .env 并删除固定实例，因此不执行；直接使用原版管理 API。

## Data and Fresh Execution

使用现有 corpus-v3 的同 seed 业务数据与历史作为来源，live 场景在新目录派生，记录原始 manifest hash 和必要的实例/源码身份变换；重新计算文件与 tokenizer hash。oracle 仍在工作目录之外，不能把新执行真值塞进模型可读历史。

准备器通过原版 Java 端点创建机型、飞机、架次，上传带时间戳的 256 行 synthetic CSV，并通过查询端点读回。CSV/DM 返回的字段大小写和数值字符串若需要规范化，仅在 RAG 适配器按声明的 schema 处理；保存原响应，不接收布尔、非有限、空数值、重复列/ID、错误时间/设备/表名。canonical hash 由按时间顺序的时间戳与目标传感器数值计算，与上传语料独立对比。

Java 上传后的 createDataMapping 失败可能仍返回 200；因此先通过原版 API 创建 config-item，上传显式带 parentItemId 和 sortieId；准备后及每案取证都必须 GET `/aircraft/sorties/{id}` 和 `/aircraft/mappings?sortieId=...`，核验 table→item→sortie→aircraft 的实际关联。CSV 查询按表名读取，不能用 URL 中的设备/架次参数替代此独立关联检查。

新增架次接口只返回成功消息，真实 sortieId 须通过列表按 aircraft + sortieNumber 唯一匹配取得。mapping 的 csvTableName 在此上传路径保存去掉一个 `csv_` 前缀的 deviceName；验证器只按这个明确规则规范化一次，拒绝重复/歧义映射。

本轮时序工具成功后，可信工作区状态保存实际读回数据与来源 hash。算法工具只能接受固定 instance/flight ID，将该数据序列通过原版 infer 接口执行，CPU、整批、确定的列选择与 shuffle=false。每次执行先验证自有实例身份和空闲状态，再保存 POST infer 及后续 state 原始响应；确认本次调用完成、完整覆盖每个输入行 ID、结果均为有限数值，并绑定数据 hash、算法 source hash 和本次执行标识。记录参数，不把已有非空结果当作本次成功。失败不回退 synthetic state。

身份检查还覆盖 gateway 原版 `/api/smgr/rules/match` 对 infer/state 的实际匹配规则、固定 loopback 目的端口及原样目标路径。所有响应含错误状态及未知 JSON 都先由 HTTP response hook 保存，再做契约判断；replay header 在管理端、连接、匹配和实例端同样被拒绝。模型返回只保留一份真实原始数据/结果与证明摘要；重复的 before/after、HTTP 和完整身份在私有 `.raw.json` 保存，并在公开工具回执附文件 SHA。

不能使用上游 manager 的 `/highlevel/{id}/infer` 作为新执行证明：它忽略内部 infer/wait HTTP 状态后读取旧 state。必须经原版 gateway 的实例代理（Web 同源 `/instance/{owned_instance}/infer`）直接 POST 实例 `/infer`，固定 `detach=false`，要求该 POST 本身 2xx 且返回完整有效结果；GET state 仅作辅证。若实例路由尚未就绪，则返回 unavailable。负控保留旧成功 state，再使新 POST 返回 422/500/超时，断言 live 不通过且不能读取旧 state 补成功。

原版统计实例由 framework/server.py + analysis_stat_afd/base.py 合成，须保存实例目录两个有效文件的 hash 和完整模板 algorithm 身份。参数固定 data_cols=[vibration_mm_s]、batch_size=256、device=cpu、shuffle=false、detach=false。直接 infer 返回 ModelResult 列表，不能按 ProgressResponse 解析。要求结果行数=256、ID 无重复且集合恰为 range(256)，禁止把数据库从 1 开始的自增 ID 与算法从 0 开始的 dataset 行号混用；双方通过保存的有序时间轴关联。

自有算法 template 设置 restart_always=false，并在启动后记录进程 PID/start_ticks/cwd/argv 与实例身份。实例 `/stop` 只置 interrupt，关闭超时 HTTP 也不证明 CPU 工作线程停止；新 infer 超时、外层取消或状态异常后，隔离该实例并停止 live 矩阵，只有核验自有实例进程实际退出后才可重建继续。禁止只凭 HTTP abort/stop 返回值重用仍可能运行的实例。

算法统计输出作为模型业务证据，确定性校验覆盖输入输出关联与来源引用；维修结论仍需基于对应手册的测试规则。本报告不把统计异常分数声明为真实故障诊断能力。

analysis_stat_afd 实际输出是 exp(-0.5×Mahalanobis²) 的批内 min-max 归一化：异常离群行通常趋近 0，较正常行趋近 1。context 必须说明其方向与批依赖，不能把高值称更异常；全部常值时可全 0，不能据此自动判故障。fault_code 若用于报告，只能依据合成手册的明确振动阈值规则并标注规则来源，不能声称算法原响应含 fault_code 或版本字段。

## Full Chain Gate

live 与 replay 运行入口显式区分，旧 canonical 原始记录和评分不改写。需要同时存在：实际 Web 同源调用、OpenCode 自有会话/模型归属、真实 Entity 任务、Java 的真实机型/设备/架次与 DM 读写、原版算法新执行、RAG 索引/检索、实际报告文件和各自有效证据，才允许本案 full_system_verified=true。该标记表示选定业务链全真实，不表示全部 PHM 功能已验收；业务模型得分另计。IoTDB 若仅有启动健康证据，必须单列为旁路服务，不能称本案使用其时序存储；按当前 Java 源码，此 CSV 查询链实际使用 DM。

full gate 还要求本案 completed 且 safe_to_continue=true；会话超时或后续算法隔离不能沿用先前成功回执给 full=true。完整执行但报告字段错误可以 full=true/score=0。RAG 手册上传名称包含内容 hash，避免旧 replay 文件名与新协议内容冲突；语料内容和主要评分不按模型结果修改。

在 live 4B 结果出现前冻结三组配置：9B/64K 总窗口在八个历史档位各三 seed；4B/64K 在 8K/16K/32K/48K 各三 seed；4B/128K 在 8K/32K/64K/96K/128K 各三 seed。后者依据已完成的 4B 原生 128K 容量证据，检验较小模型换取更长窗口的实际取舍。每组原始记录分开，不能把不同窗口成绩合并为单纯参数规模差异。

依旧每轮 probe + business 共用 180 秒，三个历史段、六次 prompt；固定事实分母与 provider 归属。单用户串行、整卡 768 MiB 显存余量与 3 GiB RAM 起始门槛不降低。若部署服务导致资源门槛不满足，记录配置不可行，不卸载用户服务或改分数。

## Tests and Invariants

单元：真值隔离、live 派生身份/hash、数值字符串/大小写明确规范化、完整/重复/缺失行 ID、旧 state 与新执行区分、resource ownership。
进程内 E2E：不同 fake Java/算法上游实际 HTTP 契约；算法必须消费先前真实查询数据、缺失时序拒绝、POST/timeout/非空旧结果不可通过、源身份不符拒绝；replay 原始回归继续通过。
真实运行：先组件正控，再最小 live 案，之后固定三 seed 长度矩阵。Web 配置若有变化，执行既有真实浏览器代理回归。

不改热路径/shared_state/生产权限；secret 仅存运行目录且不归档。回滚停止自有 session、以 PID start_ticks/cwd/argv 或完整 Docker container ID + 本次 label 核验后停止自有服务，模型仍核对 digest。保留镜像、原始数据与失败记录，既有 Ollama 不重启。

## Primary Sources

- [Apache IoTDB Docker deployment](https://iotdb.apache.org/UserGuide/V1.3.x/Deployment-and-Maintenance/Docker-Deployment_apache.html)
- [DM official downloads](https://eco.dameng.com/download/)
- 原版 data_module 的 pom.xml、SchemaInitializer、CsvController/CsvService、IoTDBConfig，以及 openarch_algo 的 asgi.py、framework/server.py、analysis_stat_afd/base.py（固定 SHA 见既有系统报告）。
