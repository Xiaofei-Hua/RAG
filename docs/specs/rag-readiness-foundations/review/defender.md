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
