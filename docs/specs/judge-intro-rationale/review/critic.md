# Critic Review — Judge Intro Rationale (P4)

**Review date**: 2026-10-29  
**Scope**: requirements REQ-001–004、design、tasks；独立审阅，未以defender结论替代判断。  
**Mode**: 完整critic，核对在线grounding/LLM judge降级、Prompt单源与原提示注入边界。本轮是设计评审，不是实现或真实质量验收。

## Verdict

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- **可进入红绿实现。** 当前没有必须修订的设计finding；192槽实验及后续QA36仍待实施复核、冻结和真实全文验收。默认关闭和第3/4步资格均未改变。

## Findings

无新增finding。此结论不表示新增提示已能消除模型错误；设计给出了可检验的局部假设和保留失败的对照方法，实际效果必须由既定实验决定。

**praise (non-blocking)**：修复针对“声明没有详情”与“资料没有信息”的具体混淆，保留原声明及核验分母；不通过删除引言、指定布尔值或改写返回理由制造改善。四个同上下文事实正负控保留了错误数字、错误否定和无依据属性的拒绝边界。

## Evidence and Method

已直接读取 `data/eval/readiness-recovery-20261025/thinking-source-mapping-qa-v1-20261029/r1-TjJ-c4/thinking-c4/model-http-responses.jsonl:15` 的完整实际HTTP输入和输出。请求包含岚桥技术记录与维护补充：型号LQ-6、校准180天、通电端子禁令及操作顺序均在场。声明只是“根据提供的上下文信息，岚桥采集器 LQ-6 的相关信息如下：”；返回的false本身属于原引言允许范围，但理由声称没有该对象的任何具体信息，与输入直接冲突。HTTP 200、stop、合法JSON和4/4 coverage均不能证明该理由正确。

P4在P1末尾明确上述语义区别，并要求引言内真实断言继续按证据核查。它没有把“如下”设为豁免关键词：原P1对数字、主体、条件和来源的要求保留，REQ-002也要求核查事实。新actual的目标是消除无据理由，不是固定supported=true或false。原27中的既有引言也必须按完整理由审计，不能只处理新actual。

研究依据已独立查看。[FActScore论文](https://aclanthology.org/2023.emnlp-main.741/)以受来源支持的原子事实为评价对象；[作者实现](https://github.com/shmsw25/FActScore/blob/main/factscore/atomic_facts.py)确有部分引导句对应空事实的分支，并使用模型抽取事实。这里可借鉴语义区分，但本方案没有复制其过滤和额外调用，也没有把该研究当作本地Qwen提示有效的证明。

## Contract Checks

| Boundary | Independent assessment |
|---|---|
| Prompt and applicability | `core/prompts/domain_profile.py:152` 是当前P1来源；计划仅追加该可选模板。`agent/eval/judge.py:367` 仍以原默认关闭flag及本地Ollama条件启用，外部API、关闭路径和批量路径不受本候选控制。 |
| Sync/async and calls | `judge.py:591`、`:609` 共用同一构造方法，单次请求仍各调用一次现有judge接口；无重写重试、第三方judge或新分类器。SDK既有重试应如实计数，不能等同于一个逻辑槽。 |
| Unknown and counting | 不改split_claims、max_claims、mapping适用范围、schema或解析；缺模板、调用失败、熔断、无法解析仍走原None路径。计数和覆盖不得因引言改为已支持或从分母移除。已计划永久None/覆盖及关闭路径回归。 |
| Cache and state | 完整新prompt进入原缓存key；当前同步/异步均按prompt取缓存。无新增shared_state键、请求级单例状态、持久化或并发控制；实验仍需沿既有隔离进程/缓存方法复测实际模型。 |
| Untrusted evidence | 原资料/声明分隔和忽略内部指令要求位于公共构造方法，P4是分隔外可信规则；没有执行证据指令或改变输出格式权力。其他CORS、Admin、SSRF、上传、PII和权限边界未触及，无新增STRIDE措施需求。 |
| Cost and rollback | 调用预算不增，追加输入token是确定成本；输出长度和耗时不因此获得不变保证，须按已要求的完整token/耗时实测。保留P1可回退，不能用局部通过开启默认配置。 |

## Validation Adjudication

32例由原27逐字对象、新actual及四个同上下文控制组成；后五例是已知缺陷的开发验证，不能称新留出。正确180天应支持，错误90天、否认实际存在的信息和具体无依据属性仍须拒绝并给出符合资料的理由；仅为引言的槽沿原规则允许任一布尔值，但完整理由必须真实。

P1/P4三轮共192逻辑槽、每臂96。沿原四个纯来源映射案例且没有重试/缓存时，预期每臂12个本地确定性槽与84个模型槽，合计24本地、168模型。严格JSON仅以实际模型响应为分母；本地规则raw/strict为N/A，不能按192个模型返回统计。原案例中26条事实加四条新事实使每臂事实槽为90，两个引言各三轮为6；引言仍计入全部质量审计。失败、None、冷首槽、重试和未执行均保留，不能以补跑或成功子集授予资格。

设计已要求P4全部96槽完整质量且逐项不退步，并分别检查标签、完整理由、严格格式和None；这能够避免只以bool或JSON通过掩盖本次缺陷。首调用前冻结协议应把这些既有要求具体化为实际32个对象、原P1与仅追加P4的payload、共同runtime/mapping配置和既有隔离/缓存安排；这属于执行原设计，不新增模型预检或门槛。

只有NLI合格后才运行原三题、c1/c4、三轮、两臂的36次QA。候选18/18需要完整正文、来源、工具配对、全部claim与理由及覆盖合格；三题的有效并发上限是3，不能当作真实四请求队列证据。原QA及旧Tj失败保持独立，不能跨轮拼接。后续独立新留出、同轮性能与第3/4步要求照原门槛执行。

本轮只读了设计、相关生产控制流、既有协议及保存的真实HTTP证据，并检索所引原始研究。**未运行测试、模型或业务函数，未改生产代码、原始结果或HEAD。** E6/E7及F-02不在本P4评审范围。
