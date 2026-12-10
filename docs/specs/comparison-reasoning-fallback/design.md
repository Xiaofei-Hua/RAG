# Design

## Problem and Research
source-binding冷路径B/M各0/3：两属性主结论正确，但均把第三份不同对象当作Wickmere别名。原始问题并未要求第三方；已有提示明确不扩对象，追加规则仍不能解决。此结果不支持继续叠提示。
[Qwen作者模型卡](https://huggingface.co/Qwen/Qwen3.5-9B)说明3.5思考通过API模板参数控制，旧文本软开关不受官方支持；不能假定已有/no_think文本等于无思考。[AdaptThink原始论文](https://aclanthology.org/2025.emnlp-main.184.pdf)提供按问题分配思考的思路；本文不移植其训练，也不用额外模型判断难度。
假设：同一次生成保留模型原思考能力可消除本题错误。仅验证退路，尚不证明任何自动复杂度路由、整体性能提升或默认资格。

## Frozen Probe
使用source-binding协议的B实际原始payload（不是M），只删除reasoning_effort。所有message（含旧/no_think文本）、完整三源、顺序、温度0、原max_completion_tokens4096、60s读取/180s工作预算保持。现有models.llm_models.bind_task_policy在FAST_LLM_NO_THINK_ENABLED=false时就是此参数边界；不新加think参数或缩预算。
预定T1/T2/T3三次串行真实HTTP，同一33/33GPU隔离运行时，不问题预热、不重试，完整保存SSE/内容/思考是否存在/finish/usage和首模型内容/完成时间。只比较与既有B输入差异；B三轮作为此前已暴露诊断背景，**不声称新同期配对试验**或以历史延迟作净收益门禁。
三轮全题核对仍包括无据额外身份/事实，判据不因主结论正确而放宽。未完成None，不加轮。失败则这条退路不能认定有效；成功才进入生产接入设计及多题真实API资格。每次仍一次调用，但思考耗时可能明显增加，必须如实记录。

## Scope and Invariants
冷路径不改生产代码/default，不改shared_state、检索、调用数、输出检查或取消契约。真实API后续仍必需；首模型内容不是受检正文。只有有效才讨论保留复杂比较思考、或所有自由生成保留思考的精确范围；不因控制任务已通过而宣称新组合通过。
生产测试矩阵沿用单元+进程内E2E+golden；本阶段协议无生产更改，不重复全量测试。

## Runtime Headroom Followup
T三轮都实际思考，0/3完整；T2仅reasoning的6823个非空事件已大于4096窗口，下界支持运行中越窗，而不是把字符数冒充token。T1/T3是否越窗尚无确数。当前OpenAI转换忽略max_completion_tokens，native num_predict默认-1由server限制到10倍ctx；实际不是4096硬输出上限。默认num_keep=4，滑移可丢前部证据/指令。[Ollama维护者对同架构问题的解释](https://github.com/ollama/ollama/issues/14939)为机制旁证，不能替代本地因果。
新增限定三次H探针：同模型/完整messages/有效sampling与think=true，native /api/chat仅把num_ctx设8192以取得原生usage，并保留与OpenAI转换一致的temperature0/top_p1、继承原模型presence_penalty1.5/top_k20和原默认frequency_penalty、num_predict=-1。不增加生成调用、不更换量化/引擎、无额外问题预热；首调用前零输出预载8192确认33/33GPU。窗口改变会重新分配GPU内存，GPU不全驻留则不执行三槽，保留None。
先用两种入口的_debug_render_only对照完整渲染字符串（不产生模型输出），确认消息模板/think前缀相同；这属于本次已知兼容边界的最小核对，不建立通用哈希门禁。capture原生prompt_eval_count/eval_count及全流、reasoning/content/完成时刻，报告prompt+eval是否越8192；缺失仍None。原native流和本轮上下文会不同，故不能当旧T的同期性能比较。
这只是窗口容量假说的三次绝对质量探针，仍按原完整义务；成功再讨论精确生产配置，失败不声称模型能力或质量gate有错，不追加轮。不改主Ollama或生产配置。后续OpenAI恢复4096会自动重载，以实际/api/ps确认；无其他模型测量混行。

Review clarification: num_predict=-1的native兜底上限随ctx4096→8192由40960→81920；不是所有有效上限相同的性能因果对照。180s工作预算不变。
