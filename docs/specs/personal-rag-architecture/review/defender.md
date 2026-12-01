# Defender Review

2026-12-01。独立核对首次个人知识问答、两种传输和同机核验的设计。实验配置可以进入实现及正式对照。是否设为默认要等未参与设计的题目和真实 API 给出质量结果。

## Findings

| ID | Severity | Location | Trigger and impact | Root cause | Decision and verification |
| --- | --- | --- | --- | --- | --- |
| DEF-01 | High | design.md §Online architecture；grounding_guardrail.py 142、146、194；judge.py 735 | 一份回答有9、16、17条声明，或一批中同时出现真假、漏项、重复ID。把某批的第0项映射到另一批，或把漏项当作通过，会提高公开可信度。 | 原批处理仅支持1/2/4，旧的来源映射只在批大小为1时执行。问答前16条上限和一次请求8条上限分别作用于不同层。 | accepted。设计修订为先按原始位置处理确定的来源映射，再以最多8项组批。9项为8+1，16项为8+8。17项时原第17项留在总数与unknown内。须在同步、异步下逐槽核对乱序、重复、缺失、空值、非布尔与取消。真、假、未知均保留。 |
| DEF-02 | High | design.md §Online architecture；fast_mode.py 59；grounding_source_context 测试 29 | 已经找到两份正确资料，单遍仍能省掉比较结论、漏掉正文引用，或把另一设备的证据标成缺值依据。 | 前三条相关来源不能自行证明回答覆盖全部义务，也不能证明正文编号对应其声明。Fast 原路径还会显式记录 grounding 未计分。 | accepted。人工按完整正文和公开编号判定。对同一输入做既有/紧凑生成、既有/8项核验的可配对比较。保留当前证据顺序、证据不可见时的原降级，以及 Fast/Thinking 各自实际的模型调用数量。 |
| DEF-03 | Medium | design.md §Framework selection；retrieval/workflow.py 71、173 | 指代缺少上文时，主题匹配会返回多台设备。登记未发布或已删除时，另建的全文索引仍可能有旧记录。 | 词法命中与请求范围、版本或指代解析是不同信息。 | defended-with-alternative。保留既有 FilterScope、公开证据筛选、历史及工具编排。若扩展个人直答，必须在发出首个公开正文前决定是否回到原路径，并延续同一请求预算。本轮框架测量支持检索选型，不足以用独立旁路替换已发布行为。 |
| DEF-04 | Medium | design.md §Source consolidation；chat.py 784、844、1244、1363、1606 | 两种传输的计时、来源计数和中途失败处理并不相同。无条件合成一个传输驱动会改变公开结果。 | JSON 在保存会话前计算耗时，SSE 在保存后计算；出过正文以后不能重新降级为另一个答案。 | defended-with-alternative。共享请求对象的保存、元数据上下文及推理采样，保留原生异步流和 JSON 驱动。下方隔离原型已有21项端到端回归通过。 |
| DEF-05 | Medium | generate/skill.py 原型第173行 | 老部署同时启用 Deep evidence-led 和 Fast compact，只关闭新增个人核验时，Thinking 也会切换格式。 | 新的 Thinking 入口直接读取原先只用于 Fast 的压缩开关。 | closed。初版离线复现Thinking提示346→301字，随后增加独立个人合成开关。修订后将已有Fast开关保持true、个人开关false，三类实际Thinking消息与前版逐字一致；只开个人开关，普通事实题357→312字，比较/引原文题分别维持508/363字。 |

## Framework evidence

同机38文档、top-3、5轮，已有明确来源的27题使用原标签。Haystack、LlamaIndex、SQLite FTS5的默认分词均覆盖9/27题。使用相同双语分词后均覆盖27/27，单次检索P95依次为0.214、0.231、0.070毫秒。SQLite FTS5适合作为小型本地词法索引的候选。短文全文覆盖不能外推到长页分块、更新或最终回答质量。

我另外在已安装的三个实现上运行原来没有 `sources` 的3题，依据冻结的人工规则分别预标晨星记录、岚桥主技术记录、Harbor记录。三套双语配置都将对应记录排第一。合成的未登录词在FTS5及Haystack返回空，LlamaIndex返回三个无关文件。无上下文的“它的采购价格是多少？”三者均返回暮云、晨星、河湾，无法确定所指。补标3题与原先27个明确标签分别记录。原型初次模型回答中，泵压力题已有两份原文但没有明确高低，岚桥防护缺项无正文引用，岚桥采购价格误引暮云。[独立检索补测（defender-framework-missing-and-routing.json）](../validation/evidence.zip) · [单遍样本（single-pass.json）](../validation/evidence.zip)

## Source consolidation

- JSON 和 SSE 共有11处成功或降级提交点。`_capture` 的11次调用占154个非空行，`_save_exchange` 11次占49行，`_build_metadata` 9次占115行，另有2处降级元数据合计10行。隔离原型的原版文件与本次工作树在开始实施前逐行相同。用请求级对象共享33处调用的固定参数，同一项目格式下从1,595降至1,445非空行，实测净减150。公开推理采样仍经既有入口，时间点和会话保存顺序仍由原调用点控制。[原型（defender-chat-after.py）](../validation/evidence.zip) · [JSON 与 SSE 路由](../../../../api/routers/chat.py)
- 当前工作树采用的路由与通过测试的原型逐字相同。回归使用该原型替换导入的 chat 模块，真实 FastAPI 路由配合仓库密封测试依赖。`tests/e2e/test_e2e_chat.py` 和 `tests/e2e/test_frontend_contract_hardening.py` 共21项通过，覆盖来源显示开关、历史保存三态、空正文、流式分段过滤、能力回答、RAG、只采样公开正文和熔断降级。JSON Fast 的 source_count 取 retrieval_count，公开元数据带检索和生成耗时。SSE Fast 用最终来源数并可提取结构化答案。保留生成前中断、已经发布文本后的快照冲突及 SSE 事件顺序。[端到端合同](../../../../tests/e2e/test_frontend_contract_hardening.py)
- Thinking 两端在早一阶段已经共用生成准备和成功状态投影。第二个隔离原型仅合并成功返回载荷、来源映射选项及核验不可用状态，正常格式下从1,093降到1,081非空行，净减12。同步推理及反思、原生异步草稿、等待方式、日志、最终失败载荷均有差异。相较于请求级整合，进一步统一两个执行驱动的收益证据很小。[生成原型（defender-generate-after.py）](../validation/evidence.zip)
- 六个后端业务包的纯重导出模块共27个、319非空行，其中非 `__init__.py` 合计12行。仅作直接调用的函数共31个、111行，其中包含公开路由、可替换依赖和兼容导入。上一轮工作树实计38,931行，距19,602仍差19,329行。以上仅按已验证改动报告，无法用薄包装推演减半。[源代码盘点（defender-source-inventory.json）](../validation/evidence.zip)

- 混合检索可共享前置的预算解析、过滤范围和缓存，以及成功路径的图谱可见性、分数融合和最终提交。缓存命中空列表仍须发布一次回执并重新过滤文档。图谱筛选会写回通道状态，最终发布就地替换所返回的文档列表。保留当前 cache_put、发布、返回的顺序和同一列表对象；没有有效分数时继续给 None。两端继续分别执行重排、MMR以及出错降级，同步端必要时退到稠密/稀疏搜索，异步端报告空且已降级。上下文令牌按进入顺序逆向恢复，异步取消传播。缓存键覆盖筛选范围、四级预算、检索计划与重试身份。[混合检索](../../../../core/retrieval/hybrid_retriever.py) · [已有通道与缺失分回归](../../../../tests/unit/test_retrieval_benchmark_channels.py) · [范围回归](../../../../tests/unit/test_retrieval_frontier_filters.py) 修订后原1631→1554非空行（净减77）。固定时钟的同步/异步22组独立前后差分，对返回文档、receipt、缓存/发布顺序、四项上下文恢复与取消结果逐组一致。常规成功日志改为两端共享一条文本，保留最终计数和耗时。[差分结果（defender-hybrid-lifecycle.json）](../validation/evidence.zip)

## Acceptance

核验输入只含本次保留证据。以同一份证据和已知真假构造错引用号、否定翻转、数值换算、单位相同但工况不同以及两来源缺一方，逐条记录判断正确性并对照原模型。保留在线判断只给布尔或未知与离线解释接口的差异。请求超预算、取消或证据过长时须保持可观察的未知数量和降级，不能给缺少的判定补真。原题八参数中“每运行120小时检查”和“每360小时更换”分别计义务，可直接检出紧凑合并造成的限定串用。[原有核验回归](../../../../tests/unit/test_batched_grounding.py) · [保留证据测试](../../../../tests/unit/test_grounding_source_context.py)

正式验收固定Fast、Thinking各30槽，分别报告第29个合格完成耗时，合计取第57个，并列所有尝试P95、合格数、失败原因。上一轮原版仅11/60合格，因此原版正式第57个观测及100倍比值未定义。由全请求180.042秒导出的1.8004秒是实测参考门槛。旧30题可用于配对回归，独立新题在配置冻结后一次评审。默认设置与合格判断等待真实双模式交付。

## Reranker relevance

交叉编码器的高分只适用于文档相关性。已有 score 必须来自成功重排，按一次 sigmoid 将原始 logit 转为概率；阈值0.95相当于原始分约2.944。同名来源和原文标题、字段属于目标对象、所用文档当前仍可见，都是绕开 grade 的限定。原版 I 的两道缺项题（岚桥与 Wren）恰好缺少所问字段，按设计不能以高分保证能回答。应分别统计命中捷径时省去的 grade 次数，以及改写、最终正文与首个已检正文延迟的变化。

首版测试将可见性和真实生产形状的rerank元数据固定，验证控制分支。题名 P2 对 P20、山南记录只有山北的字段、已执行 `increase_sparse_budget` 再获 accept、存在失败非检索工具而 tool_evidence 为空，均能触发捷径；可导致跳过可能恢复证据的 grade/rewrite。正例同名同字段也触发。保留这些反例作为限定范围的回归，正式 J 仍按实际测量版本评审。[控制反例（defender-j-grade-cases.json）](../validation/evidence.zip)

## Formal I

Thinking 传输30/30，人工合格28/30。岚桥防护题只交付服务预算提示；Wren G7 防护题为无对应来源的通用中文拒答。两者保留在分母。公开50个来源片段与冻结材料逐项对应。全部请求P50为19.618秒、P95为132.089秒；合格数不足固定第29名。整批耗时390.484秒，同模型生成26次、grade 17次、在线judge 34次。八参数更换周期和Harbor保修缺项按原文合格。[逐题结论（quality-i-thinking.json）](../validation/evidence.zip) · [实测指标（quality-i-thinking-metrics.json）](../validation/evidence.zip)


## Formal J and K contract

J Thinking 的30个请求均交付，人工合格29，固定第29名耗时30.502秒。Wren安装资料题依旧给出无来源的中文通用拒答。岚桥题在一次 grade 预算被拒后仍交付了正确、可定位的答案。J 与 I 的27题正文及有序来源逐字相同，两轮共同合格28题中有26题在J更快，中位差为−4.905秒。J有19次grade和35次judge，均略多于I；agent从32次降至11次。合格提升一题与整体等待改善可观测，不能据此将收益归因于少做grade。[J逐题结论（quality-j-thinking.json）](../validation/evidence.zip) · [J实测指标（quality-j-thinking-metrics.json）](../validation/evidence.zip)

K 删除具名高分跳过grade的实验。对冻结I与K分别走同步、异步15个场景，30组固定时钟差分的SkillResult字段、grade输入与次数和时钟读数完全一致。终态、人工纠错和双证比较照常提前返回；正常grade的真/假/未知、超预算、取消、错误和重写上限均维持。J中所有具名样本，包括四个反例，在K均调用普通grade。重构的成功/失败日志详略有别。[K合同差分（defender-k-grade-contract.json）](../validation/evidence.zip)


## Formal K

Thinking 29/30合格。30个问题的正文及51个有序公开证据片段与J逐字相同。唯一未交付实质回答的是Wren G7防护等级，仍为无对应来源的通用中文拒答。固定第29个合格耗时为30.100秒，所有尝试P95也为30.100秒，P50为13.312秒。J、K共同合格29题，17题在K较快，配对中位差−0.174秒；整批用时从126.448秒增加至162.552秒。两轮各有19次grade、35次judge、11次agent，观察值来自单轮。与F相比，K恢复岚桥防护缺项及岚桥电压/价格，未丢失原合格题；共同合格27题均更快，中位差−27.114秒。F所有尝试P95为165.327秒，正式合格P95不可计算。[K逐题结论（quality-k-thinking.json）](../validation/evidence.zip) · [K指标（quality-k-thinking-metrics.json）](../validation/evidence.zip) · [与J、F逐题配对（quality-k-thinking-paired.json）](../validation/evidence.zip)


## Full framework prototypes

两套框架各通过实际检索器、提示合成与同机模型回答30题。Haystack Pipeline 为25/30合格，LlamaIndex compact为26/30；各调用同一模型30次。所有尝试P95分别为9.465和9.919秒。两者都正确引用Wren G7记录并说明未列防护等级，也都漏掉扫描仪题的A4/灰度/150 dpi，英文风机题完成换算却未明确Birch记录值更大。Haystack的中文风机答案在“且资料中明确”处断句，LlamaIndex同题也触及生成上限，但末句完整且内容满足题目。两套青岚数值虽对，补充说明分别误述本次其他来源和青岚没有其他条件，原文有潮湿环境禁令。Haystack另漏电阻测量的25摄氏度条件，LlamaIndex错用采购资料限定解释保修。两份实验各为独立单管线，未覆盖生产工具、会话、发布和核验合同。[全部60条判定（framework-quality.json）](../validation/evidence.zip)


## Conversation continuation

冻结的 r13、r14 问的是同一句“那下雨时到哪里找他们？”。r13 当前会话先由用户限定驿桥放映队的内部排练志愿者，助手只确认范围。排练卡写明下雨时志愿者去木梯间，场务卡中的陶钟堂适用于公开放映的观众。A 检索两次后得到 weak，64.473 秒返回缺证提示。K 在 general_chat 已能复述正确对象，却没有发起检索，94.237 秒返回无来源的答复。两者均未满足 r13。K 还输出了 `<|endoftext|><|im_start|>user` 和换行后的“请帮我写一份……”；整个后缀逐字进入已保存的 assistant 正文。历史仍为两组真实问答，没有新增独立用户轮。r14 把同一条范围约束放在另一个会话，K 询问“他们”指谁，满足该题，A 仅泛称资料不足。单次配对支持这两项行为差异，具体是哪个控制参数使意图结果变化还需单因素实验。[冻结题与来源（critic-holdout.json）](../validation/evidence.zip) · [A 收据（receipts.json）](../validation/evidence.zip) · [K 收据（receipts.json）](../validation/evidence.zip)

赞成将解析限于个人默认配置、多轮已开、有明确会话 ID 且含指代的短追问。JSON 和 SSE 均先以原问做意图，再在 RAG 分支取历史（评审时 `api/routers/chat.py` 885、924、1329、1399 行）。harness 仅向本轮消息加入原问，历史在 `shared_state.conversation_history`，有历史时 `AgentSkill` 还会跳过直接检索，普通工具模型使用 `context.messages`（`agent/harness/orchestrator.py` 1125、1154 行，`agent/skills/agent/skill.py` 229、310 行）。因此要在意图及首次普通工具选择这两个消费点提供同会话最近 human 的有限范围信息。原始问题继续用于本轮消息、保存、采集和对外回答。显式工具需求沿原流程；不以历史助手、工具输出或其他会话补齐。检索结果须给出本轮可见的排练卡及对应引文，撤下排练卡时应澄清或说明缺证。把陶钟堂写入历史再重复 r13，可检验历史是否被误当事实。

现有 general_chat 已先聚合流式模型输出，再统一检查并返回，JSON 和 SSE 的直接及回退分支均走此函数（`api/routers/chat.py` 437–482 行）。原样回放 K 正文，现有清理器在完整输入及分片后重组的输入均保留下一角色。此处在首次公开、保存和采集前识别实际完整的下一角色边界即可。回归对照应包含跨模型分片的同一边界、孤立单记号及用户明示要解释完整协议序列的字面例子。

同夹具分别只启用范围承接、只启用正文边界，再合并复验。前者以首次工具实参含内部排练志愿者、r13 正文给出木梯间并引用排练卡为通过；后者以复播时两种传输、历史和采集均只含真实助手答复为通过。r14 仍须澄清对象或列有来源的条件选项。首次请求、显式单轮、普通闲聊和自定义配置沿原路径，对照读历史次数与实际耗时。上述为设计验证条件；配对 A、K 的既有成绩维持原判。


## Evidence probe after K3

K3 的 r13 答复能复述“内部排练志愿者”，分类仍为 general_chat、0.95，无检索、无来源，也未答出木梯间。支持只在个人模式、有同会话用户限定、询问具体地点/时刻/数量且原分类仍为闲聊时，以限定对象和当前条件走普通共享工作流。只把发布门控后的 accept、有可用文档用于入图；weak、conflict、empty、超预算或不可用均维持原路由。探查不能给图填充证据、好评或合格引用。若“文档”仅指库内材料，使用既有 `include_corrections=False` 最直接；默认富化可把空检索的单条已批准人工纠错构造为 Document 并改为 accept（`core/retrieval/corrections.py` 61、97 行）。正式工具图仍保留纠错能力。[K3 原始收据（receipts.json）](../validation/evidence.zip)

图外诊断保留分类器真实标签和 0.95。探查改路由后，图内表示 RAG 意图可信度的值应为 unknown，否则 `GenerateSkill._compute_confidence` 会把闲聊的 0.95 计入回答可信度（评审时 `agent/skills/generate/skill.py` 1205、1221 行）。工作流的一次调用可触发多方面检索及一次纠正，再入图还会产生正式检索（`core/retrieval/workflow.py` 258–273、413 行）。复用同请求预算与实际计数，记录已经发生的探查、正式检索及耗时。

更小的可对照方案是满足相同窄条件时直接进入原工具图，交给图中原有的检索、grade 和发布判断。以 r13、r14、只有错误场务卡、同会话与当前话题无关的事实问句分别配对比较，固定模型、材料和预算，检验有来源的答案、正确澄清及新增费用。若探查没有减少错误入图、改善澄清或提高合格率，额外一轮检索的开销就没有收益；其余请求无需探查。


## Corrections and mixed requests

K5 的 r17 Fast 实际交付了原件和获准勘误，正文只引证据2说雾蓝台，遗漏证据1的原位置螺纹架及勘误本季适用。已有笼统差异提示，无法补足这两个事实。Thinking 同夹具能分别指出原件、勘误和范围。支持先只改 Fast 既有的一次生成输入，在装入本轮正文的普通证据与纠错证据同时存在时，要求分列两项及各自可见编号，并保留勘误的适用条件。参考文字写“适用于本季”，版本字段写“未指定”，不应将两者混写。若普通片段不支持旧位置，只能说明差异待核实。无勘误和过期、退役的来源均沿用已有筛选。[K5 收据（receipts.json）](../validation/evidence.zip)

r12 原版在两次 judge 超时后返回服务限额提示，K5 的 SSE 返回错误。两份实际收据均没有 calculator 成功记录。现有图先执行 agent 同批发出的普通工具，再 retrieve，然后 grade 进入 generate 或 rewrite（评审时 `agent/harness/orchestrator.py` 479–492、515–522 行）。强制入图只能改变入口，第一批计算实参仍可能在读到数量前产生。最小实验可先仅改入口；若真实记录中没有取得原文后发出的本轮成功计算，应保持 r12 不合格。若继续实现，可在确实请求数据依赖计算且已取得可用取数证据时，请原工具规划器补发至多一次计算，用现有 ToolsSkill 的成功 ToolMessage 及 tool_call_id 配对（`agent/skills/tools/skill.py` 50–71 行），携带两种证据继续正常生成。无需复制计算器、另起无界循环或重写普通单轮图。

真实两槽分别验收 r17 的这两处地点、适用范围和编号，以及 r12 的每张2枚来源、真实计算 7×2＝14 和正文交付。单独验证把同一文件改为每张3枚时，计算实参和结果随之成为 7×3＝21。只有文件身份或 route、开始事件、未完成的工具调用、程序心算与同批猜中的14，均缺少后一个任务所需的实算依据。两题定向实验的收益只适用于这两个已复现问题。[原版定向收据（receipts.json）](../validation/evidence.zip)


## Corrective expansion trial

K6 留出集只有 r11、r16、r19 的两种模式使用 multi_query，共6次。Fast r11 的扩写调用 120.550 秒后失败，记录为 failed=1、timed_out=0；回退原问后获得 weak，120.801 秒交付中文通用缺证提示。该题在 K5 扩写成功也用了104.787秒。K6 的其余5次扩写分别耗时22.598、26.763、26.220、31.735、24.777秒。同批按每个请求完成时间和时长推算，r11 与 r18 重叠119.51秒，与 r09 重叠59.29秒。这解释了为何需要整批对照；现有请求收据不能单独分解模型排队时间。[K6 留出收据（receipts.json）](../validation/evidence.zip) · [K5 对照（receipts.json）](../validation/evidence.zip)

支持只对个人通用配置、既有本机端点的 multi_query 复用 rewrite 解码与不支持参数时的旧调用。异步共享工作流在工作线程调用同步 multi_query_expand（`core/retrieval/workflow.py` 436、620 行），还存在直接调用 amulti_query_expand 的路径。两处均继续按 transform 计预算，保留原问在首位、查询数量及空/失败回退。HyDE 与指代改写也使用底层帮助函数，应沿用原行为。旧扩写缓存按 prompt 与模型取值，短解码有效时需区分策略，避免热切换复用旧输出。该能力主要控制本机推理选项，可用的 token 参数取决于模型配置，未提供强制墙钟上限。

先对原 60 题和独立 36 槽在同设备、权重、并发、预热及预算下逐题配对，检查正文、来源、工具结果和停止条件，然后比较所有尝试 P95、合格固定分母 P95、整批时长及上述6次扩写。若更短的扩写损害了已有合格题或新题尾延迟未降，维持 K6。r11 仍须英文说明卡上没有具体钟点；更快交付相同中文缺证提示仍属未合格。单轮对照可作本配置的采纳依据，未直接测得其他领域或设备的收益。


## Formal Thinking on K6 and K7

同一冻结题规下，K6 原生引擎、K6 的备用 Ollama 0.31.2、K7 原生引擎均为29/30。Wren G7 要求用英文解释指定安装记录没有列防护等级，三个候选均给出没有引文的通用中文拒答。三轮均交付30份完整正文，每轮共51个公开证据片段，逐一对到原始资料。有一次额外 grade 请求被限额拒绝的岚桥防护等级题，实际交付的答案按冻结语义标准合格。三轮均无超时计数。

| Configuration | Qualified P95 at rank 29 | All attempts P95 | Batch time |
| --- | ---: | ---: | ---: |
| Native K6 | 32.189 s | 32.189 s | 224.592 s |
| Alternate engine, K6 source | 28.981 s | 21.528 s | 106.063 s |
| Native K7 | 28.989 s | 18.391 s | 98.783 s |

备用引擎改变了26份正文，一题更换两份来源的先后次序，正文引用仍逐一对应。K7 与 K6 全部30份正文及有序原文一致，共同合格29题有27题更快，配对耗时差中位值为−0.657秒。Wren 扩写在 K6 用120.517秒后失败，备用引擎用11.776秒成功，K7 用0.346秒成功。K7 多执行3次正式检索，生成/核验调用数与 K6 一致。[K6 逐题判断（quality-k6-thinking.json）](../validation/evidence.zip) · [备用引擎逐题判断（quality-alt-thinking.json）](../validation/evidence.zip) · [K7 逐题判断（quality-k7-thinking.json）](../validation/evidence.zip) · [备用引擎配对（quality-k6-alt-thinking-paired.json）](../validation/evidence.zip) · [K7 配对（quality-k6-k7-thinking-paired.json）](../validation/evidence.zip)

另36个留出请求的全尝试 P95 从119.950降至47.971秒。分模式看，16个 Fast 从120.801降至5.230秒，20个 Thinking 从45.915升至47.971秒。六次扩写的累计操作时长从252.643降至6.857秒，其中 r11 的两个模式仍未满足英文要求，四个删除/未发布场景的答复继续满足资料可见性要求。r17 Fast 的新措辞分别引用了原登记及本季勘误。[六次扩写的原始状态、预算与人工复核（quality-k6-k7-holdout-expansion.json）](../validation/evidence.zip)
