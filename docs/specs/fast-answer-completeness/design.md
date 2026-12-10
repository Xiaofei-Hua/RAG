# Design

## Decisions and Model Change

v4，基线c005ec9。上轮qwen3:14b候选引用36/36正确，但比较完整性30/36，六次比较均缺明确关系。用户现要求改用qwen3.5:9b；该模型本地已存在（GGUF/Q4_K_M，约6.6GB，模型元数据支持completion/tools/thinking），不下载或更新已有权重。旧模型数据保留为历史。开发四格分离模型与策略；最终主基线按下文v3修订为可用14A、候选为9F，不将跨模型组合差异冒充提示消融。

本轮无需改变接口或数据模型。模型默认迁移与新提示候选分片实现；候选全保持显式opt-in。本机.env只改LLM_MODEL，不改业务数据、凭据或服务配置。运行中的服务不在本轮重启/部署范围，启动后读取新默认；隔离测试通过显式--model使用新模型。

## Research and Rationale

研究从[作者主页](https://github.com/Tebmer)追踪[Re2论文](https://aclanthology.org/2024.emnlp-main.871/)及[官方实现](https://github.com/Tebmer/Rereading-LLM-Reasoning)。其方法在同一次输入中重读问题，不要求新增输出思维链；假设是改善因果注意力下的输入理解。迁移方案仅重复原问题一次，不重复整个证据区，增加O(question length)预填充，不增加模型往返。论文覆盖模型不同于本机Qwen3.5，不能推断本机必然有效。

[Prompt Repetition](https://arxiv.org/html/2512.14982v1)报告在多种非推理模型上的改善，并分析预填充与输出开销；其实验没有验证当前Qwen3.5:9b/RAG，所以本轮不宣称免费提速，不复制整段上下文。该证据支持输入重读作为有依据的备选，而不是按旧比较题写固定答案。

[Let Me Speak Freely](https://aclanthology.org/2024.emnlp-industry.91/)及[作者代码](https://github.com/appier-research/structure-gen)观察过格式限制下的表现下降；[实现者反驳](https://blog.dottxt.ai/say-what-you-mean.html)指出解析评测的混杂，[后续工程分析](https://blog.dottxt.ai/comparing-the-quality-of-structured-generation-engines.html)也强调schema合规不等于语义正确。因此不能得出所有结构化输出必然变差。推荐先用轻量自然语言“结论/依据”任务组织，不引入JSON解析器、额外修复调用或新发布协议；必须检查语义结论，而非只看标题出现。

[Ollama结构输出](https://docs.ollama.com/capabilities/structured-outputs)证明单次受限生成是可行备选；本轮不先实施，因当前缺陷是任务完成度而不是JSON格式错误。Qwen3.5[官方模型卡](https://huggingface.co/Qwen/Qwen3.5-9B)明确不正式支持Qwen3软思考开关，需API参数；[Ollama兼容文档](https://docs.ollama.com/api/openai-compatibility)说明reasoning_effort=none请求关闭思考。本机Ollama 0.24.0 show有thinking能力但无新版thinking元数据；必须用实际请求/响应验证，不仅相信当前在线文档。

当前应用温度为0。本轮固定该温度与服务原有参数进行相对现状对照，不同时引入官方推荐采样这一混杂因子。采样推荐不能被当作质量证明，今后可另做多随机重复研究。

## Stage 1 — Default Model and Reproduction

只更新当前模型默认来源utils/env_utils.py、.env.example、部署示例和deploy_ollama.sh、常用acceptance/control/public QA默认及judge异常模型名回退；run_grounding_ab增加可覆盖的--model默认。README/部署指南和当前API示例同步；历史规格、旧实验和明确旧模型测试保留。显式env/CLI仍优先，不更新lock依赖。

红测试隔离dotenv验证未配置时的默认值、显式覆盖；JSON/SSE进程内E2E对新旧两个模型验证实际序列化与一次生成/PII/None。全局默认还影响Thinking工具绑定及结构输出，因此在正式Fast计时之外复用run_control_call_probe --variants A验证新9B的intent/grade原始响应，并运行隔离的Thinking检索工具闭环（有真实工具调用、检索证据、最终正文与来源）。失败按真实兼容性缺陷处理，不用mock成功代替。Fast无思考另重放同题已捕获的A/F请求并保留原始reasoning/content响应、结束原因和物理尝试数。区分请求控制与响应观测；A确实暴露推理、F不暴露且正文正常才报告本地接口观察符合关闭思考，字段不足则执行状态unknown，不从延迟或过滤后正文反推。兼容探针不计入216次质量/耗时主对照。

先用已知6题，隔离运行旧14B的A一次、新9B的A一次、新9B的F一次：A为原提示且FAST_LLM_NO_THINK_ENABLED=false，F为旧引用v2+无思考。若新F已完整通过，不实施下方新提示代码，直接以F进入多轮/留出；避免在不再复现的缺陷上增加逻辑。若新F仍失败，进入Stage 2。这不是跳过研究，而是隔离模型迁移效应。

## Stage 2 — Conditional Single-call Candidates

保持旧引用v2文字不变。两个独立开关均默认false：FAST_ANSWER_CONTRACT_ENABLED、FAST_QUERY_REREAD_ENABLED；后者仅在同一human消息末尾、/no_think前加一次原问题。新规则单源位于DomainProfile。

冻结contract文字：

> 回答按“结论”和“依据”组织，先用“结论：”直接完成用户的任务，再用“依据：”列出支持结论的资料。比较问题的结论必须明确说明比较关系（如高于、低于、相同），或说明哪些条件或信息缺失导致无法比较；不能只把两方数据并排作为结论，也不能把某一项更高解释为整体更好。依据须逐项保留用户要求的数值、单位、适用条件和[证据N]；如答案部分可得，分别回答已知项和缺失项。简单问题允许两部分各用一句，不重复无关背景。

冻结reread文字：

> 请再次阅读原始问题，并完整回应其中每个要求：{question}

_get_prompt构造system的原生成规则+按开关启用的citation/contract，human沿原generate_human+可选reread+/no_think。各因子独立，不把citation开关当其他因子的总开关；任一已启用规则缺失/空白/非法或模板无法format时回原_stream_prompt。原返回applied布尔只代表citation确实应用，不能拿来表示任意候选或自动默认资格。三入口共用，无请求级模块状态新增；原缓存配置变更需重启。不要求正文固定标题才能判质量，正确自然语言同样可通过。

若需Stage 2，只跑冻结的C=F+contract、R=F+reread、CR=F+两者，在开发6题各一次、c1，最多18次；禁止观察后再改候选文字。选择开发完整性/引用全通过者中P50最低者；若P50相差<5%，选捕获请求中实际输入字符增量更小者（同长度时依R、C、CR固定次序）。若全失败，选完整性通过数最多、再引用支持通过数最多、再P50最低的候选做诊断，默认不推广。无论选谁，留出不参与选择。

## Historical Evidence and v3 Amendment

用户提醒后找到另一本地工作区 /home/outsiderzz/Projects/PHM-integration/RAG，分支feat/phm-component-16gb，当前98526e9。先前只检索当前分支遗漏了该证据；现已读取docs/research/phm-model-test-complete-report.md及phm-thinking-context.md。早期最佳9B配置27/30、14B基线14/30包含strict提示及资源配置差异，不是纯模型能力结论。最终推荐9B为16GB共享环境的受限候选：RAG none/T0/有效4096；多步工具high/8192。短RAG在none约3–6秒，high约19–62秒；整体PHM九案报告/链均9/9，但末轮事实24/27未达25/27联合门槛。保留这些边界，不重复宣称全场景优胜。

当前开发复现：14A六题完整；9A有一题180秒预算终态、一题HTTP200流内sse_error，四题有答案；9F六题完整且含比较关系，两位独立评审逐题确认。9A是有效失败证据，全部保留。v3在调用任何留出之前改为用当前可用14A作216次主对照基线、9F作迁移候选，并补14F开发六题，形成四格诊断；不是删除9A失败，也不拿失败基线当质量门槛。原题、质量标准、AF/FA/AF顺序、单/四并发及候选文字不变。

三臂抓包当前只有max_completion_tokens=4096，无max_tokens；早期Ollama0.24实证该字段被忽略。故本轮称“请求4096，实际输出cap未证”，沿用原部署的字段行为；不声称复现了旧研究的有效预算配置，不将9A失败直接归因模型能力。若改变预算传输需独立因子和验证，本轮不混入F。

最终交付配置必须与已通过组合对应：9F通过不代表9B+全部优化关闭的9A通过。若主试验通过，再完成精确模型/端点/profile/规则范围的默认启用设计、独立评审及红绿验证；若不通过，不能把已知失败的9A部署或宣称默认运行态已验收。模型名称迁移的代码状态与可用运行组合资格分开报告。

## Validation Protocol

旧开发6题复用，不修改判据；旧6条未调用留出继续保留，另增加6条新的比较留出，涵盖反向排序、相同值、负值、单位/条件不相同、缺失一方、英文。由独立评审参与设计，候选文字冻结后才产生新数据；预期答案仅进评测元数据，不进入请求。留出集在任何新模型调用前冻结。

Stage 3用合并18题（6开发+12留出），当前可用14B A/新9B F在c1/c4做3对AF/FA/AF，每臂/并发fresh runtime/storage/index/session、一次pass、相同短预热、串行，无其他GPU测试，共216次。即使开发未过也完成诊断及留出，保持默认false；不以停止推广为由把用户要求的留出验证省掉。若存在运行环境不可用，保留失败，不冒称有效测量。

每样本由主Agent与独立critic/defender检查必要事实、单位/限定/否定、明确比较关系或合理不可比、拒答范围/部分可答、正文引用定位与支持。raw关键词分数保留，不替代语义；无法判定为unknown而非通过。只有全部候选样本通过且对应14B A无新增实质退步，才满足质量候选资格。6题重复不等于多业务盲评，留出也是合成受控集。

v3主对照14A/9F是模型+引用提示+API无思考请求的部署组合迁移，只归因该组合；开发四格14A/14F/9A/9F用于定位模型与策略交互，单轮小样本不称稳定单因素效应。C/R/CR本轮跳过，不实现代码。

记录受检正文P50/P95、完成耗时、所有失败/缺正文/unknown、逐轮与逐题反向个例、实际model/prompt/reasoning/预算及物理HTTP数。性能目标：每种并发合并P50至少比A低20%、三对方向均改善、合并P95不高于A的105%。不以摘要文本或少答字段换取速度，不推算未测的隐藏token节省。

本轮先保持所有优化默认false，包括验证成功时也先记录候选资格与已验证范围；用户指定的新默认模型则落实为9B。默认推广需要有效规则实际应用、模型/提供方/profile范围和显式false回滚的独立实现验收，不能直接把全局false改true。若结果足以进入该阶段，再补独立设计复核与红绿测试，不提前编码。

## Failure, State, and Invariants

无新增shared_state键/REST/存储；保持prepare_evidence(2048)、原问题、kept来源排序、同样输出预算及固定弱/冲突/空终态。保持原请求预算scope、一次400兼容回退、取消/超时与PII。候选不追加任何后处理比较句，不将missing变否定事实，不让合法引用提高语义评分；raw_score/total/coverage=None、judged=0、degraded=true不变。新模型支持多模态不意味着本轮增加上传/多模态能力。

## Conditions for Steps 3 and 4

第3步全局调度可在当前质量合格默认策略上独立开展，不必依赖本轮无思考候选通过。进入设计的前提是混合Fast/Thinking负载下观察到排队占首正文P95的至少20%或并发利用率/拒绝策略存在明确瓶颈，并先分离排队与服务时间；当前c4比c1慢仅是线索，不足以直接证明全局调度收益。需设计deadline/取消、公平性与背压、长短任务饥饿、同会话顺序、显存/吞吐预算；验证不改变prompt/来源/输出检查，至少3轮同工作量配对，Fast与Thinking两方P95不恶化>5%，目标总体P95降低20%或吞吐提高20%，不可用率不升。实施仍待用户决定。

第4步分段发布直接改变“完整回答检查后发布”不变量，门槛更高。先证明当前首正文主要等待完整生成而非排队/检索；设计每段的证据范围、PII/依据检查、否定/条件跨段依赖、冲突与撤回语义，禁止先发未检草稿。已有段不能因后续证据失去正确性，来源与最终持久化一致；不能把逐段多次模型judge成本藏起来。需独立设计+前后端E2E/Playwright、跨段否定/条件/冲突/取消测试与真实多轮质量不退步，目标首个可独立成立的受检段P50降低30%、最终完整性/总耗时不退步。若无法保证段落独立成立，应继续整段发布；本轮不实施。

## Tests and Rollback

先红再绿：模型默认+显式覆盖；若进入Stage 2则新增golden、独立开关与模板回退、三入口一次调用、实际HTTP参数、PII/None/degraded。进程内JSON/SSE使用client fixture，不依赖真实服务；完整unit/e2e/perf和Ruff在真实计时结束后执行，无前端变更无需Playwright。本机LLM_MODEL改回qwen3:14b并重启可恢复旧模型；所有优化false恢复原生成策略。默认模型改变在CHANGELOG标明[breaking]（未设置LLM_MODEL的行为及评测默认变化），显式旧值不迁移。用户已有AGENTS.md改动不纳入提交。

## v4 — Evaluation Setup Ordering

第一次216次主试验的首臂在两个并发场景均未进入问答：19份短文档后台并发入库复现Milvus连接关闭，结果均为unmeasured，实际问题模型调用0。原main-p1-A14目录及错误不删除，作为环境准备失败单独报告，不当质量0分、不计作36个真实模型样本。

最小修正只在scripts/run_acceptance.py的ingest准备阶段：每次上传一份，轮询已上传项到indexed，核对本份原件，然后上传下一份；全部文档就绪才进入既有预热与计时。此处已有ready轮询保留，不加固定sleep测试、不改线上连接实现、不改语料或问题/检索/回答并发。原poll deadline为整批240秒，改为单份240秒以保留有界等待；本实验19份小文档须记录总准备耗时，不能将准备时间算进查询加速。失败立即停止本场景，重试仅在新的输出目录。

新增测试用假HTTP响应控制“上传→processing→indexed→下一上传”顺序；旧代码先上传第二份会确定性失败，改后通过。并验证失败状态仍抛准备异常，使实际问答不开始。此项直接处理已复现的评测阻塞，旧PHM工作区连接owner修复留作独立合并，不借此扩展本轮业务改动。

独立critic指出indexed先于业务finally中的close，不能单凭状态当成清理屏障。v4补足：仅隔离acceptance_runtime的main创建局部threading.Lock，以包装器覆盖原_process_document整个调用（含finally）。既有/_acceptance/identity探针可选接收同一锁，等待当前入库函数返回后再读身份；所有文档indexed后，控制器调用此既有探针作为最终清理屏障，再开始相同预热与计时。没有新REST、生产锁、shared_state或持久化；锁不进入正式问答。单元Event测试涵盖已发布但尚未清理、第二份未进入、identity未返回，以及原处理异常后锁释放。此为隔离准备的规避措施，不宣称业务Milvus根因已修复。

Defender进一步核对到upload入口的重复检查也访问Milvus且不在后台锁内，因此最终顺序为每份indexed→原件核对→同锁identity屏障→下一次upload，最后一份也经过屏障后才预热。identity为同步函数，由FastAPI线程池等待threading.Lock，避免阻塞事件循环。两位独立评审认可该收口后可编码。
