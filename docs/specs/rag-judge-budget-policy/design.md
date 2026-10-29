# Design

## Evidence and Hypothesis

v2，当前9B Thinking单题160.289秒，7物理HTTP；来源行judge约120.5秒含一次SDK重试，另事实judge约18.75秒。请求全部仅max_completion_tokens=4096。当前bind_task_policy覆盖intent/grade/fast，不含judge。复用历史工作区f78fead已验证的父类完成参数合并后转换预算字段方式；不把模板冲突当作本次超时根因。

[Ollama0.24源码](https://github.com/ollama/ollama/blob/v0.24.0/openai/openai.go)、[官方兼容接口](https://docs.ollama.com/api/openai-compatibility)、[Qwen模型卡](https://huggingface.co/Qwen/Qwen3.5-9B)与本地旧研究支持以有效参数和实际响应验证。假设judge逐条二分类不需要长推理输出；必须用负例核查该假设，不能仅看速度/JSON格式。

## Budget Serialization

沿现有OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED=false opt-in，且仅http、loopback、11434、/v1端点有效。get_llm/create_custom_llm统一选择ChatOpenAI子类；仅覆盖_get_request_payload，在super已合并模型默认、bind/调用覆盖后，把max_completion_tokens移为max_tokens。未启用或非本地端点保持现有类。

该子类创建后，bind_task_policy不再注入旧extra_body静态max_tokens，避免把动态覆盖压回4096；第三方直接构造普通ChatOpenAI的旧兼容行为保留。本机受控工厂路径才是本轮有效预算保证。已有extra_body包含显式max_tokens时视为显式提供方覆盖，保留其优先级；测试必须覆盖它，不擅改用户意图。同步生成直用SDK的6144与async链4096是现状差异，各自保留，不称原已一致。

这是已有opt-in覆盖面扩大，CHANGELOG明确其生效于两工厂的agent/生成/结构化/judge调用；false回滚。不改变API密钥/endpoint/模型/数值预算/依赖。

## Judge Policy and Cache

新增JUDGE_LLM_NO_THINK_ENABLED=false；LLMJudge的专用T=0模型经bind_task_policy的judge分支绑定none，仅本地Ollama生效。judge分支不添加with_fallbacks，400或失败按原judge None/熔断路径处理，SDK原重试不变；agent/planning不关闭思考，其他控制开关独立。

缓存仍沿模块级路径及(prompt,model)接口，model命名空间追加开启的judge-none/budget-compat策略标签；budget标签还包含本judge的实际配置上限。Judge实例在构造时冻结开关与上限，模型工厂和缓存键共享同一配置；同prompt先8后4096时必须重新HTTP，同配置第三次才命中。实际模型名称对外字段不变。标签只隔离会改变响应的直接配置，不建通用签名系统，外部端点标签造成额外cache miss但不改变答案。配置变更按现有要求重启/reset；cache在同策略内复用，跨策略不得命中。失败空正文/不可解析保留未知，不当真/假；原cache存储语义不顺手扩展。

该开关实际影响LLMJudge整个实例，包括离线_reverse_question/answer_relevancy/context_precision。当前资格只覆盖逐条NLI与Thinking在线路径；离线评测保持开关关闭，不能以NLI结果承诺其他任务通过。

没有新增shared_state键、持久化位置或公开REST；输出检查与grounding总声明/unknown/coverage算法不变。纯来源行仍在原声明集，batch size仍1、并发2。judge模板entailed/supported冲突及来源元数据核验先保留，若实机出现解析/语义问题再用独立因子处理，不混进T+J归因。

## Validation

代码前红测试：两工厂真实HTTP捕获，invoke/ainvoke/stream/astream、structured/tool绑定，默认4096和调用覆盖8/32，非本地/false；旧binder对子类不覆盖动态limit；额外显式provider预算优先。judge JSON true/false/空正文/400、策略缓存隔离、原None/coverage及预算取消。进程内HTTP E2E断言真实payload和输出护栏，无外部服务。

实际正负控：本地9B、temperature0、none、同一固定任务“请依次输出从1到200的所有整数，用英文逗号分隔，不要省略、解释或使用省略号。”，分别发送旧max_completion_tokens=8/32与新max_tokens=8/32，四次独立请求，记录供应端completion_tokens/finish/content，不能把计数任务当质量提升。有效cap判据为新字段两次completion_tokens分别不超过8/32且长任务未自然完成、finish_reason=length；旧字段若自然完成须记录其实际token数，只作正负控，不将短答当有效证据。若不能证实新cap生效，停止推广但保留测量。

在T/TJ前执行有界A→T语义兼容诊断：复用上一轮control-A的8个intent与6个grade冻结请求/判据，同时覆盖真实tool calling与较长回答。旧A结果仅作为预算语义诊断，T/TJ仍同轮同配置判。Fast最终若要打开全局budget，则必须在已合格的精确Fast组合上额外做预算开启回归，不把NLI通过推广到Fast。

T=有效预算、原judge思考；TJ=T+judge none。冻结6类正负成对声明（数值、实体、适用条件、比较方向、否定、缺证据），共12条，3对T/TJ顺序AB/BA/AB，每臂fresh judge cache/进程，共72次逻辑judge；物理SDK重试如实记录，不用缓存冒充加速。候选全部语义正确、负例false而非unknown、覆盖不降，且judge P50至少减少20%/P95不恶化才可进入QA组合验证。模型/GPU实验串行，测试与计时错开。

NLI协议在首个模型调用前由独立评审冻结精确原文和判据，不用真实输出修正答案。若任何候选错误，开发诊断与新留出分开，不能把重跑暴露题称盲验。

完整Thinking QA的case IDs/原文/人工必要项/工具期望/顺序/相同短warmup/c4全部失败纳入，在validation冻结后才运行；使用原事实、比较、多源信息题，工具必须实际调用；三轮同题T/TJ，先c1识别失败再c4，保留两模式全部正文/来源/核验覆盖/调用/首正文及完成耗时。若纯judge改进仍不足，原生成思考或纯来源核验作为下一独立阶段补设计，不提前扩展本实现。最终与Fast合格配置一起做混合负载profile，才裁决3/4。

## Test Matrix and Rollback

定向unit+in-process E2E红绿、最终全后端/Ruff；本阶段不改生成/核验prompt，无golden内容变更。工厂输出HTTP golden契约保留，原None≠0、PII、工具配对/过滤与检查后发布不变量全部保持。新增策略失败不抛出热路径。全部flags初始false，不修改本机.env默认。回滚false并重启，旧默认model仍9B。用户AGENTS.md保持未暂存。

## v3 Judge-scoped Budget

真实兼容诊断已复现全局T的intent比较题新增4096 token截断/空正文，尽管真实calculator往返与八项长答未退步。故T全局不能默认启用。将输出上限修正限于本次已单独验证的judge用途，其他节点保持原思考/预算配置；不把未知安全降级误称质量合格。

新增独立JUDGE_TOKEN_LIMIT_COMPAT_ENABLED=false。LLMJudge构造时冻结它：现有LLMConfig已解析全局T；本judge有效compat取现有值OR本用途开关，再作为显式bool传给create_custom_llm。全局T保持原有独立兼容开关，不撤销已授权实现；本用途false且全局false完全回原序列化。local端点约束仍由原工厂判断，非本地不被改。原有缓存命名空间按实际有效compat:cap，不按开关名字区分相同模型配置；J/no-think也继续独立。新增flag在隔离评测policy_environment统一显式设置，避免继承其他实验配置。

没有变更judge本身的prompt、声明、parser、JSON格式、模型、温度、4096 cap、SDK重试/60s超时或batch/concurrency。新增门控的作用仅是缩小预算配置范围，不能以改scope名隐瞒任何实际参数变化。两工厂预算子类、judge policy与cache已有原实现测试继续回归；增加真实HTTP E2E断言同一进程judge发max_tokens而普通模型仍仅max_completion_tokens，构造后改env不串扰，外部端点/全部false保持，并断言显式judge model_name确实传给工厂（此前构造新配置同步修正了原只改标签的行为）。

当前72次T/TJ NLI的judge请求正是本用途Tj/TjJ将发送的同配置载荷，因此允许继承该NLI结论的前提是完整72结果本身达标，且实际HTTP测试验证两种开关来源下judge消息和参数语义相同。此处不新建NLI提示或调优，不能把未完成/失败当通过；如载荷差异或NLI失败，另冻结诊断。本用途与全局T的区别必须由全QA实际捕获确认。NLI不代表离线answer_relevancy/context_precision已通过；这些任务继续关闭。

Thinking QA v2在首个QA调用前从原validation/thinking-qa-protocol.json复制，原3题/19原文、人工项、工具配对、三轮36请求、c1与配置c4（实际最多3并发）、预热和完整coverage=1不变。唯一配置修订是两臂均全局T=false、judge用途Tj=true；候选仅多J=true。原v1保持未执行记录。默认不开typed/Fast候选/控制no-think/规划，避免混入未独立验收因素。保持实际调用/None/超时/预算终态，不只分析成功样本。即使NLI达标也只有QA通过后才获在线用途资格；不推论全局预算或离线judge任务通过。

只在独立critic/defender设计通过后实现上述数行配置作用域及回归。收益指标仍是同质量下核验时间和受检首正文，新增scope选择没有模型调用或持久化成本；回滚本用途开关false并重建实例。源码默认全部false，本机.env不变。


## QA Transport Observation

QA尚未执行。现有acceptance输入采样只记录请求正文，不能提供协议已经要求的provider finish_reason/usage或截断内容。为满足原有观测范围，在tests/integration内使用临时控制器及runtime包装，归档后删除，不改业务/服务生产配置。

控制器复用run_acceptance的上传、隔离runtime、会话、顺序、计时和原工具图，只将自己启动的scripts.acceptance_runtime子进程入口替换为测试包装入口；包装调用原runtime.main。原public input capture保留，再包装仅loopback /v1/chat/completions的httpx send结果：非流响应读已有body；流响应以原始字节逐块透传并收集副本，消费/关闭时记录completed/partial及实际HTTP状态、purpose、开始/结束时间、完整body，绝不改变字节、模型参数、调用顺序或重试。请求失败保留类型和耗时，不记录headers/密钥。36 QA、12 warmup不变，观测本身不调用模型。两个臂同样启用，落盘开销作为对照的共同测量成本，不能声称等于无采样的生产极限。

采样代码用本地MockTransport验证同步/异步、普通JSON/分块SSE的字节透传、finish/usage记录、异常/提前关闭保留及非目标URL不采样。运行期间固定源码/配置，不在中途修prompt或调策略。此为原QA指标所需的观测，不是新增生产机制或泛化防御项目。

观测实施补充：controller仅另采相同native warmup的状态/body，以保留真实HTTP500原因；不增加或重试warmup。每条响应同时保存原请求payload、唯一attempt_id和send时冻结的purpose/request_budget_start，不按不同日志行序配对。complete_body表示观察到原字节流EOF；若SDK收到[DONE]后提前close，则EOF可为false而已观察的finish/DONE单独解析，缺失字段仍unknown。10项本地透传回归已通过，正式QA开始后源码冻结。

## Stream Arrival Observation for Readiness

在既有临时原字节观察器内记录流式每个实际读取chunk的到达耗时、原字节长度与累计byte offset；不读提前、不等待额外chunk、不重新分片，接收时记时间后立即yield原bytes，保持取消/异常/close。完整body仍原样保存。非stream响应只保存整体接收，不冒充token到达时刻。此观测不新增API/模型调用、请求字段、生产依赖或发布行为。

用途为后续实际输出离线重放：按原SSE数据解码正文，找出完整段落边界首次已到达的时间上界；同一个网络chunk内无法再细分token时刻，不用均匀字符速度估计。它只能测潜在等待收益，不能证明段落独立成立或授予第4步资格；仍需逐段引用/条件/否定与最终全文语义审核。第3步不能把这些客户端chunk间隔当成模型内部排队时间。

原临时观察器mock回归补充sync/async首chunk即yield、offset/byte长度递增与取消时已到达部分保留；不新增面向假设故障的通用框架。当前E v2尚无真实调用，manifest在首调用前注明此测量修订；旧已执行实验的body和时序不回填伪造。

## Recovered QA Diagnostic: Missing Source Context

恢复run虽因运行输出进入现有代码指纹而保持comparison_eligible=false，完整HTTP仍能定位独立语义缺陷，不能据此授正式性能资格。r1-TjJ-c1 fact的真实来源行“依据：[证据1] 来源=晨星泵.txt”被判false：judge输入只有[片段1]正文，没有实际编号到文件名映射。来源行原样保留；不是解析失败或模型未返回，coverage=1不代表来源正确。multisource引导“根据提供的上下文信息，岚桥采集器LQ-6的相关参数及限制如下”也false，其余三条实质事实true，需按原门槛区分非命题诊断与事实错误，不能在输出后改门槛。

按AGENTS §1.5，从[Tianyu Gao作者主页](https://gaotianyu.xyz/about/)追踪[ALCE论文](https://arxiv.org/abs/2305.14627)及[eval.py实际实现](https://github.com/princeton-nlp/ALCE/blob/main/eval.py#L276)：该实现先定位所引文档，再以文档标题和正文作NLI前提；引用有效性和事实支持是相关而不同的判断。论文离线自动评测、独立AutoAIS模型及多引用额外调用不迁移到本机热路径。可借鉴的是核验必须看见实际引用对应的材料与来源身份，不能要求只含正文的NLI猜测文件名。

下一候选范围尚在独立裁决：优先最小补齐实际generation_evidence来源映射，不更换声明抽取、删除纯来源行、改bool解析或增加模型调用；若必须采用窄分型，另写完整设计和原分母/收据契约再实施。当前代码与既有判定均不改，不开始已知会沿原输入丢失来源信息的新36对照。已中断36槽及原false结果继续归档；后续精确候选另冻结全新命名协议。

## Unmeasured Preparation Accounting

按既有D-03/F-03，仅在临时QA控制器包装原measure_scenario的返回观测：当pass.cache明确为unmeasured时，保留完整原pass为legacy_raw，将该pass样本的status_code/latency_ms/ttft_ms/token_events/answer改为None，并标记unexecuted_preparation_failure。原error、三槽总数和质量未知保持。其他pass（包括已发请求的失败及实际等待）逐字不改；不改run_acceptance生产脚本、运行时/模型行为或失败重试。

该包装在原scenario完成后保存规范化result并原样返回给上层聚合，避免总报告继续把准备失败0ms当观测。以MockTransport真实触发原measure_scenario的native warmup HTTP500分支：证明三槽无QA调用、规范化为None且legacy_raw保留0；另保留已开始请求的失败耗时正控。临时测试和源码随新QA归档后删除。无新门禁、模型调用或生产变更。
