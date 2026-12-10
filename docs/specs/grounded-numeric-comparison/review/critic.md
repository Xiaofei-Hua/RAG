# Critic Report — grounded-numeric-comparison

**Review target**: requirements.md / design.md / tasks.md，含 Design Review Repairs（2026-10-25）。
**Review mode**: 完整 critic；生成热路径和不可信证据数据边界。
**Reviewer**: 独立 critic，未修改业务/测试、未调用模型或运行 pytest。

## Summary

- Critical: 0；High: 2；Medium: 0；Low: 0。
- 初稿两项 High 已由独立 defender 接受；design:16/17/50/52 的最小替代已复读，允许进入红绿。
- F-01/F-02 为设计阶段 defended-with-alternative；实现、永久回归、修复 commit 与真实效果仍待验证，不能标 closed。
- 本轮只批准实验候选。E4 必须满足原 60/60 开发、逐项不退步、新 12 留出及正式对照门槛；不授予默认开启或第 3/4 步资格。

## Findings

### F-01 — 归属切句可抹去备选数值，错误构造唯一精确标量

- **label**: issue (blocking, must-fix)
- **id**: F-01
- **severity**: High。按 critic §2，常见清楚字段可工作，但边界的数值歧义被抹去；触及生成热路径和 REQ-002/003 的未知不能当确定关系契约，不能仅作为冷路径 Medium。
- **location**: 初稿 design Algorithm and Scope 第 4 步；当前 design.md:16/50；core/retrieval/comparison.py:90 的 `_owned_attribute_clauses`。
- **symptom**: 用当前真实子句函数输入“甲风机记录。标称风量为1立方米每秒，或2立方米每秒。”只 yield `标称风量为1立方米每秒`。英文 `Alpha fan. The recorded airflow rate is 1 m3/s, or 2 m3/s.` 同样只 yield 第一值。与另一对象 5000 m³/h 比较，第一候选为 3600 < 5000，备选则 7200 > 5000。若只检验 yield 后的子句，原文歧义会变成确定且可能反向的关系。独立 defender 另复现逗号后的误差 ± 被切掉，属于同一根因。
- **impact**: 辅助数据会给单次生成一个无依据的确定关系，原 E3 本可保留的未知/条件被转成确定值；对应 core 降级矩阵的生成/证据失败安全回退边界。
- **root_cause**: `_owned_attribute_clauses` 按中英逗号等边界切分，后续无归属片段不再 yield；它证明有限属性归属，不证明完整记录只有一个精确值。
- **recommendation**: 不重建通用跨度解析。design:16/50 在切句前检查完整 kept 正文的相关歧义；anchor 与完整属性线索共现且出现或/or、范围、近似、误差/不等式等时令整次辅助 None，而非跳过该资料再从另一份 clean 同主体文档取值。该共现只作拒绝，不作支持归属。无关第三源可忽略；英文用词边界，另一工况未记录不能被当作当前值缺失。
- **verification**: 永久回归包含上述中英 or/或、逗号后 ±、同主体 clean + ambiguous 两份资料、record 不误命中 or、第三方歧义资料、两道实际流量输入正控。None 时原 E3 消息逐字相同，不添加数值辅助或 0/相等；实际证据及引用编号仍完整保留。
- **status**: accepted-by-defender。2026-10-25 已复读 design:16/50，设计替代成立；实现与测试 pending。

### F-02 — Decimal 默认精度仍可舍入乘法并制造相等

- **label**: issue (blocking, must-fix)
- **id**: F-02
- **severity**: High。按 critic §2，有限普通小数属于明确支持输入，但边界精度路径未闭合；涉及生成辅助的事实关系，不能以使用 Decimal 本身证明精确。
- **location**: 初稿 design Algorithm and Scope 第 5 步；当前 design.md:17/52；待实现 numeric_comparison 的换算与格式化。
- **symptom**: 标准库实际复现 `Decimal('1.00000000000000000000000000001') * Decimal(3600)` 在默认 28 位上下文等于 `Decimal(3600)`；提高精度可见准确积为 `3600.00000000000000000000000003600`。它应大于另一记录 3600，直接比较舍入结果会错误输出等于。
- **impact**: 无范围或近似的输入也可生成错误关系，违反 REQ-002 的准确换算和 REQ-003 的未知回退；这是本次新辅助的热路径边界。
- **root_cause**: Decimal 构造精确不代表后续乘除不受上下文精度影响；初稿只明确处理不能有限表示的除法，未处理乘法和后续 normalize 的舍入。
- **recommendation**: design:17/52 的所有乘法/除法使用 localcontext 并启用 Inexact trap；任何不精确运算返回 None，使用 `format(value, 'f')` 输出，不再调用 normalize。无需扩大精度或新增单位库。
- **verification**: 长小数乘 3600 的永久回归必须 None；普通整数/有限小数、等值、零、负值保持正确；不能有限精确表示的除法 None。局部上下文不污染其他请求；辅助 None 回原 E3。标准库实测 Inexact trap 能截获上述乘法，不是推测。
- **status**: accepted-by-defender。2026-10-25 已复读 design:17/52，设计替代成立；实现与测试 pending。

## Design Admission

praise (non-blocking): 设计明确当前瓶颈是子问遗漏而非算术错误。候选只提供可追溯记录值关系，不把单位统一推导为同工况性能；仍保留全部实际证据，最终正文必须独立通过原质量判据。选择性思考失败不被用来放宽成本或质量门槛。

- 已静态核对 Fast 三入口均先 `_prepare_documents` 再 coverage/publication 检查。该函数从 prepare_evidence 的实际 evidence 回建 kept_documents；按 design:24 在这之后传入 helper，可复用与生成一致的顺序，不应从原检索候选或历史重建。
- 适用性保守：直接两对象单属性、一个明确目标流量单位、每对象唯一直接标量、原 kept 编号；未定义形态返回 None，原完整 E3 输入仍可作答。
- O(kept 正文) 与最多两条记录的成本有界；<1ms 和首次 import 仍是待测预算，不能把静态复杂度当端到端收益。
- 缓存仅模板、请求数据局部、三入口一致、默认 false、异常/未适用逐字回 E3、实际一次模型调用和最终检查/PII均写入验证范围。不存在新增 shared_state/API/持久化所有权。
- 红绿应证明上述行为与失败回退，真实 120 槽再独立验证是否减少遗漏；该设计无法提前保证 60/60，故不能现在宣称质量已修复。

## Security Boundary

| STRIDE item | Review |
|---|---|
| Spoofing | 不新增调用方或权限；来源索引只取本次 kept 顺序。 |
| Tampering | 原证据不改写；辅助 JSON 在独立不可信定界内，实体/属性只作数据；需 golden 验证。 |
| Repudiation | 沿已有完整输入/输出和失败槽记录，无新增审计机制。 |
| Information disclosure | 不引入历史/文件名推断或额外外发；最终 PII 路径不变。 |
| Denial of service | 两条输出、线性扫描、异常回原 E3；无新模型/检索/依赖初始化。 |
| Elevation of privilege | 无新增工具执行、代码生成执行、REST 或权限面。 |

设计级缓解已足以开始红绿。两项 High 的真实实现和永久回归仍须按 tracking 四列闭环；本文未声称源代码或真实模型资格已通过。

## Implementation Review — 2026-10-29

**Review target**: `core/retrieval/numeric_comparison.py`、Fast三入口 `_prompt_values`/每请求render、DomainProfile可选规则、单元golden及实际ChatOpenAI MockTransport E2E。
**Review boundary**: 只写本critic报告；读现有日志并执行小型无网络纯helper复现，未运行pytest/真实模型、未修改业务代码、未提交。

### Initial Implementation Decision

首次复核新增High F-03，并复开原High F-01；F-02的精度替代已实现且有永久回归。F-01/F-03未完成前不冻结E4真实120槽。以下保留首次复现和修复复核过程；后续准入以末尾Final Verification为准。

### F-01 — Implementation continuation: unowned numeric lists still lose later values

- **id**: F-01（原发现的同根因实施续评，不新建编号）
- **severity**: High，critic §2 High(a)，生成热路径仍可把本应None的同字段多值变成确定关系；触及REQ-002/003。默认关闭减小暴露，但不能使候选通过。
- **label**: issue (blocking, must-fix)
- **location**: `core/retrieval/numeric_comparison.py` 的整文 `_AMBIGUOUS` veto；`core/retrieval/comparison.py::_owned_attribute_clauses` 的既有标点/and切句行为（不要求修改共享helper）。
- **symptom**: 原问题 `Compare the nominal flow rates of A and B, express both in m³/h.`，A正文 `A nominal flow rates are 1 m³/s, 2 m³/s.` 或 `...1 m³/s and 2 m³/s.`，B正文 `B nominal flow rate is 5000 m³/h.`。首次实际helper复现均产生A3600 < B5000；第二记录7200被丢弃，可能给相反大小关系。首修and/comma已None，但把同一续列分隔改为分号或换行仍复现3600 < 5000。
- **impact**: 单次生成得到无依据的确定关系，本可保留的多记录歧义被辅助数据掩盖；原or/±测试通过不足以关闭该同根因问题。
- **root_cause**: 预切句veto只覆盖部分数值连接标志，既有归属切句仍可丢弃其他分隔后的无主语数值。
- **recommendation**: 仅在numeric helper的相关整文veto中覆盖既有切句分隔符后的标量续列；不要改共享归属算法或扩大单位库。命中令整次None，另有clean同主体记录也不能覆盖。显式第二主体的字段仍须可独立归属。
- **verification**: 永久回归覆盖and/comma/分号/换行续列及clean+ambiguous资料；对照 `A nominal flow rate is 1 m³/s and B nominal flow rate is 5000 m³/h.` 和原两题golden应保留正确辅助。None返回后原E3消息逐字保持，不追加0或相等。
- **status**: verified-by-test-test_unowned_numeric_continuation_cannot_be_lost；已复读最终整文veto、永久5种续列回归和49 passed日志，当前工作区修复已验证；fix commit/tracking仍由主线补齐，不提前标closed。

### F-03 — Target unit matching accepts an unsupported compound unit fragment

- **id**: F-03
- **severity**: High，critic §2 High(a)，新辅助在目标量纲/单位边界上未安全回退；涉及生成热路径及REQ-001/003，不是显示拼写问题。
- **label**: issue (blocking, must-fix)
- **location**: `core/retrieval/numeric_comparison.py` 的 `_UNIT` / `_TARGET_UNIT` 及target提取。
- **symptom**: 同一A/B输入，将问题目标改为 `cm³/h`，helper仍生成m³/h的3600/5000；改为 `m³/s²`，A1m³/s与B7200m³/h得到m³/s的1/2。首次helper复现明确超出所支持的目标单位而未回退。首修已拒绝cm、s²与hourly；独立defender再复现 `kg/m³/h` 和 `m³/s⁻²` 仍截为支持单位，当前边界确未排除前置/与后置⁻。
- **impact**: 不兼容量纲或不同尺度的请求会收到与原问题不一致的派生数值/单位，违反只在明确m³/s、m³/h目标下构造关系的范围。
- **root_cause**: 从任意位置寻找支持单位的子串/前缀，没有完整的目标单位token边界。
- **recommendation**: 只强化目标单位前后边界，遇支持字符串嵌于SI前缀、复合量纲/指数、单词片段时整体None；不增加未知单位换算，不引入通用单位解析器。原中英目标单位和相邻正常问题标点仍保持支持。
- **verification**: 永久回归cm³/h、m³/s²、hourly、kg/m³/h、m³/s⁻²均None，原m³/s与m³/h及两题真实golden仍通过；None走原E3，引用与原证据不变。
- **status**: verified-by-test-test_target_unit_must_match_the_complete_unit；已复读最终完整单位边界、永久5种拒绝回归和49 passed日志，当前工作区修复已验证；fix commit/tracking仍由主线补齐，不提前标closed。

### Verified Boundaries and F-02

`praise (non-blocking)`：实现没有把本次目标改称算术错误修复。数值关系仅作为有来源的单次生成辅助，规则继续要求解释原工况、标明换算是派生值，并禁止从记录值顺序推断同工况/整体性能。

| Boundary | Evidence and conclusion |
|---|---|
| F-02 precision | 所有乘/除均在localcontext中trap Inexact，输出format f，不normalize；长小数乘3600与不能有限表示的除法永久测试为None。无换算时Decimal构造/比较不经舍入；零/负值/相等按数学含义保留。F-02实现已核对，不伪称未提交修复为closed commit。 |
| Ownership | 只遍历本次kept正文；不读source文件名当实体，不取history。所问属性须在实体归属字段且数字/单位结构明确；缺方、多候选、未知单位/负控返回None。F-01所述续列是已明确的例外待修。 |
| Kept scope / citations | 三入口先_prepare_documents，再coverage/publication/非空检查，再传同一kept_documents到_prompt_values；helper只从该集合enumerate 1-based引用，既不复用检索原候选也不缓存记录。反序证据golden和HTTP测试验证引用[2,1]。 |
| Request isolation | _get_prompt只闭包规则/模板，每次selected.invoke得到本次消息，再局部追加本次primitive数据；交错async测试用Event证明3600与7200不串题。辅助不是模板首题缓存。 |
| Off / fallback | 只有numeric和E3两flag同时on才附加kept；off返回原question/context两个键。numeric规则缺失/格式化失败不替换原E3；helper异常或None不追加标题/空段。单位/多值不适用仍应走该相同回退。 |
| Prompt trust | 额外实体/属性/数值只在JSON数据定界内；规则要求忽略数据中的指令，保留原正文/证据与工况。没有模型代码执行、二次补写、输出模板接管或新权限面。 |
| Generation / publication | 实际ChatOpenAI+MockTransport覆盖sync/async/stream/JSON/SSE × flag on/off，均一次HTTP、原context保留、none仍在实际payload，PII被处理后发布/持久化。Fast grounding依旧raw_score=None、judged=0、degraded，不把辅助当judge分数。 |
| Cost | 没有新增模型/检索调用或候选预算；helper无jieba初始化，最多两条结果。<1ms和真实端到端收益仍待测，不能把代码形态和mock通过当作性能证据。 |

### Evidence Ledger

- `numeric-comparison-red.log`: **28 failed**（新helper/_prompt_values缺失）；`numeric-comparison-green-first.log`: **102 passed, 1 warning**（相关单元矩阵）。
- `numeric-http-green.log`: 首版fixture相关 **7 failed, 3 passed**，保留；`numeric-http-green-final.log`: **10 passed**。
- `numeric-review-red.log`: 本次and/comma及目标单位 **5 failed, 1 passed, 28 deselected**；首修 `numeric-review-green-final.log`: **44 passed**。之后纯helper分号/换行复现证明该绿不能视为所有F-01边界已闭合。
- 本critic未另跑pytest。上述纯函数复现仅导入现有numeric helper并传合成文本，没有真实模型、服务请求或新增业务/测试文件。

真实E3/E4 120、新12留出及504正式均未执行。本报告不给默认、质量收益、第3/4步或新留出资格；修复后仍须按原冻结方案独立验收。

### Final Verification — 2026-10-29

已按主Agent要求**只读**最终helper、永久测试和 `numeric-review-boundaries-green-final.log`，没有再运行测试或模型。最终结果为 **49 passed in 3.36s**，覆盖numeric单元与三入口/JSON/SSE实际HTTP mock。

- F-01：整文veto现覆盖连接词及既有切句标点/换行之后的无主语数值。and、逗号、分号、换行、句点五类永久负例及clean+ambiguous都None；显式`and B nominal flow rate...`正控、两道实际单位/工况golden和反序引用仍通过。共享归属helper未改。
- F-02：所有单位转换乘/除仍trap Inexact，长小数与非有限除法拒绝；原有限转换、零、负值和等值及原工况数据保留。没有增加Decimal全局状态或normalize。
- F-03：目标匹配现要求明确左边界与单位后的终止/标点，cm³/h、m³/s²、hourly、kg/m³/h、m³/s⁻²五类不再截断为支持单位；原支持单位golden通过。不增加单位或一般表达式求值。

**最终实施裁决：当前工作区没有剩余已复现的算法/接口阻断，可继续稳定版本验证和E3/E4 120槽协议冻结准备。** 本轮新F-03及复开F-01均已通过永久回归验证；F-02也有实现/测试证据。三个High的正式closed仍须主线按仓库tracking补入修复commit、验证和永久回归四列，不能把工作区验证写成已提交闭环。

默认仍为OFF。全后端矩阵和Ruff须在最终稳定版本按原流程收尾；<1ms helper预算、原120生成的遗漏修复/完整质量及实际耗时、未曝光12题和504正式都尚未授予。特别是提供正确可追溯数值数据只证明候选输入正确，不能保证模型正文一定写出比较关系，也不能推断同工况优劣。第3/4步资格继续独立。

### Experiment Preparation Check — 2026-10-29

只读复核新 `validation/development-protocol-v1.json`、design Runtime Consistency、临时answer probe和既有mock红绿日志；没有运行测试、模型或性能测量。

- 30个完整case对象与原 `rag-evidence-led-answer/validation/development-inputs-v3.json` 完全相同；每题formatted_context中的实际正文、来源及编号均与evidence顺序一致。辅助没有取到上下文外的原候选。30项首调用前适用记录齐全，仅原中英两道单位/工况题产生派生记录，其余28题为None。
- 两轮顺序E3/E4、E4/E3，共120生成和4次原16token预热；两臂均在同一隔离0.31.2、相同qwen3.5:9b下执行。旧0.24只作根因记录，不与新E3基线拼接。原逐项人工要求保留，新阶段完整语言/引用及60/60不退步要求明确；不因旧题曾通过而跳槽。
- 临时runner在业务导入前设置开关，E4保留全部E3开关并仅开启numeric；通过生产 `_prompt_values` 交入同一evidence。manual_required只写结果档案，不进入模型。实际请求保存完整messages/endpoint，响应保存完整流/失败和全部物理尝试，足以离线核对每题是否追加以及追加内容；无需为此增加模型调用。
- `numeric-probe-red.log` 的E4未继承E3/未追加数据为1失败、2通过；`numeric-probe-green.log` 为18通过。实际ChatOpenAI+MockTransport两题验证E3消息完整保持，E3T只去掉none，E4只在原human消息后追加规则/派生JSON，其他wire字段一致。旧mode pilot的2倍耗时函数未用于E4，不替代原正式+10%门槛。
- 已冻结性能记录显示两道适用题首次函数调用约1.932/1.397ms，重复P95约0.106/0.185ms，首次import约1886.5ms。故现有证据只支持重复调用低于1ms，不能把首次调用或启动成本宣称为预算已达；记录保留，不删慢值，也不要求追加测量来改写它。

**准备裁决：没有新发现的输入混杂或观察缺口，可以保留该120槽协议。正式首调用仍须等待主线处理当前完整矩阵失败并冻结稳定版本；本次核对不替代该既有门禁。** 真实遗漏修复、全部60质量、新12留出、504正式及默认启用均未授予。
