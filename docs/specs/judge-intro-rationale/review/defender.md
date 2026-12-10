# Defender Review — Judge Intro Rationale (P4)

**Date**: 2026-10-29  
**Scope**: REQ-001–004、design、tasks、实际 QA HTTP 第 15 行、现有 judge/profile/cache 及原 NLI/QA 协议；先独立审阅，再复读 `review/critic.md`。  
**Verdict**: Critical 0、High 0、Medium 0、Low 0。当前设计可进入红绿实现；192 槽与后续 QA36 的真实质量、成本及默认开启资格尚未取得。

## Independent Evidence

已直接读取 `data/eval/readiness-recovery-20261025/thinking-source-mapping-qa-v1-20261029/r1-TjJ-c4/thinking-c4/model-http-responses.jsonl:15` 的完整请求和返回，attempt 为 `309148d2e6814e17a39807126a02ece1`。同一 payload 内明确存在岚桥 LQ-6 的型号、180 天校准和接线端子禁令；claim 只说“根据提供的上下文信息，岚桥采集器 LQ-6 的相关信息如下：”。返回理由却称没有该对象的任何具体信息，与输入直接冲突。

该槽 `supported=false`、HTTP 200、stop 及合法 JSON 均原样保留；问题是理由失实，不是布尔值必须翻为 true。原非命题规则允许任一可解析 bool，但不允许未知或无据理由。4/4 coverage 或自动分不能覆盖这项完整质量失败。

P4 在 P1 末尾区分“声明没有给出属性”与“资料没有信息”，同时明确引导语内的数字、属性、否定及来源事实仍须核查。这是针对已观察混淆的局部假设，不是按“如下”关键词豁免标题。它既不删除原 claim，也不把包含错误 90 天或无依据属性的句子强制判为支持；原事实要求继续适用。

## Contract Assessment

| Boundary | Independent assessment |
|---|---|
| Applicability | `core/prompts/domain_profile.py:152` 为当前 P1 单一来源；计划仅追加该文本。`agent/eval/judge.py:367` 仍由原默认关闭 flag 和本地 Ollama 条件控制，批量与外部路径不改。 |
| Prompt and calls | `judge.py:548` 的公共构造方法保留原资料/声明分隔；同步 `:591` 和异步 `:609` 仍沿各自的一次调用路径。没有新增分类器、模型复判或返回理由后处理。 |
| Cache and failure | 完整 prompt 用于原缓存键（`:237`、`:431`、`:468`），追加规则自然区分 P1/P4。模板失败、调用失败或解析不可用仍返回 None；不为引导语改判 false/true 或补 0。 |
| Claims and receipts | split、max_claims、source mapping、schema、解析及全部分母保持。确定性来源核对与模型理由分别观察，不把无 HTTP 的本地结果计为模型格式成功。 |
| Cost | `design.md:16` 已明确只有新增输入 token 是静态可知成本；输出 token、重试及时延仍需实测。预定逻辑调用数不增，不等于实际重试或理由长度必然不变。 |

没有新 shared_state、持久化或权限边界，不需要为本提示变更新增防御框架。单元/真实 transport mock 能证明实际提示、schema、预算、None 与调用契约；不能用 mock 的正确理由证明模型质量，后者由既定真实对照承担。

## Critic Adjudication

| Finding | Severity | Decision | Evidence |
|---|---|---|---|
| 无新增 finding | — | 与独立结论一致，无需设计替代或额外门槛 | 已复读 critic 全文，并独立核对实际 raw、P1 公共构造/缓存路径及实验分母。 |

本结论不是根据 critic 的判断直接接受。原实际输入足以证明理由错误；新方案没有要求固定标签或改变输入事实，控制组保留可能的误放行路径；成本与适用范围也可在原设施内验证。因此未发现需要扩大实现或阻止红绿实现的设计问题。

## Validation Scope

原 27 个 case 对象逐字复用，加实际引导语和四个同上下文事实正负控，是相称的最小扩展。两个不同引导语都要完整审计；正确 180 天、错误 90 天、否认实际存在的信息及无依据对象属性不能因表面形式类似引导语而免检。新 actual 的 claim/context 从原 HTTP 分隔中逐字提取，旧 raw 不覆盖；P1 基线文本也须冻结，不能随生产 P4 更新。

32×2×3 为 **192 个逻辑槽**。两臂都使用相同 mapping，沿原四个纯来源案例，无重试且实际未命中缓存时，预期每臂为 12 本地＋84 模型，总计 24 本地＋168 模型，仍以真实执行记录为准。P4 全部 96 槽包含 90 事实和 6 非命题引导语；后者仍要求可用 bool 与完整真实理由。严格 JSON 资格只针对实际 84 个模型返回，本地 raw/strict 记 N/A，不能写成 96/96 模型格式合格。失败、None、冷首槽、重试及未执行保留，不能按成功子集或补跑拼接授予资格。

三轮顺序和原隔离进程/缓存方式足以检验本提示差异，无需加第三方 judge 或额外真实预检。所有标签、完整理由、格式及耗时分账仍需在首调用协议冻结；当前设计通过不代表 192 已执行或 P4 已有效。

NLI 合格后再做原三题、两臂、c1/c4、三轮的 36 次 QA，只改变 P4 模板，候选须 18/18 完整且逐项不退步。正文、来源、工具配对、全部 claims/理由、raw_score 与 coverage 都要保留；只修好本次引导语不足以使整槽通过。三题最多形成三个同时请求，不把 c4 配置当实际四请求证据。旧 Tj、旧 QA36 失败及本轮结果保持独立。

后续独立新留出仍待开发资格后编制和冻结；已公开的反例不再是盲测。延迟用既定线性分位方法，模型区间及客户端等待不能直接解释为纯推理或排队；本次追加规则是否增加理由长度和等待须如实报告。默认及第3/4步仍遵原完整质量、性能和后续实验资格。

## Research and Limits

已核对 [FActScore 论文](https://aclanthology.org/2023.emnlp-main.741/)和[作者实现](https://github.com/shmsw25/FActScore/blob/main/factscore/atomic_facts.py)：其评价对象是原子事实，实现确有部分引导句对应空事实的处理，并另用模型抽取事实。P4 只借鉴语义区分，保留本仓库全部声明与预算；这些来源不证明该提示对当前本地模型有效，也不授权复制过滤或新增模型调用。

本次只读文档、源码、已有真实 HTTP 和所引原始研究，并写本报告；未运行测试、模型或业务 helper，未改业务、原始结果或 HEAD。E6/E7 与 F-02 不属于本评审，亦未因 P4 获得实施闭环资格。
