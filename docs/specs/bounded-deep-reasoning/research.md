# Deep Reasoning Architecture Research

## Decision
2026-11-06，按用户“调研其他系统、不能反复调用大模型”重定主线。推荐将思考深度、检索轮数、发布核验分开控制：主答案一次有界推理，证据不足才有界补查；核验优先使用本地确定性检查及专用小判别模型，停止默认逐句唤起9B生成模型。此为研究与待验证设计，未声称已部署或质量已通过。

## Local Evidence
当前Deep四个必经模型用途为intent、agent、grade、generate；另逐句judge。最新同输入四API，H0每题12物理调用且180秒无正文，过滤纯结构后的H1每题10调用、161.583/165.511秒完整交付。H1生成前后约37–39秒已具备正文，核验继续占用约123–128秒；6条中5条有效、简写“不能”两次未知。完整事实、比较、条件、来源不变且双独立评审无新增回退。
仅合并成现有B4也不能直接启用：之前真实对照40→14次核验，却新增错误拒绝正确零单位关系。只关思考、换某版引擎或改提示词也有已归档失败；本研究不重跑这些已否定的大组合。

## Public Systems and Transfer
以下是公开API能力与工程方法，不是商业聊天产品完整内部实现的逆向结论；不能据文档断言任何产品没有隐藏检查或“一次请求就是一次前向计算”。

| Source | Published mechanism | Transfer and limitation |
| --- | --- | --- |
| [OpenAI reasoning](https://developers.openai.com/api/docs/guides/reasoning) | 同一请求可先生成内部推理再回答；按任务控制effort | 把主要推理集中在回答阶段；深度不必等价于多次独立HTTP调用。具体参数依模型支持，不能照搬给Ollama |
| [OpenAI latency](https://developers.openai.com/api/docs/guides/latency-optimization) | 合并可合并步骤、减少请求、非必要任务不用LLM；后处理可以按块进行 | 优先减少实际生成工作，再优化排队；分块仍须完成对应检查，进度文字不算有效首段 |
| [Claude thinking](https://platform.claude.com/docs/en/build-with-claude/thinking) | 思考与工具协作，深度可按复杂性/effort调整 | 单个常规RAG问题不用把每个小检查做成长推理；跨工具回合有状态要求，不等于额外生成“反思答案” |
| [Gemini thinking](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking) | thinking level/budget依版本而异，工具回合保留thought signatures | 区分“本次思考多少”与“调用几轮”；本地Qwen不可假定支持相同字段 |
| [DeepSeek thinking](https://api-docs.deepseek.com/guides/thinking_mode/)与[Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) | 模型内思考和回答可在同一响应；支持特定方式切换思考 | 保留最终回答推理，不为固定布尔判断反复生成长推理；Qwen3.5不以旧/think软开关作为正式支持方式，必须实测当前供应端 |
| [Claude citations](https://platform.claude.com/docs/en/build-with-claude/citations) | 引用定位作为结构化输出，可随文本块流式返回 | 编号、来源、引文位置可用程序处理；引用指向有效不等于事实必然受支持，不能替代语义核验 |
| [Anthropic effective agents](https://www.anthropic.com/research/building-effective-agents) | 从简单方案开始，很多任务优化单次检索增强调用即可 | 常规资料问答不默认套研究型代理循环 |
| [Anthropic research agents](https://www.anthropic.com/research/multi-agent-research-system) | 广泛研究使用多agent并行探索；其观察中tokens约为普通聊天15倍 | 适合复杂研究，不适合本机单GPU的短事实比较；不能把“深度研究”架构直接当低时延深度问答 |

## Researcher-to-Implementation Trail
从[Akari Asai主页](https://akariasai.github.io/)追踪[Self-RAG论文](https://arxiv.org/abs/2310.11511)与[作者代码](https://github.com/AkariAsai/self-rag)：反思信号可与生成合并，按需检索。但原方法依赖新增token训练与段级搜索，不能只给现有9B加一句“自检”就宣称复现；训练/多候选搜索不列本轮实现主线。

从[Soyeong Jeong主页](https://starsuzi.github.io/)追踪[Adaptive-RAG论文](https://arxiv.org/abs/2403.14403)和[实现](https://github.com/starsuzi/Adaptive-RAG)：依据复杂度选择无检索/单步/迭代路径，原实现有小模型分类器。可借鉴选择计算量，复用本项目已有意图与检索覆盖信号，不能为了少调用又追加一次大模型路由。内网资料事实仍必须走授权资料，不能用无检索路径替代证据要求。

[MiniCheck论文](https://arxiv.org/html/2404.10774v1)与[作者代码](https://github.com/Liyan06/MiniCheck)直接研究专用小模型替代昂贵的生成式事实检查。其分析说明不应假设越细的原子拆分越好，并承认省略/指代会需要上下文；论文的多文档推理适用性有限。[判别模型卡](https://huggingface.co/lytang/MiniCheck-DeBERTa-v3-Large)标注English，不能直接据其英文结果承诺中文可用。尝试作者个人主页liyan06.github.io不可达，保留访问限制，以原论文/作者代码为依据。

[MiniCheck实际代码](https://raw.githubusercontent.com/Liyan06/MiniCheck/main/minicheck/minicheck.py)提供非LLM模型batch_size和短分类输出；新默认7B版本不等于这里要采用的小判别器。我们借鉴“批量判别而非长文本生成”，不把调用库默认7B当消除了大模型成本。

可做一个有界中文可行性探针：[mDeBERTa NLI模型卡](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli)给出约0.3B规模、含中文的XNLI评测和三类推断示例。它是通用NLI，不是已经通过本项目的RAG核验器；单位换算、多来源、范围/否定、上下文长度均需本地验证。模型卡均值或中文准确率不能当我们的放行阈值，也不能借相关性reranker分数代替蕴含判断。

## Recommended Order
1. 保持生成和检索不动，先离线验证专用小判别器能否替代热路径逐句9B核验。使用已有原始证据/输出、真假对照和新的独立留出；不重新调用大模型生成同题。
2. 通过后接入原mandatory output guardrail，保留PII/来源、None/覆盖/警示与发布次序。对应最新题大模型调用目标先从10降至4（intent、agent、grade、generate），不冒称立即只剩1次。
3. 再复用既有意图与证据accept/coverage结果，减少重复agent/grade决策，常规资料路径目标不超过2次大模型调用（最多1次已有控制＋1次回答）。复杂补查仅因真实资料缺口触发，明确总预算；不泛化绕过工具与访问范围。
4. 轻量核验通过后再评估检查后分段发布。每块事实/引用/必要条件/PII完成检查才发正文；仍可能依赖后文的比较结论不得抢发。调度双槽作为后续降低争用的辅助手段。

## Avoided Misinterpretations
文档建议不是实测收益。一次生成中的自检不是独立证据；来源链接存在不是事实正确；数值相等不等于同工况可比较；None不是False或0；把检查挪到后台后先发全文会改变现有发布契约，当前不采用。普通思考模式、工具型代理和长时间深度研究应分别配置，不能一键将所有昂贵机制都打开。
