# PHM Model Optimization — 16 GiB

## Scope and Evidence

2026-09-13，RTX 5070 Ti 16 GiB，单用户；BGE-M3 使用 GPU、reranker 使用 CPU，与模型共用显卡。本轮按用户授权恢复测试与优化，只修改 RAG。上游 Web dev `e9e2ca6c478a00f1104f5d1375abfb741d92fb05`、Entity、Java data_module 和 OpenArch 算法源码保持固定；原工作区未提交改动保留。

基础调研见 [model survey](phm-open-model-tool-use-survey.md)。本轮事实来源是 `data/phm_system_eval/optimization-v2/` 的请求、响应、GPU 样本、原版业务服务执行证明和 SHA；可提交的派生汇总保存在 [artifacts](artifacts/phm-model-optimization-native.json)。报告区分严格模型契约、真实业务链和引用/历史事实三个层面。

64K 始终指模型配置的总窗口。4K/8K/16K/32K 是实验的输入或历史目标，实际输入还包含系统提示、工具定义、回包和新消息；不是把 16K 历史冒充 16K 总请求。本轮缩短的是实际输入，未把 `num_ctx` 从64K改成16K后做容量对照。Thinking 与最终回答共用输出预算，不能把配置的窗口都留给输入。

部分质量实验期间后台下载 Gemma。对应 manifest 明确 `timing_comparable=false`；耗时仅供定位，不计算吞吐加速比。HTTP 成功、JSON 可解析、真实工具执行与答案正确分别核验。缺测保留 null，不压成质量 0，也不缩小验收分母。

## Qwen Native Experiments

Qwen3.5 9B Q4_K_M，Ollama 0.24.0，64K、f16 KV、单并发。探索 seed=101；P0/P1/P2 分别测试 4K/16K/32K × 五类问题，其余只测试 4K。每案最多六次生成、180 秒；固定原文、真值、工具执行和严格评分。

| Profile | Thinking | Requested T / top_p / presence | Output | Strict | Tool cases | QA cases |
| --- | --- | --- | --- | --- | --- | --- |
| P0 | off | 1 / .95 / 1.5 | 4096 | 5/15 | 3/6 | 2/9 |
| P1 | off | .7 / .8 / 1.5 | 4096 | 5/15 | 3/6 | 2/9 |
| P2 | on | 1 / .95 / 1.5 | 4096 | 6/15 | 6/6 | 0/9 |
| P3 | on | .6 / .95 / 0 | 4096 | 2/5 | 2/2 | 0/3 |
| P4 | on | 1 / .95 / 1.5 | 8192 | 3/5 | 2/2 | 1/3 |
| P5 | off | P1 + 通用引用说明 | 4096 | 4/5 | 2/2 | 2/3 |
| P6 | on | P2 + 同一说明 | 4096 | 2/5 | 2/2 | 0/3 |

top_k=20。P0/P1 的 QA 核心事实均命中，但引用严格契约只通过 2/9。P2 提高了这组工具题的通过数，却在全部九道纯 QA 中耗尽输出预算，未给出有效最终 JSON。P4 增大输出上限只修复部分案例，P6 的“核对后结束”指导也没有消除问题。降低输入不是单调增益：P0/P1 的工具题在 4K、16K、32K 分别通过 1/2、2/2、0/2。

P5 在探索集较好，随后先冻结选择，再测试从未用于本轮调参的 seeds=1101/2202/3303，4K/8K/16K × 五类，共 45 案。**严格通过 17/45，未达预定 41/45**；45 案完成、unknown=0。分类为单工具 6/9、工具链 3/9、多跳 7/9、版本冲突 1/9、缺证据 0/9。九道缺证据题均能正确拒答，但七例把要求的单个 `source` 字符串输出成数组，另两例缺失或改名，仍按失败计。该提示词改进没有获得稳定泛化结论，不能凭探索 4/5 部署为通用代理。

后续独立评审发现，P5/P6 的旧指导无条件使用复数 `sources`，与部分题目的单数 `source` 有歧义。因此这些失败属于“模型＋提示契约”的结果，不能全部归因为模型能力。旧提示和45案结果保留原字节；后续 Gemma 新指导明确区分两类字段，单独冻结，不修正历史得分。

这里的工具由原生诊断器模拟，用于定位能力；真实 PHM 另行验证。P5/P6 含诊断提示词，部署生成器拒绝它们，防止把没有实际发送的提示词算进部署效果。

补充的 [sampler audit](artifacts/phm-model-optimization-sampler.json) 发现重要后端限制：本机 journal 的 Qwen runner 使用 `--ollama-engine`，模型 blob 与记录的 model-show 对应；所报 v0.24.0 的 [runner](https://github.com/ollama/ollama/blob/v0.24.0/runner/ollamarunner/runner.go#L897) 与 [sampler](https://github.com/ollama/ollama/blob/v0.24.0/sample/samplers.go) 源码未接入 presence/repeat/frequency penalty。因此表中是**请求配置值**，不能称为官方整套采样已经生效。实际二进制 SHA、版本、原始 journal 和源码 SHA 均已归档，未做可重现编译比对。

另冻结两份短输入请求，固定 seed=731、Thinking=false、输出256，只把 presence/repeat 从0/1改为1.5/1.1，依次实发一次：都正常停止、生成53 tokens，内容/thinking/tool_calls 哈希相同。它只说明这次参数组合下未观察到输出变化；既不能证明所有参数效果，也不能单独解释旧 Thinking 失败的根因。两请求属于协议诊断，不加入65探索或45留出分母。继续在该引擎中改这些未接入的参数，不是有证据的优化方案。

## Real PHM Experiments

业务链为 Web → OpenCode → Entity/Java → DM 时序 → 原版 `analysis_stat_afd` 本次执行 → RAG 当前手册 → 业务报告。IoTDB 服务在场，但 CSV 数据存于 DM；该结果不代表所有 PHM 算法或 GPU 算法并发均已验证。

工具使用 RAG 仓库拥有的评测适配层，调用真实上游；合成设备、任务、时序与手册来自冻结语料。改进是明确参数/前置调用关系，并向模型提供绑定到私有完整证据 SHA 的简短投影。完整 256 行时序、算法全部输出、实际 HTTP 与实例身份都保留用于独立验真。精简回包不从 oracle 生成，不能跳过真实查询或算法执行。这套数据绑定工具是评测设施，不能作为未限定范围的生产业务工具直接开放。

探索 seed=1，每组全新 Entity 数据库和 OpenCode 状态，同组 4K、16K 顺序一致：

这是**工作流辅助完成率**：runner 逐轮指定业务目标、工具步骤和权限，再分别检查历史事实及报告。模型实际生成参数、调用工具并撰写报告，但该成绩不能替代“给一个总目标后自行规划全部步骤”的成功率；原生工具选择与依赖执行诊断的失败仍有效，原生题本身也给出了部分步骤约束。

| Configuration | Reports | Real chains | Last-round facts | Maximum actual input, 4K / 16K |
| --- | --- | --- | --- | --- |
| P2 + 原说明、完整回包 | 2/2 | 2/2 | 5/6 | 25,445 / 38,562 |
| P2 + 增强说明、完整回包 | 1/2 | 2/2 | 4/6 | 26,070 / 39,368 |
| P2 + 增强说明、精简回包 | 2/2 | 2/2 | 5/6 | 14,390 / 26,067 |
| P0 + 同样增强说明、精简回包 | 2/2 | 2/2 | 6/6 | 13,261 / 25,825 |

P2 两种完整/精简回包间节约约 11K–13K 实际 token，真实证据链仍可验真。小样本并不证明所有任务都会提高准确率；第二轮的历史事实也有遗漏。P0 与 P2 使用相同采样，仅 Thinking 开关不同，表明契约清楚后，简单业务链无需统一开启 Thinking。

历史启动失败未抹除：`live-p2-raw-exploration` 含参数错误、工具未完整执行；`live-p2-described-exploration` 因实例路由证明未就绪被隔离，score=null。正式对照前已重新核验进程、完整有效源码、manager template 和 gateway 实际路由，未提前运行本案业务来缓存答案。

派生证据见 [live exploration](artifacts/phm-model-optimization-live.json)。按预先冻结的 P0 + 增强说明 + compact，使用全新 seeds=11/22/33、4K/8K/16K/32K 历史完成 [12 案留出验收](artifacts/phm-model-optimization-live-holdout.json)：**12/12 报告、12/12 真实链、36/36 末轮关键事实通过，unknown=0**。满足预定报告至少11/12、完整链12/12、关键事实至少33/36的门槛。

严格的末轮 probe JSON 格式为 10/12，另两例虽关键事实全部正确，但有 Markdown 等包装，保留严格格式失败，不将“事实命中”说成“全部输出契约通过”。最大实际请求 44,468 tokens；观测 GPU 峰值 13,983 MiB，最小余量 2,320 MiB。配置窗口仍为65,536；本轮没有证明接近64K全满时仍保持相同质量，也没有测多用户或GPU业务算法抢占。

另对 P2 的实际 OpenCode 回包做了 [Thinking 续轮校验](artifacts/phm-model-optimization-thinking-roundtrip.json)：14 个独立工具调用，在73处后续历史中重新出现，其 `reasoning` 字段逐字哈希均与供应端响应匹配。73不是独立样本数，也不代表 Gemma 的跨用户轮策略已验证。

## Capacity Edge

在上述12案验收后，另外冻结旧seed=1的48K/56K历史两案，使用相同P0 compact有效配置、全新Entity/OpenCode状态，逐案读取完整结果后再派发。它们是[容量探索](artifacts/phm-model-optimization-capacity-edge.json)，不加入12案留出。

| History target / measured | Maximum actual input | Final actual input | Final request retains full history parts | Auto compaction | Report / last facts |
| --- | --- | --- | --- | --- | --- |
| 49,152 / 49,020 | 58,821 | 58,821 | 1、2、3均在 | 0 | 通过 / 3/3 |
| 57,344 / 57,165 | 62,959 | 27,923 | 仅第3段；第1、2段全文已不在 | 1 | 通过 / 3/3 |

两案真实链完整、末轮严格JSON均通过，unknown=0；整卡峰值分别13,651/13,739 MiB，余量2,652/2,564 MiB。按实际provider timestamp排序核验了25次请求：56K第三轮的正确JSON已在62,959输入的压缩前请求中生成，随后才有40,011输入的摘要请求和23,882输入的继续请求。因此3/3不是压缩后对未见旧事实的复问成绩。经过摘要后，最终业务请求仍含所测六个事实标识，但不再包含前两段全文。此处区分逐次请求与“曾经出现过”；标识存在和定点事实正确，都不能证明被压缩历史的任意细节仍可回答，本轮没有新增压缩后的未见事实复问。

usage对照规则没有检测到后端静默截断，但56K案已发生明确的应用层压缩；峰值请求仅剩2,577 tokens窗口空间，小于配置的4,096输出上限。因此不能把62,959输入作为长输出任务的通用预算。58,821未压缩成功也只是一案观测，不是最大稳定容量。默认部署应给实际工具回包、生成和后续轮次保留空间。

准备日志保留了一次错误的Entity `/health`探测（上游实际状态入口为`/`）。补充状态与实例检查发生于派发后，单独标注，未补写成事前证明；本案执行前的就绪、实时算法身份和资源仍由runner原有门禁及本次实际链核验。

## Gemma Candidate

实测替代配置为官方 `gemma4:12b-it-qat`，model-show 为11.9B、Q4_0，独立 Ollama 0.34.0、64K、f16 KV、单并发，与同一真实 RAG 共用 GPU。使用官方 Gemma tokenizer，问题/真值相同，填充文本按各自 tokenizer 达到目标；与 Qwen 的比较包含后端、量化和 tokenizer 差异，不是纯权重因果比较。证据见 [Gemma experiments](artifacts/phm-model-optimization-gemma.json)。

| Profile | Thinking | Guidance | Strict | Tool cases | QA cases |
| --- | --- | --- | --- | --- | --- |
| G0 | off | 原始契约；4K/16K/32K | 4/15 | 4/6 | 0/9 |
| G1 | on | 同G0 | 7/15 | 6/6 | 1/9 |
| G2 | off | 新引用指导；仅4K | 2/5 | 1/2 | 1/3 |
| G3 | on | 同G2 | 3/5 | 1/2 | 2/3 |

四组均请求 T=1、top_p=.95、top_k=64、presence=0、输出4096。40案完整执行，unknown=0。G0错误多为把“PHM档案0”等展示标题当来源；G1虽工具题全过，仍有两道 QA 耗尽输出，其余多数严格引用错误。G2/G3只补充通用来源、字段类型与停止指导，不改工具/题目/评分、不注入答案、不自动修复输出；与各自原始4K五题比较为1/5→2/5、3/5→3/5，未形成稳定提升。两组单工具题最终答案均正确，但分别先调用错误工具、重复调用已完成工具，所以总体仍计失败。新指导也未解决缺证据题的来源错误。

原生观测最大实际输入31,976，整卡峰值12,661 MiB；这说明该配置在本轮共享场景可装载运行，不证明任意64K质量。未选定 G2/G3 进入新留出，不复用已看过的数据宣称新验收；部署生成器继续拒绝这两个仅用于原生诊断的 profile。

G0 在与 Qwen 对照相同的增强说明＋compact真实 PHM 链中，再测试 seed=1 的4K/16K历史：**2/2报告、2/2真实链、6/6末轮关键事实**，最大实际输入13,376/25,815，整卡峰值12,620 MiB。24个实际 OpenCode 请求均显式 `reasoning_effort=none`。末轮严格 probe JSON为0/2，六轮 probe 均有包装等格式问题，事实正确不改判严格失败。这是同样的工作流辅助小样本，没有正式Gemma留出，也没有验证Gemma Thinking在全部上游入口的互操作；暂不足以替代已完成12案留出的Qwen配置。

## RAG and Pipeline Entry Points

RAG 真实 HTTP 使用两个问题、三种路由用例：已知维护周期的 fast，以及当前/废止手册选择的 fast、thinking。默认、显式 none、显式 high 各三次，共九次；核心维护周期、处置代码和当前来源均正确。每组六条 provider 请求全部核验：默认省略 `reasoning_effort`，none/high 按值发送；none 响应不含 reasoning，默认/high 含 reasoning。请求和响应 SHA 均匹配。每组一条流式记录 usage 缺失，不能计算完整 token 总量或正式性能提升。

修改后的 `LLM_REASONING_EFFORT` 独立于 UI 的 fast/thinking 工作流；覆盖两种 LangChain 工厂与生成技能直接 SDK。默认保持原行为，非法配置不发送未知字段，SDK 故障保留旧降级。没有实现“Thinking 耗尽自动切 off”；直接 SDK 的既有重试与 HTTP 异步生成是不同路径，不作超出实现的承诺。

另外提供 opt-in `--knowledge-retrieval-alias`，解决 Entity 工作区要求 `knowledge_retrieval`、RAG 工具原名 `rag_search` 的契约缺口。[实际 OpenCode 正控](artifacts/phm-model-optimization-alias.json) 中只允许精确别名，观察到一次 completed 调用、非空真实检索证据和正确的17天回答；两个工具实现字节相同。强制名称正控证明适配可用，不代表自主工具选择能力；没有回写旧 holdout bundle，也未把这一案加入12案成绩。

原版 OpenArch Pipeline 在独立 RAG runtime 启动，没有修改源码。实际入口结果见 [pipeline evidence](artifacts/phm-model-optimization-pipeline.json)：

- `/cron/generate` 通过 Responses API 返回正确 `30 8 * * *`。
- `/agent/chat` 实际依次调用 `view → patch → format → view`，名称改为 PHM-VALIDATED、nodes 保持空，收到完成 history。
- LLMNode 的 Responses 开/关 reasoning 均得到维护周期 17；Responses 开启时可读到 reasoning。
- LLMNode 的 Chat 分支回答正确，但原代码读取 `reasoning_content`，本次 reasoning_state 为空。这是上游字段兼容限制，没有改其他组件掩盖它。

这些是协议与一个有界流水线修改案例，不等于任意复杂 DAG 的开发成功率。LLMNode 对外 state 的 answer 是原框架序列化字符串，不将它冒充原生 JSON 对象。

## Implementation and Reproduction

配置方法见 [deployment guide](../deployment/PHM_COMPONENT_DEPLOYMENT.md)。主要交付是独立模型 Thinking 参数、可追溯的 profile/新 bundle、保留完整证据的 compact 投影、资源/引用证明缺失时停止的评测门禁，以及固定分母留出验收。

原生矩阵可重复使用 `scripts/model_capacity/focused_eval.py prepare/run`：prepare 显式选择 profile、lengths、seeds 和 phase；run 从冻结 manifest 读取，拒绝覆盖参数。正式 holdout 必须先提供 phase=selection、profile、exposed_seeds 的选择记录，并使用新的 seed；不能复用本报告已暴露数据宣称新验收。

真实 PHM 复现使用 `scripts/phm_system_eval/{corpus,live_prepare,runner}.py`，部署与实例所有权步骤见 [live evaluation](../deployment/PHM_LIVE_EVALUATION.md)。runner 接受 `--tokens 4096 8192 16384 32768 --seeds ... --mode live`。修改过回包的实验使用 `live_bridge --view compact`，增强工具说明用 `bridge.render_tools(..., enhanced=True)`；默认 raw 与旧矩阵保持不变。

实例就绪必须等 manager 更新监听端口、gateway 匹配到相同端口，并核对原版进程与有效文件 SHA 后再保存 owner。`start` 返回或 socket 出现均不足以证明这条路由已稳定。只使用隔离合成表；重传 CSV 可能覆盖表，不能对已有业务表运行 seed。

## Recommendation

当前16 GiB单用户的默认候选保留 **Qwen3.5 9B Q4_K_M，P0，模型Thinking关闭**，RAG显式 `LLM_REASONING_EFFORT=none`、BGE-M3在GPU、reranker在CPU、单模型单并发、64K总窗口、4096输出。可复现的新配置为 `data/phm_component/recommended-qwen35-phm/`；生成命令与启动步骤见部署指南。该bundle只提供通用RAG检索与可选别名，评测用的合成数据绑定PHM工具保持评测范围，不能把本轮分步runner当作已开发完成的通用自主业务代理。

优先采用用途/参数/依赖明确的工具契约，以及保留可审计原始证据的精简回包。日常历史先用8K–16K，必要时32K；这是一种基于已测范围的保守配置建议，不是新增自动限流或路由实现。原始长文通过检索补充，实际请求预算要包含系统提示、工具、回包和输出。48K/56K属于边界探索，后者已依赖压缩，不建议把窗口填满作为默认使用方式。

Thinking提供显式可选配置：它在本组原生工具题有收益，但在严格QA中会消耗预算甚至无最终答案，因此不全局开启，也没有自动耗尽恢复承诺。Gemma 12B QAT可在这张共享显卡运行，尚无足够严格QA与留出证据支持替换默认模型。**本轮达成的是指定PHM工作流的有界可用性；通用工具代理、任意长文问答、复杂DAG自主开发仍未达到可直接放开的证据门槛。**

## Engineering Validation

| Check | Result | Evidence under optimization-v2 |
| --- | --- | --- |
| Profile / resource / evidence red-green | 各新增失败先保存，再修复；不计为独立模型样本 | profiles / optimization / evidence-score / policy-ram logs |
| RAG reasoning unit + HTTP E2E | 红16F4P与2F1P；绿含旧契约33P | rag-reasoning-*.log |
| Gemma profile contract | 红3F35P；绿44P，后续全量含g1续轮 | gemma-profile-*.log |
| Gemma citation guidance | 红5F51P→绿56P；旧提示golden不变、篡改冻结配置拒绝、CLI/直接部署拒绝、g3续轮 | gemma-guidance-*.log |
| Retrieval alias | 红2F22P；绿27P；实际指定工具调用通过 | alias-*.log、alias-live/ |
| Unit + in-process E2E + perf | 最终1570 passed、9 skipped、3第三方弃用警告；含g2/g3增量 | full-matrix-final.log |
| Browser adapter | 11路由、POST、SSE；184上游受跟踪文件不变 | browser-regression.log |

全量回归的可独立重现命令如下，不调用本机供应端、不下载 Hugging Face 模型：

```bash
cd /home/outsiderzz/Projects/PHM-integration/RAG
PYTHON_DOTENV_DISABLED=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 OPENAI_API_KEY=ollama \
LLM_TIMEOUT=2 LLM_MAX_RETRIES=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q -o faulthandler_timeout=90
```

这里的 `ollama` 是本地兼容客户端参数，目标端口用于拒绝真实供应端连接。前两轮全量在相同旧测试阻塞并主动中止，日志保留：`test_memory_store_semantic_fallback_to_like` 没有真正注入“embedding不可用”，会尝试加载真实模型。本轮只把该测试依赖改为显式失败，并断言 LIKE 命中 m1，未改 MemoryStore 生产实现。第一轮还观察到旧测试连接本机 Qwen3 14B，因此后续隔离供应端；当时没有正式模型实验在运行，未停止全局 Ollama。中止轮不冒充通过的矩阵。

最终增量经独立critic/defender审查，新增C/H为0；原1561项矩阵保留，新增指导后的1570项矩阵单独归档。代码、配置和日志SHA见 [validation](artifacts/phm-model-optimization-validation.json)。本轮实际修改仍全部位于RAG工作树，五个上游clone最终保持clean及固定SHA。

## Cleanup

已按PID/start/cwd/argv、容器完整ID/镜像/标签核验后停止20个当前自有组件与算法进程及三个容器，测试端口均关闭；原系统Ollama保留相同PID/start/argv且无模型驻留。数据、模型、镜像、容器与网络保留以供复现。DM在30秒stop后exit137、OOMKilled=false，是收尾行为，不计为模型OOM，也不宣称所有服务优雅退出。原始收尾证明在`data/phm_system_eval/optimization-v2/final-cleanup/`，推荐bundle已生成，测试专用服务没有继续驻留。
