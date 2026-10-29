# Design

## Cause and Hypothesis
单温度24诊断已失败，不能靠随机采样补遗漏或消除循环。真实Thinking comparison在原0温度有一次60秒空正文；同输入另外两次约30秒才作答。多源事实需18–22秒，但输出只是检索证据中的两个明确事实。原生Qwen35单执行位使这些占用阻塞其他请求和judge。

最小新假设：最终资料组织不重复执行长隐藏思考，可以保留本题已完成的前置检索/规划和后置核验，缩短最后生成服务成本。此假设不声称复杂问题无需推理；先回放原两个实际深度payload，验证核心失败是否可改善，再决定是否值得生产设计与复杂留出。方案不更改Thinking所有节点，也不改变任何prompt/证据。

## Frozen Diagnostic
从rag-decoding-root-cause/validation/protocol-v1.json复制原前两份Thinking完整actual_payload及原manual；A原样，N仅新增/替换reasoning_effort=none。T0不变，不同时修正max_completion_tokens映射，不加top_p或有效/无效penalty。2题×2臂×3轮=12生成；AB/BA/AB，每场fresh worker，共6原16token native warmups。每槽一次HTTP、共同60秒墙钟，保存全部SSE正文/推理、首正文、停止标记、HTTP起止及None。没有重试，没有额外探测；与其他模型/测试不并行。此60秒仅诊断共同界限，不冒称生产180秒的可用率。

复用已通过43本地检查的run_decoding_root_probe，只在另一个冻结协议支持明确candidate_overrides，并以actual payload差分测试证明N仅reasoning_effort不同；旧温度协议回放完全不变。不得覆盖旧24结果/输入。新12只改变一个参数，应用受检首正文与raw模型首正文仍分开。

候选须6/6整题正常完成、原manual逐条成立且无配对质量退步；有原A缺失时完整分位保持None，只能说完成率改善。若A/N全部6都有正文才计算全组线性P50/P95，目标N/A P50<=0.8且P95<=1.05；如原A有至少一次未完成而N同题3/3全质完成，满足小试效用条件。所有已生成新增文字也须有依据，特殊token/指令泄漏不通过。独立评审人全文审阅；这是已曝光输入，不是留出。

## Boundaries and Next Decision
当前只准备诊断，无生产策略/env/默认修改。通过后才写用途绑定的生产设计：保持agent/grade/rewrite/judge策略不变，参数能力仅当前本地Ollama，已有400/取消/预算边界复用；扩展复杂比较、跨文档条件与多义问题的质量留出。与ComparisonPlan独立，不能用后者的零调用收益给本因子背书。

失败停止该因子扩大，回到已证输入/运行时行为再选择有依据的下一最小因素，不能继续堆盲试。未知值不当0，真实3/4仍需合格全组合、混合排队及完整段落核验依据。
