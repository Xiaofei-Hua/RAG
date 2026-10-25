# Critic Report — rag-readiness-foundations

**Review target**: `docs/specs/rag-readiness-foundations/{requirements,design,tasks}.md` v1，基线 `5bb373d`
**Review mode**: 完整critic；检索/生成热路径及实验归因，Stage C仅审边界，不批准编码
**Review date**: 2026-10-25

## Summary

- Critical: 0
- High: 1
- Medium: 2
- Low: 0
- Conclusion: 必须先修订F-01的路由优先级；F-02/F-03属于冷路径实验协议，应在首个相关模型实验前冻结。修订后Stage A/B可进入红绿实现，不把Stage C待补内容视为实施许可。本critic未运行测试或模型，仅写本报告。

评审读取根/core/agent/tests规范、critic模板、planner/comparison/workflow/coverage/selector/HybridRetriever与既有分面测试，并核对上一轮实际来源、模型输入及文档发布状态。八份相关原文均已indexed，故本轮缺证据不能归因为准备漏传。设计的实体归属与任务要求分离对应真实触发路径，而非假设风险。

## Findings

### F-01 — Typed解析在原分类前执行会覆盖显式图表路线

**Label**: issue (blocking, must-fix)

- **id**: F-01
- **severity**: High。依据critic §2“常见路径正确但边界路径未闭合”；触及共享检索planner与visual通道热路径，不能降为Medium。不是指提示无法保证所有输出，而是确定性的分类优先级回退。
- **location**: `docs/specs/rag-readiness-foundations/design.md:19-21`；`core/retrieval/planner.py:154-166,284-295`；`tests/unit/test_natural_comparison_plans.py:43-47`。对应core AGENTS §2的planner/channel策略、§3检索工作流与visual降级边界。
- **symptom**: 开启typed候选并输入“比较图1和图2的峰值”。该问题满足v1声明支持的“A和B的共同属性”，于是分类前解析成功并强制COMPARISON；现有分类器本应因图1/图2走VISUAL。英文“Compare the peak values of chart A and chart B.”同样兼具新语法与显式chart标记。若visual通道可用，新路径仍会采用comparison权重/通道配置，丢失原visual检索能力。
- **impact**: 已有图表比较会从能调用视觉证据的路线变成纯文本比较，可能漏来源或安全拒答；默认关闭不能替代对候选启用路径的回归保护。
- **root_cause**: v1把两实体语法识别同时用作最高优先级路由决策，没有保留现有显式路线的优先级。
- **recommendation**: 修改design.md:21：先获取原分类，仅在SEMANTIC/COMPARISON等明确批准的类型应用typed分解，至少显式保留VISUAL与GLOBAL_SUMMARY既有优先级；或定义等价的先行路线保护。不要为此扩大为视觉比较新机制。本轮typed失败/不适用时保留原路线。
- **verification**: 在新typed开关开启时，为上述中英图表比较增加纯planner回归，断言仍VISUAL且配置允许时保留visual能力；继续运行现有 `test_explicit_visual_route_is_not_replaced`。普通中英两实体比较仍得到对称facet/anchor，显式false与未识别语法仍保留原计划。
- **status**: open

### F-02 — 新30题与旧18题的历史分位数不能直接作为性能准入门槛

**Label**: suggestion (blocking before formal experiment)

- **id**: F-02
- **severity**: Medium。依据critic §2“契约/指标口径欠定义”。仅涉及冷路径实验裁决，不改变在线热路径，故不适用热路径最低High。
- **location**: `docs/specs/rag-readiness-foundations/design.md:50-52`；上一轮 `docs/specs/fast-answer-completeness/design.md` 的18题/216次协议。对应根AGENTS §0.1收益验证、REQ-007/008。
- **symptom**: 本轮总体分位数来自30题及新增语料，旧14A分位数来自18题、19份文档及旧检索行为。即使旧18题速度完全不变，新增12题的任务长度、weak/生成构成与语料干扰也会改变总体P50/P95。因此“相对既有14A三轮收益仍成立”没有同工作量的可执行判定口径。
- **impact**: 候选可能因题集构成变化被误判保持/失去历史收益；同轮9F对照有效，但不能同时把旧14A当作等价配对基线。
- **root_cause**: 把历史参考结果与本轮冻结量化门槛混在同一句要求中。
- **recommendation**: 修改design.md:52，以同轮同30题/同语料/同预算的9F作为量化性能门槛，14A只作明确标识的历史参考。若必须设14A量化门槛，另按相同当前协议补14A并在调用前冻结；无需为保留历史介绍而增加这批调用。整体与实际生成子集继续分别报告，0→1生成成本保留。
- **verification**: 冻结protocol明确每条门槛的两臂、题集、语料和统计分母；报告不能将旧18题总体P50/P95代入新30题的配对通过公式。质量逐项全通过门槛不变。
- **status**: open

### F-03 — 开发选择次数与预算候选身份尚未冻结

**Label**: suggestion (blocking before first relevant model experiment)

- **id**: F-03
- **severity**: Medium。依据critic §2“接口/实验契约欠定义”；只影响冷路径可复现性和因子归因，不要求新增热路径防御。
- **location**: `docs/specs/rag-readiness-foundations/requirements.md:17`；`design.md:40-50`；`tasks.md:7-9`。对应REQ-005/007、根AGENTS §1.2与§0.1。
- **symptom**: v1给出18题F/C/R/CR及P50选择，但未给开发轮次、执行顺序、用于各臂的逐题原文/顺序冻结点；正式候选又包含“有效预算”，而Stage C仍明确待补。两种执行都符合当前文字：在旧未证cap下选提示后换有效cap做正式实验，或先换预算再选择。它们具有不同的截断风险、延迟和选中候选，不能用同一个F标签概括。
- **impact**: 后续结果难以复现，预算因素可能进入尚未批准的A/B范围；候选选择受运行顺序/输入构造影响时，也缺少事前约束供审阅。
- **root_cause**: 逻辑候选已冻结，但物理实验身份和开发采样协议尚未闭合。
- **recommendation**: 首次开发调用前冻结每题证据原文与顺序、次数、运行次序、warmup和既有tie-break，保存成明确protocol/输入manifest；冻结范围不包含预期结论。A/B先明确沿用哪个已验证/未证cap配置；若预算序列化仍待设计，则本评审不授权该实现。预算经单独设计/正负控后，再用相同精确配置冻结正式两臂，并用不同标签区分旧9F与更换预算后的9F。
- **verification**: 从protocol能够不看结果重建T off/on、F/C/R/CR及正式两臂请求；抓包确认模型、温度、reasoning、预算字段以及原文/顺序仅按被测因子变化。若预算变更，单独结果和审批边界先于正式360次；不得用留出结果重新选择开发候选。
- **status**: open

## Invariant and Scope Review

| Item | Assessment |
|---|---|
| 实际缺陷闭合 | 方向通过。展示/换算尾句退出证据facet、共同属性复制到双方、正文实体锚点切断错误实体高分冒充支持。F-01需先保留显式路线。 |
| 原始任务与条件 | 通过。原问题保持，属性中的条件/数值不删除，缺值不当0；明确未提供某属性的原文可支撑缺口回答。 |
| 候选预算与成本 | 通过。复用原rerank池、最终final_k不变、最多一次changed retry；0→1生成单列。真实诊断必要：旧输出没有完整子查询候选，不能预先声称正确来源一定在前8。 |
| Anchor / None | 通过。正文归属与子查询可用分数同时满足，未匹配/分数未知为None，阈值不下降。锚点仅约束新明确两实体计划，不能作为通用别名解析器。 |
| 同文两实体与kept | 通过。同文可支持双方；原文witness、scope与裁剪/父扩展后的重检保留；最终不足时weak，不为追求完整性绕过coverage。 |
| 失败与旧逻辑 | 需按正文强约束实施：解析未命中可回原计划；typed已成功后，归属/选择失败不能丢弃required facets再当作完整accept。保持None/weak及受限回填即可，不另起泛化防御项目。 |
| 状态及并发 | 通过。不可变plan默认空tuple，scope/请求身份包含新增字段；无新共享键、请求级单例状态或持久化。sync/async及多入口共用workflow。 |
| 提示与单次调用 | 通过。规则单源、开关独立、错误回旧提示、applied只表citation、原问题只重读一次；不新增规划/修复/judge。 |
| 输出检查与安全 | 通过。PII/引用/检索不可信内容定界及发布前检查不变，过滤上界不得放宽。本轮没有新外部工具、权限或上传实现，无需另扩STRIDE工作包。 |
| 实验归因 | T检索诊断与证据齐全的提示消融相分离，最终部署组合再测，方向通过；F-02/F-03补齐统计与物理身份。 |
| 留出与质量 | 旧18题转开发、独立新12题、全样本且无逐项退步、unknown不通过，合理。新留出参与改提示后必须另设独立留出。 |
| Stage C / 3 / 4 | 未批准编码。Thinking仍需具体策略与独立评审；混合负载和离线分段证据是下一阶段进入条件，不能把20%/30%目标写成已有收益。 |

## Test Review

现有 `test_facet_support.py`、`test_facet_relative_filter.py`、`test_natural_comparison_plans.py` 已覆盖若干原文/分数/scope/裁剪不变量，适合扩展。新增回归应验证行为而非仅复刻正则：高分错误实体与较低但合格正确实体；无分数不会被锚点放行；同文真正含双方；既有rerank池中的正确实体在最终三份中保留；远山明确缺值原文进入生成；真正缺方、过滤、可见性/裁剪失败仍终止。按设计执行documents路由写入→mock混合检索读回及JSON/SSE，三入口与Thinking/MCP共用边界不变。F-01要求补显式图表路线回归。无需运行前端Playwright或新增线上judge。

## Research and Positive Assessment

**praise (non-blocking)**: 把“换算/输出要求”与“证据方面”分开，并把实体归属与相关性分开，直接回应上一轮可重复的误判；优先复用已评分池，没有默认扩大候选、改变阈值或增加模型修复调用。

**praise (non-blocking)**: 研究用途与实测结论有明确边界。[Re2](https://aclanthology.org/2024.emnlp-main.871/)支持输入重读这一待测假设；[ALCE](https://arxiv.org/abs/2305.14627)区分正确性与引用质量，[FActScore](https://arxiv.org/abs/2305.14251)支持逐原子事实审阅。它们不能证明本地9B/当前RAG必然改善，设计没有作此承诺。[MuSiQue作者仓库](https://github.com/StonyBrookNLP/musique)是按信息依赖组织问题的参考，本次两实体规则没有冒称实现其多跳系统。

**praise (non-blocking)**: Stage C明确承认尚未观察到entailed导致的实录解析失败，未把judge慢归因于单一原因，也未以删核验换速度。Stage A/B的结果不足以自动授权它或调度/分段发布。

## v2/v3 Design Recheck

**Review target**: `design.md` v3及已落盘 `validation/prompt-development.json`；Stage A/B准入复核。
**Review date**: 2026-10-25。

**Decision**: Stage A/B可进入红→绿实现。未发现新增Critical/High设计阻断项。以下是设计缓解确认，不是实现或真实质量验证完成；Stage C、第3/4步实现及任何默认推广仍未批准。

| Item | Design disposition | Remaining verification |
|---|---|---|
| F-01 | v3:21保留原分类，仅允许SEMANTIC/COMPARISON/EXACT在明确完整语法下转typed；VISUAL/GLOBAL_SUMMARY/PROCEDURE保留，v2说明明确中英图表回归。设计缓解成立。 | 新开关开启时图表仍走VISUAL，普通比较与带型号比较符合计划；实现测试待执行，不标closed。 |
| F-02 | v3:50-52只用同轮同30题9F作为当前量化门槛；旧14A注明不同时间/语料，仅历史描述。设计口径已闭合。 | 正式报告沿用该分母；0→1生成及实际生成子集单列。 |
| F-03 | v3:50/72及真实manifest固定19题、4臂、两遍正反序、152次、0温度/none、原max_completion_tokens=4096且cap未证；每题evidence原文/顺序与人工必要项独立存储。开发选择与Stage C预算变更已分开。 | runner只传query/evidence，不传manual_required/预期字段；抓包和实际计数验证各臂身份，真实调用尚未完成。 |
| Defender D-01 | v3:25/74-82明确实体出现只是必要条件；要求主体归属片段同时含目标共同属性或明确未提供该属性。三联例、兼容对象负例、同文双方与None降级切断原共现误认。接受该有界替代，不要求通用NER。 | 实现必须验证“另一实体有别的属性”不能支持目标属性；明确缺目标属性仍可支持缺口回答，异常/分词不可用均None/weak。 |

### Witness Boundary Assessment

v3把实体—属性对应限制在可判别主体/标题与其说明片段中，正文witness仍保持原文，因此与当前scope、父扩展、裁剪后的覆盖重检兼容。属性规则保留额定/标称、数值及工况，仅去语法连接和上下限等操作词；这是词法准入条件，不能被报告为完整语义归属证明。词法同义表达、复杂表格或别名可能保守漏召回，已有可选开关、真实诊断及全样本质量门槛承担这一限制，不允许为通过样本临时降低相关阈值或改未知为0。

实施时应严格落实v3:78的第三方/无法判别边界：例如比较甲/乙压力，正文“甲设备规格。丙设备额定压力12 MPa。”不能因为延续甲标题而给甲压力支持。该负例可并入D-01最小回归，要求无法归属时None；这是既有规则的具体化，不新增通用主体识别工作包。兼容/排除对象只被提及不能为其建立归属；同文分别明确两方属性或明确缺属性则应保留，避免一律拒绝多实体文本。

**praise (non-blocking)**: v3没有把属性缺数值等同缺证据；“远山未提供满载效率”可以支撑有依据的不可比回答。这样能修复本轮部分可答丢失，同时保留真正缺方时的weak边界。

本复核只读取文档、冻结manifest与既有代码，未运行测试/模型，未改业务代码或其他报告。后续实现评审须以实际代码、红绿及真实候选诊断核验上述设计承诺。


## Stage A/B Implementation Review — v4

**Review date**: 2026-10-25。只读核对当前git diff、两份新unit文件/fixtures、相关E2E、现有Hybrid/selector/coverage及三组真实检索诊断；未运行任何测试或模型，未读取新Fast盲留出。此次仅追加本报告。v4指实现评审修订，不覆盖原on失败记录。

**Decision**: 当前未发现剩余阻塞本轮隔离实测的Critical/High实现缺口，可冻结代码进入既定152次固定证据提示消融。F-04/F-05及defender报告的远山/长短名称问题已做最小实现修订并有红绿证据；修复commit与最终矩阵仍须由tracking补齐，不能把工作树修复状态冒称合并门禁四列已齐。真实回答完整性、留出、默认开关与Stage 3/4资格均未通过。

### F-04 — 字段先导续句会把另一主体的属性继承给前一标题

**Label**: issue (blocking, must-fix; implemented in v4)

- **id**: F-04
- **severity**: High。critic §2“常见路径正确但边界/失效路径未闭合”，且触及混合检索/证据覆盖热路径；此处是可按代码逐句重建的归属误判，不是泛称词法规则无法保证语义。
- **location**: `core/retrieval/comparison.py` v4前107-126；当前112-150；`core/retrieval/coverage.py:39-55`。对应design v3:78-82主体归属及None契约。
- **symptom**: 问甲/乙的额定压力，原文“甲设备规格。测试乙设备的额定压力为9 MPa。”先建立甲owner，再因“测试”属于field-led前缀而沿用甲，属性词齐全即返回True。原来的第三方负例只含“丙设备……”直接句首，不能阻止此路径。另“甲设备参考乙设备的额定压力……”可在首段直接误建支持。
- **impact**: 高分文档中实际属于另一设备的参数可被记为甲方面的非空支持，selector可能不再寻找甲的真实证据，并将不完整比较判为可生成。安全降级所需None没有在该归属不明路径产生。
- **root_cause**: 以字段先导词代替续句主体判断；匹配属性前没有排除另一已知peer或明确第三方所有格。跨片段累积属性词还会在扩展字段继承时把不同字段拼成目标属性。
- **recommendation**: 当前v4已实施：已知主体统一最长优先；归属段/续句出现非本peer保守拒绝；未知明确所有格不继承；属性词限定同一clause，标题只提供主体。放宽远山所需字段/本记录缺项续句时保留这些限制，不引入NER或模型调用。
- **verification**: `test_attributed_attribute_witness` 已加入“测试乙”“在乙”“测试丙”“甲参考乙/丙”负例、完整远山缺项原文、满载功率+轻载效率不能拼词及原连续采样/静压正例。首次v4所有格修复又误拒“甲设备的额定压力”，独立复核立即报出；当前`before or subject is None`只保留已识别主体自身紧接“的”的写法，新增单方/双方正例并保留第三方负例。实读`witness-v4-red-expanded.log`为7 failed/34 passed，`witness-v4-green.log`84 passed；后续`possessive-red.log`2 failed/43 passed，`possessive-green.log`76 passed。这些日志的用例集合不同，不把数字当同一套全矩阵。
- **status**: implemented; regression verified from saved logs; pending fix commit/final tracking closure。没有剩余已识别的本finding阻断点。

### F-05 — Typed子请求对legacy retriever可越过200返回上限

**Label**: issue (blocking, must-fix; implemented in v4)

- **id**: F-05
- **severity**: High。critic §2“边界路径未闭合”，属于共享检索预算热路径；直接违反本设计已明确的200返回容量上界，不是新增预算防御项目。
- **location**: `core/retrieval/workflow.py:379-386,488-495`；`core/retrieval/planner.py:158,238-239`；`core/retrieval/hybrid_retriever.py:230-233,1487-1494`。
- **symptom**: 合法final_k=200会得到plan.rerank_k=400。初实现把rerank_k直接写入子计划final/selection；标准Hybrid内部再截200，但不接收plan的legacy fallback直接收到top_k=400，因此同一工作流在兼容retriever上失去上界。本轮final3的8/24容量不受此边界影响。
- **impact**: 可选typed路径对legacy检索返回量和后续覆盖处理的成本超过已批准上界，改变既有final_k=200时的兼容行为。
- **root_cause**: 只依赖标准Hybrid内部限幅，子请求把原先仅内部使用的rerank预算变为公共返回数量时未限幅。
- **recommendation**: 当前sync/async两条子计划构造均使用min(200, plan.rerank_k)设置final_k与selection_k，candidate/rerank计算及主计划最终final_k保持不变。
- **verification**: 永久`test_legacy_reservoir_return_limit_remains_bounded`使用不接收plan的legacy签名并捕获真实top_k，final200时断言所有调用<=200。实读`bound-red.log`为1 failed，`bound-green.log`typed集合42 passed；异步分支静态确认采用相同限幅，现有sync/async reservoir回归继续覆盖正常8/24与最终3上限。
- **status**: implemented; regression verified from saved logs; pending fix commit/final tracking closure。

### Implementation and Test Assessment

| Boundary | Evidence and assessment |
|---|---|
| 路由/F-01 | planner先分类，只对SEMANTIC/COMPARISON/EXACT应用typed；中英chart/summary及歧义用例按开启前后计划相等断言。原VISUAL分支保持，未改通道能力。F-01实现边界已落实，提交关联待tracking。 |
| 语法与属性 | 8条显式golden覆盖本轮已暴露中文比较、记录的属性、共同条件与英文Compare属性of双方及型号。原问题不改，展示尾句不进入方面；jieba/简单英文单复数仅为保守必要条件，不宣称通用归属/别名理解。 |
| 完整原文与None | mark_facet保留实际原文；失败/异常或归属不足给score=None，未变0。trim回归删除主体标题后recheck停止生成，exception回归断言degraded和所有支持score为None。 |
|候选池与作用域 | 正常首轮candidate12/rerank8，必要重试24；每子查询返回既有已重排池，最终selector仍3。高分错误甲与第4位合格乙测试证明不是只加大数字而丢失第二方；低分/None/真实缺方保持weak，sync/async均覆盖。filter原样传递，plan fingerprint经asdict包含新字段；facet scope保留。 |
| 同文双方 | 主体与属性明确的同文双方正例保留。documents路由上传→内存dense/sparse/hybrid读回E2E验证共享workflow，来源过滤仍生效；它不是实际模型召回证明。 |
| Prompt单源/独立开关 | DomainProfile新增文本与冻结golden一致；六组新增开关组合加原baseline证明citation关闭仍可启C/R，applied只代表citation。模板缺失/错误回旧prompt。 |
| 单次生成与发布 | 三入口回归分别检查原问题次数、证据只出现一次、一次generate操作；HTTP E2E确认实际messages和none传参并保留PII/输出检查。生成质量本身仍须152次及后续留出人工评判。 |
| 默认与范围 | typed/contract/reread均缺省false；未改原citation规则、模型默认、生产.env或生成后追加调用。Stage C预算因素不进入A/B当前固定证据对照。 |
| 回归证据范围 | 初始AB定向129 passed；当前所有格追加集合76 passed。`ab-full.log`实际记录7 failed/2136 passed/6 skipped，另有`ab-path-recheck.log`16 passed，不能据此将原全矩阵改写为全绿。最终发布/提交矩阵由主Agent另行结清。 |

### Real Retrieval Diagnostic Recheck

只读核验 `/tmp/rag-readiness-20261025/{retrieval-off,retrieval-on,retrieval-v4-on}/retrievals.jsonl`，均为已曝光旧18题。off为16/18可生成，初on为17/18；初on已保留远山原文但支持仍unknown，实际暴露了defender报告的字段继承缺口。v4-on为18/18可生成，7条比较均2次检索且双方面coverage完整：

- equal真实保留星屿与霜桥；negative真实保留石湾与夜航，原来另一实体缺证据的缺口已在这次检索诊断消失。
- units_conditions由off的8次检索且weak变为2次且保留双方；one_side_missing由6次且weak变为2次并保留远山“未提供满载效率”的原文。
- English由原整题1次检索变成2个对称方面；这项额外检索成本必须计入后续总体实测，不能只报减少的项目。

这证明本次旧题检索与覆盖状态改善，不证明生成会正确换算、说出英文比较关系或避免来源范围排他陈述。最终数据仍最多3份，实际背景文档仍在，后续完整性与引用裁决必须看真实正文。原失败诊断不得覆盖；新Fast盲留出尚未读取，也未参与上述实现修订。Stage B固定证据因子仍按冻结152次执行，全失败则不选“最佳失败”推广。
