# Defender Recovery Review — PHM Live Acceptance

**Date**: 2026-09-13。
**Target**: `review/critic-recovery.md`、`recovery-20260913/{interruption,recovery-plan-frozen}.json`、持久化结果与当前冻结代码。
**Plan SHA256**: `e90c16c0a166d4376c7776dc438ddc16e02470cff74ca1f234b2fc519a417e1f`；冻结时间 2026-09-13 05:06:48 UTC。

## Decision

**恢复方案可执行，本轮没有新增 Critical/High 阻断。** 4B/64K 另开完整 12 案、保留旧部分系列、4B/128K 继续原 15 案，符合已经确认的整体 PHM 目标。主 Agent 已接受下述归属、分母及日志遗失边界，可以继续恢复和矩阵；目前尚未完成的运行与收尾证据属于待完成工作，不是永久阻塞，也不要求用户重复确认已授权的实施。

本轮仅只读源码、JSON 和文件哈希，并写本报告。没有运行测试、模型、服务、Docker 命令或评分程序，没有改实现、服务配置、既有报告或原始数据。旧 F-01–F-03 保持 tracking 当前状态，不能因恢复方案获准而提前 closed。

## Independent Evidence Check

| Item | Defender observation | Limit |
|---|---|---|
| Reboot record | interruption 记录新 Boot ID、旧 runner 不在、三容器 exited/255、临时日志目录不存在；容器 FinishedAt 为 2026-09-13 04:57:33 UTC 附近 | 只读已保存记录；不推断重启的底层原因，也不归为模型 OOM |
| 9B canonical | 24 个 result，21 completed、3 incomplete；score 为 11 通过/10 失败/3 null，report_correct 14、full=true 15 | 原 8K pilot 不计入这 24 案 |
| 9B provider/trace | 294 个被 result 引用的 provider record 均存在、session 归属正确，request 文件在；live_chain 引用的 93 条工具回执工作区一致，私有 `.raw.json` SHA 全匹配，涉及 351 条 HTTP 记录 | 这是 result 所引用子集的文件关联检查，不等于重新执行 HTTP 或重新打分 |
| Original 4B/64K | 2 个 result 均 completed/score=1/full=true；22 个 provider 引用、8 条工具回执及对应 raw SHA 匹配，涉及 32 条 HTTP 记录 | 第三案有三轮 probe 和前两轮 business 文件，没有末轮 business/最终 result |
| Recovery 4B/64K | 首次审计时新 run root 尚无权威结果，计划明确全数执行 12 案 | 后续状态以新目录实际记录为准，不能把本审计时的未完成当作失败 |
| 4B/128K | 原冻结目录存在、没有 case/result | 仍是原 15 案计划，未跑不等于零分或通过 |
| Frozen code | 三组 14 个脚本快照相同；当前 14 个脚本与旧 4B/64K 快照逐字节 SHA 一致 | 新运行身份允许另行记录，不可借恢复修改模型任务或评分口径 |
| Derived evidence | 9B `analysis-final/{cases.json,summary.json,summary.csv}` 均在 | 本轮只检查存在性及原始计数，没有重新生成派生结果 |
| Temporary tests | 独立核验原 baseline、boundary red、failure evidence red、resource red、defender final green、critic final green 六个 `/tmp/rag-phm-research/` 路径均不存在 | 原观察仍保存在实施评审，stdout 本身已经丢失；不把旧报告中的链接当作可下载日志 |

Critic 另独立核对全部会话中引用的 110/8 个唯一原始 HTTP 档案、三组各 18 个冻结配置/代码 SHA 和 24 份 corpus manifest；其范围与本报告的 result.live_chain 子集不同，计数不相加。参见 `critic-recovery.md`；Defender 不把该额外核验冒称自己的执行。

## Five-step Decisions

没有新增独立 finding；下表按 critic 的五项恢复条件裁决，沿用既有 REQ 和 F-01–F-03。

| Condition | Step 1 — Fact | Step 2 — Reachable failure | Step 3 — Cost / impact | Step 4 — Scope | Step 5 — Decision / minimal alternative |
|---|---|---|---|---|---|
| 1. Denominator and interruption | 旧目录只有 2 个 result；`analyze.py:224` 只遍历 result | 直接引用旧自动摘要会省去中断及未启动案；末轮 report 文件或 probe 也不能替代终态 | 用中断侧记补齐计数成本低，避免把环境中断解释成模型成功/失败 | REQ-005/006 | accepted；原 12 案明确为 2 成功、1 环境中断、9 未启动，完整恢复 12 案单列 |
| 2. Frozen protocol | 计划第 7–17 行冻结模型、参数、语料、代码、窗口与评分；当前脚本 hash 相同 | 挑选两系列较好尝试，或恢复时改超时/输入，会破坏原比较 | 全 12 案复测已获授权；保存 hash 和完整案清单成本低 | REQ-001/005/006 | accepted；新 12 案全数进入主比较，旧部分系列独立保留；128K 15 案规则不变 |
| 3. New ownership | 旧 live-bindings 指向共用 `live-v1/instance-owners/seed-*.json`；进程身份及实例端口随重启变化 | 覆写该文件会让旧绑定解析到新进程；仅 PID 或旧启动回执无法证明本次 owner | 新 owner 路径、Boot ID 与启动时间记录成本低 | REQ-001/002/004/006，F-01/F-03 | accepted；保留旧 owner 原字节，新 live-bindings 只指向恢复目录中的新 owner |
| 4. Fresh live proof | `live_bridge.py:29` 缓存从空开始；`live_contracts.py:153`–`:171` 每次 GET 绑定和查询数据，`:209` 发直接新 infer | 旧健康检查、旧非空 state 或复制旧工具回执，都不足以证明新实例/新案成功 | 已有固定接口和 gate 可复用，不需为关联组件开发功能 | REQ-003/004/005，F-01/F-02 | accepted；恢复后重新读回和校验，再取得新会话的直接 infer 回执；旧数据库可保留，无需重复 seed |
| 5. Lost test logs | 六条原路径确实丢失；2026-09-12 实施评审仍记载当时红绿结果 | 把摘要写回同名文件会伪装历史 stdout；只贴失效路径也会误导交付可复核性 | loss ledger 与本轮持久日志成本低，无需重跑已完成模型矩阵来弥补测试 stdout | REQ-006 | accepted；旧观察按历史记录保留，缺失明确标注；新验证按新时间归档，不冒充旧红阶段 |

## Required Recovery Evidence

以下是继续运行和收尾应产生的记录，不表示本 reviewer 已验证恢复服务成功。

1. **保存中断与原档案**：保留 interruption、冻结恢复计划、旧 9B 完成审计、旧 4B 的两份终态和第三案局部输出。新输出不写进旧 canonical；新系列的案清单、旧系列关系及全数纳入政策在首案前冻结。旧中断案只作环境中断/未知终态侧记，不补造 result，不用 score=0 代替 null；9 个未启动案也不能混入“模型失败”。
2. **记录恢复前后身份**：保存新 Boot ID、各角色新 PID/start_ticks/cwd/argv、完整容器/image/label、StartedAt、实际 Ports/NetworkID、实例动态端口、有效源码双 hash 和 gateway 当前匹配。新 owner 单独放在恢复目录，原 owner 保持可解析。`capture_process`（`live_ownership.py:12`–`:29`）并不自动采集 Boot ID；现有 validator 精确比较整个 process 字典，因此 Boot ID 放在 owner 顶层或恢复 sidecar，不要添加到 owner.process 导致冻结代码误拒绝。
3. **使用新的执行空间**：新 run root、registry、bridge/recorder 目录、case workspace 与 OpenCode session。`runner.py:92`/`:238` 拒绝复用已存在案目录，`:83` 拒绝重复注册工作区，`:437` 按本案 session 收集 provider，`live_gate.py:60`/`:67` 要求本案 workspace 和当前 trace 回执一致。保留这些约束，不复制旧回执、会话或最终报告来预填新案。启动记录须关联新 Boot ID 和新路径。
4. **恢复后重新校验业务链**：保留原专用 DM 数据库时先通过原版 Java 读回，不因重启直接再次 seed/upload；原部署指南已经说明同名表上传可能 truncate。每 seed/每案继续核验唯一 table→item→sortie→aircraft、256 行时间/单位及 canonical hash。新算法仍消费本工作区刚取得的序列，POST 自有实例 `/infer` 本身成功，返回完整 0..255 位置；前后有效源码、进程和实际路由匹配。旧 state 仅能说明旧状态，不能补成本次成功。
5. **保持隔离与预算**：重启记录证明旧进程已不在，不证明新服务健康；保存退出/新建身份关联后才使用新 guard 生命周期。不得仅清空旧 guard 就在无法确认的进程上继续。每案仍三轮六次 prompt、每轮共用 180 秒、RAM 起始 3 GiB、整卡余量 768 MiB；unknown/abort 未确认仍停止下一案。新 warmup、实际 model show/ps、有效配置和资源基线须有新日期，不能拿重启前 warmup 当恢复后的预热证明。

恢复完整 12 案减少了 4B 系列内部跨重启的混杂，但与重启前 9B 仍有时点、缓存和系统状态差异。最终模型比较须明确这一限制，不能把所有延迟或显存差值都归因于模型大小，也不能声称两模型处于同时环境的配对实验。这不妨碍继续已冻结的容量/业务测试。

## Lost-log Record and Final Validation

原 `critic-implementation.md:68`–`:92` 与 `defender-implementation.md:78`–`:84` 的结果表示**当时观察并记录**的红绿阶段。它们保留工程历史，但不能重新变成已丢失的 stdout。后续文档应通过恢复说明或 loss ledger 注明失效，而不是删掉历史失败或回填同名伪日志。

loss ledger 至少区分：原文件路径、对应命令/测试组、原评审记录的日期和结果、遗失被观察到的时间/Boot ID、`original_stdout_available=false`、仍存的评审/永久测试路径，以及新验证日志的独立路径和时间。若没有事先保存旧日志 SHA，就记未知/null，不得拿新日志、空文件或评审摘要的 hash 充当旧日志 hash。

最终测试在模型矩阵结束、主 Agent 安排的测试窗口执行，避免与 GPU 测量并行。本轮新 live 定向、后端 unit/e2e/perf 及必要浏览器检查日志放在 RAG 持久目录，记录真实命令、退出码、时间、代码/测试 hash、依赖锁与结果；日志结束后再计算文件 SHA。已有永久回归可直接提供当前修复有效性的验证，不需要为了继续模型运行而先复演全部历史失败。

若后续另做受控缺陷注入或修复撤销来证明回归能力，应在隔离副本中进行，标为**恢复后重新构造的负控**，保留当次代码/补丁与新时间；它不能冒称重启前红阶段的原日志。本 reviewer 本轮没有执行这种验证。

交付措辞可使用：“2026-09-12 的红绿观察保留在独立评审中；临时 stdout 于环境重启后丢失。2026-09-13 后的当前版本验证见新持久日志。”不能同时声称“所有原始红绿日志均已附上”。临时测试日志遗失与已保存的模型会话/provider/HTTP 记录是不同缺口，不能因此丢弃有效实测，也不能因此忽略日志缺失。

## Completion Evidence

最终主比较应来自 9B 的 24 案、4B/64K 恢复系列的完整 12 案、4B/128K 原 15 案；各系列独立标识，保留失败、超时及 null。旧 4B 部分系列、环境中断和 pilot 单列。完成后核对实际案清单/唯一 seed、终态、provider/session、trace/raw SHA、报告文件、资源与 gate，以及派生表和原始记录的一致性。

导出附件须包含冻结计划、恢复/遗失说明、新旧身份、输入/code/config 快照、完整案与 provider/HTTP 记录、派生分析及新测试日志，生成逐文件与压缩包 SHA；凭据、用户配置和数据库物理卷保持既有排除边界。只在文件实际存在后更新 artifact index 的可下载链接。

收尾仍需完成矩阵、当前测试、diff 与分 stage 提交，再为 F-01–F-03 回填 fix commit、验证与永久回归列。自有资源停止记录需核验恢复后的新身份，不能对重启前 PID 盲目发送停止命令。无需为这些已授权工作再次请求用户确认。

## Finite Boundary

本次准入依据持久文件、现有保护代码和主 Agent 已明确接受的恢复条件。新 owner/预检、12+15 案新结果、loss ledger、新日志与最终提交仍由后续工作产生；本报告未提前填入其成功状态。完整 PHM 标记继续只表示选定的真实业务链，CSV 实际读写 DM、IoTDB 为旁路服务，模型答案正确性与真实执行完整性仍分开。
