# PHM System Context Limits

**Date:** 2026-09-12 · **GPU:** RTX 5070 Ti / 16303 MiB · **Workload:** RAG 与 OpenCode 共用显卡，单用户串行。

本报告保留早期 replay 阶段的独立结果：真实 Web、OpenCode、Ollama、RAG、Entity，加上合成 Java/算法 HTTP 契约。当时未接通实际数据库及新算法执行，这批记录始终保留 `full_system_verified=false`。后续原版 Java、DM/IoTDB 与算法已在 RAG 自有环境接通；其入口和取证规则见 [live evaluation](../deployment/PHM_LIVE_EVALUATION.md)，结果见 [live comparison](phm-live-context-results.md)。新实机结果单列，不能倒改本报告分数。

组件部署与多参数规模基线见 [model selection](phm-16gb-model-selection.md)，完整复现命令见 [evaluation guide](../deployment/PHM_SYSTEM_EVALUATION.md)。9B 原始记录、实际配置和会话保存在 [9B archive](artifacts/phm-system-9b-canonical.tar.gz)，校验见 [manifest](artifacts/phm-system-9b-canonical.manifest.json)；24 份语料见 [corpus archive](artifacts/phm-context-corpus-v3.tar.gz)。

## 1. Exercised System

| Component | Actual execution | Scope |
|---|---|---|
| PHM Web | dev `e9e2ca6c478a00f1104f5d1375abfb741d92fb05` 原码 + RAG 外置 Vite；实际同源请求与浏览器代理回归 | 没有开发或提交 Web 修改 |
| OpenCode 1.18.30 | 实际 session、权限、工具、文件编辑、摘要和 provider 请求 | 每样本独立 Git 工作目录；不以模拟 LLM 代替 |
| Ollama / Qwen3.5 | 实际单 GPU 推理，固定 alias/context | recorder 保存原始流和 usage |
| RAG | 实际 BGE-M3 GPU、CPU reranker、Milvus 与手册检索 | 当前/过期手册均真实索引 |
| PHM_entity | 实际创建及查询 synthetic 任务、SQLite 与任务说明 | 源码不改；运行目录与资产在 RAG |
| Java data_module / DM / IoTDB | 按现有 DTO 与 HTTP 方法/路径回放合成设备及时序 | 未连接实际数据库 |
| openarch_algo | 按现有 ProgressResponse/ModelResult 回放已有状态响应 | 未验证新算法计算；输入 hash/version 明示 synthetic |

RAG 业务工具在本仓库实现，只开放固定业务 ID 和固定目标，不给模型任意 SQL、URL 或命令。四个 PHM 工具和 `rag_search` 的响应来自真实 HTTP 路由；回放响应携带独立来源标记，真实 Entity 响应不能混标回放。Java `code=200` 还需必需 source 成功、非空数据和身份/时间/单位一致才可作为有效证据。

## 2. Corpus and Scoring

`corpus-v3` 包含 8K、16K、32K、48K、56K、64K、96K、128K 历史，每档 3 个场景 seed，共 24 份。K=1024 tokens。相同 seed 跨长度保留同一目标机号、架次、传感器、256 行时序、算法版本和维护依据；只增长无关历史。Tokenizer 文件固定到官方 revision，并以 SHA256 核验。seed 控制语料随机性，不是 OpenCode 服务端推理 seed。

三段历史各有干扰设备、架次、单位和过期手册。六个随机事实分散在首/中/尾，探针分别询问 1、2、3 个此前未问过的键值。探针期间工具全部禁用，随后开放当轮业务工具。最终一轮每个样本只有 3 个独立事实，因此每个长度的最终事实分母是 9；此前成功的事实不并入这个分母。原文仍出现在 HTTP 请求里，也不等于模型实际完整消费，更不等于语义保留成功。

完整业务契约为：device/task→timeseries/algorithm→RAG→read 与 edit/write 报告。报告十个字段涵盖机号、架次、峰值、算法版本、故障、处置、维护周期以及三类证据来源。工具选择、参数、证据有效性、模型归属和最终文件由独立验证器判断。只写正确文件但没完成规定工具链，另计文件正确，不算完整流程通过。

每轮探针和业务 prompt 共用 180 秒，总共最多 3 轮、6 次 prompt。HTTP/会话超时或缺失指标保留 null；模型完成了但参数或文件错误才是 0。单独报告超时前文件是否已正确。每 0.5 秒采样整卡显存，包含桌面；768 MiB 余量与 3 GiB RAM 起始余量沿用组件基线。

当前 user→assistant 时间窗、session ID 与最后 user 原文共同约束 provider 归属；未来 compaction 引用旧 prompt 不会被误计到早期探针。重复 seed 也不能补独立样本分母。这两项在独立评审中有反例、修复与永久回归。

## 3. Qwen3.5-9B Results

每档 3 个独立场景。`Pass / Fail / Unknown` 分别指完整业务通过、已完成但契约错误、因超时不可评分；事实列要求正确键值对象，可容忍完整 JSON 围栏。耗时是最多六次 prompt 的整案单调时钟用时，不是首 token 延迟。

| History | Business P/F/U | Correct files | Final fact contract | Max actual input | GPU peak / reserve MiB | Median seconds |
|---|---|---|---|---|---|---|
| 8K | 3/0/0 | 3/3 | 9/9 | 22336 | 14050 / 2253 | 39.1 |
| 16K | 1/2/0 | 1/3 | 9/9 | 30337 | 14036 / 2267 | 49.9 |
| 32K | 3/0/0 | 3/3 | 9/9 | 47221 | 13956 / 2347 | 77.0 |
| 48K | 1/2/0 | 1/3 | 7/9 | 60495 | 14049 / 2254 | 120.0 |
| 56K | 0/3/0 | 0/3 | 5/9 | 52925 | 13975 / 2328 | 103.5 |
| 64K | 0/0/3 | 2/3 | 6/9 | 65536 | 14035 / 2268 | 242.6 |
| 96K | 3/0/0 | 3/3 | 2/9 | 52071 | 14049 / 2254 | 108.9 |
| 128K | 1/2/0 | 2/3 | 3/9 | 56250 | 13945 / 2358 | 131.7 |

24 案共 12 次业务通过、9 次完成但错误、3 次超时；最终文件正确 15/24。显存余量门槛全部通过，最小余量 2253 MiB，但这没有消除工具、记忆和完成时限问题。72 个探针都能唯一匹配到其真实 provider 请求；没有真值随机标记泄露。另一次真实权限负控同时确认报告可读、目录外 oracle 读取被拒绝。

8K 和 32K 各三案全通过，但 16K 有两次算法参数错误，不能推导出一个可靠性随长度单调变化的“安全最大值”。96K 三案通过业务却只有 2/9 最终事实契约命中；128K 为 1 案业务通过、2 份文件正确、3/9 最终事实契约命中。这些大历史档均有服务端消费量小于已知 user 文本下界的截断证据，不能宣称兑现 96K 或 128K 原文记忆。

派生明细见 [per-case evidence](artifacts/phm-system-9b-cases.json) 与 [summary CSV](artifacts/phm-system-9b-summary.csv)。

## 4. Qwen3.5-4B Comparison

4B 使用同一 `corpus-v3`、相同 64K alias 窗口、CPU reranker 和模型采样参数（temperature=1、top_p=0.95、top_k=20、presence_penalty=1.5）。两份官方 tokenizer 的文件 SHA 一致。独立 Entity 实例先补齐与 9B 正式矩阵前相同数量的四条 synthetic pilot 任务；实际工作目录、模型输出及输入 tokens 仍逐案记录。预热 33.1 秒单列，不进入下表。

| History | Business P/F/U | Correct files | Final fact contract | Max actual input | GPU peak / reserve MiB | Median seconds |
|---|---|---|---|---|---|---|
| 8K | 3/0/0 | 3/3 | 3/9 | 22596 | 11277 / 5026 | 33.7 |
| 16K | 3/0/0 | 3/3 | 6/9 | 37084 | 11256 / 5047 | 43.4 |
| 32K | 2/1/0 | 2/3 | 9/9 | 47052 | 11111 / 5192 | 64.3 |
| 48K | 0/2/1 | 1/3 | 9/9 | 64105 | 11246 / 5057 | 98.7 |

相同四档中，4B 为 8 次业务通过、3 次完成但错误、1 次超时；9B 为 8 次通过、4 次完成但错误。4B 最终文件正确 9/12，9B 为 8/12；4B 的额外正确文件来自超时案，不能计成完整会话成功。4B 显存峰值 11277 MiB、最小余量 5026 MiB，且各档中位耗时更短。小样本没有证明 9B 在所有 PHM 任务上都优于 4B。

最终键值事实契约方面，4B 为 27/36，9B 为 34/36。4B 8K seed 1 返回包含正确值的数组，缺少要求的字段绑定；seed 2 返回过不完整 JSON。这类结果违反输出契约，不能据此断言其完全没有记住内容。9B 更稳定的结构化事实恢复，加上原生工具集的较好表现，支持其作为通用主模型的受限候选；4B 更适合有确定性校验、任务状态外置的固定流程。两者均未达到完整自主 PHM 的验收要求。

4B 没有继续执行 56K–128K 的 PHM 会话梯度，这些档位属于未测；此前独立 native 128K 事实测试也不能填补该空白。原始记录见 [4B archive](artifacts/phm-system-4b-canonical.tar.gz)、[manifest](artifacts/phm-system-4b-canonical.manifest.json)、[summary CSV](artifacts/phm-system-4b-summary.csv)。

## 5. Observed Failure Mechanisms

16K 的 seed 1/2 没有成功消费算法工具：出现参数错误，最终算法版本/来源缺失。32K 同类三个场景能通过业务链，说明少量生成任务的正确率不随历史长度单调变化；不能以一次较长档通过推导所有短档稳定。

48K seed 1 最终探针实际输入 60495 tokens；三段原文均仍在请求中，早期和中段事实却未恢复，尾部事实正确。该样本随后成功完成业务报告。这同时说明：原文存在不保证语义保留，重新取证后的报告正确也不能证明历史没有丢失。该探针之后才发生自动摘要，不能把此前错误都归因于摘要。

56K 三个样本的完整历史仍在发往 provider 的请求里，但最终探针实际输入仅 48848–49400 tokens，低于已知 user 文本 token 下界，出现截断证据；最终事实命中下降且业务均失败。用户历史预算与总上下文是不同量，系统提示、工具定义及工具结果消耗了额外空间。

64K 三个样本均因最后一轮会话/摘要过程未在预算内结束而超时；其中 seed 1/3 已写出正确报告，seed 2 文件仍错误。文件正确与可交互闭环不是同一验收条件；超时分数保留 null，不能报 0，也不能据文件正确改称成功。统计表已单列已评分、失败与不可用样本。

## 6. Deployment Implications

仍以 Qwen3.5-9B Q4_K_M、64K 总窗口、BGE-M3 GPU + CPU reranker 作为受限候选。现有组件测试证明其在 CPU reranker 条件下的共享显存较稳，但其工具与业务可靠性没有达到无人值守验收。4B 在相同四档的业务通过数与 9B 相同、显存峰值低 2773 MiB，中位耗时也更短；其最终结构化事实契约命中较少，选型需按实际任务权衡。

实际使用应限制会话内活动历史，把大段时序、旧会话和仓库资料留在可检索存储中，按任务读取；报告引用设备、架次、时间/单位、算法版本和证据 ID，最终由确定性校验与人工复核接住错误。64K 只能作为模型配置的总容量，不应承诺可以直接塞满 64K 业务历史。当前少量场景不足以给出生产成功率或最大安全窗口保证。

## 7. Remaining Live Acceptance

需要在专用 PHM 测试环境中提供合成设备/架次和可执行算法实例，核验本轮时序数据哈希、算法版本、新执行结果与 RAG 报告关联，再重跑同一梯度。这里没有为其他组件开发新能力，也没有迁移真实数据库。拿到环境后，真实端点失败应保持不可用，不自动回退回放后报完整系统通过。
