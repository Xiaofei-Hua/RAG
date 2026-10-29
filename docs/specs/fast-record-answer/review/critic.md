# Design Critic — Fast Record Answer

**Date**: 2026-10-29  
**Scope**: 当前ignored草稿requirements/design/tasks，E6窄规则修复、E7紧凑证据答复及54/168分阶段验证设计。  
**Mode**: 独立critic；阅读当前comparison/planner/coverage、language、numeric和Fast prompt实际代码及相关既有测试；核对本轮完整比较156槽、原始c1成本数据与研究来源。没有运行测试、模型、检索或生产helper，没有改业务、HEAD、raw或tracked文档。本文件是唯一设计评审写入。

## Decision

**设计准入通过，当前无剩余Critical或High阻断。** 初审提出1项Medium实验口径歧义F-01；主线已接受并在当前design明确统计字段、分母、分位方法和缺测处理，复读后该项已解决。最终未解决finding：Critical 0、High 0、Medium 0、Low 0。

可在当前QA36冻结运行结束后，将最终三段式及独立评审归档到既定docs/specs，再进入红绿实现。此处不授真实54诊断、168开发效果、后续正式质量/性能、默认开启或第3/4步资格；实施与首调用协议仍按已写任务核对。

`praise (non-blocking)`：E6恢复已召回资料的正确归属，E7单独检验减少重复输出，二者有可区分的对照臂；没有用删条件、删失败或改成提前发布来换取更短等待。

## Findings and Resolution

### F-01 — Diagnostic Performance Selection Was Ambiguous

| Field | Review |
|---|---|
| id | F-01 |
| severity | Medium；影响实验选择可解释性，触发条件为54诊断后的候选裁决，不是生产热路径风险。 |
| location | design.md，Validation Plan的诊断“不恶化”段；当前约第31行。 |
| symptom | 初稿只说E7相对E6首受检正文与生成墙钟不恶化，未明确字段、总和/中位/分位/逐槽口径及没有生成时的分母。 |
| impact | 同一组结果可能因事后选择统计量而得出不同准入结论，无法稳定归因紧凑提示的实际收益。 |
| root_cause | 性能方向已确定，但诊断选择规则尚未落成可在首调用前冻结的唯一口径。 |
| recommendation | 在原“不恶化”要求内明确测量字段、完整分母和统计量；缺测保持None，不以成功子集或0填充选候选。正式同轮9F的≤+10%门槛不变。 |
| verification | 复读修订design：先要求E6/E7各18/18完整质量、全部18槽完成单次生成且测量齐全；client ttft_ms与唯一generate span的end-start分别按全部18槽求线性P50/P95，四个未舍入E7/E6比值均≤1.0；缺测不确定、E5的0→1单列。无新测试或模型调用。 |
| status | accepted and resolved in design；不再阻断设计准入。 |

该澄清没有降低质量或放宽正式性能要求。冻结协议和观察器须直接使用这些字段；client ttft不能在统计时换成server_ready或整个API latency。独立重算旧504的c1全部126槽，client ttft为9F P50/P95=1241.449/3509.306 ms、E5=1777.574/3746.483 ms，与研究笔记相符；服务端first_checked_body是另一组略小数值。区分字段本身具有实际意义。

## Algorithm Scope and Failure Semantics

当前_owned_attribute_clauses只有在完整主体已建立后才进入field-led延续分支；拟补硬件型号、固件版本、待机输入功率三个已复现字段并保持原赋值前缀，符合窄修复范围。不会在没有owner时从字段或文件名建立身份，也不改变主体匹配、最长已知主体优先、peer提及清除、陌生起句、归属“的”检查或长度/相关性阈值。实际类型比较入口由既有默认关闭RETRIEVAL_TYPED_COMPARISON_ENABLED控制；numeric与条件提示复用该helper，相关既有边界需由本轮既定负控一起回归。

版本主体已在正文标题明确出现，方案不需要从source猜设备或把版本当硬件型号；两类真实完整句序应作为红例，变换正常数值不应改变归属结论。设计已有对方、陌生主体、仅出现名称、不同版本和待机值不可替代输出值的负控，足以约束这次改动，不建议扩为通用归属解析器或新增广泛防御层。

明确未提供所问属性仍是可核对的缺项证据，不是所问值为0，也不是没有真实属性；流程可以在资料可靠且覆盖充分时回答已知值及无法比较。缺支持仍沿原unknown/None和weak路径。预计4次检索/0生成变为2次检索/1生成是路径和质量恢复，必须报告新增一次实际生成，不能单凭检索次数下降宣称总模型成本下降。

语言修复仅补how long加原有助动词，原According to处理、显式语言优先、冲突/引句屏蔽及不确定返回None保持。它直接覆盖已复现句法，不把ASCII比例作为语言决定依据，不新增语言模型。

数值规则只补内部数据标记不进入用户正文，继续使用原计算与绑定关系、原文条件和引用。Cobalt旧输出的定界符泄露作为呈现缺陷保留，不能因此事后改写它在旧504原语义判据下的分数；本轮约束也不得通过响应后补写、删除或伪造关系实现。

## Compact Prompt and Local Fallback

E7仅在evidence-led启用时选新DomainProfile规则；FAST_COMPACT_EVIDENCE_ENABLED默认false，单独开启无evidence-led时保持原输入。合并原文事实、直接答复和引用可以减少重复的双节内容，但“紧凑”仍须保留每项所问字段、完整关系、条件、版本、单位、建议/否定及缺项核对范围；不得以句数或少字代替语义效果。

保留比较guidance、numeric表达式、语言hint、query reread、实际kept编号及/no_think，E6/E7唯一因素是compact规则选择。新模板为空、非字符串或占位符不可用时局部选回旧evidence-led，不能落入_get_prompt外层整体回退而丢既有citation/语言/比较约束。当前设计已明确该边界，其golden及真实transport回归应按任务落实，而非增加新真实预检。

没有新shared_state键、缓存或持久化身份，没有额外模型或judge调用；原一次生成和完整检查后发布保持。局部函数状态不需要新增跨请求存储。关compact并重建对应对象即可恢复E6；原实验flags关闭时原提示逐字不变。

## Experimental Attribution and Cost

本轮原比较子集E5 78/78、9F 18/78已独立实审；这证明已取得部分比较能力收益，不能覆盖新留出退步或完整性能失败。旧c1全部126槽中9F实际生成111次、E5为120次，因此+43%左右中位等待的来源不能只凭总时延归为模型解码退步。E7减少双节重复是合理待验证假设，不是已有收益结论；同一完整输出检查仍须保留。

诊断6题覆盖两类owner失败、Sable语言、Cobalt数值呈现及原fact/multi_claim，3臂×3轮×6题=54用户请求，9个独立进程/存储及9次原16-token预热，规模与三个修复及一个compact因素相称。E5/E6区分修复前后，E6/E7只差compact；首调用前固定三轮顺序。54为用户请求数，不是固定模型HTTP数，旧E5 weak/0生成、SDK重试、准备失败及预热均另计。

历史E5必须使用原owner函数、原English regex和原numeric规则。numeric_comparison.py第7行静态导入_owned_attribute_clauses，单改原模块名可能让baseline仍使用新别名；修订design已明确在首次业务import前恢复或同步恢复该别名。原实际HTTP payload逐字复放加两个旧weak/0生成的进程内回归能验证此实验边界，不需要为此增加真实模型探针。原历史失败保留。

54诊断通过后，42题两轮E6/E7→E7/E6共168请求，每臂84，用完整全文质量选择候选；不能把已暴露42叫盲测。新12只有开发资格通过后再独立作者、独立评审及冻结；拟54题×2臂×2并发×3轮=648的最终计数是合理草案，仍须以最终数据和协议确认，不提前创建或试答。最终同期9F完整API原P50/P95≤+10%门槛未变，生成子集、全部原槽和0→1成本分开，缺测None。

client首受检正文等待与generate span墙钟只能说明观察到的区间，不能直接命名为纯推理或排队成本。后续第3/4步仍需其原混合负载/背压、取消公平性和完整段落重放依据，当前设计没有越过这些资格。

## Research and Handoff

独立核对[spaCy官方规则匹配说明](https://spacy.io/usage/rule-based-matching)：有限、清楚结构适合明确规则，规则和模型可以组合。这个适用前提与三字段窄修复一致；它不证明本项目的归属正确性或延迟收益，也不构成引入spaCy/训练新模型的理由。研究入口保留[Ines Montani主页](https://ines.io/)，本次无新依赖或外部运行服务。

当前三段式和已解决F-01足以进入归档及红绿实现。QA36运行期间仍只改ignored草稿；运行结束再归档最终设计并实施。稳定矩阵、独立实施评审、冻结实际54协议和真实完整质量/成本数据均按原任务完成，不因本设计准入提前启用默认或推进第3/4步。

## Supplemental Review — Explicit Firmware Version Conflict

**Date**: 2026-10-29。主线在编码前提供新的具体反例，本节补充并更新前述初审结论。仅静态推演现有控制流及拟新增分支，没有执行helper、测试或模型。

### F-02 — New Firmware Field Can Preserve a Conflicting Version Owner

| Field | Review |
|---|---|
| id | F-02 |
| severity | High；新规则可把另一明确固件版本的目标属性认作当前anchor的支持证据，直接影响比较事实归属。触发为新实验分支及明确结构化版本赋值，不是通用假设异常。 |
| location | design.md的Stage E6 field-led扩展；对应comparison.py的_owned_attribute_clauses主体建立、字段延续及mentions检查。 |
| symptom | 对正文“某盒V5.2配置记录。固件版本为V5.7。在连续输出模式下，同时输出通道数为10路。”，anchor=某盒V5.2、peer=某盒V5.7、attribute=同时输出通道数，若只放行固件版本字段，后续10路可继续归于V5.2。 |
| impact | V5.2的facet可能被错误记为具有实际支持，覆盖阶段不再返回未知，版本与数值关系污染；后续LLM可能识别冲突不能替这个确定性归属错误兜底。 |
| root_cause | 首句建立完整owner；新field-led允许固件版本赋值后保留owner；字段只含V5.7，没有完整peer“某盒V5.7”，故现有mentions不命中。随后“在…”与目标属性仍沿旧owner。原实现会在未认可的固件字段清owner，因此是本次扩展直接改变的行为。 |
| recommendation | 在这个新增固件版本字段分支内，当前owner等于anchor且anchor含唯一明确V版本时，若该直接赋值给出另一明确V版本，保守清owner并继续；不把owner转给peer，不从文件名重建主体，不扩为任意字段冲突解析。比较完整版本token，不能把V5.2当作V5.20前缀。 |
| verification | 静态路径可完整说明误归属；后续永久回归使用此完整句序，要求comparison_witness不支持、coverage仍为None。配同版本赋值正控、原无版本主体行为及既有完整peer/陌生主体切换负控。现阶段未运行这些测试。 |
| status | open — 需把该最小条件补入E6设计及负控后再关闭；不要求扩大解析器或增加真实模型诊断。 |

该反例与已批准“版本不同不能误支持”的负控直接对应。实际已暴露版本题所问属性也是同时输出通道数，不能用连续模式独立分句不含全部属性词来否定此路径：真正提供全部目标属性词的是后面的“同时输出通道数为10路”，其owner仍可能错误保留。

建议只增加上述明确版本不一致时的清除条件。同一版本应保留owner，仍由原字段/属性规则判断；没有完整主体时不由版本字段创建owner；明确另一版本也不自动赋给peer。字符串版本身份不作数值归一化或推断版本兼容。这里不提出硬件型号或其他未知字段的通用一致性检查。

**更新裁决：F-02修订前，E6的field-led设计仍有一个High阻断；E7紧凑答复方向及已解决F-01不受影响。** 若采用该局部替代并明确原负控，设计层面可恢复准入；实现后仍需实际红绿与独立实施复核，不能以本静态判断代替运行证据。E6/E7共同包含同一修复，旧E5继续冻结原owner函数与静态别名，三臂因子边界不变。

## F-02 Alternative Adjudication

**Date**: 2026-10-29。已独立复读最新requirements REQ-001、design的Stage E6与Validation Plan、tasks及review/tracking。**F-02状态更新为defended-with-alternative，仅设计层面；不是closed。** 当前无剩余设计准入阻断，可在既定冻结运行结束并归档三段式后进入红绿实现。

替代方案精确覆盖反例：仅当前owner==anchor且anchor有唯一明确V版本时，新增固件字段必须给出唯一完整的相同V版本才延续；不同、复合或无法确定的赋值清owner并continue。它阻止V5.7的后续10路继续归属V5.2，也不凭裸版本把owner转给peer。完整token按字符串身份及大小写归一比较，V5.2与V5.20不等，不引入float或版本兼容推断。

该保守处理限于新增固件字段和已有明确版本身份，未泛化其他字段、从文件名补主体或改变无显式版本主体的原延续路径。三段式仍保留原主体建立、peer/陌生主体、相关性阈值和None语义。它对本次新增版本边界是等价且更小的替代，不需要另加模型判断或扩展真实诊断规模。

永久回归已写入完整反例句序、同版本正控、V5.2/V5.20边界、不可确定字段、无显式版本主体及既有peer/陌生主体；witness不支持须传递为coverage=None，不能当0分。E6/E7共同采用同一规则，旧E5冻结原函数及静态别名，因子对照保持。

**实施仍待闭环**：本次只是文档和静态控制流复核，未发生业务修复、测试执行或真实54/168调用。后续必须按仓库要求补齐实现的四列闭环和永久红绿证据，再由独立实施评审决定是否可标closed；不得把此次defended-with-alternative当成实现通过。P4类型澄清不属于本字段修复，也未纳入本裁决。
