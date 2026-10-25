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
