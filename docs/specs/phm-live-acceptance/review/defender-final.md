# Defender Final Review — PHM Live Evidence and Cleanup

**Date**: 2026-09-13。
**Target**: 新 4B 两组的 result/session/provider/bridge、三个系列的 completion/analysis、`final-cleanup/{cleanup,web-identity-reconciliation}.json`、`review/critic-final.md`。
**Mode**: 有界只读审计；不执行测试、模型、服务、评分程序或重型归档，仅解析已存 JSON、读取源码并计算所选文件 SHA。本轮只写本报告。

## Decision

**本轮会话归属、原始回执、分数口径及已保存清理证据没有新增 Critical/High 阻断。** 新 4B 两组均完成冻结案清单，回执能关联到各自新会话、恢复后的自有算法实例和原始 HTTP；清理目标与自有身份记录吻合，Web 的特殊核验没有退化为仅按进程名停止。

这是上述证据范围的结论，不是整个仓库或最终交付已通过。完整工程测试、密封性检查、归档可下载性和 fix commit/tracking 仍由主 Agent 完成。尤其 pytest 的通过计数不能替代运行数据未被测试改写的检查；主 Agent 新报告的测试密封问题将另按 `phm-test-data-isolation` 评审。本报告不提前填成功、不修改模型结果，也不要求重复确认已经授权的工作。

## Independently Checked Evidence

| New complete series | Terminal cases | Business P/F/U | Correct report | Full chain | Provider records / assistant messages | Unique PHM receipts in session |
|---|---:|---:|---:|---:|---:|---:|
| `run-4b-64k-recovery` | 12 | 7 / 5 / 0 | 9/12 | 8/12 | 133 / 133 | 46 |
| `run-4b-128k` | 15 | 8 / 7 / 0 | 10/15 | 8/15 | 150 / 150 | 51 |

两组的案清单分别精确为 4 档×3 seed 和 5 档×3 seed，12/15 个 session 均唯一。每案 session-created 的 ID/directory、全部 message.sessionID、assistant 的 modelID/providerID、provider record 的 session/model 均匹配；所有 283 条 provider 记录为 completed、usage_available=true，request 文件均存在。两组全部 result 的 model_attributed、provider_completed、usage_verified、safe_to_continue、resource_gate、window_applied 均为 true。

64K 模型是 `phm-qwen3-5-4b:ctx65536`，digest 为 `c727d70306002e9d13bd0ad52e9da8d890ed532d9a75ffafa21ce2ac9ddec6ca`；128K 模型是 `phm-qwen3-5-4b:ctx131072`，digest 为 `0519aaa137392a2c9bb0110e56052cc822dee8313e0c6f7a38ae315b0df9b125`。会话中的 provider 均为 `phm-local`。

从各组所记录输入 token 数最小和最大的请求做原始 wire 抽查：

| Series | Provider directory | Actual input tokens | Request/response check |
|---|---|---:|---|
| 4B/64K | `51652a9acf2c4e008d10091c46d46a9d` | 4,811 | request.json 和 response.body 的 SHA 均匹配 record；请求及 SSE 返回 model 均为本组 alias |
| 4B/64K | `2d3aa4978e254b0a8a5367e747960c46` | 61,282 | 同上 |
| 4B/128K | `755988a15bb4454abc9b2f43da652510` | 4,811 | 同上，本组为 ctx131072 |
| 4B/128K | `f78ad84551ae4d5ebe3d5c6c7dcc6d9e` | 122,520 | 同上 |

该抽查不是把所有请求正文重新运行或重新打分；metadata 关联覆盖两组全部案，wire 正文 SHA/model 抽查为上表四条。

## Receipt and Fresh-Execution Attribution

两组会话中 46/51 个唯一业务回执与 `bridge/<evidence_id>.json` 完全相等，workspace 均为本案；对应 `.raw.json` 全部存在，SHA 与公开回执的 raw_evidence_sha256 相同。result.live_chain 引用的 43/50 条工具回执均能在本案会话中找到，未发现借用旧 4B 系列、其他 workspace 或其他模型系列的回执。

其中被 live_chain 选中的算法回执分别为 10/11 条。独立读取其私有 HTTP 和完整 proof，均满足：

- 前后 process 精确等于本 seed 的恢复 owner，source SHA 和实际 base.py/server.py 哈希与该 owner 一致。
- 实际直接 POST `/infer` 有且只有一次，HTTP 200，原返回值等于记录的本次 result；不是通过 highlevel wrapper 或仅读取 state 得出成功。
- 原输出为一个结果批，256 个 ID 恰为 0..255，256 个单列输出均有限。

`live_gate.py:60`/`:67` 的 workspace/trace 匹配、`runner.py:437` 的 session 过滤及 `live_contracts.py:209` 的直接 POST 边界在这些新案中有持久证据支撑。算法回执数大于 full=true 案数并不矛盾：算法成功后仍可能缺文件读取或报告契约，不能仅因一次算法成功就让整案通过。

## Score, Full and Null Decisions

| Case | Independently observed state | Verdict |
|---|---|---|
| 4B/64K recovery `seed-01-history-32768` | 三轮完成、完整工具链，full=true、score=0；报告与 oracle 仅 algorithm_version 不同，缺少 `source-git:` 前缀 | accepted；真实链完成与严格报告正确分开，不能事后加分 |
| 4B/64K recovery `seed-01-history-16384` | 报告正确但未完成要求的 read 操作，required_tools_completed=false、full=false、score=0 | accepted；完成一次写文件不能替代被冻结的读取与编辑/写入契约 |
| 4B/128K `seed-03-history-32768` | 报告正确，但算法参数错误、没有成功算法工具完成，full=false、score=0 | accepted；这是模型的工具调用失误，记录中没有把真实基础设施不可用改成 0 |
| 9B `seed-02-history-16384` | 报告已正确，但末轮 business=timeout，abort_verified=true，result=incomplete/score=null/full=false | accepted；保留生命周期超时，不用正确文件补终态成功 |
| 9B `seed-02-history-57344`、`seed-03-history-57344` | business=timeout、abort_verified=true，incomplete/null/full=false | accepted；没有把超时填成模型零分 |

五步判断：事实由上述原 result、round 文件、会话及冻结 truth 核验；失效边界实际可达，例子已发生；保持原判断没有额外模型成本；范围属于 REQ-004/005/006；既有“结果正确、操作完成、真实链路、基础设施可用”分开记录已经足够，不能用重新解释字段或补旧回执替代。

两组 analysis-final 的汇总与独立 result 计数一致；最终字段命中分别为 27/36、41/45。critic-final 另独立核对全部 51 案、34 行分档表、共同档位及补充诊断，本报告没有重复其全部统计工作。总 full=true 为 31/51，只支持这些案选定链路完整，不支持“全部 PHM 功能”或自主任务验收通过。

## Cleanup Ownership

### Ordinary Processes and Containers

`cleanup.json` 中三个算法 process 均精确匹配 `recovery-20260913/instance-owners/seed-*.json`。Entity、manager、gateway 的父进程 PID/start_ticks/cwd/argv 与 final-cleanup 封存 owner 相同，Boot ID 均为 `8f349603-9590-4e6b-adff-b5008eb3e7cd`。记录的 cwd/参数都指向本次 RAG 运行目录、指定原码入口及本次端口。

三容器的完整 container_id、image_id 和 owner_label 与 128K 的 live-components 一致，停止后均为 Running=false、stopped_verified=true。停止顺序为 Java、IoTDB、DM；退出码分别 143、143、137，OOMKilled 均为 false。DM 的 137 属于 06:15 清理记录，不能改写为“全部优雅退出”，也不能据此声称模型测量发生 OOM。

算法 manager_status_after 仍记录 RUNNING，但同时保存实际目标进程 exit_verified=true。接受清理判断的依据是原进程退出记录，不是异步 manager 缓存状态或 `/stop` 的成功消息。本轮未重新访问已停止进程；这些是当时保存的退出核验记录，不能冒称本轮主动探测。

两组 `switch-out.json` 的 OpenCode、recorder、bridge、RAG 父进程也与各自 service-owners 精确匹配；子进程记录仍指向同组的 uvicorn/Milvus 或已知启动链。卸载回执仅涉及对应 alias，digest 与本组测量一致，卸载后 resident=[]。最终 cleanup 记录 Ollama 仍响应 0.24.0、无驻留模型；其说明未对原系统 Ollama 执行停止/重启，也保留数据、镜像、网络和 clone。本报告没有调用 Ollama 或 Docker 验证当前状态。

### Web Identity Reconciliation

- **Step 1 / Fact**：封存 `web-ownership.json` 的 argv 确为 `[""]`；与 reconciliation.recorded_owner 逐字段相同，原记录未被覆盖。说明记录明确最初停止被拒绝。
- **Step 2 / Reachability**：只看进程名称或把任意当前 argv 写回 owner，确实会绕过归属要求。本次没有这样处理：Boot ID、PID 16265、start_ticks 91799、cwd/pgid 均维持原身份，再核对实际 Node 可执行路径和自有 stdout。
- **Step 3 / Cost**：在同一进程生命周期内增加实际启动链与配置核验成本低，足以收窄归属；无需为已授权的自有服务停止再次请求用户确认。
- **Step 4 / Scope**：REQ-006 要求只停止经身份核验的自有资源，属于本次清理边界。
- **Step 5 / Verdict**：accepted。实际 npm 标题由冻结 bundle 推导，两个子进程为精确 sh/Vite 启动命令，配置指向 RAG 的 web.vite.config.mts，host/port 为 127.0.0.1:5173。cleanup 的 Web 停止集合恰为 reconciliation 中的 npm 与这两个子进程；stdout 与原 owner.log 相同，持久 web.log 也保存对应配置命令及 loopback 启动地址。没有发现扩大停止目标到同名但不同来源进程的记录。

reconciliation 的理由记录包括当时 loopback listener 核验；本轮能独立对齐命令、身份、日志与清理集合，不能重新采集已经消失的 `/proc` 或 socket。该有限边界保留，不能把本次文档审核说成又执行了一次运行时停止测试。

审计时 SHA256：cleanup.json 为 `9dc0b59d85824d3c40166db8f7318e2cfff4fdee6e99f6bce392951bccde138f`；web-identity-reconciliation.json 为 `999eeca715bd1d95200b6da99a00d9373f4e4cf43862139caf6f241598f61d02`。

## Retained Boundaries and Completion Work

旧 4B 系列仍为 2 成功、1 环境中断、9 未启动，未并入新恢复 12 案；9B pilot 独立，原 replay 结果不并入 live 的 51 案。跨重启、缓存时点和 Entity 列表增长的限制已在比较报告保留。CSV 路径实际用 DM，IoTDB 为旁路，合成规则不代表生产诊断能力；这些范围没有因本次三组完成而扩大。

temporary-log-loss-ledger 明确旧 stdout 丢失、历史评审观察保留、新日志独立归档。本轮发现其初始名单另缺 critic 实施报告引用的四条日志：`live-critic-routing-red.log`、`live-critic-lifecycle-check.log`、`live-critic-routing-lifecycle-green.log`、`live-critic-full-gate-check.log`。已通知主 Agent；其选择追加单独 addendum、保留原 ledger。本项是清单补充，不是新增 C/H，也不允许重造旧日志。

尚在进行的完整工程测试、测试物理/逻辑数据密封检查、最终归档及 fix commits 不在本次只读验收范围，仍以实际后续记录回填。尤其主 Agent 报告首轮测试产生运行数据写入，不能仅凭通过计数宣称测试矩阵全部满足交付要求。新的隔离修复需完成独立设计准入及验证，再闭环相应工程项；本报告只确认已冻结模型证据和上述清理记录的有界一致性。
