# Results

## Decision

2026-10-25：第1、2步的设计、独立评审、实现和真实模型对照已完成。本轮观察到了明显的速度改善，但**未得到可默认开启且满足完整质量不退步门槛的候选**。四个新增开关全部保持默认false，业务`.env`未改。第3、4步未实施。

| Variant | Default | Decision |
|---|---|---|
| P / `RAG_QUERY_PLANNING_ENABLED` | false | 比较题正确答案退为拒答，新增无据扩写和不可用；不推广 |
| C / `CONTROL_LLM_NO_THINK_ENABLED` | false | 部分答案和可用性改善，但新增无据桥接关系；不推广 |
| F / `FAST_LLM_NO_THINK_ENABLED` | false | 事实与必要参数保留，但部分拒答失去正文来源定位；不推广 |
| T / `OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED` | false | 确认独立字段映射；短控制未截断，不足以证明长答案预算等价；不推广 |

预设协议只要求通过完整质量门槛的候选进入至少3对AB/BA及组合实验。本轮P/C/F均未通过，因此按`pilot_stop`停止推广、重复和组合。这不是稳定性能收益或统计非劣效结论，也不是证明每次关闭思考都必然产生这些错误。

## Implementation

- 首轮纯检索在已有意图调用中生成`retrieval_only`和`retrieval_query`；条件满足时复用标准工具调用。原问题保留给后续回答；历史、记忆、重写、未知/无效计划、自定义工具等回原Agent。请求边界清空计划状态。
- 独立intent/grade和Fast按用途绑定提供方参数；联合规划、Agent、深度生成、judge、rewrite不关闭思考。结构化输出先构造，再绑定参数，最后组装prompt，避免本机LangChain丢失绑定选项。
- 本地Ollama不接受参数时最多一次回原Runnable，回退前检查请求额度/截止时间；取消不触发回退。普通分类失败改为`confidence=None, force_rag=True`，不再把不可用当0分或转普通聊天。
- T单独设置`extra_body.max_tokens=4096`，未降低既有配置。C/F不同时开启T，保留原有效预算。所有新参数只适用于明确的本地Ollama 11434/v1端点。
- 保留检索、grade、逐声明grounding、PII、完整受检正文发布边界，未主动降低候选/核验配置或发布标准。实际调用数量仍会随路由、拒答和正文变化，下面单列这些差异。

## Setup and Measurement

Qwen3:14b / Ollama 0.24.0，RTX5070Ti 16GB；真实本地BGE-M3与BGE reranker，temperature=0。每个变体使用独立应用进程、存储、索引和会话。没有修改共享Ollama服务配置或同时运行其他测量/测试争用GPU。

Thinking使用实现前冻结的12道公开回归题与完整280篇语料，涵盖CMRC、HotpotQA比较/桥接及SQuAD可答/不可答题，保留SQuAD的来源范围。它们是已有development回归题，不是盲测。Fast使用另外冻结的3篇中文资料、6道控制题；不得绕过Thinking scope代理后把公开题直接标成Fast基准。

各模式显式关闭candidate funnel、旧直接派发和比较facet实验，grounding batch=1；每次先进行相同的短模型预热。应用缓存为首轮；提供方缓存、共享服务外部负载未受实验控制。公开题A→P→C、Fast A→F均为单轮pilot，不声称消除了顺序效应。

首段为SSE客户端收到首个非空**受检正文**，不是模型原始首token。P50/P95沿用工具的最近秩口径；6/12题的P95只作描述。保留全部尝试、失败、缺正文和请求不可用分母；HTTP200或安全预算文案均不代表答题成功。所有原始记录、逐阶段成本和请求载荷保存在隔离运行目录。

## Task Controls

| Purpose | Cases | A median | C median | Rules A / C |
|---|---:|---:|---:|---:|
| 独立意图分类 | 8 | 6.046s | 0.906s | 8/8 / 8/8 |
| 相关性判断 | 6 | 1.804s | 0.208s | 6/6 / 6/6 |

A/C的推理字段字符合计为7404/0，说明显式参数确实消除了这些调用的隐藏思考。提供方报告的completion token数不足以解释该开销，未据其宣称总token节省比例。T也通过14条短控制，均正常stop，实际HTTP同时携带原`max_completion_tokens`和独立`max_tokens=4096`；不能由短样本推断长答案截断风险已验证。

P第一版提示保留了旧三字段JSON例，8条控制均遗漏新字段，系统安全回退。补齐通用五字段完整格式后重新启动进程，P-v2八条全部输出有效计划/非纯检索决定，未加入题目答案或题型特例。原v1结果完整保留为失败的格式校准，修订后的控制也不能再称未触碰的盲测。

## Thinking Pilot

同一12题，四并发，原始请求全部收到终态。以下包含拒答及不可用正文，不表示每题都正确或更快。

| Variant | Checked body P50 | P95 | Physical HTTP attempts | Logical model operations | Request unavailable |
|---|---:|---:|---:|---:|---:|
| A | 113.116s | 180.019s | 91 | 91 | 2 |
| P | 77.227s | 180.013s | 72 | 71 | 3 |
| C | 80.001s | 152.113s | 90 | 90 | 1 |

P的P50下降31.7%，但包括提前错误拒答，不能称同质量提速。12次首次规划均实际应用，Agent物理尝试13→4，另有额外重写，不能简单把净调用变化都归给跳过12次Agent。P的HTTP尝试72与逻辑操作71分别保留。

C的P50下降29.3%、P95下降15.5%，12次intent和13次grade均带`reasoning_effort=none`，其他调用均未改变思考参数。物理调用91→90。短控制证实单次控制调用更便宜；端到端收益仍混有路由、回答/核验数量和排队变化，不能作单一因果归因。

逐题语义审阅由主Agent和独立评审Agent完成，单独于自动关键词、EM/F1与在线judge；没有外部真人盲审。正确别名Virginia Woolf/Adeline Virginia Woolf、Teru/Teruhiko未因字符串差异误判。结果摘要：

| Case | A | P | C |
|---|---|---|---|
| 龙山国小、Firefly | 正确 | 保留 | 保留 |
| 廖立 | 主答案正确；1条核验未知 | 新增无据“左衽象征贬谪/无法改变结局” | 主答案与限定保留 |
| Bismarck/Gerlach | 180s预算不可用 | 仍不可用 | grade额度拒绝，仍不可用 |
| New York colony | 180s预算不可用 | 仍不可用 | 主答案正确，但猜测NY–Pennsylvania边界争端 |
| Aaberg | 缺人物证据，未解决桥接 | 新增180s预算不可用 | 专辑+人物两证据，答对 |
| Woolf | 正确 | 保留 | 保留 |
| Teru/Mike | 两日期与先后正确 | 错误拒答 | 正确 |
| Chrysalis/Look | 正确 | 保留 | 保留 |
| Huguenot church | 正确 | 保留 | 保留 |
| Cohn职业 | 正确拒答 | 保留 | 保留 |
| Sudan | years不能支持decades，答非原限定 | 仍失配，新增无据建立政权关系 | 同样未满足限定且新增无据关系 |

A有8条主答案正确、2条未解决/限定失配、2条不可用。P为6条语义完整、1条主体正确但无据扩写、2条实质失败、3条不可用。C为9条语义完整、1条主答案正确但桥接无据、1条前提失配、1条不可用。这些分类不把未知填成0；也不等于每条声明都完成了在线核验。

P/Teru两篇正确人物证据已经被检索到，但新查询触发3个required facets，只有2个supported，最终`weak/retrieve_missing_facets`，无生成或judge。31.5s的快来自提前拒答，基线则用124.0s给出正确答案。保留原问题进入生成，并不足以消除检索规划对改写文本的敏感性。

C/New York实际返回2篇来源（Province of New York、Proprietary colony），只有1篇是该题所需证据；缺少明确说明NY–NJ及1701–1765的Line War材料。第二篇只同时提到纽约、宾夕法尼亚被授予特许状，不能支持边界争端猜测。Sudan的judge score/coverage即使为1，也不能证明“数十年”或“建立政权”的新增关系。质量门槛因此不通过。

## Fast Pilot

同一6题，分别单并发/四并发，每组6次真实生成、无HTTP失败/缺正文。Fast原有`judged=0, raw_score=None, degraded=true`语义保持；不把它说成新增完整语义核验。

| Concurrency | A P50 / P95 | F P50 / P95 | P50 change |
|---|---|---|---:|
| 1 | 4.653s / 6.097s | 0.765s / 3.031s | −83.6% |
| 4 | 14.762s / 19.576s | 4.963s / 6.742s | −66.4% |

事实、两设备数值、8项参数、6项详细字段、负温度、日期、24个月保修及潮湿禁令均保留，未见新增无据事实。两条F缺价拒答“未在提供的资料中提及”不命中旧连续关键词，自动规则5/6，语义实际正确；原自动结果未篡改。

但是F两条缺价拒答都没有A的正文证据1/文件引用，虽然来源卡仍相同、可打开原文，引用可追溯性呈现减弱。按用户的质量不退步要求保持F关闭。另四并发事实题F6.742s较A5.986s慢12.6%，没有声称每题都加速；pilot未提供稳定分位数保证。

## Verification

- 完整后端矩阵：`uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q`，2046 passed、6 skipped、3项第三方warnings。首次运行子进程找不到`uv`；补运行环境PATH后完整矩阵通过，未为此改业务代码。
- 最后增加的两条默认关闭门禁及对应单元文件：64 passed；Fast测量范围门禁所在文件：5 passed。没有后续业务代码变化。这两次定向结果不加到完整矩阵计数。JSON/SSE E2E已验证原问题、grade/grounding、Fast输出检查与PII，以及实际HTTP参数传播；取消/额度、400回退及回退失败均覆盖。
- 三组红绿记录：策略31条初始失败→通过；规划24 fail/16 pass→40 pass；格式/采样修订失败→46 pass。早期策略green文件曾因SSE测试夹具错误失败，未当作通过证据。新增golden明确五字段输出格式及严格可选解析。
- Ruff使用已缓存固定版本0.12.12；无前端改动，未执行Playwright。详细命令及日志见[test evidence](validation/test-evidence.md)。

## Artifacts and Reproduction

代码切片：`e1e5615`设计门禁，`d437de8`实现与回归，`fbc5a06`隔离测量，`62b4bca`格式与失败样本统计修订，`b9c7ad6`默认关闭与测量范围永久门禁。没有推送或部署。

- [Frozen protocol](validation/protocol.json)、[task controls](validation/task-controls.json)、[Fast corpus](validation/fast-corpus.json)、[compact measurements](validation/summary.json)。
- 原始记录：`data/performance-runs/control-call-cost-probe{,-v2}/report.json`；`control-call-cost-public-{A,P,C}-pilot/report.json`及`runtime/public-model-inputs.jsonl`；`control-call-cost-fast-{A,F}-pilot/acceptance.json`及各并发目录的`model-inputs.jsonl`。这些本地运行资产保留在data下，不把公开参考答案放进模型请求。
- [Critic](review/critic.md)、[Defender](review/defender.md)、[Tracking](review/tracking.md)。

```bash
uv run --frozen --no-sync python -m scripts.run_control_call_probe \
  --output /tmp/control-probe-new
uv run --frozen --no-sync python -m scripts.run_control_call_probe \
  --output /tmp/control-probe-plan-new --variants A P
uv run --frozen --no-sync python -m scripts.run_public_qa \
  --bundle /home/outsiderzz/Projects/RAG/data/performance-runs/control-call-cost-bundle.json \
  --output /tmp/control-public-A-new --concurrency 4 --passes 1 --reranker-device cuda --stream
# P加--query-planning；C加--control-no-think；每个变体使用全新output，串行运行。
uv run --frozen --no-sync python -m scripts.run_acceptance \
  --output /tmp/control-fast-A-new --modes fast --concurrencies 1 4 --passes 1 \
  --skip-memory --control-call-experiment \
  --corpus /home/outsiderzz/Projects/RAG/docs/specs/control-call-cost/validation/fast-corpus.json
# F加--fast-no-think；A/F都保留control-call-experiment，避免候选预算混淆。
```

## Research Follow-up

针对候选均未通过完整质量门槛的停滞，按仓库新增§1.5补查相关研究。入口为[Sehoon Kim个人主页](https://sehoonkim.org/)，沿论文和作者实现核对方法；本轮未安装外部项目或扩大实现范围。

| Source | Mechanism and applicability | Local evidence and limit |
|---|---|---|
| [LLMCompiler / ICML 2024](https://proceedings.mlr.press/v235/kim24y.html)；[任务执行代码](https://github.com/SqueezeAILab/LLMCompiler/blob/main/src/llm_compiler/task_fetching_unit.py) | 预先规划工具调用，按依赖就绪执行；代码把前序观察填入后续参数，只有依赖完成才派发。可借鉴“复用规划并保留依赖”的思想。 | 本机模型调用共享单GPU，工具并行不等于模型推理吞吐提升。P已减少首轮Agent调用，却出现错误拒答，说明调用数减少本身不是验收结果。不移植论文的速度数字或新增调度器。 |
| [IRCoT / ACL 2023](https://aclanthology.org/2023.acl-long.557/)；[作者代码与配置](https://github.com/StonyBrookNLP/ircot) | 多跳问题的后续检索依赖先前证据与已推导信息，因此交替检索和推理。它解释了为何某些后续判断有信息价值。 | 本轮NY缺桥接证据、Teru查询改写影响facet判定，支持保留证据依赖边界的必要性；不是IRCoT在本仓库的复现结果。完整移植会增加模型轮次，与当前降调用开销目标有成本冲突。 |

据此形成的**待验证推断**：下一轮若继续第1步，应优先区分原问题的回答约束与搜索表达，保持后续证据依赖，再对可复用的首轮控制结果做局部合并；不能仅凭“纯检索”标签认为所有规划等价。最小后续实验可先固定当前错误案例及新增独立留出题，对照原问题/改写查询的facet与证据变化，再决定是否调整接口。现有P pilot已否定“通用改写即可保持质量”的本轮实现，未证明上述新方案可行。该实验需另定范围，本轮没有按失败题继续调提示。

第3、4步留待用户根据本结果决定。当前最明确的瓶颈仍是多阶段模型推理与排队；这些实验展示了可减少的时间，也展示了直接合并规划或关闭思考尚未通过的质量边界。
