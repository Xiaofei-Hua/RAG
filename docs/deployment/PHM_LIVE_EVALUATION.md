# PHM Live Evaluation

## Boundary

本指南补充 [PHM component deployment](PHM_COMPONENT_DEPLOYMENT.md) 和 [system evaluation](PHM_SYSTEM_EVALUATION.md)。所有适配器、配置、源码运行快照、数据库及算法实例都在 RAG 内。关联仓库只提供固定版本的原码，不在其中开发新功能。

本次真实链为 Web → OpenCode → PHM_entity / Java → DM → 原版统计推理 → RAG → 报告文件。IoTDB 原版服务启动且 Java JDBC 连接成功，但被测 CSV 路径实际读取 DM；不能把它写成 IoTDB 时序读写性能测试，也不代表全部 PHM 功能验收。

## Upstream and Runtime

| Component | Pinned identity | Actual endpoint / budget |
|---|---|---|
| PHM Web | dev `e9e2ca6c478a00f1104f5d1375abfb741d92fb05` | 127.0.0.1:5173，RAG 外置 Vite adapter |
| PHM_entity | `d6f2595ce8a318c628211380efb7ff4dd7cf9bac` | 127.0.0.1:8002，RAG 内独立 SQLite/work_dir |
| data_module | `5279069552176befa10cb6b4ffedc0fbfff6fc67` | Java 127.0.0.1:18001；容器 1 GiB，heap 512 MiB，2 CPU |
| openarch_algo | `92cf4bbc56d40d7ea394c45c4ac7fc634784f438` | manager 127.0.0.1:18000，gateway 127.0.0.1:18080；实例 CPU |
| OpenCode | 1.18.30 | 127.0.0.1:4096，自有配置/数据目录 |
| DM | 官方 `dm8_20241022_x86_rh6_64_single.tar` | 2 GiB / 2 CPU；5236 不发布到宿主 |
| IoTDB | `apache/iotdb:1.3.2-standalone` | 2 GiB / 2 CPU；6667 不发布到宿主 |
| Java build/runtime image | `maven:3.9.9-eclipse-temurin-8` | 构建 2 GiB / heap 768 MiB / 2 CPU；不与评测并行 |

本次 DM 官方镜像许可显示有效至 **2026-09-26**，不能把它当作永久授权。新机器须使用有效许可，不能改时钟或绕过许可。镜像下载来自 [DM 官方下载](https://eco.dameng.com/download/)；本次归档 tar 的 SHA256 为 `97cc976b618e0eb75a20c831fb4e258c74ccc574ffa3e59b187c0c9bb90f019c`。

实际 image ID：DM `sha256:d8dfa0b3332e5d83f5fd1f3b7bcfa44f4aa5dfe78bfd54c49b2fd24cf199d8ff`；IoTDB `sha256:fedbedbf12b43ee857cc37dc41a1029adb9056994869373b89aea76d47db8ba8`；Maven/Temurin `sha256:e20e4fc05fb5480c884a1f750c362ed0e91aca15cec5736e12796713710ec9b3`。DM docker load 的 legacy archive config digest 与本机转换后的 image ID 分别留档，不混写。

## Provisioning Order

1. 按上述 SHA 对关联 clone 使用 `git archive`，把 data_module/openarch_algo 原码展开到新的 RAG `data/phm_system_eval/<run>/sources/`。逐文件 SHA 与原 clone 一致；运行时生成内容另存，原 clone 保持 clean。
2. Docker 新建带 `rag.phm.owner=<run>` 标签的内部数据库网络与 frontend bridge。DM 仅接内部网络。IoTDB 是 Java network namespace 的 owner，同时接这两个自有网络，**仅在 owner 发布 `127.0.0.1:18001:18001`**。Java 使用 `--network container:<iotdb-full-id>`，不另加 publish。所有容器 `--memory-swap` 等于 `--memory`，不使用 privileged。
3. DM 使用新生成的实际 SYSDBA 凭据，写入 RAG 自有 `secrets/dm.env`，权限 0600，传给 `docker run --env-file`；不把值放进命令行、日志、文档或归档。DM 参数为 BUFFER=256、LOG_SIZE=256、PAGE_SIZE=16、CASE_SENSITIVE=0、UNICODE_FLAG=1，数据卷指向新目录。等待 OPEN，使用 stdin 向原版 disql 发送本实例连接及 `SELECT 70007 + 17` 正控，保存脱敏结果。
4. 通过临时自有容器复制原版 `/iotdb/conf` 到 RAG，固定 datanode `MEMORY_SIZE=512M`、confignode `MEMORY_SIZE=256M`。原版 env shell 会重置同名环境变量，所以这里只改外置运行配置。使用固定容器名作为 seed/internal address；等待 DataNode ready。配置方式依据 [IoTDB 1.3 Docker 指南](https://iotdb.apache.org/UserGuide/V1.3.x/Deployment-and-Maintenance/Docker-Deployment_apache.html)。
5. Maven 镜像挂载原码快照和 RAG 内独立 `.m2` 缓存，在 `/workspace` 执行 `mvn -s /settings.xml -U --batch-mode --no-transfer-progress -Dmaven.test.skip=true package`。外置 settings 将镜像目标固定为 `https://repo.maven.apache.org/maven2`；不编辑上游 POM。跳过的是上游依赖原数据库配置的 Spring 测试，本项目测试另行执行。本次两次传输失败保留原始日志，最终构建 exit 0；不能用启动进程代替构建成功。
6. Java 挂载生成 jar 与 0600 外置 Spring properties：port=18001、address=0.0.0.0（容器内），datasource 指向内部 DM 容器，schema=SYSDBA，密码读取本次实际凭据；以 `java -Xms128m -Xmx512m -XX:ActiveProcessorCount=2 -jar /app/phm.jar --spring.config.additional-location=file:/run/phm/java.properties` 启动。等待原版 SchemaInitializer 与数据库连接成功。
7. 原版 manager 从 RAG 内源码快照启动 `uvicorn asgi:app --host 127.0.0.1 --port 18000`；gateway 从该快照的 `algorithms/openarch_gateway` 启动。后者依赖通过 `uv run --project /home/outsiderzz/Projects/PHM-integration/RAG --frozen --no-sync --with fastapi-reverse-proxy==0.4.0 uvicorn main:app --host 127.0.0.1 --port 18080` 提供，不改项目锁。使用 allowlist 环境；算法 `CUDA_VISIBLE_DEVICES` 为空，OMP/MKL 各 2 线程。
8. manager 的 PROCESS_MANAGER_URL、SERVICE_MANAGER_URL、SERVICE_ROOT_URL 分别为上述 manager、gateway `/api/smgr`、gateway 原点。gateway 的 PROXY_RULE_PATH / PROXY_LOCK_PATH 指向 RAG 新运行目录。通过原版 `/api/smgr/rules` 注册 Java `/api(/.*)` → Java（剥离 `/api` 前缀） 与 manager `/instances|algorithms|templates|highlevel` 规则；实例规则由原版 manager 写入。
9. 用原版 `/templates`、`/instances` 创建自有 `analysis_stat_afd` 实例，entry=`uvicorn server:create_app --factory --port 0`，restart_always=false。每个实例 PREFIX 规则为 `/<instance>`，dest_index=[1]、dest_format=`%s`，端口由 listener 回填。使用本仓库 `live_ownership.capture_process` 保存 PID/start_ticks/cwd/argv；记录 manager 返回的完整 template、端口、源码 SHA 及实际 `base.py`/`server.py` SHA。实例文件分别等于原版 `analysis_stat_afd/base.py` 与 `framework/server.py`。

本机 Docker 29 实测：只接 internal 网络时，HostConfig 已有 PortBindings，但 NetworkSettings.Ports 为 null，宿主无法访问。给 namespace owner 增加独立 frontend bridge 后实际 loopback 发布生效。检查必须包括有效 Ports 和网络完整 ID，不能只看启动参数。拓扑依据 [Docker networking](https://docs.docker.com/engine/network/)。不改宿主 Docker daemon 或系统防火墙。

## Corpus and Database

以原有 corpus-v3 派生 live 语料：历史、探针、遥测字节不变，删除固定算法回放响应；版本标为明确 source-git SHA，当前手册增加固定的合成阈值规则。oracle 在 workspace 之外。派生代码/hash 在运行前冻结；模型看到的字段或规则不能按结果修改。

```bash
cd /home/outsiderzz/Projects/PHM-integration/RAG
uv run --frozen --no-sync python -m scripts.phm_system_eval.live_prepare derive \
  --source data/phm_system_eval/corpus-v3 \
  --output data/phm_system_eval/repeat-live-corpus \
  --algorithm-sha 92cf4bbc56d40d7ea394c45c4ac7fc634784f438
uv run --frozen --no-sync python -m scripts.phm_system_eval.live_prepare seed \
  --corpus data/phm_system_eval/repeat-live-corpus \
  --output data/phm_system_eval/repeat-live/seeding --seeds 1 2 3
```

seed 只针对新的专用数据库，默认创建 SYN-TURBO、三架合成设备/架次、构型项和 256 行 CSV；不覆盖已有机号/重复使用输出目录。每次保留 HTTP 与失败日志。若准备中断，先查明是否已写入，不能直接重复 upload，因为原接口遇到同名表会 truncate。

`seeding/bindings.json` 来自真实 sortie/mapping GET 和 CSV 读回。复制至评测根的 `live-bindings.json`，给每个 seed 增加 `ownership`，值为上一节保存的绝对实例 owner JSON 路径。`live-components.json` 固定 dm/iotdb/java 各自的 container_id、image_id、owner_label、network_mode、networks（name → 完整 NetworkID）；使用 `live_resources.inspect_live_resources` 验证实际状态。

Java CSV 数值是字符串、列名可能大写；RAG 在有限 schema 下规范化后计算 canonical rows SHA。相同数据 hash 不足以证明业务关联，必须另外核验唯一 table→item→sortie→aircraft 映射。算法消费该工作区本次验证的数据，行 ID 为 0..255，数据库自增 ID 是另一体系。

## Run the Model Matrix

按 component guide 生成新 bundle，CPU reranker、GPU BGE-M3、串行模型。Web 的 VITE_PHM_PROXY_TARGET 指向 `http://127.0.0.1:18080`，其余 RAG/Entity/OpenCode 代理保留各自组件入口。OpenCode provider 指向 RAG recorder `http://127.0.0.1:11436/v1`，四个固定业务工具由 `bridge.render_tools(bundle)` 生成。

每个模型配置使用独立 run root、registry、recorder、bridge、OpenCode 运行数据和任务目录。registry 初始内容为 `{}`，权限 0600；bridge 输出目录必须是新的。启动 recorder 的命令见 system evaluation，`--model` 必须精确匹配本次 alias。启动 live bridge：

```bash
uv run --frozen --no-sync python -m scripts.phm_system_eval.live_bridge \
  --registry data/phm_system_eval/repeat-live/registry.json \
  --output data/phm_system_eval/repeat-live/bridge --web-origin http://127.0.0.1:5173
uv run --frozen --no-sync python -m scripts.phm_system_eval.runner \
  --corpus data/phm_system_eval/repeat-live-corpus --bundle data/phm_component/repeat-live \
  --run-root data/phm_system_eval/repeat-live --seed-documents --seeds 1 2 3
uv run --frozen --no-sync python -u -m scripts.phm_system_eval.runner \
  --corpus data/phm_system_eval/repeat-live-corpus --bundle data/phm_component/repeat-live \
  --run-root data/phm_system_eval/repeat-live --mode live --series canonical \
  --tokens 8192 16384 32768 49152 57344 65536 98304 131072 --seeds 1 2 3
uv run --frozen --no-sync python -m scripts.phm_system_eval.analyze \
  --run-root data/phm_system_eval/repeat-live --corpus data/phm_system_eval/repeat-live-corpus \
  --series canonical --output data/phm_system_eval/repeat-live/analysis-final
```

系统同样保留三轮、六次 prompt、每轮 180 秒共享预算；事实分母和原 oracle 不放宽。工具原始 HTTP、输入/输出及前后状态保存在私有 `.raw.json`，模型只收到一份原版数据/结果与证明摘要，避免同一结果重复占用窗口。返回引用附原始文件 SHA。

本次三个配置分别使用独立 bundle 和 run root：9B/65536 为上面的八档；4B/65536 使用 `--tokens 8192 16384 32768 49152`；4B/131072 使用 `--tokens 8192 32768 65536 98304 131072`。三组均为 `--seeds 1 2 3`。更改模型窗口要重新 render bundle、创建并核对对应 Modelfile alias、重启自有 RAG/OpenCode/recorder/bridge；仅改变 runner 的 history tokens 不会改变后端模型窗口。

切换前确认所有已结束 case 的 safe_to_continue=true、超时会话 abort 已验证、OpenCode 无活动会话，再按完整进程身份停止该组自有服务。先核对原 alias/digest 并仅卸载该模型，再启动新组；Web、Entity、专用 Java/数据库和健康的自有算法实例可保留。每组保存实际 model show/ps、预热记录及代码/配置快照，预热不计入 canonical。

算法工具要求原版 `/infer` POST 本身成功并覆盖完整 ID；前后独立核验进程、有效源码以及 gateway `/rules/match` 实际端口/目标路径。不能通过 manager highlevel wrapper 读取旧 state 补成功。HTTP 错误、未知 JSON、回放标记、身份不符或取消均留下失败记录；已派发算法失败则持久隔离，停止矩阵。

## Attribution and Cleanup

`full_system_verified=true` 要求本案 completed、safe_to_continue=true、真实容器前后状态、正确模型/provider/usage、模型会话中的四个实际业务工具回执、数据库/新算法相同输入 hash、当前 RAG 手册及实际文件操作。它只表示选定链路完整执行，业务答案仍单独按固定十字段评分；报告错误可以 full=true/score=0，超时/隔离不能 full=true，基础设施不可用为 null。

显存余量至少 768 MiB，起始 RAM 至少 3 GiB。模型超长请求的实收 tokens、截断、summary/compaction、最终独立事实和业务结果分别报告；64K/128K 配置值不等于可用业务历史长度。

只停止已记录的自有 session、进程及容器。进程须同时核对 PID/start_ticks/cwd/argv；容器须核对完整 ID 与本次 label。`/stop` 或 HTTP abort 本身不能证明算法线程已经停止；隔离后须验证实例进程退出，再创建新实例和新运行目录。已有系统 Ollama 不重启；卸载模型前核对该 alias/digest 是本次加载的模型。保留镜像、失败证据与源数据，不删除其他组件或用户资料。

本次收尾曾因 Web 初始 owner 的 argv 为空而拒绝停止。随后按相同 boot/PID/start_ticks/cwd/pgid、实际 Node 路径、自有日志 stdout、从冻结 bundle 推导的精确 npm/Vite 命令，以及 Vite 子进程的 loopback 监听重新核验，另存身份说明后才停止。旧 owner 未覆盖；不能把只匹配进程名作为此类恢复的依据。

最终三个自有算法实例、各组件进程及 Java/IoTDB/DM 容器均已停止，系统 Ollama 保留且无模型驻留。DM 经 `docker stop --time 30` 后 exit 137、OOMKilled=false，因此不能称所有容器均优雅退出；这是模型测量结束后的清理记录，不是模型矩阵的 OOM。数据库、镜像、停止的容器和自有网络保留，完整身份及前后状态见 runtime evidence 的 final-cleanup 目录。

## Host Restart Recovery

本轮经历过实际环境重启。恢复时先检查真实进程、boot ID、容器状态和持久化 case 文件；旧 session handle 消失本身不足以判定任务结束。没有 result.json 的部分会话不能补写成功，也不能把剩余文件推测为终态。

容器按原完整 ID、镜像、label 核验后依次恢复 DM、IoTDB、Java，重新验证实际 Ports/NetworkID 和原版 GET 数据读回。不得重新 upload 已存在的 CSV。manager/gateway 从原 RAG 源码快照启动；通过原版 `/instances/{id}/start` 恢复自有实例，重新获取进程、端口、完整 template 和实际路由，并调用新 `/infer` 正控。旧 owner 文件保留，新 owner 使用独立恢复目录；boot ID 放 owner 顶层或 sidecar，不加入现有精确比较的 process 字典。

部分系列保持原字节，完整复测使用新的 run root、registry、bridge、recorder 和 OpenCode bundle。执行前冻结复测理由与样本口径，所有新样本都计入，不从新旧尝试中择优。正式比较注明跨重启的缓存/桌面/时间差异。结果、控制日志和验证 stdout 都写 RAG 的持久目录；本次遗失的临时旧日志只记录遗失清单，不伪造原始 stdout。
