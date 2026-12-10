# Defender Report — rag-judge-budget-policy

**Review target**: `requirements.md` / `design.md` / `tasks.md` v1; independent critic report pending.
**Review date**: 2026-10-25.
**Scope**: Stage C design review only. No business code, model calls, tests, defaults, old documents or other review files were changed.

## Independent Decision

核心方案可进入定向红→绿准备：两工厂统一完成预算序列化、judge独立none且不新增400回退、策略隔离缓存，均与已复现的配置缺口相称。尚无业务实现层面的High阻断发现。正式批准仍待独立critic核验；下面的冷路径协议定义必须在首次相关真实调用前落盘，不能等看到结果后选择口径。

本阶段不能声称9B默认运行态已验收，不能将预算字段修复称为160秒超时的唯一根因，也不批准默认启用、第3步调度或第4步分段发布。

## Verified Facts and Reuse

- `models/llm_models.py:124-132,256-263` 的两个工厂共用ChatOpenAI参数；`:140-178` 的旧binder只覆盖intent/grade/fast，并会静态注入extra_body预算。v1把转换移到父类最终参数合并后，并对子类停止重复注入，可保留调用覆盖；显式provider max_tokens的优先级单独声明并要求HTTP回归，合理。
- `agent/eval/judge.py:353-358` 使用专用temperature=0模型；`:386-457` 同步/异步入口沿request_budget、原SDK重试、异常None和熔断处理。单独绑定none且不增加with_fallbacks，符合不额外增加物理请求的范围约束。
- 原Thinking实录有6逻辑操作、7物理HTTP；两个judge并行，约18.75秒和120.50秒，后者失败。总声明2、judged1、unknown1、coverage0.5。更改配置不允许把这些旧失败改写为成功。
- 缓存当前仅按prompt/model查询与写入（judge.py:400,415,434,449）。策略命名空间是本次直接改变模型响应所需的最小隔离，不必引入通用签名框架。
- `design.md:23` 保留原来源声明、batch1/并发2和解析器；把模板字段冲突与来源元数据核验分离，避免混淆T/TJ收益来源，合理。

## Independent Design Notes

| ID | Severity | Decision | Required boundary |
|---|---|---|---|
| D-01 | Medium | accepted; before first real experiment | 预算正负控固定任务和可判/不可判标准；QA固定题目/必要项/顺序/预热/c4终态范围 |
| D-02 | Medium | accepted; clarify measured scope | J开关在LLMJudge模型层绑定，实际也影响逆向问题生成及context precision；NLI实测不能授权全部judge任务 |

### D-01 — Freeze Observable Success and QA Population

1. **Fact**: `design.md:29` 指定8/32预算与长计数任务，但未给字面任务和“证实cap生效”的执行判据；`:35` 给事实/比较/多源类别，未固定case IDs、逐题manual_required、预热和两臂顺序。
2. **Trigger**: 两个自然短答都少于8 tokens时，不能据此证明8/32预算生效；不同QA子集、暖机顺序或失败后删去c4样本会改变时延/覆盖口径。
3. **Cost**: 仅冻结已有四次预算请求和既定QA对照的manifest/判据，不新增在线调用或扩展基准规模。
4. **Scope**: 属REQ-004与真实资格裁决。
5. **Alternative**: 长任务正常需求应明显超过32；记录实际HTTP字段、completion_tokens、finish_reason和正文，区分触及cap、自然提前结束、usage缺失、旧字段也被当前提供方支持等不同终态。不足以证明时标unknown。QA在首个调用前冻结题目、证据/必要项、顺序、warmup、c1/c4次数及停止条件；未执行样本仍保留未执行状态，不能算通过。

这是冷路径实验定义，不阻塞同范围红绿实现；首次真实调用前必须完成。

### D-02 — Judge Model Policy Has Broader Consumers

1. **Fact**: `agent/eval/judge.py:709-715` 的_reverse_question调用同一个_ask，服务answer_relevancy；`:771` 的context precision也用同一个_ask。v1在_get_llm绑定J，因此不只改变在线逐条NLI。
2. **Trigger**: 启用J的进程运行离线完整judge指标时，逆向问句生成也会收到none；12条NLI和Thinking QA均不直接验证该任务的输出质量。
3. **Cost**: 不需扩大本轮模型实验或拆类。明确开关实际作用范围，并将资格限制为本轮验证的在线NLI/Thinking配置即可；其他任务保持自己的关闭配置。
4. **Scope**: 属REQ-002/005的配置含义及质量资格，不能把全部LLMJudge任务默认为已测。
5. **Alternative**: 设计明确“实例模型层生效，离线逆向问句/相关性指标未实测，本轮不授予其启用资格”；如以后要统一推广全部judge任务，再独立验证。原工厂预算适配仍按既定opt-in作用于两工厂，不混同J的收益主张。

## Critic Adjudication

待独立critic报告后逐条核实。当前没有把未收到的finding预标accepted或closed。

## Honest Limits

- 预算传输正确不意味着增加原实际预算，或所有供应端都采用相同字段；仅授权规定的本地Ollama opt-in路径。
- 合理的预算上限可能揭示原来未生效上限掩盖的截断，必须看最终content、调用与核验覆盖，不能只看HTTP200。
- 单条NLI必须同时验证true与false，未知独立报告；T/TJ都使用有效预算，因此该对照只归因judge思考策略。
- 策略变化按重启/reset生效；本报告不承诺进程内热切换。缓存标签不代替真实参数/响应观测。
- 全部实现、单元/E2E、真实正负控、NLI/QA及收益资格仍pending。

## Critic Findings and v2 Decision

已独立读取 `review/critic.md` 并核对v2正文及现有缓存调用。critic指出的F-01是本次修复直接关联的有效预算身份问题，接受其High分级；本报告v1初稿“未见High”的判断由以下核验更新。

| ID | Severity | Decision | Design evidence |
|---|---|---|---|
| F-01 | High | accepted; v2 design mitigation confirmed | `design.md:21` 将实际judge上限纳入预算命名空间，在实例构造时冻结配置，并由模型与缓存共用；8→4096必须新HTTP，同配置随后才hit |
| F-02 | Medium | accepted; v2 design mitigation confirmed | `design.md:33,39` 分开预算执行、A→T兼容、T/TJ归因和精确QA协议，Fast预算开启另做实际回归 |
| D-01 | Medium | accepted; v2/protocol definition confirmed | `design.md:31` 固定计数文本及length/usage判据；`validation/thinking-qa-protocol.json` 固定QA题目/原文/工具/完整门槛/顺序/预热/所有终态 |
| D-02 | Medium | accepted; v2 boundary confirmed | `design.md:23` 承认整个LLMJudge实例受影响，离线指标不获得本轮资格且保持关闭 |

### F-01 — Five-step Adjudication

1. **Fact check**: `judge.py:400,434` 在模型调用前读缓存，`:415,449` 将原始正文写缓存，即使正文为空或后续解析未知也不例外。v1只有T/J布尔标签；同模型/同prompt/同flags而有效cap变化时，键确实不变。
2. **Reachability**: 有效小cap返回截断JSON，随后按要求重启并提高cap，仍会先命中原截断文本。这不需要假设恶意输入，也不是通用签名风险；8/32动态上限正是本轮计划验证的边界。
3. **Cost versus impact**: 在现有model命名空间中附带本judge实际配置预算，并冻结同源配置，成本小，能避免可用新预算无法重评以及未知缓存污染实验。按缓存失效热路径边界判High恰当。
4. **Scope**: 属REQ-001/003的有效预算与策略缓存，不应沿用历史仅prompt/model的惯例而排除本轮。
5. **Alternative and decision**: 接受v2实例级同源配置方案；工厂选择、judge绑定和缓存读取不能分别重新读取可漂移环境。保持原缓存接口与空正文存储语义，不增加通用签名或新存储。sync/async小cap→大cap→同大cap回归必须分别见新HTTP、新HTTP、cache hit，None不变0/false。设计缓解成立，具体实现和回归仍pending。

### F-02 — Five-step Adjudication

1. **Fact check**: T/TJ都已打开有效预算，因此只改变judge-none；长计数证明供应端执行cap，不能证明intent/grade、工具或长回答保留原任务质量。
2. **Reachability**: 原来无效的cap开始真正截断后，T/TJ可能共同退步；只比较两臂差异看不出这项共因。Factory同时影响Fast，NLI结果不能自动迁移为Fast资格。
3. **Cost versus impact**: 复用14条control-A冻结请求/原结果、加有界工具与长回答诊断，避免重跑完整失败9A；这是最小的语义验证补充。
4. **Scope**: 属REQ-004/005，影响资格归因，不扩大在线代码。
5. **Alternative and decision**: 接受v2 `design.md:33` 的A→T诊断及Fast预算开启另验边界。历史A只作语义诊断；性能仍同轮T/TJ。QA协议已落盘，无法执行的样本保留终态，不混成快速成功。实际诊断结果尚未产生，不标verified。

## Frozen QA Protocol

`validation/thinking-qa-protocol.json` 冻结旧开发fact/comparison/holdout_multisource三题与旧19份语料。预期为实际成功检索工具调用和匹配ToolMessage，允许现有四种检索工具名；原始证据经正常上传/检索，manual_required不进入模型输入。

三轮顺序T/TJ、TJ/T、T/TJ，每个配置单独fresh进程/存储/cache/session与一次原有短warmup。先完成配置c1，再完成配置c4，合计12场景、36个QA请求，另12次native warmup单列。父任务已明确接受：三题使配置c4实际最多3个同时QA请求，**不能报告为实测四并发**；不增加重复题掩盖共享缓存差异，真正至少4个不同题的并发验证留给混合负载。

每题冻结完整事实/比较关系/限定/正文引用及真实工具要求。Readiness资格要求原声明集保持、非空核验total、judged=total、unknown=0、coverage=1且无未支持的保留事实；如果纯来源核验仍造成失败，保留该结果并进入另行评审的后续因子，不在本协议中删除声明或改门槛。NLI未过则QA仍为未执行，不伪造完成；一旦QA开始，c1质量失败不删除已计划c4样本。全部失败、空正文、length、超时或未执行均保留。

本协议只用已暴露旧开发题，未读取或披露新Fast盲留出内容，也不把这三道QA称作盲验。

## Final Design Gate

**v2可进入Stage C定向红→绿实现。** F-01设计缺口已修订，F-02/D-01/D-02的验证与作用范围已明确；允许范围仅为预算序列化、独立judge-none及直接相关缓存身份。没有授权变更声明集、重试/超时、prompt/解析器、agent/planning思考或数值默认预算。

实现、定向/完整测试、预算真实正负控、A→T语义诊断、NLI和QA质量/耗时证据均pending。任何模型/提供方组合、Fast预算开启、离线judge、默认启用及Step 3/4资格都尚未由本报告授予。

## Stage C Implementation Review

**Review date**: 2026-10-25. 独立读取当前`models/llm_models.py`、`agent/eval/judge.py`、策略选项、新unit/E2E、保存日志及四次预算原始响应；未运行模型或测试，未读取Fast盲留出。本节不将正在执行的control-T或尚未执行的NLI/QA标为通过。

**Decision**: 当前未发现新的Critical/High业务实现阻断，可沿冻结协议继续隔离语义验证。F-01的同源冻结/数值预算身份已经实现并有定向回归证据；所有策略仍默认关闭。修复commit、最终完整矩阵和tracking闭环未齐，不标最终closed；参数生效不等于Thinking质量或吞吐资格。

### Implementation Boundaries

| Boundary | Verified evidence | Assessment |
|---|---|---|
| 两工厂与本地范围 | `llm_models.py:102-128,159-168,295-305`；HTTP、loopback、11434、/v1且显式opt-in才选择子类；get/custom共用该选择 | 非本地及false保持原ChatOpenAI，未变更配置的模型/endpoint/数值预算 |
| 动态预算 | `:118-122`先调用父类完成默认/bind/invoke参数合并，再转换字段；本地已安装父类`:3156-3167`正是将max_tokens移为max_completion_tokens的位置 | 转换发生在正确层次，调用级8/32不会被模型默认4096压回 |
| 旧binder与显式覆盖 | `:198-207`对子类停止静态extra_body预算；显式provider extra_body保留 | unit捕获两工厂max_tokens=32但extra_body=11时实际HTTP为11；不能把用户显式覆盖擅改为32 |
| judge独立none | `:175-211`只给judge绑定none；judge分支在with_fallbacks之前返回，其他控制策略独立 | judge没有新增400重试或回退；agent/planning不被J关闭思考 |
| 冻结构造 | `judge.py:345-368`在构造时保存LLMConfig与J开关；延迟模型创建用同一asdict配置和显式no_think值 | 环境随后改变不会使缓存标签与该judge实际模型策略分离 |
| cache身份 | `judge.py:350-355,410,425,444,459`标签含judge-none以及budget-compat实际数值，sync/async共用 | 小cap截断未知不污染大cap；同配置之后可复用原cache。对外model_name不添加策略后缀 |
| 原失败语义 | `judge.py:396-467`仍经work预算，异常/取消返回None及原熔断；解析、声明集合、来源行、batch与coverage公式未改 | 未知没有变成false/0；不因预算修复删除难核验声明 |
| 重试/超时 | 工厂仍传同一config.max_retries/timeout；`env_utils.py:81-83`默认4096/60秒/1次SDK重试未改 | 新策略没有额外逻辑LLM调用；既有SDK重试仍须计入真实物理HTTP |
| 独立开关记录 | `control_call_options.py:3-22`新增judge_no_think，未传参数的开关明确false | 验证脚本可分别记录T与TJ；Fast C/R或CONTROL none不会被顺带打开 |

### F-01 — Five-step Implementation Adjudication

1. **Fact**: 原缓存确实会储存截断/空正文，只有策略布尔标签不足以隔离同策略下8与4096。本次没有改动原存储语义，而是在直接配置身份上修复，符合v2。
2. **Trigger and mitigation**: `test_budget_and_policy_are_frozen_and_separate_cached_unknown`分别在sync/async构造8、4096、4096的judge，之后翻转环境flag；小cap响应不可解析为None，大cap重新HTTP并得到true，第三个同配置cache hit。实际HTTP数组断言为[8,4096]且都none，直接覆盖原可达失效和构造后漂移。
3. **Cost versus impact**: 仅一个实例配置与现有model命名空间，无新存储/通用签名。避免有效预算上调却永远命中旧未知，成本与影响相称。
4. **Scope**: 属REQ-001/003，不改变prompt、解析器、cache清理策略或未知处理。预算标签在外部端点可能造成额外miss的已披露边界保持。
5. **Alternative and decision**: 接受当前同源快照实现；judge绑定时虽仍可读取当前T环境值，但其分支禁止再注入旧静态预算，实际工厂类别由冻结config决定，J由显式冻结参数决定，故不会由该读取改变judge实际策略。F-01标implemented及定向回归已核验，commit/最终矩阵仍pending。

### Saved Regression Evidence

已读取`policy-red.log`（30 failed/3 passed）、扩展后的`policy-e2e-red.log`（34 failed/3 passed）、`policy-green.log`（80 passed）及`judge-regression.log`（85 passed）。早期红记录含待修参数/策略断言，也含cache未关闭的fixture告警；当前fixture收尾关闭cache。各阶段集合不同，不声称是同一80项逐个红后变绿。

当前永久回归实际覆盖两工厂、invoke/ainvoke/stream/astream、plain/json_mode/tool三种输入契约、动态bind8、显式provider11优先、非本地/false、两路径cache数值/策略隔离、400仅1次HTTP且返回None。进程内JSON/SSE通过真实工厂到mock HTTP捕获，仍验证正文PII清理、引用保留及grounding=None/judged0；不借工厂适配绕过发布检查。现有85项judge回归作为原解析/None/coverage语义保持证据，不能代替真实真假样本评测。

### Budget Controls — Raw Evidence Decision

独立读取`/tmp/rag-readiness-20261025/budget-controls.json`四条完整请求/响应：同一固定1至200计数任务，9B、T=0、none。

| Requested field | Requested cap | Actual completion tokens | Finish | Decision |
|---|---:|---:|---|---|
| max_completion_tokens | 8 | 692 | stop | 原字段没有约束该响应；完整完成长任务 |
| max_completion_tokens | 32 | 692 | stop | 原字段没有约束该响应；完整完成长任务 |
| max_tokens | 8 | 8 | length | 长任务未完成，供应端cap生效 |
| max_tokens | 32 | 32 | length | 长任务未完成，供应端cap生效 |

这四次满足冻结正负控判据，预算字段生效已获本地实际证据。短截断变快只说明限制生效，不是回答质量或Thinking性能收益。工厂HTTP捕获与供应端原始正负控分别证明序列化和执行，两者不混称端到端语义验收。

### D-03 — NLI Zero-request Latency Accounting

独立读验证runner发现Medium协议问题：初版`run_judge_policy_probe.py`对熔断/意外cache等0HTTP槽位仍写非空latency_ms，与冻结`nli-protocol.json:170-172`不符。五步裁决：事实可由赋值直接确认；达到原failure_threshold后后续槽位可触发；微小本地开销会进入模型主时延，修复成本一处分流；属于本轮实验口径；保留observed_elapsed_ms并将无HTTP可评latency置null即可，不增加调用或改变质量标签。已通知主Agent并复读当前`:59-61`确认实现该最小修订。此项仅静态核验，未由本Agent运行测试。

NLI聚合仍必须执行原协议：任一正式槽位未发HTTP，整个主时延资格不能由删行重算获得；已发HTTP的失败保留等待耗时。修正字段不是已跑完72条，也不是自动语义裁决。

### Remaining Evidence and Scope

F-02的A→T控制/工具/长回答语义诊断仍需完整结果；NLI72逻辑、Thinking36计划QA槽位的语义/覆盖/实际调用/耗时仍待完成。NLI的真假判定之外，如返回rationale也须人工核查不矛盾；不能只用JSON bool当完整质量。

本轮J作用于整个LLMJudge实例，但仅拟申请NLI/在线Thinking资格，离线逆向问句和其他指标继续未验证。Fast若最终启用全局T，必须验证其已合格精确组合，不能沿用预算关闭的Fast资格。当前9B默认运行态、模型普适能力、默认启用、第3/4步及真实四请求并发均未由本节授予。

## v3 Judge-scoped Budget Design Adjudication

**Review date**: 2026-10-25。独立读取REQ-006、design v3、tasks、critic v3、原QA与首次调用前复制的QA v2，并核对原A/T控制请求和工具/长回答保存结果。未运行测试或模型。收到NLI72完成摘要时其人工语义审阅仍在进行，本节不提前授予NLI或QA资格。

**Decision**: v3没有新增Critical/High设计阻断，允许只在LLMJudge构造配置及隔离选项中实施用途开关的红绿。全局T继续关闭；缓存按有效配置而不是flag来源命名；NLI结论复用、在线QA通过和默认推广是不同门槛。实现、HTTP作用域证明、最终矩阵与真实QA均未由本设计裁决替代。

### F-02 — Five-step Scope Alternative

1. **Fact**: 独立读取旧`control-A/report.json`与本轮`control-T/report.json`的intent/comparison。两条messages相同，A正文正常且confidence=0.95；T实际请求增加max_tokens=4096，HTTP200、finish=length、completion_tokens=4096、content为空，随后confidence=None/force_rag=true。T抓包同时保留旧字段，不误写为本次probe仅有新字段。历史A只作兼容性参照，不用于同轮提速归因。
2. **Trigger**: 有效上限可以在推理完成前耗尽，已经真实触发；现有保守路由避免错误自信，但不是质量通过。同一诊断的calculator两次实际HTTP正确得到4736，八项长答一次HTTP且原文数值/运行120小时/360小时/湿度建议完整，并不能抵消意图失败。
3. **Cost versus impact**: 把已有预算适配限制到judge自有配置，是常量级配置选择；不增模型调用、超时/重试、声明过滤或缓存存储，避免为了judge收益改变所有规划/生成节点。成本与已发生的全局回归相称。
4. **Scope**: REQ-006与design:49要求OR只发生在LLMJudge实例的冻结LLMConfig内，不能把新flag加入通用LLMConfig默认解析或工厂全局选择。普通intent/agent/grade/generate/rewrite只有原全局flag控制；两flag全false恢复旧行为，本地端点约束保持。这里没有修复或宣称全局T已合格。
5. **Alternative and decision**: 接受用途隔离作为F-02所揭示全局兼容性限制的设计替代路线，状态为design accepted / implementation and QA pending。不是以替代路线将原全局问题closed。critic v3的范围、实际HTTP等价、QA字段说明建议均有直接证据支持；未发现需新增提示/解析器改动的依据。

### Frozen Identity and Request Equivalence

有效compat取冻结的global OR judge-only，模型实例和cache身份必须使用同一结果与实际cap；开关来源不同但model/messages/cap/J相同，不应伪装成两个不同模型策略。外部端点继续由原工厂约束，既有标签造成额外cache miss的披露边界保持。lazy构造前后修改env不能使实例漂移，明确model_name仍须传入工厂。

按design:51保留两工厂/动态覆盖/显式provider优先/None/原SDK重试回归，并新增真实HTTP证明：judge-only=true且global=false时只有judge发max_tokens；普通两工厂仍使用原字段；global来源与judge-only来源的judge消息及完整有效参数相同。只断言布尔config不足以证明这一点。隔离policy_environment必须为未指定实验显式关闭新flag。

复用已完成NLI是复用同judge载荷的实验结论，不是复用其持久cache来制造QA加速。需保留全部72计划槽位，候选36条语义与理由均正确、无unknown、覆盖不降，并满足冻结P50/P95门槛；基线unknown原样记录，不能转false。还需HTTP等价回归确认改变flag来源不改变messages、model、温度、有效预算、格式或重试语义。若任一前提失败，应保留旧结果另立诊断，不能改题或改正确答案。

### QA v2 Protocol Recheck

已实际读取`validation/thinking-qa-protocol-v2.json`，cases与corpus分别与原v1逐项相同。36计划请求、3轮AF/FA/AF、c1及配置c4、12次相同短预热、工具配对、完整声明集和coverage=1门槛保留；c4仍最多3个不同请求同时执行，不报告实测四并发。

两臂均global=false、judge-only=true，候选唯一多J=true。文件已同步更新wire_budget_field、reasoning_boundary、arm标签、归因、首次调用前修订记录，并要求逐HTTP按用途核查：judge有效预算4096，其他节点保持旧字段和原思考；无法辨别用途应记unknown。原v1保留未执行记录，fresh进程/存储/cache仍必要，不把来源行从核验集删除。NLI人工语义与等价回归完成前不得启动QA；QA失败样本/None/等待时长也不得删除。

用途隔离没有授予离线逆向问句、answer_relevancy/context_precision资格，也没有授予Fast预算开启、全局T、全部默认或第3/4步资格。代码默认false、本机.env不变；关闭用途flag并重建实例可回滚。

## v3 Judge-scoped Budget Implementation Recheck

**Review date**: 2026-10-25。只读当前judge/模型工厂/隔离策略、新unit/E2E、四份保存日志及QA v2；未运行测试、模型或修改实现。源码新增scope门控与设计一致，没有新增Critical/High实施阻断，可按已经冻结的QA v2继续实际用途验证。该结论不是全局T、默认启用或完整Thinking质量验收。

### Scope and Frozen Identity

`agent/eval/judge.py:348-350`先构造只解析旧global flag的LLMConfig，再仅在该judge自己的配置上将用途true置为有效compat=true；用途false不会清除已经开启的global值，因而实现设计的OR。新flag在models/core/agent/scripts业务扫描中仅出现在judge构造和`control_call_options.py:12`，没有加入通用工厂或普通配置默认。两flag默认false，非本地判断仍在`llm_models.py:102-128`。

同一构造快照决定`:355-357`的实际compat:cap缓存标签和`:369-370`的工厂参数/J绑定；没有按flag来源创建伪不同策略，也没有更改prompt、parser、声明集合、None、SDK重试、超时或batch。构造后环境变化不会改变lazy创建时传入的显式配置；J绑定仍使用保存值。显式judge model_name在HTTP上为所选qwen3:14b，已经验证并非只改变缓存标签。

### HTTP Regression Evidence

| Boundary | Read evidence | Decision and limit |
|---|---|---|
| global与judge-only等价 | `test_judge_budget_policy.py:305-315`分别global=true/scope=false与global=false/scope=true，独立cache，经真实SDK序列化后比较完整HTTP body相等 | 直接相等证据覆盖sync、J=true；J=false两条binder分支均不添加任何options，async共用同一冻结config/模型序列化，结合既有sync/async回归可闭合本次两行scope变化。未夸称新增等价测试已遍历所有入口/全部NLI内容 |
| 原实例冻结、本地/非本地、明确模型名 | `:272-302`对sync/async及本地/外部四组合，先构造scope/J=true再翻env，然后真正发HTTP | 本地judge仍为max_tokens4096+none；外部保留旧字段且无none；普通get模型保留旧字段；明确model_name到达请求 |
| 同进程用途隔离 | `test_factory_budget_e2e.py:23-32,105-141`在scope仍true/global=false时先经API JSON/SSE生成，再直接judge；恢复真实get/custom工厂，拦截实际序列化HTTP | 第一条生成请求仅旧max_completion_tokens，第二条judge仅max_tokens；生成正文仍有原数值/引用、PII清理及grounding=None/judged0。这里是mock HTTP回归，不冒称真实Ollama QA已执行 |
| 原cache策略语义 | `test_judge_budget_policy.py:247-269`将用途flag加入原策略切换回归；原8→4096→4096同步/异步回归继续保留 | 变化后同prompt需新HTTP，重复同配置才复用；没有改变未知存储或把未知转false |
| 隔离运行选项 | `control_call_options.py:3-23`新增参数，policy_environment对缺省项显式false | 未要求开启用途的Fast等实验不会继承该用途flag；QA可明确开启，与v2一致 |

普通create_custom_llm本身仍只读传入config及旧global开关，未读取新用途flag；因此不是把所有custom调用变成judge。新增同进程API实证主要覆盖普通get调用，custom的非judge隔离由该源码边界及原两工厂回归支撑，不伪报一条没有执行的特定测试。

### Red/Green Record and QA Boundary

独立读取保存日志：`judge-scope-red.log`为6 failed/39 passed；`judge-scope-green.log`误指定不存在的test_judge.py，明确no tests ran；`judge-scope-green-final.log`为2 failed/48 passed，两条E2E仍使用client fixture替换的create_custom_llm；当前E2E`:12,32`保存并恢复真实工厂，`judge-scope-green-verified.log`为84 passed in 3.90s。没有把未执行当绿，也不把不同测试集合称为同一分母的逐项红绿。完整矩阵、修复commit与tracking最终闭环仍由主流程完成。

再次核对QA v2与v1：原3题/19原文逐项相同；36请求/12场景/轮次顺序/12短预热/工具配对/完整声明与coverage门槛保持。两臂global=false、scope=true且只J不同；wire_budget_field、reasoning_boundary、arm名和metrics归因均已同步。实际QA必须逐调用确认非judge仍用旧预算，不从本次mock HTTP回归推断所有真实用途已被观测。配置c4仍最多3个不同题并发。

NLI真假与rationale争议已独立记录：本defender的T36审核保留30通过和6预算空正文unknown，三条TJ支持关系用词诊断不改原预期或提示；critic严格读法与主裁处置并列保留。本次scope回归支持复用同judge载荷的NLI结论，但不能把NLI缓存当QA核验，也不能跳过QA正文/工具/引用/覆盖逐项门槛。全局T的真实intent截断限制继续成立；源码默认关闭和未验证离线judge范围不变。

## QA Transport Observation Design Review

**Review date**: 2026-10-25。只读design:60-66、原QA v2及现有`acceptance_runtime.py:304-318`、`model_profile.py:42-74`输入采样；未运行测试/模型。QA36尚未执行。现有采样只写kind/payload，无法提供原协议已要求的provider finish/usage与截断响应，因此临时透传采样属于原观测落实，有直接依据。

**Decision**: 无新增Critical/High设计阻断，可在tests/integration内准备临时控制器/包装和本地MockTransport验证后用于两臂。只改变自己启动的隔离runtime入口，仍调用原main及原上传/预热/会话/工具图；36 QA、12 warmup、参数、缓存、顺序、SDK重试、解析器、声明与发布检查均不变。这里批准的是观测设计，未审未完成的采样器实现，也未宣称QA已通过。

### Required Behavior Boundaries

- 请求采样与响应采样应使用同一已有请求/trace或预算身份及物理attempt关联；purpose在send入口快照。c4与内部并行judge会使响应完成顺序不同于发送顺序，不能按两份日志行序zip，也不能在流close时读取已经切换/结束的当前operation。无法判定用途必须unknown，不能按响应内容猜为judge或generation。这是原逐QA/逐用途观测的落实，不新增生产shared_state或API。
- 原始流每块及时原样yield，不先完整读取、重新分块、decode/re-encode后替换或消费两遍；副本只用于记录。保留response状态/元数据及底层close/aclose语义。异常、取消、提前关闭和原SDK重试仍走原调用路径；采样失败不能创造成功响应、吞掉原异常或触发额外模型请求。
- completed只能表示完整观察到传输终点；提前close/取消/异常是partial并保留已有字节和等待。EOF、HTTP200不等于模型finish=stop，不能从缺正文猜出支持false。usage、finish_reason、provider duration未返回则null/unknown，不能额外打开stream_options、换协议或修改参数来迫使提供方返回指标。
- 非流JSON读取已有body；流SSE要保留中间chunk、最终usage/finish和非JSON/错误内容。MockTransport验证需覆盖sync/async、JSON/分块SSE、原字节顺序（含跨字节边界的文本）、异常/提前close和非目标URL不采样；解析日志不得改变提供给SDK的响应。wrapper只处理限定loopback路径，不记录headers/密钥。
- 两臂使用相同采样器及冻结源码；这表示共同观测方法，不保证输出字节量不同的两臂拥有相同落盘开销。QA总体时延按观测条件报告，保留采样开始/结束及失败，不能称为无采样生产极限或把raw首token当首受检正文。无需增加模型来估计这一成本。
- 临时实现、命令及本地验证证据随原始响应归档后再删除临时文件，保证解释测量可追溯；不把它变成永久生产机制。新增E等未测因素仍由policy_environment显式关闭，QA v2的global=false、judge-only=true及唯一J差异不变。

上述是透传与归属的直接实现不变量，不是新增泛化防御清单。采样通过本地验证后仍需独立核对实际QA用途字段、全36槽位、原工具配对/语义/引用/unknown/coverage门槛；全局T和离线judge的未获资格边界继续保持。

## QA Transport Observation Implementation Review

**Review date**: 2026-10-25。只读 `tests/integration/{qa_transport_probe,run_thinking_qa_probe,test_qa_transport_probe}.py`、QA v2、原 runner/runtime 及保存日志；没有运行测试/模型或修改源码。原36 QA已启动，运行中源码冻结。本节只审观测实现，不预判任何QA质量、覆盖或性能通过。

**Decision**: 当前两份临时probe与已批准的观测设计一致，未发现新增Critical/High实施阻断。`qa-observation-green-verified.log`实际为10 passed in 1.68s；此为已保存MockTransport结果，不是真实36 QA通过证据。准备失败计时的原runner边界须按下述口径处理，不能沿原0值声称零成本。

### Payload, Stream and Correlation

`qa_transport_probe.py:17-29`仅选择loopback的指定路径，在send入口保存purpose、当前请求预算起点、独立物理attempt ID、请求JSON与开始时刻。普通模式选择 `/v1/chat/completions`，控制器的显式native模式选择 `/api/chat`；没有读取headers或修改请求、模型参数、stream选项及重试。`120-142`只调用原send一次，原请求异常记录后原样抛回。

`56-102`逐块复制原bytes并立即yield原块，不先拼齐流、不二次消费、不decode后替换SDK输入。EOF记录完整传输；提前close/aclose、读错误及取消记录partial，底层关闭仍执行。`37-54`只在结束时将副本拼接成日志文本，并以单条记录锁保护落盘；OSError不会变成模型重试。`104-118`对已消费的非流响应使用已有content，其他情况包裹原stream，返回同一response。complete_body仅表示传输观察完整，不能替代模型finish_reason或质量成功。

`test_qa_transport_probe.py:54-107`保存sync/async SSE的立即首块、完整流、提前关闭及ReadError/CancelledError回归；`109-137`保存sync/async JSON内容、finish/usage载荷及非目标URL/headers排除。`140-175`用Event明确制造第二响应先完成，核对purpose、预算起点与各自body，因而不能按两份日志行序zip。`178-191`保存native HTTP500正文及状态，原raise_for_status仍失败。没有把这些ASCII fixture夸称成所有编码/传输异常的穷举；跨字节文本在实现中先join原bytes再解码，原调用方始终接收未改的bytes。

### Controller and Frozen QA Boundary

`run_thinking_qa_probe.py:17-30`在原public input capture安装后附加响应观察，随后调用原acceptance_runtime.main；`41-48`仅替换自己启动的确切runtime命令前缀，其他参数和环境继续原runner。`54-79`按QA v2的12场景顺序逐场景调用原run_acceptance，3题、19份文档、每题新会话、每场景新进程/存储及240秒客户端超时保持。所有独立flags显式false，只有两臂共同judge用途预算true，TjJ另加judge-none；E、C、typed、global预算等因素未混入。

原runner继续逐份入库并等待cleanup identity后做相同16token native warmup，再开始QA计时。控制器 `:52`对既有warmup旁路观察，不新增预热或模型请求。QA协议的36个用户请求、12个warmup及全部SDK物理重试仍各自计数；配置c4仍只有3个不同问题，不能报告实际四并发。真实用途和wire参数最终仍必须逐记录核对，purpose缺失为unknown，不从回答内容猜用途。

### Measurement Limits and Preparation Failure

已直接核对 `scripts/run_acceptance.py:315-328`：准备阶段异常的既有占位Sample仍含0耗时，quality_pass为None。主流程已接受保留原始值为legacy_raw、将未执行槽的主计时/语义标为null/unknown，并排除计时分位数；不得改写正在运行的原结果或补成功样本。这是本次观察到的既有表示问题，聚合落实仍待最终36槽核验，不能称原runner已经满足未执行None合同。

`headers_received_ms`在普通非流调用中记录的是原send返回时刻；原send可能已读完body，因此此额外字段不能用于声明纯响应头延迟或TTFT。provider finish/usage应从已捕获body读取，缺失保持unknown；原首受检正文仍取应用发布记录。两臂同样采样只保证观测方法相同，不保证响应大小不同带来相同I/O成本；结果按有采样的条件报告，不能冒称无采样生产极限。

观测源码、mock日志及原始输入/响应应随实验归档后再删除临时脚本。全局T的intent截断、离线judge未获资格、源码默认off及第3/4步待完整质量与混合负载的边界均保持。

### Critic F-03 — Five-step Adjudication

1. **Fact**: 已读critic `review/critic.md:269-281`并独立核对runner `:315-328`；准备异常确实构造带0耗时的unmeasured占位，而QA v2要求未执行None。不是将真实请求的失败耗时与缺测混为一谈。
2. **Trigger**: 入库或原生预热失败发生在用户QA开始前即可触发；上一轮开发已有native HTTP500，故是实际可达的冷路径。若直接对raw slot.latency汇总，0会污染全槽耗时分位数。
3. **Cost versus impact**: 接受Medium。问题会误导观测和性能归因，但不改生产答案或热路径分数；在聚合层区分是否开始测量是低成本修复，不需要重跑模型或中途改源码。
4. **Scope**: 属本QA既定未执行/unknown计时合同，不能用“benchmark旧代码”排除；也不扩成通用日志或持久化改造。
5. **Alternative**: 接受冻结后聚合替代：仅准备失败且cache=unmeasured的未执行槽主计时/质量为null，原0完整保留legacy_raw，全部槽位仍在分母；已实际发起后超时/HTTP错误等保留真实elapsed。native状态/body单列，0占位不进入实测分位数。当前状态为 **accepted alternative / aggregation and data verification pending**；未把尚未实现的数据处置标closed，也不要求中断当前QA。

## Interrupted QA Infrastructure Boundary

**Review date**: 2026-10-25。只读`/tmp/rag-readiness-20261025/{ollama-gpu-failure.log,thinking-qa-v2.log,thinking-qa-v2-interruption-ledger.json}`，未运行模型、测试、GPU探测或服务恢复命令。

GPU日志在19:51仍显示33/33层GPU，19:56:12出现CUDA unknown error及runner exit status 2；20:15:56明确CUDA初始化失败，随后20:15:57为0/33层GPU、权重/KV/计算图均在CPU。它证明本轮提供方基础设施失常及后续执行环境变化，不证明judge-none导致故障，也不足以将最初每个超时请求都精确归为CPU运行。不能仅凭“driver version is insufficient”的错误文字就断言需要升级驱动；WSL NVML与Windows状态的进一步诊断及重启授权由主流程处理，本defender没有独立执行那些诊断。

完整ledger实际有36个索引：3个`completed_with_request_budget_failure`（Tj/r1/c1，观察耗时约180166.8、180090.0、180056.2 ms），3个`interrupted_or_unexecuted`，30个`unexecuted`。前三条HTTP200返回服务预算终态、没有来源/成功grounding，不是完成了所问知识回答；真实等待与intent操作记录必须保留。中断3槽不能当作已证明零物理调用，后续以原捕获记录说明已发生尝试；另30槽明确未执行。后二类主elapsed/quality当前为null，未补0秒或成功样本。

因此本轮没有有效、完整的Tj/TjJ质量/性能对照，也不授予在线Thinking资格。服务预算终态的原first_checked_body字段仅描述终态消息可发布时刻，不能混入“成功且完整核验的知识答案”分位数。保存所有槽和原失败，实际发生的调用/超时/取消与尚未发生的调用分开，不把不可用转成语义false或0分。

这次故障不回写此前已完成的NLI或Fast实验裁决，也不拿NLI结果填补QA缺项。真实GPU环境恢复后如重试，须另命名保留本轮ledger、原响应及硬件变化，不把新结果替换当前失败；恢复与后续模型运行由主流程授权处理。F-03的准备失败0值聚合回归仍pending，本次ledger保留了未知边界但不是native500三槽数据回归的替代证据。

## Stream Arrival Observation — Design Review

**Review date**: 2026-10-25。独立审阅`design.md:70-76`后准入，再复核下节实现；本修订仍为临时测量，不改生产发布、模型调用或请求参数。没有新增Critical/High设计阻断，可在既有MockTransport合同中做最小红绿。

用既有send起点的单调时钟记录每个实际消费到的chunk，长度/累计offset均针对原始bytes。元数据只作轻量内存追加，随原finish落盘；不得先读后续块、重新分片或每块同步落盘后再yield。它增加按chunk数线性的少量观测内存与CPU成本，两臂采用同一修订，但不能声称字节量不同的两臂有相同绝对观测开销。

后续重放应先按真实SSE帧与JSON正文解码，将段落所需最后字节对应到实际chunk边界；只有完整事件/字符已经到达时才有该段的可用到达上界。byte offset不能直接当解码字符下标；同一chunk内各token无可识别先后时刻，不插值或按字符均摊。SDK消费、缓冲及本地调度可能使这个观察时刻晚于网络/提供方产生时间，故它是本观察点的上界，既不是模型内部排队，也不是用户已收到的正文时间。

取消/异常/提前关闭只保留已观察部分，未到达的事件和段落为unknown；非流响应没有token/chunk到达序列，不由整包接收伪造首token。已有EOF、DONE、finish及语义成功的区别不变。当前段落仍须经过原引用/条件/否定与整答语义审核，时间上界不能授予第4步发布资格，也不能替代第3步实际混合负载profiling。

该修订须在新E2首个实际请求前记入manifest，旧实验只有body而无chunk时序者不能回填或估算为真实记录。没有要求额外模型、通用观测框架或改变既有预算、重试和发布行为。

## Stream Arrival Observation — Implementation Recheck

只读`tests/integration/qa_transport_probe.py:31-68,74-107,118-132`、对应mock用例及保存红绿。`Recorder.stream_chunk`保存原part、以`len(part)`累加byte offset，并以原started_monotonic计算elapsed；sync/async读到一块后调用它，随后yield同一part。没有读取下一块、等待、decode/re-encode SDK输入或新增send。arrivals与chunks均属于当前Recorder，随既有finish记录在同一attempt中；同步锁与文件写入仍只在结束处。

已有非流已消费response分支只保存完整content，`chunk_arrivals=[]`；取消/读异常/提前close通过原finish保留目前列表，原异常及关闭委托未变。body仍按原方式在保存时拼接，计时元数据不是重建或改写响应的来源。对中断造成的不完整UTF-8/SSE末尾，后续重放应保持不完整/unknown，不从日志中的替代字符推断未到达段落。

`test_qa_transport_probe.py:78-140`的sync/async正常、partial与ReadError/CancelledError用例检查首块立即可取、已到达块数、各块byte长度之和、最终byte offset及elapsed界限。fixture含“甲”的UTF-8字节，明确总bytes长度大于字符数；JSON用例检查空arrivals。原反序purpose/请求身份、native500及准备失败保留用例继续保留。保存`stream-arrival-red-verified.log`为8 failed/3 passed，`stream-arrival-green.log`为11 passed/1.79s。本defender没有执行模型、GPU、pytest或重跑全矩阵。

**Decision**: 实施符合已准入的最小观测设计，标implemented/targeted verified，未见新增Critical/High。它只提供未来真实输出重放所需的观测数据，未证明潜在首段收益、语义可发布或任何线上资格；没有把此前GPU中止QA补成成功。临时脚本仍须随原始测量归档后清理，F-03旧QA准备失败零占位的最终聚合验证也不由这项chunk回归代替。
