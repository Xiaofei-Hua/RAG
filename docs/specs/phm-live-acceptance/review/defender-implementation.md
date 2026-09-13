# Defender Implementation Review — PHM Live Acceptance

**Date**: 2026-09-12。
**Target**: `live_contracts.py`、`live_ownership.py`、`live_bridge.py`、`live_prepare.py`，以及后续交付复核中的 `live_resources.py`。裁决沿用 `review/critic.md` 的 F-01–F-03，不把实现反例另造为重复 finding。
**Source snapshots**: `data_module` = `5279069552176befa10cb6b4ffedc0fbfff6fc67`；`openarch_algo` = `92cf4bbc56d40d7ea394c45c4ac7fc634784f438`。

## Admission

**本次有界实现范围没有剩余 Critical/High 代码阻断，可继续真实组件正控和 live 链路验收。** Defender 独立新增的 26 项永久检查已通过；此前确认的 replay 来源混入、未知结构向外抛错、场景身份错配、失败响应丢失及实际容器网络漏验反例均已切断。F-01–F-03 保持 open，等待 tracking 的实现提交、验证与永久回归记录；本报告不提前宣布完整 PHM live、长历史矩阵或合并门禁通过。

本轮只修改两个 `tests/` 文件及本报告，所有持久路径使用 `tmp_path`。HTTP 经过真实 bridge/contract 代码和 MockTransport；所有权正控只替换进程快照读取，仍实际执行有效文件 hash、manager、connections 和 gateway 匹配校验。资源测试只使用合成 inspect 数据。未启动服务、容器或模型，未操作 Docker daemon、原始运行数据及关联仓库，也未运行全量测试。

## Decisions

| Finding | Severity | Decision | Implementation evidence | Result |
|---|---|---|---|---|
| F-01 | High | accepted | `live_contracts.py:181` 的直接 infer、完整结果及失败 guard；`live_ownership.py:27` 的实例/文件/路由；`live_bridge.py:134` 的持久隔离 | 原失败、来源与身份反例已修；真实执行验收和提交仍待完成 |
| F-02 | High | accepted | `live_contracts.py:76` / `:134` 的真实 mapping、读回 hash；`live_bridge.py:105` 的当前场景绑定；`live_prepare.py:136` 的实际创建 ID | 同数据 hash、不同业务绑定的反例已修；真实 Java/DM 整链仍单独验收 |
| F-03 | High（实现阶段升级） | accepted | `live_resources.py:11` 同时验证声明与实际端口、完整 NetworkID、容器资源与身份 | 实际端口/网络 7 项初始反例已修；不替代真实 socket 和整机余量证据 |

## F-01 — Fresh Execution, Provenance and Lifecycle

- **Step 1 / Fact**：原 `openarch_algo/asgi.py:435`–`:450` 的 highlevel 包装会在底层失败后读取旧 state，先前设计评审已有原函数控制流复现。新实现 `live_contracts.py:209` 直接 POST 自有实例 `/infer`，`:210`–`:216` 校验这次 POST 的结果和随后的 state，未调用该包装。初次实现仍有另一条可达边界：算法 manager、connections、before/infer/after 没有统一拒绝 replay 标记或限制对象形状；来源与形状验证现收敛于 `read_live_json`（`:13`）和 `live_ownership.py:51`。
- **Step 2 / Trigger**：Defender 正控使用真实所有权 validator 和两个临时有效文件。保持数据、实例和输出有效，逐一把 5 个算法 HTTP 响应标为 `synthetic_contract_replay`，旧实现仍可成功；把 manager/connections/state 或嵌套 connection 替为未知结构，旧实现有 500；把真实 owner 的 source SHA 改为另一个合法 SHA，context 仍可宣称冻结旧版本。这些反例来自同一个真实 bridge HTTP 调用入口，初次独立套件为 15 failed / 1 passed，见下方日志。修复后均返回 HTTP 200、available=false、score=null、full_system_verified=false；算法身份/状态失败还保持隔离。
- **Step 3 / Cost**：统一读取原响应并作类型/来源检查、比较当前场景的 source-git 与实际 owner、查询原版 gateway 有效匹配，成本低至中等。没有必要改原版 highlevel 行为、算法 server 或让错误结果降为模型 0 分。失败响应归档只需在已有 HTTP 边界保留证据。
- **Step 4 / Scope**：REQ-004 要求原版新执行、版本与输入绑定；REQ-005/006 要求失败不可用及可复核记录。所有反例都在本次 live 适配范围内。原版算法计算结果的 0 是合法业务数值，与工具不可用的 null 分开。
- **Step 5 / Alternative**：仅核验 manager 模板和当前 PID 的监听端口不能证明 gateway 此刻把 `/infer` 和 `/state/1` 转给这个 PID。`live_ownership.py:70` 通过原版 `/api/smgr/rules/match` 核验实例名、启用状态、目标 loopback 端口和精确后缀；推理前后都执行。原版接口已经足够，无需改关联组件或给上游伪造 run ID。客户端 `execution_id` 仅用于本地取证关联。
- **Decision**：accepted。设计的直接 infer、持久隔离与实际所有权检查已实现；当前范围可继续验收，finding 未提前 closed。

### Persistent Guard and Data Ownership

`live_bridge.py:134`–`:153` 在发起所有权请求前把隔离状态写入 registry 同目录的 `live-guards.json`。任何 BaseException 都重新保持隔离，finally 保存状态；新 app 从该路径读取 guard。仅在直接 POST、状态和后置身份验证完成后才返回可用。整个请求受单个 asyncio.Lock 串行保护，时序缓存按 workspace 区分，刷新前先删除旧值（`:103`）。

Critic 的独立 `test_phm_live_critic_lifecycle.py` 覆盖跨 workspace 借用、失败刷新后复用旧数据，以及 Event 控制取消后 bridge 重启仍隔离，报告 3 项通过。Defender 已阅读测试控制流；本轮不重复其执行或将该运行时间称作自己的独立结果。直接 infer 的失败/timeout/不完整结果永久回归位于 `test_phm_live_inference.py`，包含在 Defender 最初独立执行的 28 项基线内。

guard 表达“不可复用”，不声称客户端取消已经停止原版 CPU 线程。确认自有进程退出后重建属于后续运维步骤，不能通过删 guard 文件继续矩阵。

### Failure Evidence and Public Output

Defender 另增两项永久负控：mapping HTTP 500 和直接 infer HTTP 500。初次均已安全降级，但遍历该次自有 trace 下所有 JSON，找不到合成错误响应或状态码；日志为 2 failed / 16 passed。该缺口不能凭“工具已返回 unavailable”辩护，因为 REQ-006 还要求保留原始失败记录。

修复后的 `live_bridge.py:46` 在响应 hook 读取状态、原正文、响应 SHA 和来源标记；`:184`–`:200` 先保存完整 `.raw.json`，再将其 SHA 放入模型可见记录并缩减重复 proof。两项原负控保持不变，现均通过。完整数据、结果、前后 identity 与 HTTP 记录保留在私有 trace；模型可见 proof 保留绑定/新执行和 hash，避免同一 256 行被多份证据重复灌入上下文。该原始归档是本轮新增真实 HTTP 证据，不是 oracle 或 replay 响应。

## F-02 — Business Binding and Original Response Contract

- **Step 1 / Fact**：原 `CsvService.java:175`–`:183` 会吞掉关联插入失败，`:694`–`:695` 的 CSV 查询只按表和顺序返回数据；HTTP 成功和数据 hash 相等不能证明设备/架次归属。新 `validate_binding` 要求实际 sortie 和唯一 mapping，比较正整数 ID、aircraft、flight、item 和表，且仅按已确认规则去掉一个 `csv_` 前缀。
- **Step 2 / Trigger**：Defender 保持上游 mapping 与 registry 自洽、读回 256 行及 canonical hash 不变，只把 registry aircraft、flight 或 table 改成另一个值。旧实现仍可用这份真实但不属于当前固定参数的证据回答当前场景；三项初始失败现已通过。`live_bridge.py:105`–`:110` 在读回前把 registry 绑定关联到实际 scenario；失败时不会继续 infer。
- **Step 3 / Cost**：比较已有三个场景身份字段成本低。实际绑定仍由原版 GET 取得，不把上传请求参数回显当作存储证明；准备器不需修改 Java 事务或额外开发接口。
- **Step 4 / Scope**：REQ-003/004/005 明确要求当前业务身份和数据来源闭环，属于本设计；固定参数工具并不能替代工具背后的业务关联检查。
- **Step 5 / Alternative**：单独校验数据 hash 能证明数值一致，不能等价证明 aircraft/item/sortie/table 关系。采用独立 GET、唯一映射、当前场景比较和数据 hash 的组合是必要且足够小的方案。
- **Decision**：accepted。当前负控已切断；真实 Java 上传、GET 关联、DM 读回和新推理仍由真实运行记录证明。

`normalize_series`（`live_contracts.py:41`）按原版 DM 的大写列名和字符串数字做受限规范化，拒绝重复/错误传感器、布尔、非有限/空数值、行数不符及非递增或越界时间。`rows_digest` 对有序时间戳与规范化数值独立计算 hash。`validate_inference`（`:113`）要求 256 个从 0 开始的位置恰好覆盖、单列有限输出及有限 loss；不把 DM 从 1 开始的自增 ID 直接当作算法位置。

`live_prepare.py:22` 校验原 manifest 的各文件 hash，再在新目录派生；移除原工具 response fixture，改用明确 source-git 身份。`:43`–`:56` 正确说明原版统计值低值偏离群、常值可能全零，合成故障代码来自 current 手册明示的 10 mm/s 阈值规则。这里没有把原版算法说成返回故障代码，也没有把公开手册规则与仅供评分的 oracle 混合。原历史和时序保留，变换后的 manifest 单独计算，旧 replay 记录不改。

## F-03 — Actual Ports and Attached Network Identity

- **Step 1 / Fact**：初次 `validate_container` 只比较 HostConfig.PortBindings 与 NetworkMode，没有读取实际 NetworkSettings.Ports/Networks。parent 已报告一次实际 internal-only 容器中声明 publish 存在、实际 Ports=null 且不可访问；Defender 没有重启或操作该容器，而是独立用合成 inspect 固化同一控制流边界。
- **Step 2 / Trigger**：保持配置、完整 container/image ID、标签、预算和运行状态均正确，仅将实际端口置 null/空、改成 public bind 或增加数据库发布，四项均被旧实现判通过。另保持 NetworkMode 不变，实际移除 frontend、更换同名网络 ID 或附加外来网络，三项也被判通过。初始 7 failed / 1 passed，修复后全部通过。
- **Step 3 / Cost**：从已有 inspect 数据提取实际有效端口和网络名→完整 NetworkID，与自有冻结记录比较，成本低；无需系统级网络改动或额外端口暴露。设计阶段 F-03 为 Medium，但实现会把实际 public/额外数据库发布或外来网络仍标 verified，影响已经进入声明的隔离边界和 full gate，故接受 critic 在实现阶段升级为 High；依据为上述可触发反例，而非仅凭评审者判断。
- **Step 4 / Scope**：REQ-002 的独占网络与 literal loopback、REQ-005 的资源门槛及 REQ-006 的资源归属都在范围内。
- **Step 5 / Alternative**：声明 publish 或一次启动成功不能等价替代实际状态。`live_resources.py:15` 允许镜像声明但未发布端口的 null 值，仍要求有效发布恰为 namespace owner 的 127.0.0.1:18001；`:16`/`:32` 要求实际连接网络完整集合等于 owner.networks。Java 的 network namespace 还须指向完整自有 IoTDB container ID（`:42`）。
- **Decision**：accepted。该实现补齐已接受的 F-03，不代表单靠 inspect 已测得宿主 socket 可达、RAM 或 GPU 余量。

## Red and Green Evidence

所有命令均从 `/home/outsiderzz/Projects/PHM-integration/RAG` 执行；以下共同前缀禁止 dotenv 和在线模型来源，命令无真实 HTTP、Docker 或 GPU 调用：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
OPENAI_BASE_URL=http://127.0.0.1:9/v1 \
uv run --frozen --no-sync python -m pytest <tests> -q > <log> 2>&1
```

| Phase | Tests substituted above | Result | Log |
|---|---|---|---|
| Baseline | `tests/unit/test_phm_live_contracts.py tests/unit/test_phm_live_corpus.py tests/e2e/test_phm_live_inference.py tests/e2e/test_phm_live_database.py tests/e2e/test_phm_live_bridge.py` | 28 passed, 2.60 s | `/tmp/rag-phm-research/phm-live-defender-stage1-baseline.log` |
| Boundary red | `tests/e2e/test_phm_live_defender_boundaries.py`，初次 16 项 | 15 failed, 1 passed, 1.81 s | `/tmp/rag-phm-research/phm-live-defender-boundaries-red.log` |
| Failure evidence red | 同上，加入 2 项归档负控 | 2 failed, 16 passed, 1.83 s | `/tmp/rag-phm-research/phm-live-defender-evidence-red.log` |
| Resource red | `tests/unit/test_phm_live_defender_resources.py` | 7 failed, 1 passed, 2.29 s | `/tmp/rag-phm-research/phm-live-defender-resources-red.log` |
| Final independent green | `tests/e2e/test_phm_live_defender_boundaries.py tests/unit/test_phm_live_defender_resources.py` | **26 passed, 1.96 s** | `/tmp/rag-phm-research/phm-live-defender-final-green.log` |

永久回归只落在两个 `tests/` 文件；生产实现修订由 parent 完成。Critic 最终独立执行整组 `tests/unit/test_phm_live_*.py tests/e2e/test_phm_live_*.py`，**82 passed, 2.45 s**，日志 `/tmp/rag-phm-research/phm-live-critic-final-green.log`。Defender 已读取该日志，未为了重复输出而再次执行矩阵；该 82 项不计为自己的独立执行次数。

## Finite Boundaries and Follow-up

本轮没有可被列作 live 成绩的模型会话。parent 报告的原版 Java/DM/IoTDB 启动、原版统计新 infer，以及 Docker 增加自有 frontend 后实际 loopback 发布，属于其组件准备记录，Defender 未独立重复运行。它们尚不能替代一个包含 Web、OpenCode、Entity、Java/DM、RAG、新算法和实际报告文件的完整案。

`live_gate.py` 与 runner 的最终调度/归因由 critic 另作第二阶段复核。本报告没有独立执行其六次 prompt、三轮共用各 180 秒、算法失败后停止下一案、全链路 score 与 full 标记的集成路径；不得把本轮 26 项 green 当作该部分的验收。业务回答错误可为 0，必需服务不可用必须为 null；full 标记只说明选定真实业务链，不能表示诊断准确性或所有 PHM 功能通过。

CSV 数据在当前原版路径实际读写 DM；IoTDB 为启动旁路服务。整卡 768 MiB 余量、起始 3 GiB RAM、原版代码/有效文件身份、原始录制和来源分列要求均保留。没有以范围外为由拒绝 finding，也没有新增未转单的范围外缺陷。
