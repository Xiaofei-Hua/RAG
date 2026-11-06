# Design

## Evidence and Hypothesis
selector.py:79–94先保证facet覆盖，随后总会补到final_k。U3实际已有两方全属性记录，第三源无本题对象却进入生成。三轮来源定位提示仍错误，三轮原thinking则遗漏/空答；不能把模型持续失败当可放宽的措辞门槛。
[RAGChecker原始实现](https://github.com/amazon-science/RAGChecker)区分检索覆盖与噪声敏感度。这里的最小因子为“有支持证据集合”，保持原prompt/预算/无思考，不添加新指令。该方法不是把未命中判为事实不存在或给None打0，而是检验覆盖后的补位是否有净收益。

## Cold Probe
取U3完整原payload与实际kept，typed_comparison从原问题取entities/attribute；对每份真实正文逐对象调用既有comparison_witness，保留支持任一所需facet且实际相关性已知>=0.35的资料。若任一所需facet无支持、相关性未知或解析异常，保持完整原集合。保留所有合格记录（至原上限），不每对象只取一条；明确缺测沿既有witness，保留原文/原字段。不能以manual/sources标签构造选择结果。
冷路径仅验证本题所问两个属性，没有把typed解析涵盖任意尾部义务作为事实。原cp01额外措辞是单位表达和逐属性结论，选中文档完整保留85Pa、两属性和单位；manual仍只给评审，不送模型。
按实际编号重建上下文后只替换原human中的证据块，原问题、语言、规则、system、无思考、温度、4096字段及60s/180s预算完全不变。确定性选择数据/完整实际输入必须在首调用前冻结。三次S串行HTTP、无额外预热/重试，全部槽保留，非新同期配对实验；旧B仅失败背景。捕获完整SSE、finish/usage/首模型内容/完成时间，默认不变。
S3/3全题正确仅支持接入研究；不以暴露单题证明筛选泛化或端到端收益。S失败则停止该最小分支，不加轮、不挑输出。

## Production Boundary
尚不写生产代码。若有效才在生产设计中确定适用scope（有额外未表达义务则保留原路径）、保持同对象冲突记录、缺测、未知/异常退回原检索的规则。主问题不是强制只保留两个来源，不把通用来源、别名说明自动判无用。完整真实API/多题及新独立留出验证是推广依据，而非声称任意删文已被形式化证明安全。
无需新LLM调用、API或shared_state键。后续单元+进程内E2E应覆盖全部上述边界，本冷路径不重复全量矩阵。当前只有隔离实验产物，不改热路径/安全基线/default。

## Production Integration
真实对照复用现有 control_call_options 的独立布尔开关映射，将新选择开关显式传给隔离 API 子进程；默认 false，验证单项开启不影响其他项。无需新增实验框架。
S的语义3/3支持开发，资源竞争使其耗时/完整协议不合格。以下设计并不因此取得默认资格。新开关 RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED 默认false，只作用于已经由RETRIEVAL_TYPED_COMPARISON_ENABLED产生facet_anchors/attribute的plan。

纯函数置于core/retrieval/comparison_selection.py。输入原query、实际ranked documents、当前plan，不解析展示字符串，不读取manual/文件名来判断对象。先复用typed_comparison，要求与plan的anchors/attribute一致；再完整匹配受限问题：
- 英语Compare [the] ATTRIBUTE of [the] A and [the] B，后面只允许已识别的单位表达（express both in UNIT / expressing FIELD in UNIT；FIELD必须是所问attribute内的完整词组）、逐属性larger/higher/smaller/lower结论、已有same-static-pressure记录结论形式。
- 中文沿既有比较A和/与B的ATTRIBUTE句式，可有已有流量单位统一和同静压记录结论；额外解释、列出其他项目、按另一份规则/政策等未被表达的要求不匹配整题，原样返回。
- UNIT复用现有受限换算单位语法；不拓展单位算法。属性/对象不硬编码设备、名字或数值。不支持的语言/问法继续原流程，适用率必须报告。

然后对实际完整正文计算现有comparison_witness(anchor, attribute, peers)与evidence_relevance。任一实际score未知/非有限，或任一必要对象没有>=0.35的完整所问属性witness，返回原集合。该分数阈值沿用现有coverage，不给None填0。
覆盖足够后，**保留所有含任一对象字面名称的候选**（复用ASCII边界），不局限完整witness：这样同对象仅覆盖部分字段的冲突/补充记录也保留。它比冷路径S更保守，但本题选中集合仍相同。只剔除既无对象名称又非覆盖必需的补位；不称这些资料已被判无关/不存在。若保留正文含明确跨源引用标志（see/refer/according to，参见/参考/详见/见附/依据/按照，或数字方括号引用），返回原集合，避免将本题数据依赖的通用说明剪掉。没有声称捕捉任意隐含语义引用；未覆盖场景仍由后续真实对照检验，而不是新增无限证明义务。

共享workflow在初轮和一次纠正轮的rank_by_authority之后、evaluate_evidence之前调用同一个helper（同步/异步共四处）。已有可选通道融合在此前完成；人工纠错仍在外层enrich，不被新函数裁掉。候选预算、检索请求身份/次数、grade、generate、NLI与发布检查不变，原documents对象/metadata不改写。没有新增shared_state键、对外API、持久化或安全边界。异常log后原样返回；优化不可用不转成事实负证据或0分。

## Budget and Validation
选择复杂度O(N×2×文本长度)，N原final_k上限，纯CPU且无额外推理。目标是减少无关补位造成的错归及输入成本；不承诺每题更快，适用范围以实际计数报告。
先写红测试再实现：闭合范围与未知/额外义务回退、实际cp01与golden选择、保留部分字段冲突/重复/明确缺测、跨源引用回退、None和异常原样、同步/异步共享workflow、真实API mock单例的一次生成/来源/受检发布。加入已有12暴露题的选择行为golden，不修改原语义判据。关闭时输入与原状态不变，不新加模型修订。
代码独立并行评审通过后，定向单元+进程内E2E；一次最终完整矩阵在独占资源时执行，不每编辑全量。无前端改动，Playwright不适用。
随后先实际API两模式已暴露12题新运行，再冻结多轮当前默认对照与新独立留出；新候选增加本开关，其他未经证明因素维持原状态。CPU/GPU并发环境检查只用于已发生资源竞争，不用防御审计替代质量/性能成果。出现新实质错误回退此开关，不因为S单题正确启用默认。

## Accepted Review Correction
F-CSS-01（High）已由独立双方确认并接受最小修正：在任何删文之前，对helper原输入调用既有structured_version_conflict；为真则原样返回。冲突依赖metadata而非正文对象名，不能通过名称裁剪消除原CONFLICT。回归使用无对象名但同document_family/applicability/authority、active不同revision补充片段；不引入通用前后对账。设计缺口已处置，允许红绿实现；finding实现状态仍open，待commit及验证/回归证据闭合。
