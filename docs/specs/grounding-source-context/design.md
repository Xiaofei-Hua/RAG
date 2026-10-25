# Design

## Evidence and Research

真实恢复诊断r1-TjJ-c1中，fact来源行“依据：[证据1] 来源=晨星泵.txt”被判false，judge理由明确缺文件名/编号映射。生成时上下文有完整来源，核验时Generate传入prepared.contexts的裸正文，GroundingGuardrail仅标[片段1]，丢失了必要证据身份。原metadata-only来源行一直保留，调用和分母不减少。

另一条“根据提供的上下文信息，岚桥采集器LQ-6的相关参数及限制如下”被判false，三条实际事实全部true。独立defender按冻结quality_gate的“no unsupported retained factual claim”裁决为无新增独立事实的引导句诊断；规则从未要求raw_score=1或每个字符串true。该false、4条分母、0.75原分数必须保留，不删标题、不补true、不为此扩分型。纯来源映射则是可独立验证的事实，仍须修复。

依AGENTS §1.5，[Tianyu Gao作者主页](https://gaotianyu.xyz/about/) → [ALCE原论文](https://arxiv.org/abs/2305.14627) → [实际评测实现](https://github.com/princeton-nlp/ALCE/blob/main/eval.py#L276)。实现先定位引用文档，再以标题及正文为NLI前提；本轮借鉴让验证器看见实际引用材料的身份。其额外多引用NLI、独立模型、离线指标和论文收益不迁移；不把公开基准当本机质量证明。

## Minimal Data Path

新增GROUNDING_SOURCE_CONTEXT_ENABLED=false。仅GenerateSkill的同步/异步两入口把prepared交给同一纯辅助方法：
1. off时原样返回prepared.contexts。
2. 没有结构化kept evidence的legacy路径保持原contexts，不从sources去重列表、文件名或历史文本拼映射。
3. on且kept非空时，复用core.retrieval.evidence.render_untrusted_evidence(prepared.evidence)，返回仅含该整体字符串的list。原编号保持1..N；不能逐条分别调用renderer造成每条都编号1。GroundingGuardrail仍加外层[片段1]容器，内层[证据N]映射明确。
4. 不直接复用prepared.context：它可能在evidence格式化之后追加历史，不能让历史获得检索证据身份。只用本次token-budget/publication已处理的kept-set。生成消息完全不变，NLI的事实文本不增删，仅补同次实际来源身份及已有不可信定界。
5. 格式化异常记录类型并返回[]。现有GroundingGuardrail._prepare的empty-context降级保留split_claims全数、judged=0/unknown=total/score=None/degraded=true，不发模型；不得构造supported=false充当异常。该行为是异常降级，不计正常路径减少调用收益。

生成内部grounding_contexts及其拥有的shared_state.retrieved_contexts同时使用此值，确保后续output_guardrail在无缓存时看相同依据。来源列表和generation_evidence原样、既有grounding_assessment/faithfulness缓存和每请求清空保持。没有新shared_state键；retrieved_contexts仍list[str]检索文本，但on时含原证据身份定界，agent/AGENTS.md条目需说明此opt-in语义。默认off不改变原消费者消息，未修改外部REST字段。

不改LLMJudge、split_claims、entail提示中的旧占位、真假解析、来源正则或声明预算。真实声明集包含原来源行和引导句，正文只在原输出护栏后发布。更长NLI输入自然进入既有prompt/cache identity；不另加哈希门槛。

## Cost and Failure Boundaries

假设补齐来源身份消除“核验缺材料”假阴性，保留事实真假区分，不增加模型调用。正常复杂度O(已保留证据字符数)，一次格式化，复用已转义的证据renderer；输入增加来源/标题和定界文字，记录输入长度/可得token、实际每purpose调用数及首受检正文分位数。CPU helper预算<1ms用于小语料开发，端到端收益须实测，不承诺输入增加后更快。

元数据和正文仍是不可信数据，继续既有renderer字段/边界转义和judge <<< >>>指令隔离。此次不加强泛化注入框架。只对当前已实际保留的证据补数据，绝不从磁盘重读更完整文档，也不改变检索、阈值、历史、发布资格。格式化失败依既有未知降级；unknown不作为0。

## Validation and Frozen Experiments

双独立critic/defender设计及实施评审。红绿测试仅tests/：
- 单元golden验证编号/来源/正文同kept顺序，原off/legacy字节不变，不含已裁剪文档或历史；格式化失败触发原unknown及None收据。
- Generate sync/async→原GroundingGuardrail→judge使用完整原claims，保存2/4等分母和每claim调用数；同单例交错请求不串来源。
- 进程内JSON/SSE E2E通过client/mock模型验证真实judge请求内容与原生成输入不变，坏来源/错编号/错误事实负控、PII/引用检查、取消/预算相关既有回归。
- 后端完整矩阵及Ruff；无前端变化。

先冻结来源NLI对照：复用恢复run三题真实9条声明（8条可核对事实/来源和1条非命题引导）及实际kept-set，追加来源错编号、存在但错配的文件名、越界编号、虚构来源及错误数值等负控。每项期望/事实分类由独立评审在第一调用前冻结，不送期望给模型。三轮source off/on，J scoped budget+none均启用，T0/4096/原超时重试；一条NLI一次调用、全部保留。原9条非命题引导不要求被改为true，仍须返回可解析判断以满足覆盖；正文事实和来源的真假须全部正确，不能用平均数抵消退步。无真实新留出泛化声称。

来源对照通过后再命名完整QA三轮36：沿原3题、19文档及c1/c4顺序，两臂均source on，TjS只开judge scoped budget、TjJS额外judge none，其他节点仍legacy。这样QA仍隔离judge none，来源修复效果单列于此前source实验。原自动keywords只是诊断，完整正文/真实检索工具配对/所有事实与引用/原声明集/coverage=1和unknown=0均独立审。引导false保留原分数，原始判定不重写。旧GPU及运行目录指纹中断36都独立保留、不拼接、不补成功样本；任何新准备失败的未测时间为None，已发生失败保留真实elapsed。

新开关加入已有control experiment参数传递，使协议明确控制off/on。默认部署配置不改；开发probe仍在tests/integration并于完成归档后移除，不提交一次性脚本。CPU及模型实验串行，其他冻结实验未结束时不改代码/HEAD。

## Rollback and Readiness

关闭开关并重启返回裸正文核验。现有独立J预算和none开关仍off，任何组合只有各自精确配置实测通过才可考虑默认。该数据修复不直接实现3/4，不变更其质量、混合排队或完整段可独立核验的门槛。
