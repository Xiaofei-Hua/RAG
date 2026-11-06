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
