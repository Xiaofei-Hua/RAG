# Critic Recovery Review — PHM Live Acceptance

**Date**: 2026-09-13。
**Target**: `data/phm_system_eval/live-v1/recovery-20260913/{interruption,recovery-plan-frozen}.json`、三组原 `protocol-frozen.json` 及持久化结果。
**Mode**: 有界、只读恢复方案审计；沿用 F-01–F-03 的身份、失败隔离与真实证据边界。

## Decision

**新增 Critical: 0；High: 0。恢复方案可执行，以下验收条件须保持。** 完整重跑 4B64 的 12 案并明确命名为恢复系列，比拼接重启前后样本更易解释；所有新案均须纳入，不能按成绩选择旧/新尝试。此结论不代替恢复后的实际服务、进程、数据库和资源预检，也不标记既有 findings closed。

本轮没有运行测试、模型或服务，没有修改业务实现、配置或原始数据；只读取文件、计算哈希并写本报告。审计的恢复计划 SHA256 为 `e90c16c0a166d4376c7776dc438ddc16e02470cff74ca1f234b2fc519a417e1f`，冻结时间为 2026-09-13 05:06:48 UTC。

## Persisted Evidence

| Series | Independently checked state | Reporting boundary |
|---|---|---|
| `run-9b/canonical` | 24 份 result：11 通过、10 失败、3 incomplete/null；full=true 15 案。completion audit 的三条业务 timeout 与 incomplete 对应 | 已完整持久化；8K baseline pilot 不进这 24 案 |
| `run-4b-64k/canonical` | 两份 result 均 completed/score=1/full=true；第三案有三轮 probe、前两轮 business，无末轮 business 与 result | 原计划 12 案中 2 成功、1 环境中断、9 未执行；不能以旧 2/2 描述完整模型通过率 |
| `run-4b-64k-recovery/canonical` | 审计时尚无权威结果；冻结为另开完整 12 案 | 4 档 × 3 seed，全数单列，不能从旧两案或恢复案择优 |
| `run-4b-128k/canonical` | 无已执行结果；原冻结计划为 5 档 × 3 seed | 保持原 15 案，不能提前宣称通过或记为失败 |

三组原 protocol 中各 18 项代码/配置 SHA 均与当前文件一致；14 个脚本快照也一致。`corpus-live-v2` 的 24 份 manifest 内声明文件哈希全部匹配。9B 的 294 条 provider 引用及旧 4B64 的 22 条引用均存在、对应本案 session，request 文件仍在；两组分别核对 110 / 8 个唯一工具原始 HTTP 档案，SHA 与会话回执一致，公开 trace 也与回执一致。上述检查证明这些已完成案的持久证据仍可读取，没有重新执行或重评分。

## Accepted Recovery Conditions

1. **分母与中断归因**：旧第三案标环境中断、无权威最终结果，score 保持 null/full 未验证，不能称模型超时、零分或成功。已完成的单轮 probe 可保留为局部观察，不能补造最终业务结果。`analyze.py` 只发现 result 文件，因此原系列必须另用 interruption 侧记展示中断及未执行数，避免默默漏掉。新 12 案的完整比较独立统计，旧部分系列不合并进它的分母。
2. **冻结与可比性**：恢复系列执行前保存原计划引用、配置/语料/源码/hash 及明确 case 清单；保持模型、参数、64K/128K 窗口、事实/业务评分、seed、180 秒共享预算和资源门槛。9B 与恢复 4B 跨重启、时点和缓存状态，不能将性能差异全部归因于模型大小，也不能声称这是同时环境下的配对控制。完整复测降低了 4B 内部环境混杂，不消除与旧 9B 的时点差异。
3. **新旧身份分离**：旧 result/provider/trace/owner 文件保持原字节。恢复后的 Boot ID、容器启动时间、进程 PID/start_ticks/cwd/argv、有效源码与实际 gateway 路由写新目录；新 run 使用独立 recorder、bridge、registry、会话与工作区。主 Agent 已明确新 instance owner 放 recovery 目录，不覆盖旧 owner。新 live-bindings 只连接新 owner，旧绑定仍解析到旧证据。
4. **恢复后重新取证**：旧进程退出与原容器 exited 记录只证明中断，不证明新实例健康。继续执行前须核验完整自有容器/镜像/label、实际 Ports/NetworkID、预算、Java sortie/mapping/256 行 hash、新算法有效代码与端口；每案仍要求新 infer、对应会话工具回执、完整状态和安全 gate。旧非空算法 state、旧 readiness 或重启前的 full=true 不能充当恢复后成功证据。保留原专用数据库时先读回核验，避免重复 seed/upload 覆盖数据。
5. **证据遗失声明**：旧 `/tmp` 红绿 stdout 已丢失，保留历史评审记录并另列 loss ledger，不能把其旧路径称为仍可取得的原始日志，也不能补写伪装成当时 stdout。后续当前验证日志存 RAG 持久目录、注明新运行时间；新绿验证不追溯替代历史红阶段。原始 live 会话/provider/HTTP 持久证据与这些临时测试日志的保存状况分别说明。

主 Agent 已在本轮明确接受上述条件，正在独立恢复服务。本 reviewer 没有代为确认新的运行身份或预检已经通过。真实结果仍须按固定计划与 full gate 逐案产生，最终范围限于选定 CSV→DM→新统计算法→报告链，IoTDB 旁路边界不变。
