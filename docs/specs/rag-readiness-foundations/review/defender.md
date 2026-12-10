# Defender Report — rag-readiness-foundations

**Review target**: `requirements.md` / `design.md` / `tasks.md` v1; critic report pending independent completion.
**Review date**: 2026-10-25.
**Scope**: Stage A/B design only. No model calls, tests, business-code changes, old-document edits, or new holdout creation were performed.

## Independent Decision

v1 的路线成立，但 Stage A 需先消除实体共现冒充实体—属性归属的可达歧义，再批准该阶段编码。Stage B 的一次生成、C/R/CR 消融、完整语义与引用门槛、提示冻结后独立留出均合理，可独立准备；正式样本与历史14A性能参照的统计口径仍需澄清。Stage C 明确尚未批准编码，本报告不授予 Thinking 策略或第3/4步上线资格。

认可的范围边界：复用已评分 reservoir，候选评分预算不提高；最终文档仍最多3份；相关性不可用保留 None；保留现有一次纠正和发布前检查；正文引用与完整关系分别审阅；所有优化默认关闭，旧失败保留。

## Decision Table

| ID | Severity | Decision | Evidence and reason | Required design change |
|---|---|---|---|---|
| D-01 | High | accepted; design revision required | `design.md:25-27` 允许正文含两实体即分别支持；`core/retrieval/coverage.py:28-40` 的 witness 是全文，`core/retrieval/selector.py:66-75` 只消费分数及 witness 留存，不能证明目标属性归属于该实体 | 把实体提及定义为必要条件；明确多实体/排除性提及歧义的保守处理及正负控 |
| D-02 | Medium | accepted; metric definition required | `design.md:50-52` 的新30题与历史14A旧18题不同，整体P50/P95不能直接承担旧收益仍成立的门槛 | 以当前同30题9F对照为门槛；历史14A仅比较共同旧18题，并标注历史条件和描述性限制 |

## D-01 — Mention is not Attribute Ownership

1. **Fact check**: `design.md:25` 定义实体匹配、该子查询分数及原文 witness，`:27` 允许同文确含双方即同时支持。当前 `mark_facet` 的 witness 是完整原文；`coverage.py:66-80` 只按分数阈值和全文保留统计覆盖，selector 无另一个归属判断。原文可追溯不能替代实体—属性对应。
2. **Reachable case**: 查询比较“甲设备与乙设备的额定压力”，候选正文为“甲设备额定压力12 MPa。兼容设备：乙设备。”且两次子查询均给足相关分数。两实体均真实出现，全文也保留，按v1可同时满足两方面，实际乙压力没有证据。排除性引用“此数值不适用于乙设备”也有同类问题。这是当前拟改边界，不是设想外部安全攻击。
3. **Cost versus impact**: 无需通用NER或辅助模型；可先对无法保守确定归属的多实体/排除性提及保留 None，并明确同文双方正例所需的独立归属 witness。代价是部分歧义比较保持 weak；影响是防止缺方被伪装成已覆盖并进入生成。属于热路径边界未闭合，按 critic 模板 §2 为 High。
4. **Scope**: 属 REQ-002 的正文归属/方面支持及 REQ-004 的不放宽 weak，不应推到无关后续任务。
5. **Equivalent mitigation**: 接受保守降级作为替代于完整语义归属算法，但必须在设计写清准入条件、歧义路径和回归案例。至少包括：双方同文各有独立目标属性的正例；仅兼容/列表/否定性提及另一方的负例；另一方明确未提供属性仍可作为缺口证据的正例。不得通过删掉这些输入或降低相关阈值闭合。

当前裁决：等待设计修订；尚未验证实现，不标 closed。

## D-02 — Comparable Performance Populations

1. **Fact check**: `design.md:50` 正式样本为旧18+新12，`:52` 同时要求相对旧14A收益仍成立。旧14A只含18题。
2. **Reachable case**: 新增题更短或更长，即可在各旧题延迟完全不变时改变整体分位数；缺方 weak→正常生成还改变实际生成子集。全体分位数直接相减不能解释成保持旧收益。
3. **Cost versus impact**: 不必新增14A模型实验。现有每样本记录足以提取共同旧18题，当前同30题9F对照仍提供有效性能门槛。
4. **Scope**: 属 REQ-007 的实测对照和成本分解口径。
5. **Equivalent mitigation**: 当前9F/候选按相同30题、同预算、同并发和轮次对照；历史14A仅在共同旧18题作描述性参照，注明运行时间/配置差异。旧弱回答0→1生成和整体/实际生成子集继续分开。

当前裁决：建议写明口径，不要求重跑历史模型。

## Critic Adjudication

待独立 critic 报告完成后，逐条读取原始证据并按五步树裁决；本节目前不表示认可或否认任何尚未收到的 finding。

## Honest Limits

- 相关性和文本 witness 是检索支持信号，不能代替最终回答的关系、限定、单位与引用人工审阅。
- 受控完整证据提示消融只隔离生成能力，不能替代端到端召回资格；新12题必须在候选冻结后生成并在正式阶段使用。
- 三轮单/四并发与新留出足以验证本次局部候选，不代表通用多实体、别名、所有语言或所有领域通过。
- v1的 Stage C 未具化；本报告不会把旧预算修复、单次raw响应或测试绿当作当前9B默认运行态验收。
- 没有新范围外缺陷需要转单；上述两项均留在本feature设计范围内处理。

## Critic Review and v2 Adjudication

已读取独立 `review/critic.md`，并核实v2正文。以下“设计缓解成立”不表示实现/真实验证已完成。

| ID | Severity | Decision | Verified design response |
|---|---|---|---|
| F-01 | High | accepted; design mitigation confirmed | `design.md:21` 先保留原分类，只在SEMANTIC/COMPARISON/EXACT且语法完整匹配时typed；`:70` 要求中英图表路线回归 |
| F-02 | Medium | accepted; design mitigation confirmed | 与D-02同一问题，不重复计数；`design.md:50-52` 使用同轮同30题9F门槛，旧14A仅作异时异语料历史参考 |
| F-03 | Medium | accepted; design mitigation confirmed | `design.md:50` 明确旧max_completion_tokens=4096且有效cap未证；`:72` 冻结19题、两遍顺序、152次、相同预热/原文顺序/manifest和tie-break，Stage C仍不获许可 |

### F-01 — Five-step Decision

1. **Fact**: `planner.py:154-166` 的VISUAL/GLOBAL_SUMMARY分类原先优先，`:284-295` 的VISUAL计划保留受配置控制的视觉能力。v1直接typed覆盖的事实成立。
2. **Trigger**: “比较图1和图2的峰值”和“Compare the peak values of chart A and chart B.”同时满足新比较语法及显式视觉标志，候选开启时可达。
3. **Cost**: 只需保留既有路由优先级并加中英planner回归，不必实现视觉比较新机制；修复成本低于检索模式退步影响。
4. **Scope**: 属共享planner热路径及本次typed入口边界。
5. **Alternative**: v2采用先分类、有限允许列表。EXACT仅完整比较匹配时转换，既保留带型号文本比较，又不抢占VISUAL/GLOBAL_SUMMARY/PROCEDURE。接受该最小缓解。

设计项可进入实施验证；回归未运行，不标实现closed。

### F-02 — Five-step Decision

事实、触发和低成本替代见D-02；critic额外指出新语料也会改变旧题检索干扰，这一点成立。因此即使提取共同旧18题也只能作历史描述，不能冒充同轮等价配对。v2完全移除了旧14A硬门槛，接受其设计缓解；不要求新增14A调用。

### F-03 — Five-step Decision

1. **Fact**: v1未冻结开发次数/顺序/逐题输入，且A/B正式候选引用了Stage C待定义的有效预算。
2. **Trigger**: 先旧cap选提示再改cap和先改cap再选提示均能按v1执行，可能选中不同候选；属于可复现性缺口。
3. **Cost**: 冻结manifest与运行协议属于必要实验设计，不增加在线调用。无须新增持久化设施。
4. **Scope**: 属REQ-007，且直接涉及Stage C编码授权边界。
5. **Alternative**: v2保留A/B现有预算请求身份，将预算修复隔离为以后单独评审的候选；开发固定19题×4臂×2遍，顺序F/C/R/CR及反序，每臂fresh、相同预热并保存原文顺序。接受。首次调用前仍必须实际落盘manifest；本次报告不宣称该文件已完成或已运行。

## Remaining Design Gate After v2

critic三项设计响应成立，D-02与F-02合并处理。D-01仍等待正文修改：仅把实体放在句首/标题位置还不够，若同文为“甲设备额定压力12 MPa。乙设备质量8 kg。”，乙的任意其他事实不能证明其压力方面。应要求同一归属witness包含目标共同属性或明确未提供该属性，歧义维持None。该要求无需通用NER；其支持语法和召回限制应明确，真实正负控应覆盖同文双方属性、另一方别的属性、明确缺属性三联场景。

## v3 Final Design Gate

已核对v3的 `design.md:21,25,74-82`，D-01的最小设计缺口已闭合，**允许 Stage A/B 进入红→绿实现**。本裁决只批准当前明确的文本两实体比较与单次提示候选；Stage C、第3/4步实现、默认推广均不在本次许可内。

D-01 五步复核：

1. 原事实与反例不变，未将共现误说成普适语义归属。
2. v3现在要求主体归属片段内具备共同属性或明示缺属性，例“甲压力12；乙质量8”不能再按设计给乙压力建立支持；兼容/引用/排除对象不建立乙的主语归属。原触发路径在设计中被切断。
3. 属性使用既有词法分词和有限英文单复数归一，不增加模型调用或通用NER工程。词法支持范围较窄的代价已经披露，不能靠放宽阈值抵消。
4. 变更直接服务REQ-002；原问题中的比较方向、单位换算和条件继续保留，由原问题驱动回答。字段范围可支持上下限提取，不把操作词强加成原文必须出现的词。
5. 接受v3的保守替代：主体/属性无法对应、分词不可用或异常均None/weak；原文witness包含所依赖标题，裁剪后仍重检；同文双方分别归属；0.35不变。三联正负控及兼容对象负例在`:82`明列。不能从允许沿用标题归属推导出任意第三方/无法判断的句子自动继承支持。

最终状态：D-01、F-01已完成设计修订核验；D-02/F-02及F-03设计口径已明确。实现、单元/E2E、真实候选池诊断、提示开发选择、新留出及正式多轮质量/性能证据全部pending，未将任何finding标为实现closed或运行verified。

留出纪律保持：先有当前提示/算法冻结，再独立生成12题；开发manifest和留出分离，首次调用前冻结物理输入与协议。仅能以实际通过的精确组合申请后续资格，不能用设计准入替代质量结果。

## Stage A/B Implementation Adjudication — v4

**Review date**: 2026-10-25. 本节独立读取当前实现、永久回归用例、critic实施报告和已保存日志；未运行测试或模型，未读取Fast盲留出，未修改业务代码。

**Decision**: 当前没有剩余已识别的Critical/High实施阻断，可冻结当前候选进入既定固定证据提示消融。下述修复已在工作树落地，相关红绿记录已核验；修复commit、最终测试矩阵和tracking四列仍须补齐，不能标作最终closed。新留出与正式多轮回答质量尚未完成，全部优化继续默认关闭，不授予第3/4步或默认9B运行态资格。

### Decision Table

| ID | Severity | Decision | Implementation evidence | Remaining condition |
|---|---|---|---|---|
| D-01 / F-04 | High | accepted; implemented; targeted regression verified from saved logs | `comparison.py:88-150` 最长主体优先、同句属性、非本peer拒绝、明确第三方所有格拒绝；保留本主体自身所有格；完整远山缺项原文恢复支持 | 修复commit、最终矩阵、正式质量验证；不重复计算同一归属修复链 |
| F-05 | High | accepted; implemented; targeted regression verified from saved logs | `workflow.py:379-386,488-495` 两入口typed子请求返回量均限幅200；主计划final_k不变 | 修复commit和最终矩阵 |
| F-01 | High | accepted; implementation confirmed | `planner.py:134-154` 保留既有分类，只允许SEMANTIC/COMPARISON/EXACT进入typed；图表/摘要回归保持原路线 | tracking关联最终提交/矩阵 |
| F-02 / D-02, F-03 | Medium | accepted; experiment constraints retained | 当前9F同题对照、历史14A描述性参考、A/B仍用旧预算身份；固定开发顺序与候选冻结边界未放宽 | 实际开发manifest、候选选择与正式实测 |

### D-01 / F-04 — Five-step Implementation Decision

1. **Fact**: 独立核验原实现确有两类可达归属问题。其一，已曝光的远山完整原文含“轻载效率”及“本记录没有提供满载效率”，旧字段续句规则会清除标题owner，真实初on已经召回原文却仍weak。其二，原主体遍历先匹配短名，Atlas/Atlas Pro及中文短长名可能把长名文档判成短名支持。critic的“甲规格。测试乙的额定压力……”也确实可沿用甲owner；属性词跨片段聚合会把不同条件下的字段拼成目标属性。它们均在当前比较归属边界内，不能以保守算法为由忽略。
2. **Trigger**: 前一问题直接出现在本轮已曝光旧开发语料，不是留出驱动的特例。后两类由高分检索文档进入mark_facet即可触发，分数达到0.35不能纠正主体归属。相应负例和短长名正负例已永久写入`test_attributed_attribute_witness`及最长主体回归。首次所有格修补又误拒“甲设备的额定压力”正例，独立复核及时指出，未用错误负判维持虚假安全。
3. **Cost versus impact**: 修复只调整既有词法归属判断，不新增模型、重排或NER调用。通用字段/本记录续句恢复已明确主体，最长匹配消除已知peer前缀冲突；同clause属性及其他peer/第三方所有格拒绝约束放宽后的边界。代价仍是保守规则对复杂表达可能保持None，符合既定设计。
4. **Scope**: 属REQ-002的实体—共同属性witness与REQ-004弱支持不升级；应在本轮修复，不移为无关任务。不改变原问题操作、单位条件、0.35阈值、原文裁剪复检或None语义。
5. **Alternative**: 接受当前有界替代。`comparison.py:139`的`before or subject is None`只豁免已识别主体紧接“的”的自身所有格，保留“甲参考丙”的第三方负例；属性只在当前clause匹配，标题仅提供owner。已核验`witness-v4-red-expanded.log`的7 failed→`witness-v4-green.log`84 passed，以及后续`possessive-red.log`的2 failed→`possessive-green.log`76 passed。各集合不同，不把这些数量相加当全矩阵通过。

裁决：D-01与F-04同一实施链的已识别问题已修复；不宣称通用语义归属证明，后续真实回答质量仍是独立门槛。

### F-05 — Five-step Implementation Decision

1. **Fact**: 合法final_k=200可产生rerank_k=400；初实现将内部rerank预算直接作为子请求返回量。标准Hybrid再次限幅，但不接收plan的legacy retriever可收到top_k=400，critic事实成立。
2. **Trigger**: typed开启、合法上限输入和legacy签名即可触发，永久`test_legacy_reservoir_return_limit_remains_bounded`直接捕获调用top_k；不是本轮final3才安全就能排除的不可达场景。
3. **Cost versus impact**: sync/async各在现有子计划构造处加相同限幅即可，不增加检索或评分调用。超出既定上界直接改变兼容路径成本，接受High修复。
4. **Scope**: 属本次将rerank reservoir暴露给最终selector的边界，不扩为通用预算设施。
5. **Alternative**: `min(200, plan.rerank_k)`同时约束子计划final_k/selection_k，保留candidate/rerank评分预算及主计划最终3份。实读`bound-red.log`1 failed、`bound-green.log`42 passed；两入口静态一致。接受实现，等待提交及最终矩阵关联。

### Other Implementation Boundaries

| Boundary | Independent assessment |
|---|---|
| Default and route | 三个新开关默认false；typed未抢占VISUAL/GLOBAL_SUMMARY/PROCEDURE。未改模型默认、生产环境或Stage C预算策略。 |
| Candidate reservoir | 子请求确实返回原先已评分的rerank池，最终selector仍最多3份；正常8/重试24预算未扩大。第4位正确另一方、低分、缺失分数、真实缺方及sync/async回归覆盖关键行为。filter原样传递。 |
| Witness and fallback | 原文witness保留；裁剪后重新核验；无法归属/词法异常走None及weak，不伪造0分或清洗后的证据。 |
| Prompt single source | `fast_mode.py:243-276`独立读取三个开关，从DomainProfile取规则；启用规则缺失、错误或渲染失败回原prompt。C追加system，R只在human重读问题一次；applied布尔仍只表示citation。 |
| Single generation | sync/async/stream三入口使用同一提示构造；相关单元与HTTP E2E检查一次生成、证据只出现一次及现有发布前检查。没有补写LLM调用。 |
| Test evidence | 保存的定向绿已读；`ab-path-recheck.log`为16 passed。`ab-full.log`仍是7 failed、2136 passed、6 skipped；首个失败为子进程找不到uv。不得用定向复跑将该旧日志重述成全绿，最终矩阵仍由主Agent完成。 |

### Real Retrieval Evidence and Qualification Limit

只读核验旧18题`/tmp/rag-readiness-20261025/{retrieval-off,retrieval-on,retrieval-v4-on}/retrievals.jsonl`：off可生成16/18，初on17/18，v4-on18/18；七条比较均为两个子检索。单位/条件题由off的8次降至2次，单方缺项由6次降至2次且保留远山明确未提供目标属性的原文；初on失败记录完整保留。英文题从原单次整题检索变成两次方面检索，其额外成本也必须进入端到端统计。

该证据仅表明旧题检索/覆盖状态改善；`should_generate=True`不是关系完整、单位换算正确或引用忠实的评分。后续仍按冻结152次提示开发和独立新留出正式协议审正文，不选择“相对最佳但仍失败”的候选推广。本次修订全部来自已有开发原文与独立通用边界复核，未读取或用盲留出调整实现。

## v5 Prompt Revision — Independent Design Gate

**Review date**: 2026-10-25. 只读审阅v5、`validation/contract-v2.txt`、两版开发manifest及152次真实回答，未运行模型/测试，未读取Fast盲留出。本节批准设计，不表示C2/CR2已通过质量验证。

**Decision**: 允许当前冻结C2/CR2进入红→绿及76次隔离开发实验。修订直接针对已观察的事实限定、比较关系和缺项范围失败，不包含题目实体、具体答案、文档编号或按case分支；不增加生成调用。旧152次四臂均存在真实失败，不能选择“最优失败”通过门槛。新文本仍默认关闭，须两遍各题全通过才能进入原正式协议。

### Observed Failure to General Rule

| Observed evidence | v5 response | Independent assessment |
|---|---|---|
| C/CR的`holdout_partial`把原“额定直流电压12 V”缩为“额定电压12 V”；本审阅88条中对应4条全局限定失败，原manual_required单独通过 | 保留完整参数名称以及直流/交流、额定/标称限定 | 直接修复原数值意义的丢失；这是通用参数类型，不是把该题答案写入提示 |
| 原C/CR单位/条件题正确列2700和2400，却只回答同工况不能判断，未完成题目要求的已记录数值大小关系 | 将记录值关系与同工况推断分开，先必要单位统一、分别给工况，再说明推断边界 | 与冻结必要项一致；保留不可比结论同时补齐可答关系，不把不同条件的数据误当共同工况 |
| F/C/R反序题有42/30及高低结论，但完全遗漏共同27摄氏度/60%条件；C单方缺值题遗漏230 V | 共同工况也需说明，缺方时仍保留已知数值的条件 | 这些数字不进入新提示；使用一般条件规则补漏，不放宽人工限定门槛 |
| C/CR范围重放题称“资料中仅包含夜航温控器的数据”，实际还有青岚和暮云资料 | 只解释相关资料缺项，禁止用排他措辞概括全部输入，不穷举无关来源 | 对应真实范围错误；不要求每次缺项回答罗列所有背景文档，也不将仅列相关核对范围自动判错 |

独立实读F/R反序题全文均无共同温湿度，C/CR有明确缺直流限定，因此“四臂均未资格通过”并非只转述其他reviewer结论。152次非比较逐样本报告在`/tmp/rag-readiness-20261025/prompt-defender-quality.json`：F22/22、R22/22、C20/22、CR20/22；这是11题子集，不等于整体候选通过。

### Protocol Review and D-03

初读v2开发manifest时，arms已为C/CR且两遍，但`generation_attempts`仍为152，selection也保留旧R/C/CR/F文字。按五步裁决为Medium、accepted：事实是配置自相矛盾；执行时可形成错误预期或选择范围；修复只需使元数据与既定19×2×2一致；属于REQ-007实验协议；无需扩大实验或增加新基线臂。已即时通知主Agent，随后再次读取确认改为76，selection明确仅C2/CR2各38样本全过、同轮P50与实际输入增量、最终C2优先；历史F只作描述。**D-03设计修订已核验，首调用前的该协议缺口已消除。**

其余协议逐项核验：

- 新旧manifest的19题原文、顺序和manual_required完全相同；只改变候选contract版本及两臂集合，不用新题选择候选。
- 两遍C/CR→CR/C、fresh进程、同16-token短预热、温度0、none和旧max_completion_tokens=4096保持；有效cap未证，不能带入另行实现的Stage C预算因子。
- 每样本仍一次生成；原citation/reread不改。C2与CR2的差别仍仅为重读因子，不能由本轮直接宣称相对历史F或C的同期速度因果收益。
- 必要事实、全局单位/参数/运行限定、正文引用与缺项范围分开记录，未知不通过；要求每臂两遍38/38，不挑选较好的一遍。
- 语言跟随保留为诊断，冻结题没有的英文全文门槛不在观察结果后新增。v2文本的语言承诺可以另记是否实现，不能用它替换原质量条件。
- 若C2/CR2全失败，保留全部失败并重新审设计；不得因成本已投入降低门槛。选定后才进入原30题、三轮c1/c4共360次正式对照；新12题仍未读/未调用，不承担开发选择。

### Remaining Qualification

没有新增Critical/High设计阻断。当前准入只涵盖冻结contract文本及既定实验，不批准上线、默认启用或第3/4步实现。永久golden/现有三入口回归、76次真实输出、独立逐样本质量、后续盲留出与正式多轮成本仍待实际完成；提示文字变长可能增加输入成本，必须由实测输入增量和首正文耗时记录判断，不能预宣称收益。

## v6 Minimal Reminder — Independent Design Gate

**Review date**: 2026-10-25. 独立核对`design.md:100-106`、53字`validation/contract-v3.txt`、`prompt-development-v3.json`及v1/v2已保存人工记录；未运行模型/测试，未读取盲留出，未修改生产prompt。

**Decision**: 允许当前冻结v3文本进入红→绿及同期R/CR3两遍76次开发实验，未发现新的Critical/High设计阻断。准入仅基于可验证的最小因子，不将R旧36/38当作合格，也不预先认定CR3能修复缺陷。

### Evidence and Scope Decision

1. **Observed fact**: 本defender的v1非比较报告为R22/22；独立读取critic逐样本记录为R比较14/16，两条失败均同一反序题遗漏共同温湿度。此前已直接读取其两遍原回答，确有数值/关系/引用而完全无共同条件。v2的非比较C2为20/22、CR2为18/22，仍漏直流，CR2还新增“每运行360小时更换”的不支持限定。不能用变长提示或局部恢复替代完整门槛。
2. **Reachable hypothesis**: 在原F+R不变时，仅提醒比较值保留各自/共同测试条件，有可能补上已识别缺口；同时新指令仍可能改变其他输出，故必须重审19题全部两遍，不能只重跑失败题。
3. **Cost versus impact**: 新文本53字，不包含设备名、预期数值、温湿度实例、运行时间或直流示例，不改变回答结构/格式。没有二次生成、自检模型或新增检索；输入增量与实际单次调用仍要记录，不能单凭短文本宣称时延收益。
4. **Scope**: 属REQ-003的原条件保留及REQ-007因子验证。提醒明确仅比较时生效，条件属于原文对应参数且不得移用/补充；不把未知变0、不覆盖原引用规则或重读原问题、不放宽实体witness/相关阈值/来源边界。
5. **Alternative and decision**: 接受当前单一条件提醒作为可测替代于继续叠加长contract。它是一般的数值归属规则，不是把开发题答案编码进提示；能否泛化由尚未读取的新留出与正式对照判断。任何开发样本出现新遗漏或不支持事实仍失败，不凭平均通过率推进。

### Frozen Protocol Verification

- 新旧开发manifest的19题query、evidence及顺序、manual_required逐项相同；v3两臂R/CR，contract_revision=3，两遍R/CR→CR/R，共76请求，次数与文档一致。
- R为本轮同期基线，CR3为唯一新候选；只有CR3两遍38/38必要事实/全局限定/正文引用/范围均通过且无逐样本退步才可选择。不同轮次答案不能互相挑选填空，旧v1/v2结果完整保留。
- F+R原引用与重读文字不变，只在CR3启用当前短contract；模型9B、温度0、none、旧max_completion_tokens=4096、fresh进程和既有短预热保持。Stage C已经有实现不等于其预算开关可以混入本轮。
- 语言继续非门槛诊断；本轮不承诺修好所有英文风格，也不删原失败来制造通过。逐样本与原必要项分开的全局事实限定检查保持，含计时基准和建议性质。
- 当前开发时延只记录；同期R使新增提醒的影响可观察，历史R结果只用于假设来源。原30题/三轮/c1-c4正式对照性能门槛不变，12题盲留出仍只在开发候选最终冻结后使用。

当前准入不改变默认关闭状态，不授予正式质量、Fast预算开启、默认9B运行态或第3/4步资格。当前假设失败时须保留结果并重新选择路线，不能把“接近全过”解释为可推进。

## v3 Development Results and v7 Request-scoped Design Gate

**Review date**: 2026-10-25. 本defender已独立审阅v3的44条非比较样本，记录在`/tmp/rag-readiness-20261025/prompt-v3-defender-quality.json`：R22/22、CR3 20/22。直流及360小时计时基准恢复；CR3的details两遍新增“资料未给出其他未列参数”，被实际第二份资料的校准周期/接口/型号反证。原manual_required仍44/44，整体42/44；并未用关键词过关掩盖附加声明错误。critic另审比较/范围为R14/16、CR3 12/16，合并R36/38、CR3 32/38；此处明确引用其独立结果，不冒称重复审了该子集。两臂都未获资格。

### Admission

独立读取`design.md:108-128`、v4开发manifest及critic v7意见后，**允许v7请求级适用策略进入红→绿及冻结R/CR4两遍76次开发实验，当前无新增Critical/High设计阻断。** 该裁决只批准一般输入规则，不批准默认启用、正式质量或第3/4步。

当前观察能证明单次输入提示改变伴随了回答项的恢复与退步；“注意力偏移”只是可能解释，没有实际attention观测，不作为设计正确或效果必然的论据。收窄作用范围的收益仍需同轮实测。

### Five-step Adjudication of Prior Gaps

1. **Fact**: `comparison_witness`原本刻意把“明确未提供目标属性”视为有价值的检索信息，不能证明存在两方数值；当前全局`_chain`又复用整条链，若首请求选模板后缓存选择，就会串到其他问题。这两点都可从现有接口和此前实际缺项文档确认，不是把critic结论当权威。
2. **Reachability**: 明示缺项时若直接用witness布尔准入，会违背“缺方保持R”；同一缓存链先处理有双方值的比较、再处理非比较或显式同工况问题，会复用错误提示。两者均处于计划支持的正常路径。
3. **Cost versus impact**: v7用独立数值适用性及无状态渲染选择处理，无新模型调用、持久化或依赖。只提取既有主体遍历，保留原witness的any属性支持，成本与当前缺口相称，不扩为通用NER/数值理解器。
4. **Scope**: 属REQ-003输入策略与REQ-004安全回退，不能通过修改检索weak/None/0.35、删除缺项信息支持或事后补结论修复。数值门控只判断是否加提醒，不承担事实真值核验或自动计算关系。
5. **Alternative and decision**: 接受v7双模板+每请求纯函数选择的替代。原query可明确typed、两个主体都有归属明确的目标数值、且问题没有显式同工况要求时才加同一53字；归属不明、目标明示缺项、只有标题/无数字、语法/分词异常均返回已验证R。缓存只保存静态模板和无状态render runnable，sync/async/stream及开发runner共用。两项设计缺口已闭合，实际实现尚待验证。

### Implementation Boundaries to Verify

- 数值资格必须对应完整目标属性，而不是任意正文数字。落实已列“属性错位”回归时应包括同一clause中的不同字段，例如目标为满载效率而原文是“甲满载功率500 W以及轻载效率93%”；即使满载/效率词都出现且效率后有93，也不能冒充满载效率数值。属性末词必须属于所定位的目标属性片段；歧义退R，不为此扩展通用抽取。
- 同工况否决应识别条件语义；单纯问两数是否相同不是同工况要求。否决逻辑不按case ID、文件名或特定实体/数值匹配，所有不支持表达沿原R，不修改原问题。
- 必须使用本请求实际保留/裁剪后的上下文；不能用召回池中已丢弃的数值决定提示。主体遍历提取前后的原检索witness正负例、明示缺项、裁剪与异常None回归必须保持，不能借新资格规则收紧检索覆盖。
- 不适用或门控异常时，实际system/human须与同flags且contract=false的R逐字一致，含换行、引用及reread顺序；不能误退到无引用/无重读的旧裸prompt。模板配置损坏沿原合同，与门控异常分开验证。
- 同缓存链顺序交替和并发不同问题均须逐请求选择；不得把选择结果写成全局flag/实例请求状态。三入口仍一次生成并保留检查后发布、PII与引用处理。
- 解析O(当前上下文长度)，仅复用既有词法依赖；新渲染开销、冷初始化和可能的前缀缓存变化都应计入真实成本，不由“纯函数”推定零成本。

### Frozen Experiment Decision

v4 manifest的19题query/evidence/顺序/manual与原v1逐项一致；arms=R/CR，R/CR→CR/R，两遍76、contract_revision=4，提醒文本仍v3。R是同期基线，CR4是唯一新候选，要求两遍38/38必要项、全局事实限定/引用/范围全部通过且逐sample无退步。不能组合不同版本的好答案，也不能把这19题改称盲验。

原9B/none/T0/旧max_completion_tokens=4096身份及预算兼容关闭保持；Stage C真实预算诊断不授权在本轮顺带打开T。语言仍只诊断，原正式30题/三轮/c1-c4的性能门槛不变。12题新留出仍未读取/未调用，只在完整候选冻结通过后使用。当前代码、红绿、76次真实质量及后续正式资格全部pending；critic无新增High的结论与本次独立核验一致。

## v7 Implementation Adjudication

**Review date**: 2026-10-25. 独立读取comparison/fast_mode及指定unit/E2E当前代码、critic F-06与保存日志；没有运行模型或测试，未读取盲留出。当前未见新增Critical/High业务实现阻断，可继续冻结开发验证，仍不授予默认或正式运行资格。

### Verified Implementation

- `comparison.py:80-156`把原归属遍历提取为生成器，原支持位置yield非空clause，原witness用any消费；并未要求检索witness有数值，明示缺项/None/0.35/裁剪合同保持。数值检查仅在新增适用函数中出现。
- `comparison.py:159-192`要求两锚点各自的归属陈述具有连续目标属性词组及紧接的数值表达；中文词间仅空白/“的”，英文词间空白。已有“满载功率500 W以及轻载效率93%”回归拒绝跨字段拼接；只有标题、错误实体、同句缺项与其他字段数字不能准入。无排序/换算，也不把布尔资格当事实核验。
- `fast_mode.py:270-298`保存两份静态模板；render中selected每次新建，只读当前question/context。`_get_chain`缓存无状态渲染Runnable，async和stream使用同一选择入口；正文上下文仍由当前_prepare_documents产生，覆盖终态在生成前照旧检查。
- 门控异常或不适用直接渲染同一R模板，没有留空占位/附加换行；模板损坏仍走原配置回退。默认false、原引用/reread顺序、一次generate、预算与发布前PII/引用检查均未改。
- 开发runner仍调用生产_get_prompt；起始计时在本题chain.astream之前，包含本题上下文格式化、门控和词法冷初始化，未藏到额外模型预热。纯门控开销尚不能从总生成时延中单独归因；正式统计须保留实际总体成本。

### F-06 — Five-step Adjudication and Later Evidence

1. **Fact**: 首119项记录里的cached_prompt确实只调用_get_prompt，原三入口/API参数化也都是不适用提醒的题，critic关于证据范围不足的陈述成立；不能把直接renderer复用等同全局生成链回归。
2. **Trigger**: 若生成链错误缓存首次选择，或适用模板没有进入某入口，原题目全部不适用就不能发现。当前源码未见该缺陷，但现有测试不足以证明其不存在，符合Medium而非已复现High。
3. **Cost**: 补真实_get_chain复用及适用比较输入即可，不需业务封装或新增模型调用。
4. **Scope**: 属v7既定缓存/三入口验证合同，属于必要行为回归，不是扩大防御基线。
5. **Alternative and decision**: accepted。已独立读取追加的`test_generation_chain_cache_keeps_request_selection`（同链交替sync/并发async）、三入口比较分支以及HTTP comparison参数化，原R逐字/异常断言保持。随后实读`/tmp/rag-readiness-20261025/v7-entry-green.log`确认81 passed/1 warning；该证据晚于critic初稿所述execution pending。F-06的追加回归现已执行通过，commit/最终tracking闭环仍待补，不能把81合并冒称最初119的组成部分。

已读原红33 failed/36 passed、首绿6 failed/113 passed（模板换行差异）、修正后119 passed/3 warnings。旧失败保留；新增81是另一集合。全矩阵仍须由主Agent最终完成，本报告未亲自执行任何测试。

### Honest Eligibility Limit

英文同工况否决当前是有限词法近似：`in the same units`或`in the same document`也会命中`in ... same`而保守退R，即使实际是单位/文档指示而非工况。已告知主Agent；这不会改证据、放行weak或编造关系，但可能漏加有用提醒。因此不能报告成所有英文同工况语义均被准确识别，属于优化适用范围的有限边界。原“数值是否相同”正例已覆盖；更广问法的效果仍由未读新留出与正式质量门槛裁决，不靠放宽门槛补救。
