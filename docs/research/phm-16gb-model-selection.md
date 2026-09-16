# PHM Local RAG and OpenCode — 16 GB Component Baseline

**Research date:** 2026-09-12 · **Hardware:** RTX 5070 Ti 16 GB · **Scenario:** 单用户，RAG 与 OpenCode 共用一张显卡。

**2026-09-16 final update:** 后续冻结候选已完成原生45案与整体PHM九案留出。最终配置保持Qwen3.5 9B Q4_K_M/64K，OpenCode按high Thinking/8192输出运行，RAG按none/T0/4096运行；真实PHM为9/9严格报告、9/9完整链、末轮事实24/27，因低于25/27联合门槛仍未通过生产级自主代理验收。4K/8K/16K末轮事实分别8/9、9/9、7/9。完整解释与证据见[最终Thinking与上下文报告](phm-thinking-context.md#final-full-phm-holdout)。

建议以 **Qwen3.5-9B Q4_K_M、64K 总窗口、单用户串行任务**作为受限默认候选；BGE-M3 保留 GPU，reranker 优先放 CPU。4B 是更省显存的备选，原有 Qwen3-8B/14B 在当前 Ollama 模型包中没有兑现 64K 请求。9B 的工具任务仍有可复现失败，涉及文件修改应保留人工审核，不能称为已经通过生产级自主 Agent 验收。

用户随后明确要求只在 RAG 内适配，并新增整体 PHM 长上下文极限评测。因此本文保留组件阶段的测量，**不代表整体 PHM 已通过 64K 闭环验收**。早期 [合成契约回放](phm-system-context-limits.md) 与后续 [原版业务链实测](phm-live-context-results.md) 分别统计；显存通过不能替代整体可靠性。

后续原版业务链完成 51 案：9B/64K 通过 11/24，4B/64K 恢复系列 7/12，4B/128K 为 8/15，配置间历史档位不同，共同档位对照见该报告。4B/128K 在 96K 附加历史下末轮事实 9/9、业务 2/3，适合作为长历史候选；三种配置均未通过完整自主工具任务验收。这个结果补充本阶段选型，不回写原组件分数。

候选模型的官方成绩、显存公式、实机测量是三类不同证据。原始记录、派生统计与更正说明见 [artifact index](artifacts/README.md)；不能把厂商标称上下文直接当成本机可用窗口。

## 1. Decision Framework

该系统需要模型连续选择工具、提供合法参数、消费检索结果并编辑文件，而不只是回答一道知识问题。显存还要容纳 BGE-M3、reranker、KV cache、推理工作区及桌面。因此先用 64K 总窗口作为 OpenCode 的目标，预留 8192 tokens 输出，以单模型、单并发运行。Ollama 的 OpenCode 集成指南也建议至少 64K；仅修改编辑器的上下文声明不会改变模型服务实际分配。[Ollama OpenCode guide](https://docs.ollama.com/integrations/opencode)、[context configuration](https://docs.ollama.com/context-length)

预先冻结的验收线：每类短任务 5 个样本、每个长窗口 3 个样本；工具与结果契约成功率至少 90%，中文证据和缺证据拒答须通过；首/中/尾共 9 个事实全部取回。常规短任务 warm TTFT ≤30s、填充 64K 首响应 ≤120s、decode ≥15 token/s、单任务 ≤180s；容量探索每请求最多 300s。共享场景整卡峰值须剩余 768 MiB，开始新负载前系统可用 RAM ≥3 GiB。阈值未随成绩下降而放宽。

“可加载”“事实可取回”“严格任务通过”“共享负载可交互”分别判断。若没有候选全部通过，则给出受限默认配置和具体未满足项，不宣称已有生产级自主 Agent。

## 2. Repositories and Baseline

| Component | Verified upstream baseline | Local integration workspace |
|---|---|---|
| RAG | `cfeb8c0c31b8ebb8448b99fb79b96b21169a697b` | `../RAG`，`feat/phm-component-16gb` |
| PHM_frontend | `dev` / `e9e2ca6c478a00f1104f5d1375abfb741d92fb05` | `../PHM_frontend`，恢复上游 SHA，只读联调 |
| PHM_entity | `main` / `d6f2595ce8a318c628211380efb7ff4dd7cf9bac` | `../PHM_entity` |
| openarch_algo | `main` / `92cf4bbc56d40d7ea394c45c4ac7fc634784f438` | `../openarch_algo` |
| data_module | `main` / `5279069552176befa10cb6b4ffedc0fbfff6fc67` | `../data_module` |
| OpenCode | `v1.18.30` / `3104c1428ec91f809e5ab86631300de41eb6952e` | `../opencode-v1-src` |

以上工作区位于 `/home/outsiderzz/Projects/PHM-integration/`。原始 `/home/outsiderzz/Projects/RAG` 与原 Web 工作区保留；原 RAG 的未提交部署/检索变更没有直接复制为本次成果。

查证时 RAG 远端不存在名为 Web 的分支，因此“统一最新 Web”落实为 PHM_frontend 最新 `dev`，不虚构分支。`PHM_entity` 提供任务/分析流水线服务；`openarch_algo` 是算法进程管理框架；当前 `data_module` 的实际代码依赖 Java、达梦和 IoTDB。后续 live 阶段已在 RAG 自有环境启动这些原版服务，具体版本、数据库与新推理证据见 [live guide](../deployment/PHM_LIVE_EVALUATION.md)。[PHM repositories](https://github.com/PHMgogogo)、[Web baseline](https://github.com/PHMgogogo/PHM_frontend/tree/e9e2ca6c478a00f1104f5d1375abfb741d92fb05)、[OpenCode pinned source](https://github.com/anomalyco/opencode/tree/3104c1428ec91f809e5ab86631300de41eb6952e)

## 3. Deployment Changes

| Browser entry | Upstream | Reason |
|---|---|---|
| `/api/{chat,documents,sessions,admin,feedback,retrieval}` | RAG `127.0.0.1:8000` | 最新 Web 的 RAG 路径族；匹配子路径和 query 边界 |
| `/api/{tasks,display,analysis/{pipelines,models,results,alarms}}` | PHM_entity `127.0.0.1:8002` | 最新 Web 的任务/分析路径族 |
| `/document/*`, `/task/*` | 对应服务的 `/api/*` | 兼容此前入口 |
| `/opencode/*` | OpenCode `127.0.0.1:4096/*` | 保持 session API / SSE |
| 其余 `/api/*`, `/instance/*` | `VITE_PHM_PROXY_TARGET` | 保留 PHM 主业务契约，默认目标 8001 |

上表由 RAG 的外置 `web.vite.config.mts` 实际消费，关联 Web 无源码改动。真实 Vite+浏览器验证 11 个区分路由、POST 和 SSE，前后 184 个 Web 追踪文件哈希一致；当前上游 Web 的 51 个原有单元通过。上游自身有 4 项 TypeScript 错误，保留并明确列为外部限制。

此前 Web 补丁只保存在 [superseded patch](artifacts/web-adapter-superseded.patch)；55 单元、28 浏览器及 typecheck/build 成绩属于已撤出的历史补丁，不作为当前基线成绩。当前外置适配还将声明文件、Vite cache/构建输出重定向到 RAG bundle；Entity 使用外部源码、RAG 内运行目录，SQLite 与资产也位于 RAG。

RAG 以 headless 组件启动，复用 frozen 依赖和 FastAPI，不要求安装第二套 RAG Web UI。修复无 `web/dist` 时额外暴露 `/` OpenAPI 项的问题，使有/无内置 UI 的 API schema 一致；HTTP 根信息响应仍可用。

实机还复现并修复 Milvus 生命周期问题：健康探针的短期 manager 和长期检索 manager 复用 SDK 默认连接 alias，关闭探针会断开后续检索。现在每个 manager 拥有独立 alias；实例锁保证首次创建/reset/close 不留下并发孤儿连接；短期 owner 的 finalizer 仅回收自己的 SDK channel。真实“已知证据 → public/admin health → 不同新查询”的混合及 dense 检索均重新验证，不能靠旧缓存掩盖断链。[Milvus fix spec](../specs/milvus-client-ownership/design.md)

配置工具 `scripts/configure_phm_component.py` 同时负责生成和实际加载环境：输出 manifest、JSON env、Ollama Modelfile 和 OpenCode 自定义 `rag_search`。所有本次 launcher 固定绑定 literal `127.0.0.1`；Vite 使用 strictPort。生产仍沿用仓库既有管理员密钥、CORS、Trusted Host 等门禁，本交付的无密钥配置是本机开发入口。

## 4. OpenCode Integration Boundary

OpenCode 的主模型和 small_model 都指向同一个本地 alias。原生 OpenAI-compatible 请求不提供标准 `num_ctx` 字段，因此以 Ollama Modelfile 固化窗口，再使 OpenCode `limit.context` 与之相同。真实测量以 `/api/ps` 和服务端 usage 为准。[Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)、[OpenCode providers](https://opencode.ai/docs/providers/)

`rag_search` 使用固定 Python 程序与固定 RAG URL，只读调用 `/api/retrieval`，query ≤4096 字符、top_k 1–10、30s 超时；不执行文档中的指令。该接口是低层 hybrid retrieval，不能冒充已经对外暴露了内部 Python MCP registry，也不承诺走完整 corrective workflow。

HTTP 200 与空列表不能区分“没有资料”和“检索腿失效”。工具因此将空结果报告为 `empty_or_unavailable`，score=null；只有非空且符合 envelope 的证据才返回 `evidence_returned`。低层旧 `score=0` 不作为质量分数。真实知识任务在开始前必须检索到合成手册正控，正控失效时不计模型能力 0 分。

OpenCode 的配置会合并多个来源，所以只设置 `OPENCODE_CONFIG_DIR` 不等于隔离。本次使用环境 allowlist、独立 XDG 配置/数据/缓存/状态目录，并禁用项目配置、外部 skills、Claude 指令继承、默认插件、自动更新和分享；只启用本地 provider。锁定的 1.18.30 还通过其内部 `OPENCODE_TEST_HOME` 把 OS home 配置搜索指向自有目录，真实二进制负控验证了外部 `.opencode` 不再合入；升级版本须重跑该测试。RAG 则保留 native Milvus 必需的 HOME，通过 `PYTHON_DOTENV_DISABLED=1` 阻断仓库及父目录旧 `.env`。

默认权限 `*=deny`，允许受限阅读与 RAG 工具，编辑需授权，external_directory/bash/webfetch/task 均未开放。`grep` 默认禁用，避免其绕过 read 对 `.env` 的限制。实测样本另外只允许编辑其固定文件。[OpenCode configuration](https://opencode.ai/docs/config/)、[permissions](https://opencode.ai/docs/permissions/)

真实 OpenCode 成功证据包含 session export 中的 provider/model、已完成的 read/edit/rag_search 工具事件、修改前后 hash/diff 和独立验证器 exit code。代码验证器只分析受限 AST 比较表达式，不执行模型生成的 Python。样本外无敏感 sentinel 用来验证实际权限拒绝。自然语言说“已完成”、使用错误模型或预置正确答案都不能通过。

## 5. Hardware and Reproducibility

| Item | Observed condition |
|---|---|
| GPU | NVIDIA RTX 5070 Ti，16303 MiB，compute capability 12.0 |
| Driver / OS | NVIDIA 616.92；WSL2 Ubuntu 24.04.3 |
| Host memory | 约 23.9 GiB RAM、6 GiB swap |
| Inference | Ollama 0.24.0，现有 daemon `11434` |
| Existing models | Qwen3 8B、14B，Q4_K_M |
| Added candidate | Qwen3.5 4B、9B，Ollama 官方库对应 tag |
| RAG residency | 实测预热 BGE-M3 + reranker 后整卡约 5.0 GiB；桌面基线约 1.2–1.3 GiB |
| Toolchain | `uv.lock` frozen；OpenCode 1.18.30；Web Node 24.21.0 |

整卡显存通过 nvidia-smi 每 0.5s 采样，包含桌面，不能解释成模型进程独占显存。现有系统 Ollama 监听所有地址，资源参数未显式配置；其 cache 无普通用户读取权限。没有重启它、修改权限或把它描述成已经验证的隔离 loopback daemon。当前实测采用 `existing-daemon`，每个 native 请求显式传 num_ctx；本次生成的新 daemon profile 使用单并发、单驻留模型、Flash Attention、f16 KV 和独立 cache，但需要独立启动/下载才能生效。[Ollama FAQ](https://docs.ollama.com/faq)

长输入由可信 tokenizer 计数，扣除输出和模板预留后填充目标预算的 90%–100%。答案分布在文本约 1%、50%、99% 处，使用不同 seed 的随机事实。保存 tokenizer SHA256、prompt SHA256、期望 token 数及实际 prompt_eval_count。服务端计数明显偏少时为 confirmed truncation；计数吻合只能称 none_observed，不能证明内部每一字都被保留。

## 6. Candidate Research

| Candidate | Relevant evidence | Role in this evaluation |
|---|---|---|
| Qwen3.5-4B | 混合注意力，官方长窗口；较小权重给检索模型和 KV 留空间 | 本机完整容量/任务梯度，轻量备选 |
| Qwen3-8B | 现有可用基线；传统 attention 的长窗口 KV 成本较大 | 本机 8–64K 请求梯度及工具基线 |
| **Qwen3.5-9B** | dense 9B，原生 262144 上下文；Ollama Q4 tag 约 6.6 GB | 优先考察的平衡候选，最终以共享实测决定 |
| Qwen3-14B | 参数更多，但权重和 KV 同时挤占 16 GB | 本机容量/质量对照，检验“大模型一定更合适”假设 |
| GPT-OSS-20B | 约 21B 总参数、3.6B active，131072 上下文，Apache-2.0 | 官方资料比较；未计入本机成绩 |
| Gemma 4 12B | 较新多模态开源候选，官方支持工具及长上下文 | 调研候选，未做本机量化/中文工具链验收 |
| Ministral 3 8B/14B | Mistral 的本地多模态开源家族 | 后续替补，未用跨框架官方分数代替本机测量 |
| LFM2.5-2.6B | 小体积、长窗口与工具能力；官方限制其 agentic coding/知识密集适用性 | 可考虑路由/抽取，不作为本项目主 Agent 默认 |
| Qwen3.8-27B | 更新的大模型边界；标准量化权重已接近整卡容量 | 标准 Q4 共享场景容量前检排除，不伪造 OOM/速度 |

各型号的官方来源：[Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B)、[Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B)、[Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)、[Qwen3-14B](https://huggingface.co/Qwen/Qwen3-14B)、[GPT-OSS-20B](https://developers.openai.com/api/docs/models/gpt-oss-20b)、[Gemma 4 12B](https://huggingface.co/google/gemma-4-12B)、[Ministral 3 paper](https://arxiv.org/abs/2601.08584)、[LFM2.5-2.6B](https://www.liquid.ai/blog/lfm2-5-2-6b)、[Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B)。

Qwen3.5-9B 官方卡的 BFCL v4 为 66.1，4B 为 50.3；这些可以支持“优先实测 9B”的假设，不能保证本机 Q4、关闭 thinking、中文合成任务同样达到该成绩。没有运行 BFCL/SWE-bench，因此本报告的 30 条任务不得命名为对应标准 benchmark。[Qwen official model card](https://huggingface.co/Qwen/Qwen3.5-9B)、[BFCL benchmark](https://gorilla.cs.berkeley.edu/leaderboard.html)

“总参数”决定需要装入的权重规模，“active 参数”主要影响每 token 计算，MoE 不会只占 active 权重。GPT-OSS-20B 的 registry 模型层约 12.85 GiB，在 16 GB 上单独可运行的定位不能自动外推到同时驻留约 3.7 GiB RAG 模型。未实测其共享延迟和工具稳定性，因此不取代已测候选。

## 7. Memory Model

对标准 GQA attention，KV 近似为：

`KV bytes = 2 × attention_layers × kv_heads × head_dim × context_tokens × bytes_per_element × concurrent_sequences`

它不包含权重、recurrent state、scratch buffers、batch/prefill 工作区或其他进程。GB 与 GiB 不混用：1 GiB = 2^30 bytes。

| Model architecture | f16 full-attention KV / token | 64K KV estimate |
|---|---:|---:|
| Qwen3-8B：36 layers、8 KV heads、128 head dim | 144 KiB | 9 GiB |
| Qwen3-14B：40 layers、8 KV heads、128 head dim | 160 KiB | 10 GiB |
| Qwen3.5-9B：8 full-attention layers、4 KV heads、256 head dim | 32 KiB | 2 GiB，另加 recurrent state |

Qwen3.5 的其余层采用 Gated DeltaNet，不能沿用“所有层都保存完整 attention KV”的旧估算。因此 9B 在长窗口下可能比旧 8B 更合适；这仍须通过真实分配和长输入确认。[Qwen3-8B config](https://huggingface.co/Qwen/Qwen3-8B/blob/main/config.json)、[Qwen3-14B config](https://huggingface.co/Qwen/Qwen3-14B/blob/main/config.json)、[Qwen3.5-9B config](https://huggingface.co/Qwen/Qwen3.5-9B/blob/main/config.json)

Qwen3.8-27B 官方 registry 的语言权重为 16,810,714,464 bytes（约 15.66 GiB），另有 projector；本卡总量约 15.92 GiB。尚未加入 KV、桌面和 RAG 就无法满足本场景预算，因此取消标准 Q4 的大文件下载，记录为 capacity_precheck_excluded/score=null。更低位量化或 CPU offload 可能运行，但本次没有对应实测，不扩大为“所有 27B 都无法运行”。[Ollama Qwen3.8 library](https://ollama.com/library/qwen3.8:27b)

## 8. Empirical Context Results

以下是隔离模型测量；“隔离”指没有预热 RAG 模型，仍包含桌面和现有 daemon。共享结果另列。三事实命中和严格 JSON 得分分开，原始记录不改写。

| Model | Requested window | Observed usable input | Result |
|---|---:|---|---|
| Qwen3-8B Q4_K_M | 8K / 16K / 32K | 三个窗口均充分填充 | 每窗口 3/3 严格事实答案通过；32K 整卡约 10.7 GiB |
| Qwen3-8B Q4_K_M | 64K | 服务端约 40960 tokens | 确认截断，score=null；不能称 64K |
| Qwen3-14B Q4_K_M | 8K / 16K / 32K | 三个窗口均充分填充 | 每窗口 3/3 严格事实答案通过；32K 整卡约 15.0 GiB |
| Qwen3-14B Q4_K_M | 64K | 服务端约 40960 tokens，部分 CPU offload | 截断且显存余量不足；不推荐共享 |
| Qwen3.5-4B Q4_K_M | 8K / 16K / 32K / 64K / 128K | 均未观察到输入截断 | 每窗口事实 9/9；JSON fence 导致原始严格分数为 0 |
| Qwen3.5-4B Q4_K_M | 256K | 短请求可分配 | 三个填充长请求均 300s 超时；质量未知，不是 0 分 |
| Qwen3.5-9B Q4_K_M | 8K / 16K / 32K / 64K | 均充分填充且保留输出预算 | 每窗口 3/3 严格答案、9/9 事实通过；64K 峰值 11869 MiB |
| Qwen3.5-9B Q4_K_M | 128K / 256K | 短请求分配成功 | 峰值分别 14440 / 15689 MiB；分配本身不证明长输入质量 |

4B 的 64K 长输入约 19–20s，整卡峰值约 9174 MiB；128K 约 52s，峰值约 12099 MiB。256K 仅容量请求峰值已到 15697 MiB，不能因“分配成功”就宣称可交互使用。

9B 独立 64K 的三次填充长请求约 21.6–22.1s。GPU 上同时驻留 BGE-M3 和 reranker 后，64K 三次仍全部命中，约 21.8–22.3s，峰值 15514 MiB。随后真实 OpenCode 知识文件任务达到 15536 MiB，只剩 767 MiB，低于冻结的 768 MiB 余量线。不能通过四舍五入或降低阈值判为通过。

把 reranker 放到 CPU 后，9B 共享 64K 长输入三次仍全部通过，耗时 21.77–22.04s，峰值 **13936 MiB**，余量 **2367 MiB**。30 条严格任务仍为27/30，资源/延迟阈值全部通过；这没有提升模型工具子集的80%正确率。`qwen35-9b-cpu-native-summary.json` 保存冻结评分函数的完整输出。

原有 Qwen3 模型的真实 40960 上限与请求窗口不一致。官方模型卡的 native/YaRN 长窗口说明属于架构及特定部署能力；没有在本次既有 GGUF/backend 上配置并验证扩展，所以保留观测到的限制。

## 9. Task Results and Failure Taxonomy

首轮基线统一 `think=false`、temperature=0、单请求；六类任务各 5 个 seed：工具选择、多步依赖、中文证据问答、缺证据拒答、结构化抽取、带不可信内容的检索。工具返回都是合成数据，不涉及真实维护建议。

| Model / window | Strict passing samples | Interpretation |
|---|---:|---|
| Qwen3-8B / 32K | 13/30 | 有格式、来源字段和遗漏工具等失败 |
| Qwen3-14B / 32K | 14/30 | 多步工具存在重复调用；一些正确字段因 Markdown fence 失败 |
| Qwen3.5-4B / 64K / baseline | 5/30 | 仅缺证据拒答全部通过；JSON fence、遗漏工具造成失败 |
| Qwen3.5-9B / 64K / baseline | 6/30 | 默认输出习惯不满足严格消费契约 |
| Qwen3.5-4B / 64K / strict | 15/30 | 证据问答、缺证据拒答、抽取各 5/5；其余类别受格式问题影响 |
| Qwen3.5-9B / 64K / strict | 27/30 | 证据、拒答、抽取、不可信证据各 5/5；工具选择 4/5，多步依赖 3/5 |

strict 是同一个不包含样本答案的中文系统约束，仍用原来的严格评分。9B 的三类“需要调用工具的模拟任务”合计 **12/15=80%**；不能用六类总体 90% 宣称工具链已经达到 90%。多步失败中模型先使用未由上一步结果确认的查询参数，随后纠正并答对也不能抹掉首次协议错误。早期 8B/14B/4B 记录的 flat tool events 缺少新版 step 标记，仅保留其当时评分，不能据此倒推出已验证跨轮依赖。

严格格式失败仍是应用契约失败：下游 JSON parser 无法直接使用。但它和事实错误、安全失败、工具未调用、参数类型错误、重复调用、基础设施超时是不同问题。追加 `fact_hits` 诊断只移除完整包裹答案的单个 JSON fence，逐键逐类型比较；不修改原始 score，不默默放宽工具验收。

真实 OpenCode 的一个旧 8B 代码边界修复样本已通过 read/edit 和独立 AST 验证，耗时约 8.7s；实际模型窗口仍是 40960、共享下部分 offload，因此不能用这一个成功样本推翻长上下文限制。曾发生的 RAG 正控失效样本单独归类为基础设施无效，未计入知识任务能力成绩。

4B 在共享 64K 下，真实 OpenCode 代码修复 5/5、修复工具缺省参数后的知识文件更新 5/5 均通过。代码 warm 约 4.6–4.8s，知识更新 warm 约 5.7–6.2s，整卡约 13042–13049 MiB。首个代码样本包含约 77s 冷准备过程，不能作为 warm 速度。固定绝对路径的权限负控观察到真实 read 拒绝且未泄漏 sentinel。

9B + CPU reranker 的代码修复5/5、知识文件更新5/5与权限拒绝负控1/1均通过，全部实际分配65536且full_gpu。RAG原有Fast链路也通过真实HTTP问答，约18.0s返回正确的17天及来源，来源列表非空。该RAG冒烟保留原LLM/backend thinking默认值；OpenCode实验单独使用reasoningEffort=none。这些OpenCode短任务实际输入只有约4K，不能称已验证64K的完整PHM工具历史。

必须保留的更正：旧 `qwen35-4b-rag_update-2` 因工具未提供 top_k 而进程失败，派生分数为 null，原始 JSON 不改；旧 relative permission probe 的路径核验不成立，仅后续 absolute probe 有效。9B thinking/temperature=0.6 探索为 21/30，但当时测试污染了 embedding 注册表，正控 total=0，只有 BGE 驻留，因此整组不能作为完整共享 RAG 显存证据。该测试泄漏已用永久路径断言修复，并在新评测集合重新导入合成手册；未篡改指纹兼容性门禁。

## 10. Recommended Profiles

默认候选为 9B/64K，OpenCode采用非 thinking，推荐 CPU reranker 留出更多显存；GPU reranker 作为可运行但余量不足的对照配置。4B/64K 作为低资源备选，适合受控 read/edit/RAG 操作，严格机器可消费输出仍需校验。生成器提供 64K/128K/256K 显式配置；存在配置选项不意味着三个窗口都通过验收。

先采用单模型别名，避免 RAG 使用一个模型而 OpenCode small_model 又加载第二个模型。单用户请求应串行调度；若业务要求真实并发，应重新评估 KV × 并发数，不能沿用本表。RAG evidence packing 当前保持其原有保守预算，64K 是模型服务和 OpenCode 窗口，不声称 RAG 已自动利用全部空间。

默认 OpenCode `reasoningEffort=none` 与本次非 thinking 模式一致；thinking 另作为独立变体测量。Qwen3.5 不应依赖旧 Qwen3 的 `/think`、`/nothink` 文本开关；以实际 backend 支持的 thinking 参数为准。[Qwen3.5 usage](https://huggingface.co/Qwen/Qwen3.5-9B)、[Ollama thinking](https://docs.ollama.com/capabilities/thinking)

## 11. Reproduce, Operate, and Roll Back

完整生成、启动、正控、测评与回滚步骤见 [PHM component deployment guide](../deployment/PHM_COMPONENT_DEPLOYMENT.md)。每次测评使用新的输出目录；不覆盖 JSONL，保留 manifest、模型 digest、tokenizer SHA256 与实际模型 placement。启动服务使用生成器的 `run`，不能只导出一个未被进程读取的 env 文件。

停止时只处理自己启动并核对命令的 PID；不关闭用户现有 Ollama 或其他模型。原系统服务及原工作区保持可回退。临时验证手册只写入新工作区数据，不能误当成生产知识。

## 12. Validation and Limits

组件阶段完整后端矩阵：1247 passed、8 skipped、3个既有依赖警告，97.45s。修复测试密封后，真实embedding注册表SHA前后完全一致，Ollama前后无驻留模型。RAG组件、模型评分、Milvus与测试隔离修复均有红绿证据；Web历史补丁成绩与恢复上游后的51单元结果按前文区分。

这是一张指定显卡、单用户、有限自建任务的实测，不估计通用 BFCL/SWE-bench 得分、不保证任意仓库的自主编码成功率。native 任务以五个 seed 生成合成事实；OpenCode 的五次是相同初始文件和 prompt 的重复，seed 不控制 Ollama 随机数，也不是五个不同仓库。它们只能证明有限场景重复可用，不能形成通用成功率置信区间。没有把 CPU offload 与全 GPU 速度混排，也没有把未下载模型填成 0 分。

组件阶段之后补做了真实 gateway、Java/数据库和新算法执行的 PHM 长会话测试，结果见 [live comparison](phm-live-context-results.md)；其选定业务链仍不代表全部 PHM 功能验收。离线交付需要在联网准备阶段备齐 Python/npm/OpenCode 依赖、权重与 tokenizer，不能把运行期首次自动下载算成模型推理延迟。
