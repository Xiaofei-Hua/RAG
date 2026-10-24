# Design

## Decisions and Hypotheses

用户已批准四步全量执行，缺少业务数据时改用公开 benchmark。先完成已有修复交付，再依次建立固定评测、profile、最小性能实验。

H1：当前 Thinking 的主要成本是多个模型往返，尤其逐声明 judge 重复读取相同上下文。上一轮四并发首轮约 80.6s P50 / 100.3s P95；这是 4 题描述性统计，不是 SLA。请求级 judge 累计时间不可直接当关键路径时间。
H2：将一次回答中的多条声明合并为最多 4 条一批的判定，能减少上下文 prefill 和排队次数；仍保留全部候选分母、最多 16 条核验、并发最多 2。1 条声明直接走原方法，降低短回答开销。
H3：若测量显示批量结果不可靠或端到端收益不足，应保持默认逐条；改进不以降低核验覆盖换速度。其他模型调用削减和全局调度只在 profile 证明必要后另立最小实验，不同时改变多个因素。

测量后更新：48 题真实四并发基线显示，意图分类和证据评分的条件阶段中位耗时高于 judge。H1 中“多个模型往返”的方向成立，但不能把 judge 认定为唯一或最大瓶颈。受控批量实验未达速度门槛，因此保留 B=1；结果与限制见 `results.md`。

## Stage 1: Delivery

任务前临时快照已因环境重启丢失，不能猜测重建旧树。已保存当前完整 Git 恢复点 `refs/codex/recovery/pre-performance-20261024`（`5a9bfda6ac`），按依赖归档 27 个提交；完整组合基线为 `1f293a5051`。混合文件包含之前开发，不冒称本轮原创或独立通过验收的小 PR。完整边界见 `../trust-performance-closure/delivery.md`。
将预算/存储等基础模块先于消费者提交；交叉耦合文件保留依赖说明。完整六阶段状态通过既有最终验证后成为性能对照基线。评审 finding 只引用真实包含实现和永久回归的提交；最终组合验收与每个中间提交的证据分开。
不新增 PR 或推送；PR 规模规则适用于后续可合并切片，历史 checkpoint 不包装为功能 PR。

## Stage 2: Public Evaluation

选择 CMRC2018 中文抽取问答、HotpotQA 多跳/比较、SQuAD2 有答案/无答案问题的官方 dev 数据。计划 64 题：24 / 24 / 16；48 开发、16 留出。Hotpot 在 bridge/comparison 中均衡抽样；SQuAD2 在有/无答案中均衡抽样。固定随机种子，CMRC/SQuAD 按文章分组，Hotpot 支持文档不跨调优/留出集合；保留全部原始段落，不用前 1000 字截断证据，也不猜 qrels。
数据下载与抽样作为持久可复用的 scripts 工具；数据源链接、版本/日期、许可、原始 ID、原始 supporting facts 明确归档。公开文本仅用于本地模型评测。原始缓存不进 Git；冻结的样本及引用按各源许可保存。
沿用隔离 runtime、HTTP/SSE 测量和真实本地模型。评测 corpus 由样本段落和 Hotpot distractors 组成，属于小语料本地 RAG 设置，不与官方 fullwiki leaderboard 直接比。
SQuAD2 的无答案只对原 paragraph 成立，因此其请求使用既有 FilterScope 限定原段落所在文档，作为拒答诊断；CMRC/Hotpot 对各自采样 corpus 检索。不能把 SQuAD2 的原标签直接当作合并语料无答案标签。
评分固定各数据集官方语义：CMRC 中文分词/最长连续共同片段 F1，Hotpot 英文归一化及 yes/no/noanswer 特例，SQuAD2 多参考答案取最大及空答案处理。报告答案 EM/F1（自由长答案会受长度惩罚，明确限制）、补充答案包含率、文档级证据 recall/precision、grounding total/judged/unknown、终态/异常数量；文档级引用不是 Hotpot 官方 supporting-fact 分数。无答案案例另报拒答精度/召回。保留原问题，不用参考答案改写请求。留出集在候选策略锁定后执行；它是本轮工程留出集，不保证模型预训练未见过。
HTTP ChatRequest 当前不开放 filter 字段。为保持公开 API 不变，隔离 benchmark runtime 使用 harness 代理，仅为冻结样本的 SQuAD2 问题注入现有 shared_state.filter_expr，并收集实际 generation_evidence；其余请求走原实现。该代理只存在于评测进程，测试须验证 JSON/SSE 都传入相同范围。CMRC/Hotpot 在混合采样 corpus 检索。

最终定向回归复核发现补充答案包含率的已复现漏计：`根据资料，**My Favorite Martian** 是…` 归一化后英文前面紧贴中文逗号，旧“前后空格”判断为 false。仅该补充指标改用 Unicode 单词边界，并允许汉字作为英文短语的相邻分隔；仍拒绝 Parisian 中的 Paris。官方 EM/F1 不变。加入真实形状与词内反例回归后，所有已存原始回答统一离线重算，标记评分版本 v3；不再调用模型、不改变样本或标签。答案被提及不等于回答正确，包含率仍不能用作准确率。
证据分别统计 generation_evidence（实际送给模型）和最终 citations（用户可见），按原文档 ID 去重。无答案题的 evidence recall 为 None，不填 1。基础设施异常/预算终止为 unknown，不能计作正确拒答；只有正常终态的 metadata.refused=true 计入拒答混淆矩阵。正文局部“未提及”不覆盖实质回答，未被系统标记的自然语言拒答保守计为非拒答。SQuAD2 缺少 harness receipt 或最终 route 不是 rag 时单列 scope_not_applied，不能声称已完成原段落范围评测。

## Stage 3: Profiling

复用 RequestBudget 各阶段计数，增加最小请求级 span 记录（kind/start/end/outcome/cache），保持可选、无正文和凭据，不引入跨请求可变状态。并发请求各自记录，离线计算模型操作墙钟并集和调用累计量。这不是完整 skill 阶段：预处理/hooks/缓存读取等属于请求未解释余量；不为本实验扩展全面 tracing。
先检查本机 Ollama 版本和真实响应：生产 OpenAI-compatible 路径若不提供 native timings，则保留未知，不改生产 adapter 以制造分解。通过本地 native `/api/chat` 对同一组代表性模型输入作受控 replay，获取 total/load/prompt_eval/eval duration；标明 replay 与生产墙钟是不同实验。未被 native 分项解释的时间为 residual，包含排队/调度等，不能声称精确 queue。应用准入等待若新增调度则单独直接测量。
缓存必须区分应用级明确命中与 provider prompt cache；模型不返回 cached tokens 时留空。模型重放仅保存公开 benchmark 的输入，禁止把用户生产问答带到报告。

## Stage 4: Batched Grounding Experiment

为 LLMJudge 增加 sync/async `entail_many`，输入带稳定批内整数 ID 的最多 4 条声明，共享上下文；输出逐 ID 的严格 bool verdict。单条 API 兼容。批量 prompt 同样使用资料定界和忽略其中指令，profile entail 指令仍是单一领域事实来源；新增通用批量格式附加在 judge 层。
GroundingGuardrail 用可回滚开关 `GROUNDING_BATCH_SIZE` 控制，初始默认 1，仅接受 1/2/4；其他值安全回到 1。每批调用仍通过现有 `work.run/await_run("judge")`，不得绕过模型/期限预算。批结果按 ID 映射；缺失/歧义项可在剩余预算内逐条补核，预算耗尽则未知。请求取消保持传播。
批量与逐条缓存隔离（prompt 自然不同）；不把批量语义结果注入旧逐条缓存以污染 A/B。预热/未预热条件分别报告。复杂度从 O(N) 模型调用降为 O(ceil(N/B)) 正常批调用，异常补核上界仍受原 16 次 judge 和总 32 次模型调用预算约束。
先对冻结答案/上下文做成对核验实验，含来源原句支持与明确矛盾 golden；确认输出/覆盖与受控速度门槛后在开发集测试端到端。锁定策略后留出集一次验收。比较顺序交替 AB/BA，模型/检索/生成参数一致；每个结论标明样本数、缓存状态、失败数。目标：多声明 judge 调用至少下降 40%，受控 workload P50 至少改善 15%；答案和引用指标不下降、unknown 不增加。若统计证据不足或质量退步，开关保持 1，记录实验结论。2026-10-24 完整控制实验 B=2/4 均未达 P50 门槛，停止失败候选的后续开发集 A/B；冻结保留 B=1 后对 16 题留出集只测现行策略，不据此声称批量端到端收益。

### Claim-level Quality Gate

固定输入实验用至少 32 条人工可直接由原文核对的控制声明，明确支持、矛盾、未提及三种标签；混合批内包含正反样本、数字/主体替换及中英文案例。比较 B=1/2/4 的 false support、false reject、unknown 与模型调用/耗时，批量不得新增 false support，false reject 与 unknown 不得增加。批内全 true 即使覆盖率 100% 也不得通过。单元 golden 固化协议和预期标签；真实模型预测单独报告，不把与逐条一致等同真实正确。只在真实声明级门槛及端到端指标均满足时启用候选。若 B=4 失败可固定只试 B=2，依同一预先声明标准选择；不反复改留出标签。

## State, Degradation and Safety

不新增 graph shared_state 键；请求成本仍由 harness 发布 request_cost 整键快照。profile 的 span 属于预算对象私有请求状态，输出 only primitive。所有热路径 instrumentation 异常不得影响业务；未知计时为 None。无新线上持久化，离线结果路径由 CLI 指定；现有隔离路径契约复用。
不改 admin/CORS/SSRF/上传权限；只使用 loopback 和官方公开数据下载。新增 prompt 保持注入边界和 strict bool。完整检查后发布语义不变。新开关是可选增量配置，无既有 REST/shared_state 字段语义改变。

## Validation and Rollback

单元：数据抽样/分组/证据保存、指标已知答案、span 并发区间、批量映射与未知降级、成本上限、同步异步一致、领域 prompt golden。
进程内 E2E：真实请求预算 + 假模型验证批处理调用数/覆盖/JSON/SSE发布结果；不依赖外部模型。
真实：隔离公开基准、native replay、固定输入 judge A/B、开发与留出 HTTP A/B；不在测量时并行跑其他模型测试。不改前端，复用交付基线已有 Playwright 验证。
先红后绿，最终一次合适的单元/E2E/perf矩阵。热路径已有固定预算和 None/degraded 不变量必须保持。回滚为 `GROUNDING_BATCH_SIZE=1`；profile 默认关闭；历史基线保留 Git 提交可对照。
