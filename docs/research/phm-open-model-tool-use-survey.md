# PHM Open Model Tool Use and RAG Research

**Research date:** 2026-09-13 · **Target:** RTX 5070 Ti，16,303 MiB 显存，单用户，RAG 与 OpenCode 共用显卡。

**Phase:** 调研与静态分析。收到暂停指令后已停止开发和新增评测；本文不构成生产验收，也不表示下列优化已经实施。

**2026-09-16 follow-up:** 本文提出的Thinking、输出预算与协议方向已经完成后续实测。最终仍选择Qwen3.5 9B作为受限默认：OpenCode high Thinking/8192，RAG none/T0/4096；整体PHM九案报告与真实链均9/9，但末轮事实24/27低于25/27门槛。旧8K漏工具与Thinking关闭及背景干扰一致，RAG另有预算字段和Grade契约缺陷；最终8K为9/9末轮事实，因此不支持“8K必然失去工具能力”的硬上限解释。详见[最终报告](phm-thinking-context.md#final-recommendation)。以下正文保留调研阶段当时的候选判断。

## Decision

目前可以确定下一步的候选和工程方向，**还不能确定已经有哪个本地模型满足整个 PHM 的自主任务要求**。

1. **保留 Qwen3.5 9B Q4_K_M 作为已测基线，把 Gemma 4 12B QAT 列为第一替代候选。** 前者在本机共享负载下已证明能运行 64K；后者的全局 KV heads 与滑动注意力配置使它具备有竞争力的纸面容量条件。两者均不能凭公开成绩直接获得 PHM 验收资格。
2. **Qwen3.5 9B 当前非 thinking 配置不适合作为无人校验的通用 PHM Agent。** 既有实测中，三步依赖工具链仅 4/15，长问答完整引用严格通过仅 5/45。扩大窗口没有解决这些问题；但现有结果也不足以否定 thinking、不同采样和正确工具协议下的模型能力。
3. **整个 PHM 有多条独立模型调用路径。** OpenCode、RAG 知识问答、流水线 Agent、流水线 LLM 节点、cron/节点帮助和可选 ez_agent 都需要纳入分析。换掉 OpenCode 的模型不会自动改变其余入口。
4. **优先解决工具与证据契约、协议兼容、任务状态和上下文分配。** 64K 应作为总窗口容量；常见任务先设计较短的有效证据输入，历史按需恢复。这个方向有充分依据，具体成功率和最佳预算仍要通过后续验证确定。
5. **其余候选按约束分层。** Nemotron Nano 9B v2 可作为混合架构备选；Granite 4.2 8B 可作为较短上下文或量化 KV 的备选；GPT-OSS 20B 需要重新安排显存。常见 27B 以上标签不适合作为当前共享显卡的默认方案。

本文中的“优先候选”表示值得投入下一阶段验证，**不等于模型排名或承诺优于当前基线**。历史报告中的“日常推荐”应结合本次更严格的工具与引用结果理解，不能扩展为整个 PHM 已可靠可用。

## Evidence and Scope

证据分为四类，全文分别使用：

| Evidence | What it establishes | Limit |
|---|---|---|
| 本机已有测量 | 指定模型、量化、参数、负载与任务的实际表现 | 不外推到未测模型、thinking 配置和其他业务 |
| 固定版本源码 | 当前接口、提示构造、数据流与可配置边界 | 不表示所有代码路径都已部署或实际执行 |
| 官方模型卡、论文、基准仓库 | 发布者报告的能力、结构、协议和评测方法 | 发布者成绩与本地量化部署可能不同 |
| 配置与权重元数据推算 | 排除明显不合适的容量方案，确定候选顺序 | 不替代整卡峰值、延迟和质量实测 |

本次重新核对 PHMgogogo 的公开仓库与 Web 远端。账号下可见的四个业务仓库均已纳入；Web 当前使用 `dev`，远端仍为 `e9e2ca6`，没有发现名为 `Web`/`web` 的分支。这里的“全部系统”指这四个仓库、RAG 和固定版本 OpenCode 的公开源码范围，不包含无法看到的私有插件、未提供的生产配置或外部平台内部实现。

| Repository | Inspected revision | Role |
|---|---|---|
| PHM_frontend | `e9e2ca6c478a00f1104f5d1375abfb741d92fb05`，dev | 设备工作区、OpenCode、知识问答、流水线及业务页面 |
| PHM_entity | `d6f2595ce8a318c628211380efb7ff4dd7cf9bac` | 任务、模型、结果、报警、流水线与展示资产 |
| data_module | `5279069552176befa10cb6b4ffedc0fbfff6fc67` | Java 数据服务，DM、IoTDB、多来源数据 |
| openarch_algo | `92cf4bbc56d40d7ea394c45c4ac7fc634784f438` | 算法实例、训练推理、流水线及其他运行模块 |
| RAG | `e5e7a19913d11e269ea3920f08c12465e15825c7` | 检索、问答、组件配置与既有评测适配 |
| OpenCode | `3104c1428ec91f809e5ab86631300de41eb6952e`，v1.18.30 | 工具调用、工作区文件操作、会话与上下文管理 |

模型资料和注册表查询截至 2026-09-13。来源清单包含读取快照的 SHA256、模型 revision、注册表 manifest 和本地源码定位；原始资料留在 RAG 的研究数据目录。第三方资料不因下载到本地而变成模型实测证据。

## What Tool Capability Means for PHM

PHM 所需的工具能力至少包含以下七层。仅能输出合法 JSON 的模型只满足其中一部分。

| Layer | PHM example | Failure that matters |
|---|---|---|
| 工具选择 | 知识问题用手册检索，遥测问题查询对应架次 | 不调用工具、调用不存在的工具、答非所问 |
| 参数构造 | 设备 ID、架次、时间段、参数名、数组和 JSON Patch | 名字合法但业务对象或参数关联错误 |
| 依赖执行 | 查询设备后取得架次，再读取数据、执行算法 | 提前猜 ID；把提交成功当计算完成 |
| 状态持续 | 切换任务后使用当前 workspace、模型版本和结果 | 沿用旧任务、旧实例或过期手册 |
| 错误恢复 | 数据源不可用、缺少参数、工具结构变更 | 编造成功、无限重试、把缺测当正常值 |
| 证据回答 | 把测量、算法结果和当前手册条款关联起来 | 数字正确，引用或版本错误 |
| 资源与时限 | 多次生成、检索及算法在共享显卡下完成 | 能载入模型，但整条任务超时或被截断 |

工具规划和业务正确性需要同时成立。确定性程序适合负责计算、结构检查、数据身份和持久化回执；模型仍应负责从真实工具目录中选择工具、处理分支、解释证据并完成新任务。不能通过把答案写进工具回包、预先执行必需步骤或替模型补调用来宣称模型工具能力提高。

## Public Benchmark Findings

### Comparability

BFCL 官方榜页本次读取仍标注 **2026-04-12**，对应评测提交 `f7cf735`。新模型卡中的 BFCL v4 分数不一定已经进入这个榜单。本文不以榜单缺席判断模型没有工具能力，也不把不同机构自行报告的数字排成一个统一总榜。[^bfcl]

BFCL 的静态 AST、真实用户工具请求、多轮依赖、搜索和记忆是不同维度。一个直接例子是官方 CSV 中的 xLAM-2-8b-fc-r：多轮 70.00%，但搜索 6.50%、记忆 13.98%，整体 46.68%。这支持“专用函数调用成绩不足以证明整体 RAG/Agent 能力”的判断。该榜单的 Long Context 子项也不能直接解释为通过 64K 中文 PHM 长上下文任务。[^bfcl]

τ²-bench 的任务包含环境状态、工具和规则约束，比一次 JSON 调用更接近业务闭环；但模型卡使用的环境修订、模拟用户、重试和推理预算仍可能不同。Granite 4.2 报告的是 **τ³-bench**，不能与 Qwen/Gemma 的 τ² 数字直接比较。[^tau2] [^granite42]

长上下文同样需要区别指标。RULER 检查检索、关联和聚合；MRCR 多针任务强调相似记录的区分；LongBench v2 使用另一套任务与评分。它们都比“模型声明支持多少 tokens”更有价值，却不能互相换算。RULER 论文明确指出，单个 needle 的成功会高估有效上下文能力。[^ruler]

### Candidate Evidence

以下均为公开证据，**不是本轮新增实测**。“未列”表示本次核验的一手资料没有给出可引用的该项数字，不代表 0 分。

| Model | Public tool / agent evidence | Long-context evidence | Research judgment |
|---|---|---|---|
| Qwen3.5 9B | 发布者 BFCL v4 **66.1**，τ² **79.1** | LongBench v2 **55.2**；原生 262,144 | 保留为本机已测基线；优先分析 thinking 与调用协议 |
| Qwen3.5 4B | 同表 BFCL v4 **50.3**，τ² **79.9** | 同表 LongBench v2 **50.0** | 容量充裕的受控任务备选；不能由单项超过 9B 推出总体更强 |
| Gemma 4 12B IT | 发布者 τ² 平均 **69.0**；本次模型卡未列 BFCL | MRCR v2，8 needles，128K：**43.4**；原生 256K | 第一替代候选；需要中文证据、引用和多轮工具对照 |
| Granite 4.2 8B | BFCL v4：模型卡 **52.39**、技术博客 **50.29**；τ³ **58.06** | RULER 64K **80.99**、128K **71.41** | 2026-08-25 新版；官方分数有差异，默认长缓存较重 |
| Nemotron Nano 9B v2 | 发布者 BFCL **v3** **66.9**，reasoning-on | RULER 128K **78.9**，reasoning-off | 混合架构备选；不同推理模式和旧版基准需单列 |
| Ministral 3 8B / 14B Instruct 2512 | 官方声明函数调用，给出工具模板；本次未列同口径 BFCL | 官方 256K 窗口；缺本机有效长工具证据 | 适合考察短一些的有效上下文，先解决 KV 容量 |
| GPT-OSS 20B | 官方原生函数调用、结构化输出及可调推理预算 | 官方 128K；未取得本机 PHM 对照 | 共享显存约束下不是首选，作为资源重分配候选 |
| xLAM-2-8b-fc-r | BFCL 官方 CSV：多轮 **70.00%**、整体 **46.68%** | 同榜记忆 **13.98%**；非 PHM 长问答评测 | 可研究工具专项方法，不选为唯一 PHM 主模型 |

表格逐行来源：Qwen [^qwen35]；Gemma [^gemma12]；Granite [^granite42]；Nemotron [^nemotron9]；Ministral [^ministral8] [^ministral14]；GPT-OSS [^gptoss]；xLAM [^bfcl] [^xlam]。

Granite 4.2 的两份官方资料在 BFCL 8B 一项不一致，本文保留两个原值，不自行挑选或平均；这不影响其缓存容量判断。Granite 4.1 8B 的 BFCL v3 为 68.27，可作为旧版对照；不能与 4.2 的 v4 数值相减，声称新版退步。FunctionGemma 270M 则是 Google 明确面向特定函数任务进一步微调的基础模型，官方不把它定位为直接对话模型；Mobile Actions 微调后的成绩不能代替 PHM 规划与 RAG 能力。[^granite42] [^granite41] [^functiongemma]

### Larger and Specialized Models

本次也核验了更近发布的 Qwen3.8、GLM、DeepSeek、Nemotron 与小型专用模型，避免把“最新模型”限于此前熟悉的几个名字。

| Model / family | Relevant fact | Why it is not the default on this machine |
|---|---|---|
| Qwen3.8 27B | 官方报告 Terminal-Bench 2.1 / Terminus 73.0、SWE-bench Pro 61.7 | 常见 Ollama 标签权重和投影层合计约 16.52 GiB，尚未计 KV 与 RAG |
| Qwen3.6 35B-A3B | A3B 是激活量，完整模型仍有约 35B 参数 | 已查标签合计约 21.07 GiB |
| Gemma 4 26B-A4B | MoE 总参数与激活参数不同 | 已查标签合计约 17.33 GiB |
| Nemotron 3 Nano 30B-A3B | 混合 MoE；官方 BFCL v4 53.8 | 查询的默认 30b 标签模型层约 22.61 GiB；不能外推为所有量化版本 |
| GLM-4.7-Flash Q4_K_M | 已有工具模型生态 | 查询标签仅模型层约 17.71 GiB |
| Qwen3.8-Flash-Next | 125B backbone，另有 51B n-gram 与 4B MTP；6B 为激活量 | 不属于本机 6B 小模型 |
| GLM-5.3-Flash | 官方列出 320B 总参数、18B 激活参数 | Flash 命名不代表本机可全量驻留 |
| DeepSeek-V4.1-Flash | 2026-09 新模型；552B backbone、196B Engram | 与 16GB 单卡的部署级别不同 |
| Liquid LFM2-8B-A1B | 官方实际约 8.3B 总量、1.5B 激活；使用专门调用格式 | 可跟踪低资源工具方向，尚无本机中文长 RAG 证据 |

来源为对应官方模型卡及查询到的注册表元数据。[^qwen38] [^qwen36] [^gemma26] [^nemotron30] [^qwenflash] [^glm53] [^deepseek41] [^liquid] [^weights]

更低位量化、CPU offload、专家分层加载可能改变容量，但也改变延迟和错误分布。本文排除的是这些常见标签作为**当前共享负载的默认配置**，不是断言任何 27B 模型都不可能启动。2-bit 版本能加载，仍不能证明中文引用、JSON Patch 和长工具链质量满足要求。

许可证也应在真正选定 checkpoint 时冻结：Qwen3.5、Gemma 4、Granite 4.2、Ministral 3、GPT-OSS 的上述卡片标为 Apache 2.0；xLAM 研究权重标为 CC-BY-NC-4.0；FunctionGemma 使用 Gemma 条款；Nemotron 使用 NVIDIA Open Model 条款。不同代际和衍生量化不宜按系列名推断授权，尤其不能把 Gemma 4 与 FunctionGemma、Qwen3.5 与 Flash-Next 的条款混为一谈。[^qwen35] [^gemma12] [^granite42] [^ministral8] [^gptoss] [^xlam] [^functiongemma] [^nemotron9] [^qwenflash]

## Memory and Context Analysis

### Budget Method

本机实测可见总显存为 16,303 MiB，约 15.92 GiB。部署预算至少包含：模型权重、KV 或循环状态、预填充及计算缓冲、推理运行时、embedding/reranker、桌面占用，以及可能使用 GPU 的业务算法。磁盘模型文件大小只覆盖其中一部分。

常规全注意力、单序列、FP16 K 和 V 的理论存储量为：

`KV bytes = 2 × attention_layers × kv_heads × head_dim × tokens × 2 bytes`

混合架构要逐类计算，滑动层使用实际缓存窗口，并另外计算循环状态。下面的结果不含 padding、批处理缓冲、临时张量和运行时保留，不能当作峰值显存。

| Model | Inspected weight payload | FP16 KV at 65,536 tokens | Implication |
|---|---:|---:|---|
| Qwen3.5 9B Q4_K_M | 6.142 GiB | 全注意力部分 **2.00 GiB**，另有线性注意力状态 | 本机共享负载已运行；总峰值仍明显高于两项之和 |
| Gemma 4 12B IT QAT | 模型 6.497 GiB；全部层 6.660 GiB | 全局 **1.00 GiB** + 滑动 **0.3125 GiB** | 值得优先验证；实际缓存分配和工作缓冲尚未测量 |
| Nemotron Nano 9B v2 | 本次未冻结量化文件 | 全注意力部分 **1.00 GiB**，另有 Mamba 状态 | 容量结构有潜力；不能省略循环状态和后端支持验证 |
| Ministral 3 8B | 5.609 GiB | **8.50 GiB** | 权重虽小，默认长 KV 对共享负载很不利 |
| Ministral 3 14B | 8.459 GiB | **10.00 GiB** | 两项已超过整卡；需更短上下文、KV 量化或 offload |
| Granite 4.2 8B Q4_K_M | 官方 GGUF 4.981 GiB | **10.00 GiB** | 两项约 14.98 GiB，未给 RAG 和缓冲留出合理空间 |
| GPT-OSS 20B MXFP4 | 12.846 GiB | 本文未完成其后端缓存逐项核算 | 仅权重已占大部分显存；官方 16GB 可运行不等于本负载足够 |

权重是文件/注册表层大小，不是 GPU 分配量；不同格式的 projector 是否加载也由实际文本/多模态路径决定。配置和权重来源见 [^configs] [^weights]。

Gemma 的计算需要特别说明：12B 配置是 48 层，其中 8 层全局注意力、40 层 1,024 滑动窗口；全局使用 `num_global_key_value_heads=1` 和 head_dim 512，滑动层使用 8 heads、head_dim 256。不能把滑动层的 8 heads 套到全部全局层。`attention_k_eq_v=true` 也不意味着缓存自然减半：参考实现中 K 后续经过位置变换，V 使用另一归一化路径，仍分别缓存。Ollama v0.34.0 的转换器明确写出分层 KV heads。上述 1.3125 GiB 是按真实分层配置计算的理论值。[^gemmaconfig] [^gemmaimpl]

Qwen3.5 9B 的 32 层包含 8 层全注意力、24 层线性注意力；Nemotron Nano 9B v2 的配置包含 4 个全注意力层。这解释了为何参数数目相近的模型在长上下文上的容量要求差距很大。[^configs]

### Practical Optimizations

**优先减少无关输入和重复生成，再考虑更激进的量化。** 工具调用经常重复携带系统提示、schema、历史与回包，输入整条遥测序列可能比多一次短生成更昂贵。

可考虑的容量手段及其代价如下；本轮均未实施：

| Option | Expected effect | Evidence still required |
|---|---|---|
| 缩短有效上下文，按需恢复历史 | 同时降低预填充负担与无关干扰 | 关键旧事实、任务状态和证据能否正确恢复 |
| Flash Attention 与合适的批量 | 减少注意力临时存储 | 当前 GPU、模型架构、后端实际启用情况 |
| KV q8_0 | 常规缓存约减半，含量化额外开销 | 工具参数、引用与长事实的同题对照 |
| KV q4_0 | 常规缓存约为 FP16 的四分之一 | 更严格的长输入质量对照，不作为第一选择 |
| embedding 改 CPU | 给生成模型释放显存 | 检索尾延迟、CPU 和整机 RAM 压力 |
| 单模型复用、生成请求串行 | 避免多入口额外分配 KV | 队列等待、嵌套 RAG 调用和取消传播 |
| 更大模型 CPU offload | 放宽显存容量 | 本机 CPU/RAM、预填充速度和完整任务时间 |

Ollama 当前文档将 KV 类型列为全局选项，并说明并行请求会扩大上下文内存；因此不应在共享现有 daemon 上随意改一个变量就把前后结果混为同一配置。后续若研究新后端，使用独立实例与明确版本。[^ollamafaq]

## Existing Local Results

### Qwen3.5 9B at 64K

已有专项测量固定 Q4_K_M、Ollama 0.24.0、`think=false`，GPU BGE-M3 和 CPU reranker 已预热。75 案是 15 个基础场景乘 5 个长度，实际输入约 6.2K–56.2K。没有观察到 OOM 或输入截断。

| Observation | Result | Supported interpretation |
|---|---:|---|
| 非工具问答的事实/拒答字段 | 44/45 | 在该合成资料与任务中能较好提取事实 |
| 非工具问答严格答案，含完整引用 | 5/45 | 引用归属与契约明显不足 |
| 单工具 | 13/15 | 比依赖工具链稳定，但仍有漏调用 |
| 三步依赖工具链 | 4/15 | 当前配置未达到自主任务要求 |
| 实际约 31.5K 及以上的三步链 | 0/9 | 已测长档明显失败；不能定义通用长度阈值 |
| 整卡采样峰值 / 最小余量 | 14,011 / 2,292 MiB | 该共享串行负载容量成立，不代表任意并发成立 |

三步链的 11 个失败案没有实际调用工具，最终把必需值写成 null；这些是模型行为失败，不能解释为业务服务不可用。引用失分也不只是 JSON 外面多了代码块：事后仅抽取 DOC 编号，45 个问答案仍仅 9 案能恢复预期 ID 集合。短档三步任务合计也只有 4/6，不能把 16K 命名为已证明安全的自主工具窗口。

还有一个需要控制的配置因素：该次 `temperature=1, top_p=.95, top_k=20, presence_penalty=1.5` 与 Qwen 官方 thinking 通用建议一致，而测量关闭了 thinking。官方非 thinking 通用建议为 temperature .7、top_p .8。这个差异提供了合理的研究方向，**没有证明改成推荐采样就一定修复失败**。thinking 的输出长度预算也必须单独考虑。[^qwen35]

完整冻结协议、逐档结果和原始归档在[专项报告](/home/outsiderzz/Projects/PHM-integration/RAG/docs/research/qwen35-9b-64k-focused.md)。

### Selected Live PHM Chain

已有真实链路经过 Web、OpenCode、Entity、Java/DM、原版 `analysis_stat_afd` 新推理、RAG 当前手册和报告文件。三组配置的业务通过/失败/不可用分别是：

| Configuration | Pass / fail / unavailable | Scope qualification |
|---|---:|---|
| Qwen3.5 9B / 64K | **11 / 10 / 3**，24 案 | 三个不可用是超时，不能转为模型 0 分 |
| Qwen3.5 4B / 64K recovery | **7 / 5 / 0**，12 案 | 明确命名的完整恢复系列，不混入中断前两次成功 |
| Qwen3.5 4B / 128K | **8 / 7 / 0**，15 案 | 不同长度档位，不能与另两组直接比较总百分比 |

4B/128K 在 96K 附加历史档末轮字段为 9/9、业务为 2/3，只能说明这个小样本中保留事实较好。128K 附加历史档三案均截断。9B 的某些报告正确，但必需的新算法没有调用成功；另一些完整链路成功，却因版本标记或引用字段不合约而失败。必须保留这些区别。

这条链实际使用 DM 中的 CSV；IoTDB 连接验证不等于 IoTDB 时序读写、吞吐和故障恢复验证。它没有覆盖流水线编辑、全部算法、模型注册、结果/报警资产、数据导入、外部来源或所有页面。专项 75 案使用仿真工具 DTO，也不能填补这些业务覆盖空白。

详细计数与限制见[真实链路报告](/home/outsiderzz/Projects/PHM-integration/RAG/docs/research/phm-live-context-results.md)。本文没有重新执行或重新评分这些历史结果。

## Whole-System Analysis

### Entry Points

下图表示源码中的调用关系。`ez_agent` 是可选独立模块，本次没有证明它是现有 Web 的默认路径。

```mermaid
flowchart TD
    W[PHM Web dev] --> O[OpenCode 会话]
    W --> R[RAG 知识问答]
    W --> P[流水线 Agent / cron / 节点帮助]
    W --> B[数据和业务页面]
    O --> T[OpenCode 注册的工具与文件操作]
    T --> E[PHM Entity]
    T --> D[Java 数据服务]
    T --> A[算法实例]
    T --> L[RAG 检索接口]
    B --> E
    B --> D
    B --> A
    P --> PT[view / patch / format]
    P --> PR[独立 Responses API 调用]
    A --> PN[流水线内的 LLMNode]
    PN --> PR
    R --> RG[检索工作流及生成模型]
    D --> DB[DM / IoTDB / 外部来源]
    Z[可选 ez_agent] --> CLI[ezcli 命令工具]
```

OpenCode 和 RAG 的生成调用使用 Chat Completions 路径；流水线中的直接调用使用 Responses API；Agent SDK 还会自行组织消息、工具和流事件。这些是多个客户端对模型服务的要求，不能只检查一个 `/chat/completions` 请求能否返回文本。

### PHM Frontend

Web 的 `src/api` 分别实现 OpenCode、knowledge-agent、pipelines、aircraft、csv、unified、task、display、instance 等客户端；路由包含设备工作区与算法管理。OpenCode 创建 session 和异步 prompt 时传递工作区目录，允许单独选择 provider/model；知识问答则调用 RAG 的 `/api/chat/stream`。流水线使用另一套 Agent 接口。[^webcode]

**影响：** 后续模型统一必须覆盖这些入口的配置和返回契约。仅看到 OpenCode 聊天窗口回答正常，无法推断知识面板、流水线编辑、cron JSON 或节点帮助正常。结果最终要能回到对应业务页面，文件里存在一个正确 JSON 只是其中一层。

### PHM Entity

`app/main.py` 实际挂载七组业务 router。静态扫描得到 31 个路由装饰器，涵盖任务、分析模型、分析结果、报警、流水线、CSV 导出和展示；不能仅按较旧 README 中的 Task 描述理解整个 Entity。[^entitycode]

任务创建逻辑把工作指引写入 workspace 的 AGENTS.md，其中知识类问题要求调用 **`knowledge_retrieval`**。本次固定源码和 RAG 生成的评测工具包中看到的检索工具名却是 **`rag_search`**；未发现四个业务仓库里有与前者对应的受跟踪 OpenCode 工具注册。这是需要核对的名称与注册缺口；不能据此断言用户的所有外部配置中都没有该工具。[^entitycrud] [^ragadapter]

同一设备任务列表还会包含全局任务，`initialization_required` 与列表是否为空不是同一件事。模型不能任意取第一项作为当前任务。后续证据应持续携带 aircraft、sortie、task、workspace、instance、session 的明确关联。

模型、结果、报警和展示资产的保存与读取也属于业务完成。现有评测的 `report.json` 并未替代 Entity 的模型注册、结果注册或画布保存闭环。

### Data Module

Java 控制器包括飞机/构型/架次、CSV 上传与异步任务、查询/导出、统一多来源查询，以及外部平台配置管理。数据来源分为本地与外部平台，底层包含 DM 与 IoTDB。静态路由清单记录了控制器注解；类级 RequestMapping 与方法映射需组合理解，不能简单把注解行数当端点总数。[^datacode]

工具调用必须同时解决业务含义：查询的是哪个设备、哪次架次、哪个构型参数、哪段时间、什么单位、哪个来源；上传任务是否完成；返回空数组是没有记录还是查询失败。把这些接口统称为“获取数据”的一个字符串工具，增加了模型误填参数和误判结果的机会。

**建议边界：** RAG 内的外部适配可提供清晰的只读查询与证据描述，引用现有 API。导入、配置修改和多来源同步属于原组件职责；研究需要覆盖其接口，但本项目不接管其实现。

### Algorithms and Pipeline

算法仓库含统计、机器学习、深度学习的异常检测/预测/健康评估/趋势分析，以及 framework、open_pipeline、gateway、storage、r2c2r、ez_agent、YOLO 等模块。管理入口支持算法文件与模板、实例生命周期、状态、日志、连接以及训练/推理包装。既有测量只执行了统计异常检测，无法代表全部算法。[^algocode]

一些深度学习配置可选择 CPU 或 CUDA，YOLO 的调用处没有固定 `device` 参数。因此“整个 PHM 的 16GB 预算”还应包括业务算法可能使用 GPU 的情况；此前 CPU 统计算法与 RAG/OpenCode 共存的结果不覆盖这一组合。[^algogpu]

流水线是目前最容易被遗漏的模型使用场景：

| Path | Static behavior | Model requirement |
|---|---|---|
| Pipeline Agent | 调用 `view`、`patch`、`format` | 正确处理嵌套 JSON、依赖顺序、修改后复查 |
| `patch` | RFC 6902 的 add/remove/replace/move/copy/test 判别联合 | 区分 path、value、from 与操作类型 |
| Agent instructions | 调用 `source()` 注入整份流水线基础代码 | 大量结构说明与历史同时在上下文中 |
| LLMNode | 节点各自配置模型、base URL、key；默认 Responses API | 不能依赖 OpenCode 的 provider 设置 |
| cron generation | Responses API，严格 JSON schema | 正确结构和时间语义 |
| node help | Responses API 流式输出 | 兼容对应 SSE 事件和结束状态 |

`source()` 所在 `base.py` 为 1,236 行、41,678 个字符，定义的 Node 类及子类共 25 个。这里是静态文件字符数，**没有换算成某个模型的精确 tokens**。整份代码每轮作为规则材料，会挤占历史和工具结果预算，不能把其开销漏掉。[^pipelinecode]

`view → patch → view → format → view` 的实际任务比此前四个只读 PHM 字符串工具更复杂。高 BFCL 简单调用分数无法说明模型能保持 DAG 连接、参数引用与修改后结构一致性。

### Optional ez_agent

`ez_agent` 独立配置 OpenAIProvider，暴露一个 `ezcli(command: str)`。实现会把命令拼入 `python client.py ...` 并通过 shell 执行；提示则注入 `client.doc("ezcli")`。它对模型的要求是读取命令文档、构造命令、识别输出和处理任务状态，不能当成一个无副作用的 JSON 查询。[^ezagent]

本轮未证明它已在当前 Web 中启用。若未来纳入整体系统验证，应记录真实启用路径与工具权限；不应默认把这个宽泛命令工具加入每个知识问答会话。

### RAG and Its External Contract

RAG 内部也有不同层级：

| RAG path | Current behavior | Meaning for model evaluation |
|---|---|---|
| `/api/retrieval` | 低层 dense+sparse/RRF、可选 rerank，无 LLM | 外部模型自己选择与解释证据 |
| 内部 MCP `rag_retrieve` | 共享 adaptive/corrective RetrievalWorkflow | 包含 accept/weak/conflict/empty 等工作流状态 |
| `/api/chat/stream` fast/thinking | RAG 自己的检索与生成链 | 使用独立 LLM 配置，需单独评价生成和引用 |
| 评测 `rag_search` | 调用低层 HTTP retrieval 接口 | 不能等同于执行全部 RAG 工作流 |

内部 MCP 目前是进程内实现，不是默认可供 OpenCode 直接连接的外部 MCP 服务。接口都与“检索”相关，却有不同语义；后续必须显式选择 PHM 应依赖哪一层，并保持旧接口兼容。[^ragpaths]

RAG 能力至少要分开看：资料是否齐全与有效、召回是否命中、重排是否保留关键证据、最终模型是否正确引用和拒答。LLM 换代不能找回从未入库的手册，也不能替代设备型号、版本有效期和原始观测的关联检查。关于 RAG 与直接长上下文的研究也显示，两者优劣依赖任务和检索方式，不能由更大的窗口推出应删除检索。[^raglc]

### Existing Evaluation Adapter

现有 RAG 评测适配器暴露设备、任务、时序、算法四个业务工具，描述较通用，参数以字符串为主；手册检索另用 `rag_search`。工具回包会包含任务列表及完整时序/算法数组。已留存的一个样本中，时序 JSON 约 12.6 KB、算法 JSON 约 20.5 KB；这是个别 UTF-8 回包大小，不是所有请求上限或 tokens 数。

建议研究“简洁统计 + 可追溯 evidence handle + 按需展开”的工具回包。统计由实际数据确定性计算，保存行数、单位、时间范围、输入 hash 与结果 ID；完整明细仍可读取。不能只提供预先算好的诊断结论、隐藏错误数据或将 oracle 暴露给模型。源码依据见 [^ragadapter]。

## Protocol and Deployment Findings

### Chat Completions and Responses

当前系统真实需要两类协议。Ollama 文档说明 Responses 支持非持久化请求，不支持 `previous_response_id`/`conversation` 的持久状态语义；该页面同时列出的部分能力说明并不完全一致，应以固定版本源码与后续协议验证为准。对 PHM 的直接影响是：不能假设 SDK 的全部 Responses 状态、结构化输出、tool items 和 SSE 事件都与远端服务完全相同。[^ollamaapi]

RAG 中可以产出统一部署配置或外部兼容适配，但应保留每个客户端所需的接口。不能通过默默丢掉 Responses 字段、reasoning 参数或 JSON schema 获得“请求成功”。适配未覆盖的能力需要明确报告。

### Thinking Round Trip

静态核对得到一个具体可行方向：

1. Ollama v0.24.0 与 v0.34.0 的 OpenAI 消息结构使用 `reasoning` 字段。
2. 固定 OpenCode 的 `interleaved` 配置允许 `field: "reasoning"`；transform 会把 reasoning 内容转到消息的 `providerOptions.openaiCompatible`。
3. 固定 `@ai-sdk/openai-compatible` 2.0.41 能解析响应中的 `reasoning` 和 `reasoning_content`，并把上述消息 metadata 序列化回请求；默认 reasoning 文本路径则写 `reasoning_content`。

因此，**Ollama 场景应按其 `reasoning` 字段核对工具后的回传**，不是照搬其他服务的 `reasoning_content` 配置。现有 RAG 生成的 OpenCode 配置设置 `reasoningEffort="none"`，未设置这项 interleaved 元数据。此处是可定位的兼容性研究结论，还没有运行新配置证明效果。此前关闭 thinking 的漏调用不能归因于 reasoning 回传缺失。[^thinkingcode] [^aisdk] [^ragadapter]

Gemma、Qwen、GPT-OSS 的模板和推理控制也不能混用。GPT-OSS 使用自身的推理等级与 Harmony 格式；Gemma 使用其工具/思考模板；Qwen3.5 官方服务示例指定相应工具解析器。后续需要冻结模型 tokenizer、模板、parser 与 serving 版本，而不仅记录模型名。[^gptoss] [^gemmaguide] [^qwen35]

### Backend Choice

| Backend direction | Reason to consider | Current decision |
|---|---|---|
| 当前 Ollama 0.24.0 | 已有 Qwen 本机结果，便于保留对照 | 保持历史基线；不在研究阶段改 daemon |
| 新版独立 Ollama | 新模型格式与解析支持 | Gemma QAT 的后续前置候选；版本需锁定 |
| llama.cpp GGUF | 精细控制缓存、上下文和 offload | 条件备选；验证整个 PHM 所需协议后再决定 |
| vLLM / SGLang | 官方模型服务配方、工具/结构化输出支持 | 条件备选；本机 CUDA/量化/内存和协议兼容未验收 |

暂停前曾对 Gemma QAT 执行 pull，Ollama 0.24.0 返回 **412，要求更高版本**，未进入模型权重下载。这属于兼容性前置条件，不是模型质量失败。调研已核对 v0.34.0 发布源码；没有安装新 Ollama，也没有加载 Gemma。

结构化解码值得考察：vLLM 官方文档区分 named、required、auto 的约束方式，并明确指出合法参数结构不保证高质量函数调用。它可以降低格式错误，但不能保证正确工具、设备 ID、手册版本或业务结论。该文档是当前功能说明，不是当前本机已安装能力。[^vllmtools]

## Recommended System Direction

### Keep One Main Model, Separate Responsibilities

在 16GB 共享前提下，优先研究一个主模型复用到多个生成入口。按任务分配推理预算和工具目录，不默认同时常驻多个大模型。4B 作为受控备选时也应顺序切换，不能把两套模型驻留开销漏出预算。

| Task | Model responsibility | Deterministic responsibility |
|---|---|---|
| 知识问答 | 选择证据、解释、引用与拒答 | 版本过滤、来源 ID、检索状态 |
| 数据分析 | 选择参数和算法、解释输出 | 查询绑定、统计计算、输入输出 hash |
| 工具规划 | 决定分支、选择工具、恢复失败 | 参数校验、调用回执、超时与执行状态 |
| 流水线编辑 | 生成合法 patch、理解依赖、复查 | Pydantic/DAG 校验、持久化结果 |
| 报告与展示 | 组织证据与结论 | Schema、引用存在性、文件及业务资产读回 |

这样的分工仍要求模型有实质的工具能力。面向开放任务的模型得分与固定工作流的系统完成率应分别统计；后者提升不能自动宣传为前者提升。

### Context as a Resource

建议保留 64K 总窗口作为候选服务能力，先将常见任务的有效输入设计目标设在 **约 8–16K**，复杂任务按证据需要扩大。**这是预算起点，不是当前模型已经通过的安全窗口。** 流水线现有固定提示本身较长，应单独测量和单独设预算。

可以分配为：固定身份与任务状态、当前工具 schema、当前问题、经过检索的证据、近期工具回包、必要历史与输出预留。旧历史由任务 ID 和 evidence handle 恢复；不能仅留下自然语言摘要，丢掉实例、版本和未完成动作。

64K 总窗口中要同时容纳系统提示、工具定义、用户输入、工具结果和生成内容。工具循环会持续增长；thinking 也消耗生成时间和预算。前缀缓存可以减少重复计算，不能让模型在同一个窗口中容纳更多信息。

对于长手册，优先带入相关条款和对应版本；对于长遥测，优先带入可核查统计及异常片段；对于旧会话，恢复明确需要的事实。仍应保留纯长上下文压力测试，以检查这种组织方式是否在掩盖关键事实丢失。

### Shared GPU and RAG Deployment

部署方向仍与最初目标一致：基于当前 Web dev 的契约，将 RAG 作为组件部署，统一端点配置、健康状态和版本记录。生成模型、embedding 与 reranker 的设备选择应明确；资料入库与在线问答的资源峰值分别预算。

“单用户”不等于“只有一个模型请求”：同一个页面可能同时发起 OpenCode、RAG 与流水线调用。应在模型生成请求这一层排队，而不是持有覆盖整个 Agent 工作流的锁，否则工具内部再调用 RAG/LLM 会形成等待链。DL/YOLO 使用 GPU 时也需要明确独占、让位或拒绝策略，不能沿用 CPU 算法负载的显存结论。

### RAG-only Implementation Boundary

| Can be owned by RAG later | Requires existing configuration or another component owner |
|---|---|
| 统一生成部署清单、版本锁定、健康与容量说明 | Web、Pipeline、ez_agent 的实际部署参数接入 |
| OpenCode 外置工具、RAG 外部检索契约、证据 DTO | 原业务接口缺失的持久化语义或服务端功能 |
| 对现有 API 的兼容适配、模型协议观测 | 流水线内部硬编码的整份源码提示构造 |
| 全链路可复现数据、测量与结果归档 | 其他组件的 UI 行为、算法实现与内部权限改造 |

在“其他组件不由我们开发”的约束下，RAG 可以连接已有能力并提供配置，不能保证所有硬编码行为都能仅靠 RAG 修正。若后续某个入口需要原组件修改，报告具体接口与影响，交由组件负责人处理；不在 clone 中偷偷改实现，也不删掉该入口来宣称全系统通过。

## Decision Gates Before Implementation and Verification

本节只定义后续验证应解决的问题，本轮没有运行这些项目。

### Candidate Order

| Priority | Candidate / configuration direction | Why | Reject or escalate when |
|---|---|---|---|
| A1 | Qwen3.5 9B：保留旧配置；另设正确模板、采样与 thinking 对照 | 有本机容量和失败定位基础 | 协议正确后仍稳定漏调用、错引证据或超时 |
| A2 | Gemma 4 12B IT QAT：固定新版服务，64K 总容量 | 权重和 KV 架构适合进入实际对照 | 共享峰值超预算，或中文/工具/引用不达标 |
| B1 | Nemotron Nano 9B v2 | 混合架构和公开函数调用证据 | 中文任务、模板或本机后端支持不足 |
| B2 | Granite 4.2 8B：较短窗口，必要时单独评估 q8 KV | 新版 Agent 训练及公开长上下文结果 | 为 64K 牺牲资源仍无质量收益 |
| C | GPT-OSS 20B：CPU embedding 或更短有效上下文 | 另一种原生 Agent 模型路线 | 共存预算不足或整条任务延迟过高 |
| Fallback | Qwen3.5 4B | 已有容量与长历史测量 | 只可承担已验收任务；不默认升级为通用主 Agent |

先确认协议，再进行少量可区分失败类型的同题比较，最后才值得扩大完整矩阵。每次只改变一个研究因素；模型 A 与模型 B 若同时改变提示、工具回包、量化与超时，就无法判断改进来源。

### Full PHM Coverage

| Scenario group | Required observation |
|---|---|
| 知识与手册 | 当前/旧版冲突、缺资料、多文档关联、精确来源及有效期 |
| 设备与数据 | 型号、构型、架次、时间范围和单位一致；空值与不可用区分 |
| 任务与工作区 | 切换设备/任务后不复用旧 ID；workspace 与 session 绑定 |
| 数据导入与来源 | 异步上传状态、读回、DM/IoTDB 与外部来源分别记录 |
| 算法生命周期 | 创建、启动、训练、加载、新推理、状态和输入输出关联 |
| 流水线 | view/patch/format、多节点依赖、非法 patch 恢复、LLMNode |
| 结构化与流式协议 | cron JSON、节点帮助、Chat/Responses 工具和 reasoning 往返 |
| 结果闭环 | 模型/结果/报警注册与读回、报告、展示资产 |
| 长历史 | 旧事实在首/中/尾、相似设备和版本干扰、摘要恢复、实际截断 |
| 失败与资源 | 工具缺失/超时、任务取消、重复提交、跨入口竞争和 GPU 算法 |

测试数据应采用合成但真实入库的资料与遥测，真值不进入模型可见工具。变换设备、架次、版本、阈值、源位置、工具名称和任务分支；重复同一问题的不同填充长度不能全部当作独立业务样本。

比较时保留两组：模型自主选择和执行工具；明确业务工作流辅助。必须分别报告任务成功、必需工具实际执行、参数正确、状态持续、引用、错误恢复、实际输入长度、截断、生成次数、TTFT、整条任务耗时和显存。最终任务正确也可能伴随额外错误调用，单看最终分数会漏掉运行成本与不稳定性。近期量化 Agent 研究也观察到这种隐藏差异，但它不能直接证明本机 Q4_K_M 的失败就是量化造成。[^quantagents]

现有每档三个语料 seed 太少，不能据此建立可承诺的成功率。后续应预先固定独立任务集、重复数、时限和验收阈值，报告区间及各类失败，而非看到结果后调低要求。基础设施不可用、超时和缺测单列；未知状态保持 null，不计成模型 0 分，也不能删掉后只算成功样本。

### Confidence Register

| Conclusion | Confidence | Basis / remaining gap |
|---|---|---|
| 当前 Qwen 9B 非 thinking 配置未满足整体自主要求 | 高 | 已有原始模型轨迹与真实链路结果 |
| 全系统模型入口和工具契约需要统一分析 | 高 | 固定版本源码可定位 |
| 64K 容量与 64K 可靠任务能力应分别验收 | 高 | 本机事实、工具、引用和截断结果分离 |
| Qwen 9B + Gemma 12B 是第一组候选 | 中 | 本机基线、结构预算及一手能力资料；缺同题实测 |
| 正确 thinking 回传与证据组织值得优先研究 | 中 | 可定位协议路径和输入负担；收益未测 |
| Gemma 或其他模型已优于 Qwen、已能接管 PHM | 未建立 | 无本机同条件跨入口对照 |
| 8–16K 是稳定自主任务上限 | 未建立 | 只是设计预算，既有短档也失败 |
| 全部 PHM 页面、算法与外部数据源已可用 | 未建立 | 本轮静态分析；既有实测只覆盖选定链路 |

## Research State and Handoff

本次调研已经形成可审阅的候选顺序、容量核算、全系统入口图和后续判定条件。当前继续保持研究阶段；没有新增业务代码、模型测量或服务部署。

暂停前新增的 `docs/specs/phm-agent-optimization/` 三份设计草稿暂时搁置，不能当作已确定方案。本轮启动的自有 manager/gateway 进程及 Java、DM、IoTDB 容器已停止，数据保留；现有系统 Ollama 服务保持原状，清理核验时没有模型驻留。原始 RAG 的未提交内容和其他组件源码均保留。

下一阶段的有效目标是：用上述证据先确定一个可解释的候选配置，再证明它能在实际 PHM 入口中完成工具和 RAG 任务。研究可以支持这个方向，最终可靠性必须由明确范围的真实验证建立。

## Source Inventory

来源均在 2026-09-13 核验；模型卡分数按发布者口径记录。版本、SHA 与本地静态来源索引见[研究证据索引](/home/outsiderzz/Projects/PHM-integration/RAG/docs/research/artifacts/phm-open-model-research-sources.json)。

[^bfcl]: Berkeley 官方 [BFCL leaderboard](https://gorilla.cs.berkeley.edu/leaderboard.html) 与 [data_overall.csv](https://gorilla.cs.berkeley.edu/data_overall.csv)。本次页签日期 2026-04-12；具体分项以保存的 CSV 为准。
[^tau2]: Sierra Research [τ²-bench paper](https://arxiv.org/abs/2506.07982) 与 [official repository](https://github.com/sierra-research/tau2-bench)。
[^ruler]: [RULER: What's the Real Context Size of Your Long-Context Language Models?](https://arxiv.org/abs/2404.06654)。用于解释测量维度，不用于排名 2026 新模型。
[^qwen35]: Qwen 官方 [Qwen3.5-9B model card](https://huggingface.co/Qwen/Qwen3.5-9B)，读取 revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`；表含同系列 4B。采样建议与服务示例见同卡。
[^gemma12]: Google 官方 [Gemma 4 12B IT model card](https://huggingface.co/google/gemma-4-12B-it)，读取 revision `707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7`。12B 与 26B/31B 列严格区分。
[^gemmaguide]: Google [Gemma 4 12B: The Developer Guide](https://developers.googleblog.com/gemma-4-12b-the-developer-guide/)，2026-06-03。
[^granite42]: IBM 官方 [Granite 4.2 8B model card](https://huggingface.co/ibm-granite/granite-4.2-8b) 与 [Granite 4.2 technical article](https://huggingface.co/blog/ibm-granite/granite-4-2)，2026-08-25。BFCL v4、τ³、RULER 与工具推理模式来自这两份一手资料。
[^granite41]: IBM 官方 [Granite 4.1 8B model card](https://huggingface.co/ibm-granite/granite-4.1-8b)，2026-04-29；其 BFCL 为 v3。
[^nemotron9]: NVIDIA 官方 [Nemotron Nano 9B v2 model card](https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2)。表中 BFCL reasoning-on，RULER reasoning-off。
[^ministral8]: Mistral 官方 [Ministral 3 8B Instruct 2512](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512)。不使用旧版 Ministral 8B 2410 的榜单分数代替。
[^ministral14]: Mistral 官方 [Ministral 3 14B Instruct 2512](https://huggingface.co/mistralai/Ministral-3-14B-Instruct-2512)。
[^gptoss]: OpenAI 官方 [gpt-oss-20b model documentation](https://developers.openai.com/api/docs/models/gpt-oss-20b) 与 [model card](https://huggingface.co/openai/gpt-oss-20b)。
[^xlam]: Salesforce 官方 [Llama-xLAM-2-8b-fc-r](https://huggingface.co/Salesforce/Llama-xLAM-2-8b-fc-r) 与 [xLAM paper](https://arxiv.org/abs/2504.03601)。
[^functiongemma]: Google 官方 [FunctionGemma 270M model card](https://huggingface.co/google/functiongemma-270m-it)。网页可读，原始权重/文件访问另有许可门槛；本次未下载其权重。
[^qwen38]: Qwen 官方 [Qwen3.8 27B](https://huggingface.co/Qwen/Qwen3.8-27B)。编码 Agent 基准不等于 PHM 工具任务。
[^qwen36]: Qwen 官方 [Qwen3.6 35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)。
[^gemma26]: Google 官方 [Gemma 4 26B-A4B IT](https://huggingface.co/google/gemma-4-26B-A4B-it)。
[^nemotron30]: NVIDIA 官方 [Nemotron 3 Nano 30B-A3B](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16)。
[^qwenflash]: Qwen 官方 [Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)。
[^glm53]: Z.ai 官方 [GLM-5.3-Flash](https://huggingface.co/zai-org/GLM-5.3-Flash)。
[^deepseek41]: DeepSeek 官方 [DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash)。
[^liquid]: Liquid AI 官方 [LFM2-8B-A1B](https://huggingface.co/LiquidAI/LFM2-8B-A1B)。
[^weights]: [Ollama model registry](https://registry.ollama.ai/v2/library/gemma4/manifests/12b-it-qat) 的各明确标签 manifest；完整标签和 manifest SHA 见研究索引。Granite 使用 IBM 官方 [8B GGUF repository](https://huggingface.co/ibm-granite/granite-4.2-8b-GGUF)，Q4_K_M 文件 5,347,917,952 bytes。
[^configs]: 官方配置：[Qwen3.5 9B](https://huggingface.co/Qwen/Qwen3.5-9B/blob/main/config.json)、[Nemotron Nano 9B v2](https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2/blob/main/config.json)、[Ministral 3 8B](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512/blob/main/config.json)、[Ministral 3 14B](https://huggingface.co/mistralai/Ministral-3-14B-Instruct-2512/blob/main/config.json)、[Granite 4.2 8B](https://huggingface.co/ibm-granite/granite-4.2-8b/blob/main/config.json)。KV 数字为本文基于这些配置的计算。
[^gemmaconfig]: Google 官方 [Gemma 4 12B config.json](https://huggingface.co/google/gemma-4-12B-it/blob/main/config.json)，尤其 `num_global_key_value_heads`、`layer_types`、`global_head_dim`。
[^gemmaimpl]: 固定 [Ollama v0.34.0 Gemma conversion](https://github.com/ollama/ollama/blob/v0.34.0/convert/convert_gemma4.go#L98)；其引用的 [llama.cpp b10760 Gemma attention](https://github.com/ggml-org/llama.cpp/blob/b10760/src/models/gemma4.cpp#L215)。这只是源码核对，不是本机 CUDA 运行验证。
[^ollamafaq]: Ollama 官方 [FAQ: memory, concurrency and KV cache](https://docs.ollama.com/faq)。采用当前文档作为待验证选项说明，不倒推 0.24.0 的全部能力。
[^webcode]: 固定 Web [API clients](https://github.com/PHMgogogo/PHM_frontend/tree/e9e2ca6c478a00f1104f5d1375abfb741d92fb05/src/api)、[OpenCode client](https://github.com/PHMgogogo/PHM_frontend/blob/e9e2ca6c478a00f1104f5d1375abfb741d92fb05/src/api/opencode.ts#L83)、[router](https://github.com/PHMgogogo/PHM_frontend/blob/e9e2ca6c478a00f1104f5d1375abfb741d92fb05/src/router/index.ts)。
[^entitycode]: 固定 Entity [application/router registration](https://github.com/PHMgogogo/PHM_entity/blob/d6f2595ce8a318c628211380efb7ff4dd7cf9bac/app/main.py#L38) 与 [routers](https://github.com/PHMgogogo/PHM_entity/tree/d6f2595ce8a318c628211380efb7ff4dd7cf9bac/app/routers)。
[^entitycrud]: 固定 Entity [task instructions and task selection](https://github.com/PHMgogogo/PHM_entity/blob/d6f2595ce8a318c628211380efb7ff4dd7cf9bac/app/crud.py#L14)。
[^datacode]: 固定 [data_module source](https://github.com/PHMgogogo/data_module/tree/5279069552176befa10cb6b4ffedc0fbfff6fc67)。控制器逐文件路径和映射保存在研究索引。
[^algocode]: 固定 [algorithm manager](https://github.com/PHMgogogo/openarch_algo/blob/92cf4bbc56d40d7ea394c45c4ac7fc634784f438/asgi.py) 与 [algorithm modules](https://github.com/PHMgogogo/openarch_algo/tree/92cf4bbc56d40d7ea394c45c4ac7fc634784f438/algorithms)。
[^algogpu]: 固定 [DL device configuration](https://github.com/PHMgogogo/openarch_algo/blob/92cf4bbc56d40d7ea394c45c4ac7fc634784f438/algorithms/analysis_dl_afd/base.py#L122) 与 [YOLO call site](https://github.com/PHMgogogo/openarch_algo/blob/92cf4bbc56d40d7ea394c45c4ac7fc634784f438/algorithms/yolo_http_server/main.py#L24)。
[^pipelinecode]: 固定 Pipeline [tools and full-source instructions](https://github.com/PHMgogogo/openarch_algo/blob/92cf4bbc56d40d7ea394c45c4ac7fc634784f438/algorithms/open_pipeline/tools.py#L55)、[LLMNode](https://github.com/PHMgogogo/openarch_algo/blob/92cf4bbc56d40d7ea394c45c4ac7fc634784f438/algorithms/open_pipeline/base.py#L727)、[Responses routes](https://github.com/PHMgogogo/openarch_algo/blob/92cf4bbc56d40d7ea394c45c4ac7fc634784f438/algorithms/open_pipeline/asgi.py#L167)。
[^ezagent]: 固定 [ez_agent command tool](https://github.com/PHMgogogo/openarch_algo/blob/92cf4bbc56d40d7ea394c45c4ac7fc634784f438/algorithms/ez_agent/main.py#L211)。
[^ragpaths]: RAG [low-level retrieval route](/home/outsiderzz/Projects/PHM-integration/RAG/api/routers/retrieval.py:1)、[in-process MCP](/home/outsiderzz/Projects/PHM-integration/RAG/agent/mcp/retrieval_server.py:1)、[LLM configuration](/home/outsiderzz/Projects/PHM-integration/RAG/models/llm_models.py:125)。
[^ragadapter]: RAG [component configuration](/home/outsiderzz/Projects/PHM-integration/RAG/scripts/configure_phm_component.py:125)、[tool bridge](/home/outsiderzz/Projects/PHM-integration/RAG/scripts/phm_system_eval/bridge.py:257)、[live bridge](/home/outsiderzz/Projects/PHM-integration/RAG/scripts/phm_system_eval/live_bridge.py)。
[^raglc]: [Long Context vs. RAG for LLMs: An Evaluation and Revisits](https://arxiv.org/abs/2501.01880)。用于说明任务与检索方式的影响，不用于直接选择本机模型。
[^ollamaapi]: Ollama 官方 [OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)。Responses 限制与当前源码需一起判断。
[^thinkingcode]: 固定 [Ollama v0.34.0 OpenAI Message](https://github.com/ollama/ollama/blob/v0.34.0/openai/openai.go#L31)；OpenCode [interleaved schema](/home/outsiderzz/Projects/PHM-integration/opencode-v1-src/packages/opencode/src/provider/provider.ts:1021) 与 [message transform](/home/outsiderzz/Projects/PHM-integration/opencode-v1-src/packages/opencode/src/provider/transform.ts:322)。
[^aisdk]: Vercel 发布的 [@ai-sdk/openai-compatible 2.0.41 metadata](https://registry.npmjs.org/@ai-sdk/openai-compatible/2.0.41) 及其 dist tarball。读取固定包的序列化与响应解析源码，没有安装或执行该包。
[^vllmtools]: vLLM 官方 [Tool Calling: constrained decoding and parsers](https://docs.vllm.ai/en/latest/features/tool_calling/)。
[^quantagents]: [Flat Score, Amplified Failures: How the Error Budget Masks Damage in Quantized LLM Agents](https://arxiv.org/abs/2607.27275)。仅作为后续同时记录过程错误与最终结果的方法依据，不将不同模型、量化格式或任务的结果外推成本机测量。
