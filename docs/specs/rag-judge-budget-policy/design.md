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
