# Critic Implementation Review — PHM Live Acceptance

**Target**: `scripts/phm_system_eval/live_{contracts,ownership,bridge,prepare,gate,resources}.py`、`runner.py` 的 live 增量，以及 `tests/{unit,e2e}/test_phm_live_*.py`。
**Mode**: 完整 critic，冷路径真实性、生命周期与验收门禁，附 FMEA / STRIDE。
**Date**: 2026-09-12。
**Requirements**: REQ-001–006；沿用设计评审 F-01–F-03，以下是同一发现的实施复核，不另建重复编号。

## Decision

- Critical: 0。
- High: 3，均已在当前实现中修复并通过永久回归；F-03 从设计欠定义的 Medium 升为实施边界的 High。
- 当前有界实现范围没有剩余 Critical/High 代码阻断，**可继续原版组件正控、最小 live 案和已冻结梯度**。
- tracking 仍为 open，等待修复 commit 与测试四向关联；本报告不提前标 closed，也不以密封测试替代真实整链记录。

Critic 独立运行一次全部 live_ 密封矩阵，**82 passed in 2.45s**。未启动容器、服务、数据库、真实算法或 LLM，未触碰关联仓库、业务实现或原始测评记录。本轮仅新增自己的三份永久负控及本报告。Defender 的独立红日志已逐一读取；其负控也包含在此次 82 项独立复跑中。

## Findings

### F-01 — Owned Fresh Inference Must Survive Routing, Provenance and Failure Boundaries

- **id**: F-01
- **label**: issue (blocking, must-fix; implemented and regression verified)
- **severity**: High，依据 critic 模板 §2 High(a)：普通新推理路径成立，但实际路由、来源标记、异常响应、隔离和完整门禁边界原先未闭合。本项是冷路径验收，不改 RAG 热路径。
- **location**: `live_ownership.py:27`、`:70`；`live_contracts.py:13`、`:181`；`live_bridge.py:44`、`:126`、`:180`；`live_gate.py:16`；对应 REQ-004/005/006、AGENTS 不可用≠0 与测试密封性。
- **symptom**: (1) 实例模板、PID、有效代码和监听端口都正确，但 gateway 运行规则将 infer/state 转到其他端口或路径，旧验证仍通过。Critic 以真实 `verify_owned_instance`、仅 fake HTTP 与 `/proc` 捕获复现三项失败。(2) Defender 保留真实 ownership 路径，分别将 manager/connections/before/infer/after 标为 replay，或返回未知 shape，旧实现仍标 live 或向外 500；冻结 context 的 source SHA 与实际 owner 不同也未被拒绝。(3) 新 infer HTTP 500 会降级，但旧 trace 丢失该失败状态和正文。(4) 已有有效工具和报告时，旧 full gate 未要求本案 completed 且 safe_to_continue=True，可能对中断或隔离案仍标完整执行。
- **impact**: 外部或旧证据可能被赋给自有新执行；异常缺乏可复核原文；中断/隔离案可能被计入完整整链，破坏实际能力与基础设施失败的归因。
- **root_cause**: 旧实现以声明中的模板/监听代替有效转发规则，以成功形状代替来源验证，且失败证据与最终状态条件没有贯穿到验收门禁。
- **recommendation**: `live_ownership.py:70` 在 infer 前后调用原版 `/api/smgr/rules/match`，核验实际 rule 名、启用状态、literal loopback 自有端口、目标路径和禁止 static 替代；`live_contracts.py:13` 统一拒绝 replay 与未知 shape；`live_bridge.py:139` 将 context source 与已核验 owner 对齐；在 response hook 中先保存失败 HTTP，再校验；`live_gate.py:18` 必须同时要求 completed 与明确安全状态。上述最小修复均已实施，无需修改上游 manager/gateway。
- **verification**: routing 原始三红见 `live-critic-routing-red.log`；Defender 来源/shape/source 反例见 `phm-live-defender-boundaries-red.log`；失败原文见 `phm-live-defender-evidence-red.log`。永久 `test_phm_live_critic_lifecycle.py` 验证跨 workspace 不借用、失败刷新清空缓存、Event 控制的已派发 infer 被取消后持久隔离，重建 bridge 后仍禁止新案 HTTP；这些生命周期测试首跑即绿，不声称其存在红阶段。`test_phm_live_critic_gate.py` 固定其余完整证据，仅替换 status/safe 的四项反例均拒绝，已完成但报告错误的正控仍允许 full=true、score=0；该文件在修复后首次执行即绿，也不声称红阶段。所有上述永久用例纳入最终 82 passed。
- **status**: verified-by-test-test_phm_live_critic_routing / test_phm_live_critic_lifecycle / test_phm_live_critic_gate / test_phm_live_defender_boundaries；tracking open，等待修复提交。

实际 gateway 契约独立对照原版 `openarch_algo/algorithms/openarch_gateway/main.py:114`–`:120`、`:164`–`:190`、`:250`–`:252`：匹配使用运行时规则，manager 模板并非转发事实来源。当前前后两次核验均保存实际匹配结果。客户端 execution_id 仍是客户端关联 ID，没有冒充上游提供的运行 ID。

当前 `.raw.json` 在响应缩减前保存完整 tool_record 与逐个 HTTP 状态/正文/哈希；公开工具返回保留业务数据、证明摘要及原始文件 SHA，避免向长上下文重复送入整份证明。故模型看到的摘要与磁盘原始档案是不同层次，交付应保留这个区别。无响应的传输失败不编造 HTTP 状态或结果。

### F-02 — A Valid Database Binding Must Belong to This Frozen Scenario

- **id**: F-02
- **label**: issue (blocking, must-fix; implemented and regression verified)
- **severity**: High，依据模板 §2 High(a)：数据库数据和持久绑定分别有效，仍可能在参数/配置边界被归给另一个本案身份。
- **location**: `live_bridge.py:102`；`live_contracts.py:76`、`:134`；`live_prepare.py` 的原版 Java 准备及 live 派生；对应 REQ-001/003/004/005/006。
- **symptom**: registry 的 binding 指向另一架飞机、架次或表，fake Java 返回与该 binding 一致的真实形状、同样的 256 行与 hash，旧 bridge 只验证 binding 自洽，仍回答当前 scenario 的固定工具参数。Defender 三个独立反例在其初始 15 failed / 1 passed 中复现。另 mappings HTTP 500 虽然正确降级，旧 trace 却没有保存实际失败正文和状态。
- **impact**: 一条真实数据链被赋给错误的业务对象；失败档案不能独立区分关联故障、接口故障和模型参数错误。
- **root_cause**: 已有数据库关联验证没有再连接到冻结 scenario 的 aircraft/flight/table；失败提前抛出时局部 HTTP 证据被丢弃。
- **recommendation**: `live_bridge.py:105` 在获取时序前严格比较 registry binding 与 scenario aircraft_number、flight_num、固定 request.tableName；仍由 `fetch_bound_series` 独立 GET 实际 sortie/mapping 并比对 frozen rows hash。失败 HTTP 由同一 response hook 在校验前留存。上述修复已实施，不放宽 hash 或真实绑定要求。
- **verification**: `test_different_valid_binding_cannot_answer_this_scenarios_fixed_arguments` 固定同样数据 hash，仅改变三种身份，均 unavailable、score=None；`test_same_uploaded_data_cannot_hide_absent_or_wrong_mapping` 覆盖实际关联缺失/错误；`test_failed_upstream_response_is_preserved_in_owned_evidence` 的 mappings=500 用例要求 owned JSON 证据中同时保留 sentinel 正文和实际状态。`test_phm_live_database.py`、`test_phm_live_seeding.py`、`test_phm_live_contracts.py`、`test_phm_live_corpus.py` 固化真实 Java shape、上传/回读、有限数值、0-based 完整结果与派生数据冻结；最终矩阵全绿。
- **status**: verified-by-test-test_phm_live_defender_boundaries / test_phm_live_database / test_phm_live_seeding / test_phm_live_contracts / test_phm_live_corpus；tracking open，等待修复提交。

原版 GET 返回的 sortieId、itemId、mappingId 使用严格整数检查；mapping 的 csvTableName 按已冻结的单个 `csv_` 前缀规范化。算法只消费同一 workspace 的已验证序列，失败刷新先删除旧序列。prepare 从原版新增架次列表取得真实 ID，再通过 GET 与 readback 认证；不会将上传参数或响应中的自称 hash 当作数据库证据。

live 派生保留原 history 与 telemetry，移除 replay 响应，按真实 source 身份与统计分数方向更新必要 context/手册规则后重冻 manifest；oracle 仍在模型目录之外。密封测试能证明派生和接口契约，不能代替真实 Java/DM 的事务与持久化运行记录。

### F-03 — Actual Published Ports and Attached Networks Must Match the Owned Deployment

- **id**: F-03
- **label**: issue (blocking, must-fix; implementation severity raised and regression verified)
- **severity**: High，依据模板 §2 High(a)：设计阶段只是资源/namespace 定义不足，原为 Medium；实施反例表明实际公开端口或外来网络也会得到 verified，已成为明确安全与部署验收边界缺口，故升级 High。本项检查冷路径自有部署，不宣称当前真实容器已发生这些错误发布。
- **location**: `live_resources.py:11`、`:36`；`runner.py:284`、`:489`；对应 REQ-002/005/006、AGENTS loopback 与自有资源边界。
- **symptom**: HostConfig.PortBindings 和 NetworkMode 正确，但 NetworkSettings.Ports 实际为 null/空、公开地址或额外数据库发布，旧 validator 仍返回 True；同样，实际 Networks 缺少 frontend、网络 ID 被替换或附加外来网络也可通过。Defender 独立永久负控复现 7 failed / 1 passed。
- **impact**: 声明中的 loopback 和专用网络不能证明实际暴露/归属，full gate 可能认证不符合冻结边界的运行环境。
- **root_cause**: 旧验证只比较 Docker 配置意图，未比较实际发布端口和全部实际网络身份。
- **recommendation**: `live_resources.py:14` 读取实际 NetworkSettings，精确核验有发布值的 Ports；IoTDB namespace owner 只能发布 127.0.0.1:18001，DM/Java 不自行发布；实际 Networks 的完整 name→NetworkID 集合必须等于事前冻结 owner.networks。保留完整容器/镜像 ID、label、运行/OOM、privileged、CPU、memory/swap 和 Java 共享自有 IoTDB namespace 验证。上述修复已实施，并在案前/案后调用。
- **verification**: `tests/unit/test_phm_live_defender_resources.py` 七红见 `phm-live-defender-resources-red.log`，修复后与同 scope 的 HTTP 边界共 26 passed。Critic 最终 82 项包含该文件与 `test_phm_live_resources.py`，验证实际缺失/公开/额外端口及缺失/替换/外来网络均拒绝，精确自有配置正控通过；所有 subprocess/inspect 输入均为密封 fixture，没有启动或调整真实容器。
- **status**: verified-by-test-test_phm_live_defender_resources / test_phm_live_resources；tracking open，等待修复提交。

## Evidence Ledger

日志均位于 `/tmp/rag-phm-research/`。初始失败计数只描述当时的具体集合，不能相加当作独立缺陷数。

| Evidence | Result | Meaning |
|---|---|---|
| `live-critic-routing-red.log` | 3 failed, 2.44s | Critic 实际 gateway 目标负控及必须调用 match 的正控先红 |
| `live-critic-lifecycle-check.log` | 3 passed, 2.49s | 生命周期补充验证，首跑绿 |
| `live-critic-routing-lifecycle-green.log` | 6 passed, 2.58s | 路由修复后与生命周期联合复核 |
| `live-critic-full-gate-check.log` | 5 passed, 2.36s | full gate 修复后新增测试，首跑绿 |
| `phm-live-defender-boundaries-red.log` | 15 failed, 1 passed, 1.81s | 独立来源、shape、source 与场景绑定反例 |
| `phm-live-defender-evidence-red.log` | 2 failed, 16 passed, 1.83s | mappings/infer 失败原始 HTTP 证据缺失 |
| `phm-live-defender-resources-red.log` | 7 failed, 1 passed, 2.29s | 实际 Ports/Networks 与配置意图不一致 |
| `phm-live-defender-final-green.log` | 26 passed, 1.96s | Defender 自有边界最终复核 |
| `phm-live-critic-final-green.log` | **82 passed, 2.45s** | Critic 一次独立运行全部 live_ 单元和进程内 E2E |

Critic 最终命令，工作目录为 `/home/outsiderzz/Projects/PHM-integration/RAG`：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
OPENAI_BASE_URL=http://127.0.0.1:9/v1 \
uv run --frozen --no-sync python -m pytest \
  tests/unit/test_phm_live_*.py tests/e2e/test_phm_live_*.py -q \
  > /tmp/rag-phm-research/phm-live-critic-final-green.log 2>&1
```

本轮 runner 复核仅覆盖 live 分支与 full gate；没有重跑既有全量后端、浏览器或模型矩阵。主 Agent 的 `phm-live-prepilot-green.log` 另含其指定 runner 回归，为 84 passed；这不是 critic 的 82 项命令，二者不混写。

## FMEA

本轮是合成业务的真实性验收，没有实际维护决策，故不套用航行安全 S=4/5。

| Component | Failure mode | Effect | Current control | S | O | D | RPN | Finding |
|---|---|---|---|---|---|---|---|---|
| Inference ownership | 配置正确但实际 gateway 错目标；replay/未知 shape | 执行来源错误或不可用冒成功 | 前后有效路由+进程/源码+响应来源校验 | 3 | 3 | 3 | 27 | F-01 / High(a) |
| Lifecycle/full gate | 取消后复用或中断案仍 full | 跨案污染、错误认证完整执行 | 先持久隔离、取消重启负控、completed+safe gate | 3 | 2 | 3 | 18 | F-01 / High(a) |
| Database binding | 真数据与另一有效绑定回答本案 | 业务归属错误 | scenario 与实际 GET 双重绑定、hash、workspace cache | 3 | 3 | 3 | 27 | F-02 / High(a) |
| Failure archive | 正确降级但原始失败丢失 | 无法复核归因 | response hook + 不可变每调用原始档案 | 3 | 2 | 3 | 18 | F-01/F-02 |
| Container boundary | 配置意图遮蔽实际公开/外来网络 | 部署边界错误认证 | 实际 Ports 与完整 NetworkID 精确集合 | 3 | 2 | 3 | 18 | F-03 / High(a) |

## STRIDE and Invariants

| Area | Bounded conclusion |
|---|---|
| Spoofing | 核验真实 gateway 目标、PID/start_ticks/cwd/argv、有效双文件 hash、template 与 context source；replay 标记拒绝 |
| Tampering | 本案 manifest/输入 hash、实际数据库关联、工作区缓存隔离；旧 canonical 原始数据未改；固定 trace 与会话工具输出一致才纳入 full gate |
| Repudiation | `.raw.json` 保留失败/成功 HTTP，公开输出附其 SHA；本次直接 POST 结果与输入 hash 绑定；不把客户端 UUID 称上游运行 ID |
| Information disclosure | actual inspect 仅记录选定非 secret 字段；凭据/oracle 不进入工具工作区，原本隔离规则保持；本轮没有读取或打印实际凭据 |
| Denial of service | 持久 quarantine 阻止未知执行继续，资源硬预算与实际端口网络验证在案前/案后；未停止或修改非自有进程 |
| Elevation | 自有完整容器身份/label、privileged=false、literal loopback 发布和专用网络集合；本轮没有放宽原版服务权限 |
| None and state | 不可用工具 score=None；未完成/隔离 full=false；完成但报告错误允许 score=0，与真实执行真实性分开；没有 shared_state 或热路径变更 |
| Tests | 永久测试均在 tests，使用 tmp_path、HTTP mock 与受控事件；无真实 GPU、数据库或 Docker 调用 |

## Remaining Acceptance Boundary

- **praise (non-blocking)**：先验证自有目标，再直接新 infer；失败不回退旧 state/replay。取消后的持久 guard 在 bridge 重建后仍有效，闭合了跨请求、跨进程重用窗口。
- **praise (non-blocking)**：full_system_verified 与业务正确率分开，且 full 必须本案完成且安全。有效整链上的错误报告可以为 0 分；超时、缺少必需链路或隔离不能据旧结果转为成功。
- **suggestion (non-blocking)**：真实交付继续单列 Java 三 seed 读回 hash、运行有效源码与路由、当次镜像/许可/容器边界、真实会话 provider 归属、实际报告文件和工具原始档案。主 Agent 已报告这些准备正控中的部分通过，本 reviewer 未重复服务调用，不能以本报告替代其运行证据。
- **suggestion (non-blocking)**：full_system_verified 只指选定 CSV→DM→原版统计新推理→报告链；IoTDB 当前是旁路启动服务。不得扩写成所有 PHM 功能、真实故障诊断能力或生产可用性已验收。
- **suggestion (non-blocking)**：live 与旧 replay 的手册/算法证据形状和 source 身份有必要差异，报告应保留派生 manifest 和差异，不能把两组结果解释成只有基础设施一个变量改变。

当前实现准入不代替最小真实 live 案、固定梯度、完整仓库矩阵、浏览器回归和修复提交。此有界评审范围内的代码阻断已解决；最终交付与 tracking 闭环仍按真实证据完成。
