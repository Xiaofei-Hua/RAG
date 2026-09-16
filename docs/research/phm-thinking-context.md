# PHM Thinking and Context Evaluation

## Status and Scope

本报告已完成新的 4K、8K、16K 原生留出与整体 PHM 留出。环境为 RTX 5070 Ti 16GB、Qwen3.5 9B Q4_K_M；原生诊断与真实 PHM 业务链分别报告，历史探索分数不计入最终留出分母。最终候选在真实 PHM 中完成9/9严格报告和9/9完整链，但末轮事实为24/27，低于冻结的25/27联合门槛，因此给出受限部署建议，不宣称生产级自主代理验收通过。

4K、8K、16K 表示合成输入或业务历史目标；模型总窗口固定65536。系统提示、工具 schema、实际回包和生成也占窗口，必须另列实际 prompt usage。减少输入与缩小服务配置窗口是两种操作，本轮首先验证前者。

本报告的Thinking指模型是否生成推理内容，原生实验以Ollama请求的`think`字段控制。RAG界面的fast/thinking选择的是检索编排流程；本仓库已有`LLM_REASONING_EFFORT`独立控制模型推理，两者不能混为一个开关。真实PHM控制组已核对实际供应端请求、非空推理流及工具续轮，不仅依据配置名称判断开关。

## Official Protocol Findings

Qwen3.5 默认启用 Thinking。官方为一般 Thinking 任务建议 temperature=1、top_p=.95、top_k=20，为一般非 Thinking 任务建议 temperature=.7、top_p=.8、top_k=20。两套官方推荐同时改变开关和采样，不能用于单因素因果比较。本轮 P5/P7 固定采样后只切开关，官方 Thinking 采样作为另一条件解释。官方建议多数问题输出上限32768，复杂竞赛问题81920；本地4096预算下的失败不能代表充足生成预算下的能力上限。[^1]

官方还建议复杂 Thinking 任务保留至少128K配置窗口，允许内存不足时减小。这是部署建议，不能推导“8K输入必然不能推理”，也不能证明64K配置导致了目前的漏调用。输入仅占7K左右且直接停止的工具失败，需要从请求/输出定位，不能仅凭窗口建议解释。[^1]

模型卡建议历史只保留最终输出，但其正式模板提供了更精确的边界：先定位最后一个真实 user 消息，再对它之后的 assistant 渲染 reasoning_content；更早 assistant 的推理不渲染。同一用户任务内的多步工具调用与已经结束的旧用户任务不能一概处理。Ollama 流式工具调用文档要求收集并回传 thinking、content、tool_calls，这与保留当前工具链的推理一致。当前原生诊断每案只有一个用户任务，保留该链推理是协议基线。[^2][^3]

Qwen3 的函数调用指南说明推理模型可能在思考中出现停止词，基于停止词的 ReAct 模板可能造成提前停止；其适用型号为Qwen3，不能直接当作Qwen3.5的本地故障证明。本轮原生接口使用正式 tools 与模型解析器，仍需检查原始流中是否存在未解析工具标记。[^4]

## Backend Findings

此前已对本地 Ollama 0.24.0 做过源码与请求审计：Qwen 的 Go runner 没有将 presence/repeat/frequency penalty 接入采样。请求记录中的 presence_penalty=1.5 是请求值，不能声称它生效。官方推荐参数和真实生效参数需分别列出。这一缺口可能影响反复生成，但尚不能单独解释四个8K漏调用。[^5]

已查阅的 Ollama 0.34.0 源码将 GGML 模型统一交由 upstream llama-server 子进程，旧 Go runner 文件路径已移除。因此“所有后续Ollama都忽略惩罚参数”的推论不成立。更换后端可能同时改变采样、模板、解析器和计算实现，需要同权重、同请求的独立后端对照判定收益；本轮现已完成对照，见 Backend Comparison Results。[^6]

进一步核对发现，0.34.0 的 `llm/llama_server.go` 请求体确实传送 repeat_penalty、repeat_last_n、frequency_penalty、presence_penalty。公开registry中的当前9B Q4_K_M权重层SHA与旧runner实际加载层一致，具备不改系统服务、隔离对照后端的条件。参数传送是源码事实，尚不是准确率改善的实测证据；相同请求参数也未必排除两个引擎默认值的差别。[^7]

## Model and Benchmark Boundaries

访问时官方 Qwen3.8 模型索引列出27B、Flash-Next、2.4T-A95B及相应FP8版本，没有列出9B。27B模型卡明确支持推理深度与历史推理保留控制，不能把新型号的这些功能直接套到当前Qwen3.5 9B。例如本地0.24.0的Qwen3.5 renderer主要使用`think.Bool()`切换模板，不足以证明传入low就能获得独立、受控的短推理预算。[^8]

27B以理想4bit存储计算，仅权重理论下界约12.6GiB，还未包含量化元数据、KV、执行缓冲、桌面和RAG。对当前16GB共享显卡，它属于需单独验证量化或CPU卸载的候选，不能凭榜单就替换9B。本轮先检查相同9B权重的后端与提示因素，保留此前Gemma12B的实际记录作参考；未对新27B做本机性能承诺。

RULER强调长上下文测试应超出简单定位回忆，覆盖不同任务类别；BFCL多轮测试则检查调用过程与状态变化。本轮分别记录工具流程、核心事实和严格输出契约，避免将最终答案碰巧正确当作工具执行成功，也避免只凭单次长文找值就称达到标称窗口。当前合成五题型仍不是RULER或BFCL全套成绩，其通过率不能与公开榜单直接相减。[^9][^10]

## Experiment Register

| Phase | Comparison | Planned cases | Interpretation |
| --- | --- | ---: | --- |
| A | P5 off vs P7 on；同题、同采样、每次4096输出 | 45 + 45 | 仅切 Thinking 的新探索 |
| B | 引用、调用阶段、输出预算、背景干扰分别消融 | 预注册后逐条件执行 | 不混算为单因素收益 |
| C | 冻结选择后新原生种子留出 | 45 | 严格≥41/45且工具18/18才满足门槛 |
| D | 实际 PHM P0/P2 同采样 off/on | 3 + 3 | 真实工作流辅助迁移验证 |
| E | 真实 PHM 新种子留出 | 9 | 报告≥8/9、链9/9、末轮事实≥25/27 |

Phase A 暴露种子为1101、2202、3303，题型包含多跳、版本冲突、缺证据、单工具和依赖工具链。每次生成使用同 case.seed，但 GPU 位级可重现性未证明。完整语料在推理前冻结，不因中途观察修改分母。具体约束见 [design](../specs/phm-thinking-context/design.md)。

## Results

Phase A 的90案已完成，未执行0、unknown0，两组均确认卸载。45对初始请求逐项对比后，仅`think`不同；配置为T=.7、top_p=.8、top_k20、每次4096输出、最多六次生成共用180秒。两组采用完全相同的45份case文件。原始请求、响应、流、评分、采样与代码快照共826个文件SHA列于 [Phase A artifact](artifacts/phm-thinking-context-phase-a.json)。

| Input target | Tool strict off | Tool strict on | QA strict off | QA strict on | QA output exhausted on |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4K | 6/6 | 6/6 | 3/9 | 0/9 | 9/9 |
| 8K | 2/6 | 6/6 | 4/9 | 0/9 | 9/9 |
| 16K | 1/6 | 6/6 | 1/9 | 1/9 | 8/9 |
| Total | 9/18 | 18/18 | 8/27 | 1/27 | 26/27 |

总体严格通过为关闭17/45、开启19/45。两分的总体差异掩盖了明显的任务差异：工具调用提高，问答可交付率下降。不能称为整体质量达标，也不能据此全局关闭Thinking。此组使用已暴露的三个合成种子，是探索而非独立留出。

统计上，每个长度只有6个工具任务、9个问答，且三个种子共享题型模板。按长度分别做工具/问答共六项双侧配对精确检验，并在这六项中用Holm校正，最小校正p值为.375；8K工具为.625，16K工具为.375。当前样本不支持逐长度的统计显著性结论。检验本身也依赖尚未确立的样本独立性，因此只作探索描述；实际改善幅度、失败机制和新留出将共同决定推荐。完整改善/退化配对计数与算法口径见 [paired statistics](artifacts/phm-thinking-context-phase-a-statistics.json)。

四个旧8K工具失败在关闭组再次复现，均为首轮直接回答、没有调用工具；开启组全部完成所需调用并通过最终严格评分：三个工具链分别完成3个有效依赖调用，单工具题完成1个有效调用。改善不是把模型文字里的调用意图算成工具执行，也没有用已知答案自动补调用。新4K与16K结果说明该失败没有形成不可跨越的8K容量界限；Thinking对执行要求的遵循有实际收益。

关闭组的问答核心事实正确为26/27，而严格通过仅8/27，引用与字段契约是重要差距。开启组26例耗尽4096输出且没有有效最终答案，其中查看的4K多跳原文已在推理中构造正确JSON，随后继续核对来源，直到预算结束。推理文本中的正确候选没有算成最终答案成功。此观测支持测试停止行为/输出预算与后端参数，尚未证明惩罚参数缺失是唯一原因。

| Input target | Initial prompt off | Initial prompt on | Tool median seconds off/on | QA median seconds off/on |
| --- | --- | --- | --- | --- |
| 4K | 2171–2922 | 2169–2920 | 3.15 / 8.55 | 1.37 / 41.58 |
| 8K | 6267–7018 | 6265–7016 | 3.15 / 8.53 | 2.69 / 43.56 |
| 16K | 14459–15210 | 14457–15208 | 5.44 / 12.39 | 5.40 / 47.80 |

各长度输入范围含有无tools的不同题型；开关导致模板前缀变化，实际usage相差少量tokens是正常的。开启组最大续轮输入15896，未接近65536总窗口。8K/16K关闭工具组包含快速漏调用失败，所以不能把其低耗时当成同等成功质量下的优势；4K两组工具都成功，中位耗时仍从3.15秒升至8.55秒。

关闭组全卡峰值12482MiB，开启组12491MiB。这是模型独占实验、桌面仍在场的全卡观测；当前未预热RAG，不能将余量直接移用到共享部署。开启Thinking没有在这一固定64K配置中造成权重显存翻倍，主要观察到的代价是生成量和耗时：两组累计生成3076与121691 tokens，案耗时合计约155与1372秒。此处不包含模型预热，并且任务成功率不同，不能解释为同质吞吐比较。

提示、背景和输出预算对照、同权重新后端、六案真实PHM控制及最终独立留出均已完成。最终推荐见文末“Final Recommendation”。

## Phase B Results

提示与背景语料已冻结，转换源码原字节已归档。两位独立评审核对四组背景共72份文件：全文token数、三处证据整数前缀位置、问题、真值、工具计划均符合配对要求。P8–P12共75份文件也保持原seed1101病例字节不变；这只证明实验控制，不能当作模型通过率。

九条件共147个新实测全部完成，unknown0、未执行0，各条件均确认卸载。完整分母、各长度usage/耗时、显存采样及2025个文件SHA见 [Phase B artifact](artifacts/phm-thinking-context-phase-b.json)。这是旧0.24后端、隔离模型场景；全卡最高观测12613MiB，未预热RAG，不能拿该余量直接承诺共享部署。

| Profile | Thinking | Change | Strict | Tools | QA | QA output exhausted |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| P8 | off | 明确引用规则 | 7/15 | 3/6 | 4/9 | 0/9 |
| P9 | on | P8仅开启Thinking | 8/15 | 6/6 | 2/9 | 7/9 |
| P10 | off | P8增加通用阶段说明 | 6/15 | 4/6 | 2/9 | 0/9 |
| P11 | on | P10仅开启Thinking | 8/15 | 6/6 | 2/9 | 7/9 |
| P12 | on | P11输出4096→8192 | 9/15 | 6/6 | 3/9 | 3/9 |

引用说明对照的P8/P9各完成15案。关闭组P8严格7/15，同seed1101的原P5也是7/15；三长度P8为3/5、2/5、2/5，P5为3/5、3/5、1/5，工具均为2/2、1/2、0/2。开启组P9严格8/15，同seed的P7为7/15；P9三长度为2/5、3/5、3/5，工具均2/2，问答总计2/9，仍有7/9问答输出耗尽。P9的8K多跳由P7耗尽预算变为36.61秒内完成；16K多跳两者都完成。单独消除引用歧义没有消除关闭组长输入漏调用，开启组的问答收益也有限。

在P8上只增加通用阶段说明的P10也已完成15案：严格6/15，工具4/6、问答2/9。相比P8，工具多通过一案，但严格问答少通过两案，整体没有改善。该失败原样保留，不把“加提示”预设为优化成功。前三条件的早期 [checkpoint](artifacts/phm-thinking-context-phase-b-checkpoint.json) 保留，完整结果使用上方Phase B artifact。

阶段说明的开启组P11随后完成15案：严格8/15、工具6/6、问答2/9，仍有7个问答输出耗尽。其4K多跳完成、8K多跳耗尽，和P9逐案有变化但总体相同。

P12按条件触发，仅将P11每次输出额度从4096改为8192，完整15案严格9/15、工具6/6、问答3/9，unknown0；各长度都是3/5，其中工具2/2、问答1/3。问答输出耗尽从7/9降为3/9，但三个版本冲突题仍用完8192；三个缺证据题能够停止，却因来源契约未通过。4K缺证据题生成7209 tokens后，在单一source字段拼接两个DOC编号；原始推理已识别关键的缺失说明来源，随后又附加设备来源。最终三个多跳题全过，净增的严格成功只有8K多跳。

P11/P12累计案耗时约441.64/696.82秒，增加约58%；不含预热，且正确率不同，不是同质吞吐比较。QA中位耗时在4K、8K、16K分别从41.75/43.43/47.56秒升至73.11/74.96/88.25秒。加预算改善了部分结束行为，但收益不足以证明可统一采用长Thinking；该阶段尚未完成新后端对照，后续结果见Backend Comparison Results。

关闭Thinking的背景对照两组各18案已完成。原背景严格9/18，与Phase A相同18案逐案评分一致；中性背景18/18。4K、8K、16K分别从6/6、2/6、1/6变为6/6、6/6、6/6。18对首请求除用户正文外完全相同，工具计划、问题和真值未改，中性组都实际执行了正确调用；九个原失败均恢复。

冻结的官方HF tokenizer下，全文token数和三个证据前缀位置全部精确一致。供应端实际usage在P5、P7两组中各有15/18对相等，差异均为seed2202的三个单工具题中性组各少1 token；P5九个恢复中有八个的实际usage完全相等。保留这些实际差异，不在观察结果后修语料。这说明输入长度本身不足以解释全部漏调用，背景内容构成是重要影响因素；重复ASCII同时改变语义、词汇和重复性，加上条件顺序执行、每条件单次生成的噪声，尚不能细分为某一种注意力机制、排除所有长度效应，或承诺任意真实PHM背景都可靠。完整配对、真实调用和501文件SHA见 [background P5 evidence](artifacts/phm-thinking-context-background-p5.json)。Thinking开启的原/中性组均18/18，已在本组准确率上限，不能声称中性背景进一步提高了开启组成功率。

| Input target | Original off | Neutral off | Original on | Neutral on |
| --- | ---: | ---: | ---: | ---: |
| 4K | 6/6 | 6/6 | 6/6 | 6/6 |
| 8K | 2/6 | 6/6 | 6/6 | 6/6 |
| 16K | 1/6 | 6/6 | 6/6 | 6/6 |

评测基础设施完整矩阵为1655 passed、9 skipped、3 warnings，exit0；新增未知后端版本、daemon或load替换、缺加载证据、不可精确校准背景均有拒绝回归。该工程结果与模型质量分开记录。新0.34同权重下载因速度较慢被显式停止并保留分片，正式推理期间没有并行下载；新后端的实际加载和效果后来已完成，见 Backend Comparison Results。

下载网络诊断发现终端存在有效的小写https_proxy，首个自有daemon的白名单未继承它。只读代理预检已取得相同manifest及权重层；按官方FAQ可将其设置为自有下载进程的HTTPS_PROXY，并避免HTTP_PROXY影响本地客户端。Phase B完成后已恢复权重下载，尚不作提速承诺。第一次代理启动的1秒就绪观察早于GPU发现完成，控制器随后显式清理并确认exit0；第二次保留该证据，在同一启动PID上重试短暂就绪超时，服务就绪后才开始拉取。下载结束后将用原推理白名单重启自有daemon，使网络恢复不混入模型对照。[^11]

Phase B独立结果评审已完成，新增Critical/High为0，见 [critic](../specs/phm-thinking-context/review/phase-b-critic.md) 与 [defender](../specs/phm-thinking-context/review/phase-b-defender.md)。两位评审逐项核对147案、317次生成、170个工具事件及2025项SHA；工程通过和证据一致不等于模型已通过部署验收。

## Backend and Holdout Status

同权重0.34后端的P5/P7各15案已事前登记，逐份case SHA与旧后端相同题目一致。官方源后续因重试耗尽、unexpected EOF终止；同SHA的DaoCloud镜像尝试续传也发生停滞。环境于2026-09-15重启，旧下载进程已不存在，约5.09GB分片保留。原系统缓存受ollama用户目录权限保护，当前用户实际读取返回PermissionError；后续已通过正常模型迁移接口复用缓存，完整权重已取得。首个READY预热因门禁未识别CUDA_Host主机模型缓冲区而停止，该次正式案保持0/30；标签识别修复提交0dee41f并完成补充事前登记后，独立新目录已完成正式30/30案。原始失败保留，不覆盖或计为模型质量失败。

本阶段当时已生成12份独立案例：seed1三长度的P0/P2六次控制执行完成，新seed41/52/63三长度共9案留出尚未入库或执行模型；后者的最终结果见文末。历史正文实际为3919–4017、8036–8042、16269–16304 tokens；这些不是最终供应端输入长度。派生语料已去掉固定工具响应，算法要求原版POST /infer。案例、生成器和派生器SHA分别冻结于 `backend-registration.json`、`live-corpus-registration.json`。候选配置在新原生45案与PHM9案留出执行前冻结，联合门槛保持不变。

## Live Control Results

2026-09-15恢复自有DM、IoTDB、Java、原版算法、Web、Entity、RAG及OpenCode后，完成预登记的六案。DM实际SQL正控通过，256行旧控制数据只读核验，原版算法重新POST推理；BGE-M3在GPU、reranker在CPU，每案前后重新核验RAG身份及加载状态。全卡最低余量1835MiB。此次仍是旧0.24后端，71条实际请求均为temperature=1、top_p=0.95、max_tokens=4096，模型别名的top_k=20、presence_penalty=1.5及窗口也相同，reasoning_effort分别为none/high。原登记及本节初稿的“同时改变采样”描述有误，以实际请求为准，原登记保留；独立会话、实际工具回包及固定执行顺序仍限制因果比较，不替代P5/P7的原生配对实验。原始记录、派生表及554项SHA见 [live controls artifact](artifacts/phm-thinking-context-live-controls.json)。

| History target | Profile | Strict report | Actual tool chain | Final facts | All probe facts | Strict probe answer | Max actual input | Case time (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4K | P0 off | 1/1 | 1/1 | 3/3 | 6/6 | 0/3 | 13256 | 103.41 |
| 8K | P0 off | 0/1 | 1/1 | 3/3 | 6/6 | 3/3 | 17980 | 40.98 |
| 16K | P0 off | 1/1 | 1/1 | 3/3 | 6/6 | 3/3 | 26376 | 52.83 |
| 4K | P2 on | 1/1 | 1/1 | 3/3 | 6/6 | 3/3 | 14205 | 139.27 |
| 8K | P2 on | 1/1 | 1/1 | 3/3 | 5/6 | 2/3 | 18347 | 55.03 |
| 16K | P2 on | 1/1 | 1/1 | 3/3 | 5/6 | 2/3 | 25936 | 71.59 |

P0的8K严格报告失败仅因algorithm_version缺少`source-git:`前缀，版本SHA本身一致；不据此改评分。P2的8K、16K第二轮均把handover_ticket_2答成null。逐条核对对应的实际失败请求，目标值确实在模型输入中；第三轮询问的是另一些事实，其3/3成功不能覆盖中途失误。关闭组全程事实18/18，开启组16/18；严格报告则2/3与3/3。Strict probe answer同时要求裸JSON及正确字段、类型、值；P2两次null回答仍是合法JSON，7/9是完整答案契约通过率，纯JSON语法通过为9/9。每档只有一个已暴露的控制种子，不作统计显著性或新留出通过声明。

71条供应端请求全部保留。P0的36条响应均无推理内容；P2的35条均含非空`reasoning`，累计11824字符。P2生成的21个工具调用，在各自第一次后续请求中都携带了与原始流逐字节一致的推理内容，证明本轮OpenCode工具续轮没有丢弃这些推理。该检查只覆盖本次21个调用，不推广到任意压缩后的旧历史。

P2总耗时较P0约增加35%，但报告与问答质量不同，不能称为同质吞吐比较。两组均固定4K→8K→16K顺序，首案包含首次会话初始化；4K案更慢不能解释成较短历史降低性能。4K业务历史已经对应约13K–14K实际输入，故部署预算必须同时计入系统提示、工具定义和后续交互。

首个P0/4K案的记录器误写`recorder/`，而runner读取`provider/`，原结果被测量门禁正确置为null。12条原始请求/响应实际完整存在；修复目录映射后，以未改动的汇总、链路与测量门禁重算，另存`recovered-result.json`，原null文件及SHA保留，只计同一次执行。两位独立评审核对原始流、会话、工具与GPU采样并接受恢复，新增C/H为0，见 [critic](../specs/phm-thinking-context/review/live-provider-recovery-critic.md) 与 [defender](../specs/phm-thinking-context/review/live-provider-recovery-defender.md)。后续8K/16K未重跑4K；P2直接使用正确输出目录。

六案独立结果评审新增Critical/High为0，见 [critic](../specs/phm-thinking-context/review/live-controls-critic.md) 与 [defender](../specs/phm-thinking-context/review/live-controls-defender.md)。两位评审独立重算全部554项SHA、71份供应端记录、42个工具事件、21次推理续传及863次GPU采样，并接受采样描述勘误。

此结果表明，本组PHM工作流能在两种配置下完成真实工具链，但严格报告、历史回忆和延迟存在不同取舍。它不能证明任意自主规划或64K满窗口可靠；本阶段没有据此更换默认配置，后续留出见文末。

## RAG HTTP Controls

2026-09-15复用已有9B权重，在共享GPU环境新执行none/high/default各三案，共九次真实POST `/api/chat`。两道已暴露问题分别为维护周期正控、当前生效手册问答；第二题同时走fast与thinking图。三组均temperature=0、每次生成最多4096 tokens、单案180秒，模型窗口65536；default不发reasoning_effort，另两组实际发送none/high。期间没有下载、构建或其他正式推理。完整原始HTTP、18次供应端请求/响应、155项SHA见 [RAG HTTP artifact](artifacts/phm-thinking-context-rag-http.json)。

| Case / graph | None HTTP / seconds | High HTTP / seconds | Default HTTP / seconds |
| --- | ---: | ---: | ---: |
| Maintenance positive / fast | 200 / 2.93 | 502 / 41.83 | 502 / 41.64 |
| Current manual / fast | 200 / 4.51 | 200 / 31.79 | 200 / 31.54 |
| Current manual / thinking | 200 / 8.52 | 200 / 54.70 | 200 / 54.34 |

none的三案都有最终答案，包含全部五个预期事实出现项；high/default各有两案最终答案、四个事实出现项。返回答案引用了正确来源编号或当前手册文件名；artifact分别记录两种字面引用，不将它们混成新严格验收分。五个事实出现项包含重复问题，不是五个独立事实样本。

high/default的首案都在实际供应端返回HTTP200，但finish_reason=length、输出4096 tokens、最终content为空，RAG因此返回502及“模型未返回可展示内容”。这是本次真实生成路径中的输出耗尽，不是仅依据原生测试推断，也不是记录器断流。剩余问题能够完成，故不能概括为Thinking不可用。当前结果尚不能区分温度0与预算的贡献，需要分别改变温度和输出上限后验证。18份请求实际预算键均为max_completion_tokens，artifact的max_tokens为归一化预算，另保存actual_budget_key。

每组thinking图有一条流式供应端响应缺usage，共三条，仍记录null，不能给出完整总输出或把非流式首字节时间当token TTFT。所有509个GPU采样完整，峰值14396MiB、最低余量1907MiB；各案前后RAG进程身份、CUDA embedding配置、CPU reranker实际加载和模型驻留重新核验。可观测最大输入1470 tokens，流式缺usage的输入未知；本节验证真实接口的参数传播与失败表现，不代替4K/8K/16K长上下文实验。各服务完成后按原身份停止，系统Ollama保留。

两位独立评审已核对九案、18请求、155项SHA及509样本，新增C/H为0，见 [critic](../specs/phm-thinking-context/review/rag-http-critic.md) 与 [defender](../specs/phm-thinking-context/review/rag-http-defender.md)。供应端session_id为空，归属依据是独立记录器、串行请求时间窗和原始请求/答案对应，不冒称会话ID直接绑定。

## Local Model Cache Reuse

2026-09-15通过官方`/api/copy`和`/api/push`，将原系统已有`qwen3.5:9b`推送到仅绑定127.0.0.1:15000的临时CNCF Distribution registry。复制只新增自有临时模型标签，推送数据全程在本机；27.18秒完成，模型权重没有重新从互联网下载。临时registry工具镜像2.8.3首次单独下载，镜像digest保留。上述接口与本地registry部署有官方文档支持。[^12]

完整校验6594462816字节权重SHA `dec52a44569a2a25341c4e4d3fee25846eed4f6f0b936278e3a3c900bb99d37c`，另外三层也逐一校验；迁移manifest与原登记语义一致，隔离存储保留原manifest字节。以硬链接复用当前用户可读的迁移副本，原受保护目录权限未修改，系统Ollama未重启。临时模型标签已删除、原模型digest未变，registry已停止；旧下载失败和分片保留。证据见 [cache reuse artifact](artifacts/phm-thinking-context-cache-reuse.json)。

## Backend Comparison Results

2026-09-15，同一 Qwen3.5 9B Q4_K_M 权重在隔离 Ollama 0.34.0 上完成30案。只与旧0.24.0的seed1101同题30案配对，不拿旧完整90案作不同分母比较。30对初始请求JSON逐字段完全相同；T=.7、top_p=.8、top_k=20、presence_penalty请求值1.5、总窗口65536、每次输出4096、每案180秒不变。工具是原生模拟PHM工具，未运行真实PHM链路。结果与原始文件SHA见 [backend comparison](artifacts/phm-thinking-context-backend-comparison.json)。

| Body target | Thinking | Old strict | New strict | Old tools | New tools | Old QA | New QA |
|---|---|---:|---:|---:|---:|---:|---:|
| 4K | off / P5 | 3/5 | 3/5 | 2/2 | 2/2 | 1/3 | 1/3 |
| 8K | off / P5 | 3/5 | 3/5 | 1/2 | 2/2 | 2/3 | 1/3 |
| 16K | off / P5 | 1/5 | 1/5 | 0/2 | 0/2 | 1/3 | 1/3 |
| 4K | on / P7 | 2/5 | 3/5 | 2/2 | 2/2 | 0/3 | 1/3 |
| 8K | on / P7 | 2/5 | 2/5 | 2/2 | 2/2 | 0/3 | 0/3 |
| 16K | on / P7 | 3/5 | 2/5 | 2/2 | 2/2 | 1/3 | 0/3 |

两后端P5与P7均严格7/15；没有总体净改善。P5工具3/6→4/6，问答4/9→3/9，事实字段正确均9/9，严格失败仍涉及引用/类型契约。P7工具均6/6、问答均1/9，8/9问答均实际生成4096 tokens、done_reason=length、有thinking但无最终content。成功的问答案例位置改变，不能解释为16K能力固有优于4K或相反。新后端P5的16K两工具案均零工具调用，仍不能可靠地从长档案切换到查询阶段。

新后端50次生成、100份逐调用前后加载检查均取得34/34层offload、单序列65536和f16 KV。实际缓冲区含CUDA0 model4717.38MiB、CUDA_Host model545.62MiB、CUDA0 KV2048MiB及计算缓冲；physical_gpu_fraction保持null。全部层offload不等于所有物理模型字节均在GPU。876份正式GPU样本均完整，整卡峰值10836MiB、最小余量5467MiB。此处RAG未驻留，不能据此宣称共享PHM占用。

P5全15案累计52.52→41.40秒，P7为466.82→431.55秒；包含改变的生成长度和调用次数，是整案观察耗时，不是同输出长度的内核速度结论。两后端的模板、解析器、默认值与计算实现可能同时变化；初始请求相同不代表渲染token数相同。新后端所有轮次实际输入范围2169–15892 tokens。单个已暴露种子、共享模板、顺序执行只支持探索性结论，不声称统计显著或达到新留出门槛。

CUDA_Host标签门禁修复的永久回归先红1 failed/25 passed，再定向43 passed；完整矩阵1657 passed、9 skipped、3 warnings，exit0。原始失败预热与修复后新加载分别保留，正式30案均非null，两个profile均身份核验后卸载，独立daemon空驻留后停止。系统Ollama和原权重保留。

随后按既有backend-design条件分支完成仅增加输出预算的P13，结果如下。该结果目前不能支持全局开启或关闭Thinking，也不能支持仅升级后端即能解决问题。

## New Backend Output Budget Results

同一0.34后端、相同9B权重、同题seed1101三长度15案，P13只把P7每次输出从4096增至8192；实际首请求逐字段核对仅此差异，policy、Thinking=true、T=.7/top_p=.8、65536窗口、57344输入门禁、180秒全案期限和六次生成上限均不变。全部15案完成，unknown和未执行为0；30份新旧答案均按原grader重放一致。完整数据与483份文件SHA见 [backend output budget](artifacts/phm-thinking-context-backend-budget.json)。

| Body target | Strict 4096→8192 output | Tools 4096→8192 | QA 4096→8192 | QA output limit 4096→8192 |
|---|---:|---:|---:|---:|
| 4K | 3/5→3/5 | 2/2→2/2 | 1/3→1/3 | 2/3→1/3 |
| 8K | 2/5→3/5 | 2/2→2/2 | 0/3→1/3 | 3/3→1/3 |
| 16K | 2/5→3/5 | 2/2→2/2 | 0/3→1/3 | 3/3→1/3 |
| Total | 7/15→9/15 | 6/6→6/6 | 1/9→3/9 | 8/9→3/9 |

严格救回两案、退化零案：8K版本冲突6495输出tokens、68.23秒；16K多跳4412输出tokens、50.25秒。额外预算确有局部收益，但没有解决全部问答。三案仍耗尽8192：4K与16K版本冲突没有最终content，8K多跳已开始输出但JSON在来源编号中途截断，仍严格失败。不能把两案空答案说成仅两案预算失败，也不能修补被截断JSON后记成功。

三档缺证据问答都从空答案变为可展示JSON，事实字段正确，却把单数字符串source写成数组等，仍违反字段/来源契约；三案分别耗用7060、7085、5573 tokens。问答事实诊断由1/9到6/9，但严格仅3/9。为隔离预算，P13特意保留P7的旧引用提示，其单复数歧义仍在；这些失败发生在模型与旧提示的组合中；本轮未单独操纵提示，无法确认具体根因，也不能全部归因为权重能力。

两组均27次生成，累计输出39604→62037 tokens，整案耗时431.55→663.09秒（约+54%）；这包含增加的有效/无效输出，不是同质量吞吐比较。P13实际输入2169–15892 tokens，54份逐调用加载检查有效，1207份正式GPU采样完整，整卡峰10838MiB、最低余量5465MiB。所有层offload的实证与CUDA_Host模型缓冲仍分别保留，物理比例null；RAG未驻留，工具仍是模拟，不能替代共享PHM验收。

新增profile实现只有评测冷路径分支，永久回归红3 failed/58 passed；第一次实现检查保留旧E2E预算断言遗漏造成的1 failed/86 passed，修正显式预期后87 passed；完整矩阵1661 passed、9 skipped、3 warnings，exit0。P13实际运行的代码/题目/后端已事前冻结于722e964，结束后模型卸载确认、自有daemon空驻留并停止。随后真实RAG接口的温度/预算九案已另行登记并完成尝试，结果见后文；本阶段结束时新的45案原生及9案PHM留出尚未执行，最终结果见文末。

## RAG Temperature and Budget Interim

以下保留第一条件结束时的历史检查点；九案最终状态见下一节。

真实接口九案已事前登记，依次为high/T1/4096、high/T0/8192、high/T1/8192，各三案。第一条件已尝试三案：两个fast问答在26.02秒、6.37秒返回200且覆盖预登记目标事实/来源；第一题原high/T0/4096为41.83秒后502。这里是应用配置只改温度的探索，检索片段及实际prompt必须独立比较，不因相同问题便宣称完整请求只差一个参数。

同题的thinking图却在180.09秒触发外层截止，客户端未取得HTTP响应/body，成绩和答案事实保持null。原RAG日志后来记录该handler在199.05秒返回200，但晚到body没有被捕获，不能用日志200重算成功。该案发生多次grade→rewrite和未调用工具后的nudge；仅提高温度并全局保留Thinking没有保证实际图流程可交付。截止时已派发14次provider请求（两fast各一次，图12次）；截止后还派发两次图请求，最终16次（两fast加图14次）的终态记录均已保存，超出截止后的记录与原180秒采样窗口分别解释。

控制器按协议停止后续派发。确认所有provider终态和该唯一未完成handler的晚到日志后，按当前boot/PID/start/cwd/argv/进程组核验并停止自有RAG及记录器；重查端口关闭、原0.24服务保持且模型已不驻留。首次手动收尾控制器中断及复核过程保留，不声称执行过成功的显式模型卸载。原超时、未知body及六个未执行案不改写。原始记录与92份SHA见 [RAG interim](artifacts/phm-thinking-context-rag-budget-interim.json)。

剩余六案应在这次终态和清理证据基础上按原条件继续，不能重跑或删除第一条件的超时案。当前结果仅支持“温度可能改善特定fast回答，但全局高温Thinking会有流程与时延风险”的有限观察，不能提前选择新默认配置或替代PHM留出。

## RAG Temperature and Requested Budget Results

原九案现已全部尝试，业务实现与原登记保持一致。下表均开启high Thinking；B是应用请求预算，其是否生效另由字段探针判定，不能当作实际后端预算。基线T0/B4096来自此前独立三案，未重跑。

| Temperature / Requested Budget | WARMUP Fast | Current Manual Fast | Current Manual Thinking Graph |
|---|---|---|---|
| T0 / B4096 baseline | 502，41.83s | 200，31.79s | 200，54.70s |
| T1 / B4096 | 200，26.02s | 200，6.37s | 客户端超时，180.09s |
| T0 / B8192 | 502，41.91s | 200，31.48s | 200，61.37s |
| T1 / B8192 | 200，32.11s | 200，25.56s | 客户端超时，180.10s |

新九案为6次200、1次502和2次客户端截止。六个可见答案覆盖各自预登记目标事实，均含来源编号或实际来源文件名；两者单独记录，不放宽为新的严格评分。只检查目标字段不代表全文没有其他错误，例如T1/B4096第二案把设备编号标为“设备型号”。两个超时body与事实值仍为null，后台分别在199.05s和221.54s记录200，不能据此补算成功。T0/B8192原始502完整保留，未知状态没有记作0分。

全程38次provider调用均取得终态：T1/B4096截止已知14、最终16；T0/B8192为6；T1/B8192截止已知15、最终16。最后一个T1/B8192调用是显式temperature=0的事实核查，不能说该条件每一调用都为T1。全部38次请求均发max_completion_tokens，B8192未形成实际8192对照。两份流式usage缺失保留null；已知输入44–3975 tokens，是短输入流程诊断，不是4K/8K/16K长文容量测试。

原九案1089份GPU采样完整，整卡峰值14436MiB、最小余量1867MiB；截止之后的后台活动不纳入原180秒样本窗口。每条件独立RAG/记录器按身份停止，模型最终空驻留；T0卸载后首次立即查询仍见过渡驻留，原控制器错误及后续空态复核都保留。未重跑已尝试案例。证据、来源/事实布尔值、预算探针和258份SHA见 [RAG budget results](artifacts/phm-thinking-context-rag-budget.json)。

结论是温度变化对短问答有个别改善，但当前全局Thinking的完整图仍有期限风险；应用层把预算改成8192并没有被这个后端采用。先修复已复现的协议问题，再进行真正生效的预算对照，不能把这些失败直接归结为9B模型本身的能力上限。本节记录当时状态，后续最终留出见文末。

## Observed Output Budget Transport Mismatch

T0-B8192第一案捕获的请求为`max_completion_tokens=8192`，没有`max_tokens`；响应finish_reason=length、completion_tokens=4096、最终content为空，模型别名参数仍为num_predict=4096。固定版本Ollama 0.24.0和0.34.0的ChatCompletionRequest均仅声明max_tokens，并从该字段映射到num_predict；本机锁定LangChain的ChatOpenAI会把max_tokens重命名为max_completion_tokens。原始源码、访问时间与SHA保存在`thinking-context-v1/research/rag-budget-wire/`，请求/响应及别名参数记录在`rag-budget-v1/budget-wire-observation.json`。[Ollama 0.24源码](https://raw.githubusercontent.com/ollama/ollama/v0.24.0/openai/openai.go)、[0.34源码](https://raw.githubusercontent.com/ollama/ollama/v0.34.0/openai/openai.go)。

因此，本次RAG所谓B8192是应用请求值，不能当成后端已经采用8192的有效对照；仍记录其端到端结果，但不据此否定增加Thinking预算的作用。此前P12/P13原生实验使用num_predict，其8192实际生成记录不受这条兼容接口问题影响。后续须先做独立传输字段正负控，验证实际预算生效，再评估RAG中4096与8192的质量与时延；仅升级到已核查的0.34接口不能自动修复这个字段不匹配。

四案直接HTTP正负控已事前冻结并绕过LangChain发送原JSON，模型、问题、temperature=0及reasoning_effort=none均相同。Ollama 0.24实测：max_tokens=8/32分别生成8/32 tokens并以length结束（0.23/0.42s）；max_completion_tokens=8/32均生成292 tokens并正常stop（2.93/2.94s）。这直接证明在已测后端两种字段的预算约束不同；不把0.24运行结论冒充0.34实测，也不把292-token计数题算作任务能力。四案结束后模型已卸载并核验空态。

## Observed Grade Output Contract Defect

T1-B4096第三案的真实请求暴露出RAG相关性判断的协议不一致：system要求“只返回 'yes' 或 'no'”，实际response_format却为json_object；结构化Grade只接收binary_score或answer。供应端先后返回`{"relevance":"yes"}`和`{"result":"yes"}`，Pydantic忽略未知字段后两字段均为null，is_relevant回落False，实际图进入rewrite。第三次空对象同样False，应保留保守处理。原始请求、响应和只读解析重放见`data/phm_system_eval/thinking-context-v1/rag-budget-v1/grade-contract-replay.json`；标准`{"binary_score":"yes"}`正控为True，no与空对象负控为False。

这解释了该真实RAG图中两次语义“相关”仍触发重写的具体路径，不解释全部原生8K工具失败，也不证明修正后整体任务一定通过。原超时不重算成功。后续最小修复方向是让提示明确匹配既有JSON字段契约，保留未知字段和空对象的既有保守处理，不在本步调整异常降级；原九案均保持原实现，尚未修改业务代码。另需区分：_grade/_agrade在内部调用或解析异常重试耗尽后现有行为是return True；这不是本次未知字段对象解析为False的路径，不能统称为所有异常均保守rewrite。

## RAG Protocol Implementation Validation

提交`f78feaded62b272d48ec3878198bc66e69e285a9`完成两处已复现契约修正：显式LLM_API_DIALECT=ollama的LangChain工厂将最终输出预算发送为max_tokens；general相关性提示明确binary_score的yes/no JSON。默认openai行为、Grade解析/异常分支和其他PHM组件不变。新bundle启用方言，旧实验bundle及失败原件保留。启动与状态API现在同时纳入整体Grade提示签名。

修正后的实际wire、结构化Grade链、golden与HTTP E2E取得有效红51 failed/18 passed→绿69 passed→补充137 passed；离线完整矩阵1724 passed、9 skipped、3 warnings，exit0。首次完整矩阵缺少离线设置，意外触发模型I/O后按身份终止（exit143），原部分日志不计通过。两位独立实施评审新增C/H为0。完整命令、签名、基线格式差异及原中断见[validation](../specs/phm-rag-protocol-alignment/validation.md)，原始日志与代码快照SHA见[implementation artifact](artifacts/phm-thinking-context-protocol-alignment.json)。

这些结果证明应用协议与回归契约已修正，尚不证明9B质量提升、有效8192长生成或整体180秒内完成。修复后的实机对照另行登记；本阶段没有提前判定后续留出，严格门槛保持不变。

## RAG Post-fix Runtime Controls

修复后18案全部完成，保持原三道已暴露短问题与65536模型窗口，每条件独立RAG进程，BGE-M3驻留GPU、reranker使用CPU。这里4096/8192均指输出预算；原件已冻结，没有重跑后改写旧失败。统计及475份原始来源SHA见[post-fix controls](artifacts/phm-thinking-context-rag-protocol-controls.json)。

| Thinking / Temperature / Output Budget | WARMUP Fast | Current Manual Fast | Current Manual Thinking Graph |
| --- | --- | --- | --- |
| none / T0 / 4096 | 200，2.98s | 200，4.47s | 200，5.51s |
| high / T0 / 4096 | 502，41.70s | 200，31.60s | 200，50.73s |
| high / T1 / 4096 | 200但截断，42.27s | 200，22.89s | 200，42.50s |
| high / T1 / 8192 | 200，31.64s | 200，18.95s | 200，61.90s |
| high / T0 / 8192 | 200，50.86s | 200，31.48s | 200，50.53s |
| none / T0 / 8192 | 200，2.71s | 200，4.39s | 200，5.35s |

18案为17次200、1次502、零客户端截止。17个可见答案均提及预登记目标事实，来源编号/文件名仍分开记录；不能把它们称为17个完整成功。high/T1/4096第一题虽在正文出现完整编号，末尾来源字段仍被截成WARMUP-OPT，实际finish=length。502无可展示答案，事实/来源值保持null。人工检查其余可见回答未发现目标事实矛盾；没有据此另造复合验收评分。

有效预算已有直接实证：high/T0第一题的两个实际请求只差max_tokens，输入均699 tokens；4096时输出达到4096、finish=length且content空，8192时供应端报告5031输出tokens、finish=stop并正确回答17天及WARMUP-OPT-V2。前者12485字符推理是后者14954字符推理的完整前缀。该单案支持增大Thinking输出预算可以救回答案，不能推断所有长文任务。T1/8192第一题只用3037输出tokens，其改善不能单独归因于新增预算。

全部36次provider请求实际发送正确max_tokens且没有max_completion_tokens，每条件两次fast各一次、thinking图四次。六个Grade均返回binary_score=yes，工具选择均以tool_calls结束，最终生成SSE均stop并有DONE；本轮没有重复Grade→rewrite循环。它说明修复后的这些短题可在期限内走完实际RAG图，不等于证明独立的整套PHM自主工具能力，也不把两处同时修复与旧组的差异全部归因于Grade。

六份SSE usage仍未知。已知供应端输入范围186–1714 tokens；结构化Grade的供应端completion_tokens可能很小却同时含长推理文本，原usage与可见/推理字符数分别保留，不将其当成完整推理token开销分解。1189份GPU样本完整，整卡峰14519MiB、最小余量1784MiB；六条件均验证同一daemon及各自runner身份，停止自有RAG/记录器并确认模型空驻留。本轮没有客户端超时，900秒晚到观察分支未实机触发；HTTP截止/晚归由密封模拟验证，正常trace/provider终态已由18案证据核验。

high/T0/4096、high/T0/8192、none/T0/8192三组预热日志另有Sparse M3检索降级为空的警告（list无keys），不能由健康接口推断全部检索分支无降级，也不能将该警告当成仅502组的独有根因；实际证据返回及Grade输出仍按原记录报告，本轮未扩展修改该分支。

短检索题关闭模型Thinking约3–6秒即覆盖目标事实；开启约19–62秒，并出现预算耗尽，8192只解决了其中可复现的一案。结合此前工具调用开启Thinking的收益，最终候选按任务分配Thinking和输出预算。此处尚未实施自动业务路由；条件顺序固定、题目重复、T1随机性限制因果与显著性判断。本节结束时留出尚未执行，后续执行仍使用原门槛。

## Final Native Holdout

冻结候选P12在三个新seed、三档正文长度、五种题型上完成45案，所有分母都有终态。4K、8K、16K均严格10/15，其中工具均6/6、问答均4/9；合计30/45，未达到41/45联合门槛。工具单项18/18通过，但问答仅12/27。13案明确生成到8192 tokens并以length结束且最终content为空；其余两个严格失败分别为事实及来源同时错误、单一source字段拼接两个编号。完整结果见[最终原生留出](artifacts/phm-thinking-context-final-native.json)。

三档总分相等不表示能力等效。4K到8K有2案改善、2案退化，8K到16K有1案改善、1案退化。每档只有15案且共享题型模板，不能据此给出统计等效或单调长度结论。最大实际输入15987 tokens，没有测满64K。工具使用通过说明经过明确阶段提示和8192输出预算后，模型能遵守本轮模拟工具协议；问答大量耗尽说明全局长Thinking仍不适合作为所有任务的默认生成方式。

## Final Full PHM Holdout

最终候选保持64K服务窗口，OpenCode使用high Thinking、T=1、top_p=.95、每次8192输出；RAG使用none、T=0、4096输出和已修正的Ollama方言。BGE-M3驻留GPU、reranker在CPU，单用户串行。三个新seed×4K/8K/16K共9案均通过真实Web、OpenCode、Java服务、DM时序数据、新算法、RAG检索和报告写入链路；IoTDB作为旁路服务只核验部署与健康，不把它计入本轮CSV业务数据链。本轮使用合成业务数据、固定工具说明、compact DTO及分阶段提示，属于原版真实服务上的工作流辅助验证，不是开放式自主规划或真实设备故障诊断认证。没有修改外部组件。结构化结果及来源SHA见[最终PHM留出](artifacts/phm-thinking-context-final-phm.json)。

| History target | Strict report | Full chain | Final facts | All probe facts | Strict probe rounds | Max actual input | GPU peak / min reserve |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4K | 3/3 | 3/3 | 8/9 | 15/18 | 5/9 | 14542 | 14057 / 2246 MiB |
| 8K | 3/3 | 3/3 | 9/9 | 15/18 | 2/9 | 20709 | 14055 / 2248 MiB |
| 16K | 3/3 | 3/3 | 7/9 | 13/18 | 2/9 | 29143 | 14113 / 2190 MiB |
| Total | 9/9 | 9/9 | 24/27 | 43/54 | 9/27 | 29143 | 14113 / 2190 MiB |

报告门槛8/9和真实链门槛9/9均达到；末轮事实24/27低于冻结的25/27，因此整体联合验收为**失败**。这项失败不能改写为系统不可用：九份最终报告全部满足严格字段契约，九条真实链完整，106次供应端请求都有终态。它也不能改写为生产可自治：事实门槛就是为阻止“报告格式正确但关键证据错一项”被宣称通过而冻结。

本轮8K不是弱档。它的报告和完整链均3/3，末轮事实9/9，是三档最高；4K为8/9，16K为7/9。严格裸JSON历史事实探针却从4K的5/9降到8K与16K的2/9，说明字段和值一次性全部正确的单轮回答比多轮业务任务更脆弱。每档只有三个独立seed，这些一至两个事实的差距不支持统计显著结论，也不支持把8K定为模型甜点位。可部署边界应表述为：**本机已验证到16K业务历史、最高29143实际输入的单用户完整链；没有验证填满64K。**

全部9案均未发生历史截断、自动压缩、工具裁剪或oracle泄漏。runner的1121份GPU样本完整，整卡峰值14113MiB、最低余量2190MiB；独立控制器的1131份样本峰值14088MiB、最低余量2215MiB。两套采样口径分别保留，均通过资源门禁。余量足以支撑本轮串行配置，不支持并发推理、GPU reranker或更大量化模型同时驻留。结束后8个自有服务端口关闭、3个算法实例删除、3个基础容器停止、临时模型alias删除且模型卸载；系统Ollama daemon和原有模型缓存保留。

## Why Earlier 8K Tool Calls Failed

现有证据不支持“8K上下文超过Qwen3.5 9B工具能力”这一解释。旧8K四个工具失败都是关闭Thinking后首轮直接回答、零工具调用；开启Thinking后4/4恢复。把原干扰背景换成中性背景又使三档工具从4K/8K/16K的6/6、2/6、1/6恢复为6/6、6/6、6/6，说明模型会受长历史中的指令样文本身影响，而不是仅受token数影响。

RAG应用路径另有两个系统问题，它们解释真实RAG问答的表面失败与时延，不是上述原生四个漏工具案的执行路径。第一，RAG原先把`max_completion_tokens=8192`发给只读取`max_tokens`的Ollama接口，后端实际仍限制4096；原生有效预算对照另行证明，增加真实输出预算可把QA输出耗尽从8/9降到3/9并救回两案。第二，Grade提示要求裸yes/no，结构化响应却要求`binary_score`，模型返回`relevance`或`result`后被解析为False并进入多余rewrite。修复字段传输和Grade契约后，短题控制中没有再出现重复Grade→rewrite循环。后端升级本身只改变成功案例位置，未提高总分。

因此，旧原生8K漏工具主要与关闭Thinking时的工具阶段遵循不足和历史背景干扰一致；RAG预算传输与Grade字段契约则是另一条应用链上的独立缺陷。最终留出在真实8K链上取得3/3报告、3/3完整链和9/9末轮事实，这与“到8K就必然不能调用工具”的硬容量解释不一致，但不能排除上下文长度与具体提示、采样和任务协议之间仍有交互。

## Final Recommendation

当前16GB共享部署继续采用 **Qwen3.5 9B Q4_K_M、64K总窗口、单用户串行**。64K是服务容量，不是应塞满的业务输入。日常把业务历史控制在8K左右，允许系统提示、工具schema、检索片段和多轮回包把实际请求扩展到约20K；16K历史作为有来源核验和人工复核的上限档。本轮已验证到约29.1K实际输入，超过该值或并发请求应重新测量。

Thinking按任务分配：OpenCode多步工具任务使用high与8192输出预算；RAG检索问答使用none、T=0与4096输出。不要全局开启Thinking。它确实修复工具漏调用，但在原生问答中产生13个8192-token空最终答案，真实短RAG中也把约3–6秒扩大到约19–62秒并出现预算耗尽。若OpenCode任务只做事实读取，可先走non-thinking RAG；只有明确需要规划、工具依赖或失败恢复时进入Thinking代理，并保留最终字段和来源校验。

不建议基于本轮切换到4B或更大模型。4B/128K在部分长历史事实保持上更好，但既有真实链业务仅8/15，128K附加历史三案均发生截断；它适合作为长文阅读备选，不是整体工具代理替代。更大模型在16GB上会压缩共享RAG余量或需要更激进量化/CPU offload，目前没有同协议证据证明收益。Qwen3.5 9B仍是本机证据最充分的折中，但只获得**受控单用户部署资格**，没有通过生产级自主工具代理的冻结联合门槛。

## Sources

资料访问日期为2026-09-14，原文及SHA保存于 `data/phm_system_eval/thinking-context-v1/research/`。动态main链接表示访问时版本；正式报告以保存的字节校验为准。

[^1]: Qwen Team. [Qwen3.5-9B model card, Quickstart and Best Practices](https://huggingface.co/Qwen/Qwen3.5-9B). 文件 `qwen35-card.md`。
[^2]: Qwen Team. [Qwen3.5-9B chat_template.jinja](https://huggingface.co/Qwen/Qwen3.5-9B/blob/main/chat_template.jinja). 文件 `qwen35-template.jinja`，SHA `a4aee8afcf2e0711942cf848899be66016f8d14a889ff9ede07bca099c28f715`。
[^3]: Ollama. [Tool calling, streaming](https://docs.ollama.com/capabilities/tool-calling). 文件 `ollama-tool-calling.md`。
[^4]: Qwen Team. [Qwen3 Function Calling](https://github.com/QwenLM/Qwen3/blob/main/docs/source/framework/function_call.md). 文件 `qwen3-function-call.md`。
[^5]: Ollama. [v0.24.0 runner](https://github.com/ollama/ollama/blob/v0.24.0/runner/ollamarunner/runner.go) and [sampler](https://github.com/ollama/ollama/blob/v0.24.0/sample/samplers.go). 本地交叉核验见 [sampler artifact](artifacts/phm-model-optimization-sampler.json)。
[^6]: Ollama. [v0.34.0 llm/server.go](https://github.com/ollama/ollama/blob/v0.34.0/llm/server.go). 文件 `v0.34.0-llm-server.go`，源码树 `d8ab4b4f0ca24b51d3a46b3bf4f462e58ce66b1f`。
[^7]: Ollama. [v0.34.0 llm/llama_server.go](https://github.com/ollama/ollama/blob/v0.34.0/llm/llama_server.go). 文件 `v0.34.0-llm-llama_server.go`；权重清单 `qwen35-9b-registry-manifest.json`，模型层SHA `dec52a44569a2a25341c4e4d3fee25846eed4f6f0b936278e3a3c900bb99d37c`。
[^8]: Qwen Team. [Qwen3.8-27B model card](https://huggingface.co/Qwen/Qwen3.8-27B). 文件 `qwen38-27b-card.md`；官方公开索引缓存 `qwen38-model-index.json`。Qwen3.5接口核对来自 [Ollama v0.24.0 renderer](https://github.com/ollama/ollama/blob/v0.24.0/model/renderers/qwen35.go)。
[^9]: NVIDIA. [RULER](https://github.com/NVIDIA/RULER). 文件 `ruler-readme.md`。
[^10]: Gorilla Project. [BFCL V3 Multi-Turn and Multi-Step Function Calling](https://gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html) and [dataset documentation](https://github.com/ShishirPatil/gorilla/blob/main/berkeley-function-call-leaderboard/bfcl_eval/data/README.md). 文件 `bfcl-data-readme.md`。
[^11]: Ollama. [FAQ: model downloads behind a proxy](https://docs.ollama.com/faq#how-do-i-use-ollama-behind-a-proxy). 文件 `ollama-faq.md` 与 `ollama-faq-source.json`；只读网络预检见 `backend-v034/proxy-preflight.json`，不含代理地址。
[^12]: Ollama. [Copy a model](https://docs.ollama.com/api/copy), [Push a model](https://docs.ollama.com/api/push), [v0.24.0 model copy/push implementation](https://github.com/ollama/ollama/blob/v0.24.0/server/images.go). CNCF Distribution. [Deploy a local registry](https://distribution.github.io/distribution/about/deploying/). 访问日期2026-09-15，原文及SHA保存于`research/local-model-migration/`。
