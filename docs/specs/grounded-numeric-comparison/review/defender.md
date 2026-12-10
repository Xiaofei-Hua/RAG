# Defender Review — grounded-numeric-comparison

**Review target**: requirements / design / tasks；critic 交叉意见 F-01/F-02
**Review date**: 2026-10-25
**Scope**: 只读现有 Fast/归属/证据代码、原两题实际输入和已保存 pilot 响应；仅用标准库隔离复现现有纯 helper 与 Decimal 行为。未运行模型或 pytest，未修改业务代码。

## Decision

design:16/17/50/52 已落实两项 High 的最小缓解，允许进入红绿。没有其余已识别设计阻断。F-01 的保守整文拒绝替代与 F-02 的精确运算约束是设计准入，不是实现或真实质量验收；永久回归、提交闭环与 E4 资格均 pending，默认关闭。

## Independent Assessment

原英文失败已正确给出1800、2100及100/0 Pa，缺的是所问记录值关系。已只读核对 `comparison-reasoning-v1/r1-E3T/answers.jsonl`：英文槽实际经过约180456ms，受检正文时间为null、正文为空，不能借隐藏思考判通过。计算辅助是另一项可验证的输入组织假设，不应描述为修正原模型算术错误，也不能用相对慢思考的提速代替原正式性能门槛。

独立查看 [作者主页](https://wenhuchen.github.io/)、[PoT论文](https://arxiv.org/abs/2211.12588) 与 [原单样本实现](https://github.com/TIGER-AI-Lab/Program-of-Thoughts/blob/main/run_gsm8k_zs.py)：原方法让模型生成程序并执行。这里仅借鉴确定性计算与文字解释分离，采用开发者写定的受限函数，不迁入生成代码执行、额外推理轮次或论文效果承诺。迁移边界准确。

体积流量两单位、明确两个对象单属性、实际kept归属、唯一标量、明确目标单位构成可审计的有限范围。派生结果只补单次生成输入、不直接发布、不后补句，保留模型解释工况的职责；仍可能被忽略或诱发额外推断，必须以完整答案的60/60及新留出验证。

## Adjudication Table

| Finding | Severity | Decision | Independent evidence and mitigation | Design revision |
|---|---|---|---|---|
| F-01 | High | defended-with-alternative | comparison.py:112 切分逗号；原归属 helper 对中英“1 m³/s，或2 m³/s”只 yield 首个1，误差后缀亦丢失。改用相关原文歧义令整个辅助None，不扩共享解析器。 | :16/50 |
| F-02 | High | accepted | 默认Decimal精度28下长小数乘3600舍成3600，比较会错误相等；所有乘除Inexact trap、无舍入format f，不能只检查除法。 | :17/52 |

## Five-step Adjudication

### F-01

1. 事实：现有 `_owned_attribute_clauses` 在 comparison.py:112 按中英文逗号切开；:121/157 只保留识别的属性片段。独立隔离运行该函数，中英输入 `标称风量为1 m³/s，或2 m³/s` / `Nominal flow rate is 1 m³/s, or 2 m³/s` 都仅返回首个1；`1 m³/s，误差为±0.2 m³/s` 同样丢限定。
2. 可触发：乙记录5000 m³/h时，1换为3600会导出小于，但另一可选值2换为7200会反向；不是只损失召回。再添甲的clean文档不能消除原歧义，跳过歧义文档仍会错误制造唯一值。
3. 成本/影响：辅助把错误的确定关系放入模型输入，会损害核心事实与引用，属High；原文线性预筛成本小，无需通用跨度/实体解析器。
4. 范围：直接涉及本候选从实际证据提取精确记录的保证。原 witness 只证明属性支持，不能单凭yield证明字段唯一；不修改共享检索语义。
5. 等价替代：接受 design:16 的更保守替代。目标anchor与完整属性在原文共现仅用于拒绝；相关原文出现替代值/误差/范围/近似/界限等则整次辅助None，另一clean文档不能覆盖。无关第三源可忽略，英文标志用词界；当前字段与另一工况缺项区分，不要求推断条件。原两题、无歧义双实体、误差/或值及clean+ambiguous永久回归必须共同证明实现。

裁决为 `defended-with-alternative`（设计缓解已落盘，实施待验）。允许的召回损失只使输入回到原E3；不能静默生成未经证实的关系。

### F-02

1. 事实：独立标准库复现 `Decimal('1.00000000000000000000000000001') * Decimal(3600)` 在默认28位得到 `3600.000000000000000000000000`，与3600比较为相等。
2. 可触发：设计允许有限小数，原文没有28位上限；乘法也会丢尾数，原只对除法有限表示的说明不能保证“精确”关系。normalize同样可能按context舍入。
3. 成本/影响：错误等值关系直接违背REQ-002/003，属High；localcontext/Inexact拒绝比增加通用高精度策略更小。
4. 范围：是本功能核心计算边界，不属于额外安全封装；不能用当前两题数字短而忽略合法输入。
5. 替代/裁决：接受 design:17 的明确精确约束，所有乘除捕获Inexact后返回None，输出format(value, 'f')不再normalize。原简单转换/相等/零/负值正控及长小数/非有限除法负控进入永久回归。无需把无法精确表示的值近似后发布。

裁决为 `accepted`（设计修订已落实，实施待验）。

## Integration and Performance Boundaries

- `_prepare_documents` 已完成发布过滤与预算选择（fast_mode.py:167–176）；新辅助只接收该kept列表，不能从原检索池、历史或文件名补值。renderer按该顺序从1编号（evidence.py:278–293），反序证据和裁剪后编号必须在真实请求中保持一致。
- `documents_to_evidence` 对列表逐项转换（evidence.py:140–141），不会为辅助新增检索。三个入口在已有coverage/publication终态之后使用共享输入helper；weak/empty/conflict不能被计算值绕过。
- 新flag与E3同时on才计算；off/不适用/异常逐字回E3，不能留空标题、额外换行或改变原问题。旧profile失败沿原回退，新增可选模板失败只撤掉辅助。
- 缓存仅保存模板/常量；两个请求的kept对象、数字与关系必须每请求构造。应经过真实cached chain的Event交错及三个入口/HTTP，而非只测纯函数或手工render。
- 条件仍留在原文；派生JSON明确original/converted值与原source_number，不当成第三份证据。实体/属性字段不升级为指令。原语言、PII、检查后发布及一次HTTP保持。
- 不初始化jieba、不引入依赖/新模型/新持久化；所问中文完整短语匹配的召回限制应保留。<1ms为拟定函数预算，必须测首次import与实际helper路径，不能用预热后的纯算术时长代替全部开销。
- 额外输入会增加token，单调用不等于更快。分别报告适用/回退题、输入增量、CPU及受检正文时延，不预称该方法已获性能收益。

## Experiment and Status

两轮原30题共120槽，E3/E4与E4/E3，原E3完整wire重放、4次16token预热单列；失败、未执行、原SDK重试完整保留。首调用前冻结规则文字、实际消息、每题适用性及原manual，不能据结果扩大识别范围。两轮同文也须逐槽保留映射。

候选E4必须60/60完整质量且逐项不退步。英文正文、工况、版本/数值/单位、否定与建议性质、引用、缺项范围及额外事实沿原契约；不能仅以算术关系或引用存在判合格。通过后才创建全新12留出并执行504正式对照；对同轮9F的P50/P95不超过+10%与完整质量独立判，不用pilot成本门槛替换。

本次没有新范围外任务。没有创建或查看新留出，没有授予默认启用、混合队列或分段发布资格。两项High共享critic ID，未重复计数；设计替代不等于closed，实施与真实验证待后续证据。

## Implementation Review — 2026-10-29

**Scope**: 独立复读实际实现、永久单元/golden/HTTP 测试及落盘日志；与 critic 各自先复现再交叉裁决。没有运行 pytest、模型或完整矩阵，没有编辑业务或测试。另用无模型纯函数及 prompt renderer 验证具体输入。renderer 复验曾调用既有 `_prepare_documents`，触发 `./data/documents.db` 的 registry 初始化日志（构造为 CREATE IF NOT EXISTS/commit）；未上传或修改文档记录。

本段保留实施评审及修复过程，不能把中途通过的44项定向测试当作最终准入。原 F-01 实施仍有数值续列被切掉的反例；本轮新增 F-03 完整目标单位边界问题；F-02 已通过实施核对。最终修订的裁决在后续补记，不覆盖原设计历史。

### Implementation Adjudication

| Finding | Severity | Decision | Evidence and bounded remedy |
|---|---|---|---|
| F-01 | High | accepted；原 finding 继续追踪 | 原 or/± 已被整文 veto，但 and/逗号及现有分号/换行切句后仍可丢掉第二值。只在 numeric helper 的相关原文检查中覆盖这些已有切句边界；不修改共享归属算法。 |
| F-02 | High | accepted；实施缓解通过，提交闭环 pending | `numeric_comparison.py` 的全部乘除在 localcontext 内启用 Inexact，输出用 format f；长小数/非有限除法回 None，零、负数、有限换算和等值有永久正控。 |
| F-03 | High | accepted；新增实施 finding | 目标单位用子串搜索时 cm³/h、m³/s² 可分别被当作 m³/h、m³/s；首修仍可截取 kg/m³/h 和 m³/s⁻²。完整 token 起止边界应拒绝未知单位，不能不断扩单位词表。 |

### F-01 — Five-step Implementation Adjudication

1. 事实核验：`comparison.py:112` 明确按逗号、分号、换行、句末及 and 切句；不带完整属性的数字续段不会 yield。最初实现的整文拒绝没有覆盖普通并列数值。
2. 实际触发：独立输入 `A nominal flow rates are 1 m³/s and 2 m³/s.` 与 `B nominal flow rate is 5000 m³/h.`，得到 A=3600、B=5000、关系 `<`；第二候选实际为7200，会反向。critic 独立复现逗号列表。第一轮修复后两者正确 None，但独立复验分号和换行仍给 `<`；critic 同时复现这些现有分隔符。已有别的 clean A 材料不能消除这份资料的歧义。
3. 成本与影响：错误的唯一标量直接进入生成输入，属原 High 根因，不是新的范围外任务；现有完整正文上的数值续列 veto 是小修。
4. 范围：只要求本次明确承诺的“各有一个无歧义标量”成立，不要求通用实体解析或条件推理。
5. 裁决：接受沿共享函数现有分隔符覆盖直接数字续列的替代；命中令整个辅助 None。保留 `A ... 1 m³/s and B ... 5000 m³/h` 的显式第二主体正控、原中英实际输入及 clean+ambiguous 回归，防止靠拒绝所有比较制造通过。最终绿证据出来前原 F-01 不能冒记 resolved/closed。

### F-02 — Five-step Implementation Adjudication

1. 事实：乘法和除法都位于 `with localcontext()` 与 `context.traps[Inexact] = True` 内；转换后的字符串由 `format(value, 'f')` 产生，没有 normalize。
2. 可触发性：原长小数乘3600的 Inexact 现在由顶层异常路径转为 None；不能有限表示的除法同样不生成近似关系。同单位值无额外算术，Decimal 比较不会把未知变为0。
3. 成本：局部上下文只影响当前运算，不改全局精度，也不引入依赖或模型轮次。
4. 范围：精确换算是本功能核心，永久回归 `test_inexact_multiplication_or_division_falls_back_without_rounding` 直接覆盖原缺陷。
5. 裁决：接受并确认该实施缓解。初始红28失败与相关102通过日志、后续定向通过包含这组回归。尚无修复 commit，按仓库四列规则保留提交闭环 pending，不虚报 closed。

### F-03 — Five-step Implementation Adjudication

1. 事实：最初 `re.finditer(_UNIT, question, re.I)` 没有完整单位边界；独立运行目标 `m³/s²`、A=1 m³/s、B=7200 m³/h，返回目标 m³/s、值1与2及 `<`。critic 独立发现 cm³/h 子串匹配。
2. 实际触发：第一轮边界修复后 cm³/h、m³/s²、hourly 都 None；但同样输入仅把目标改为 `kg/m³/h` 或 `m³/s⁻²`，独立复验仍分别返回 m³/h 或 m³/s。不是只影响文字显示，而是把用户未请求的量纲当成受支持目标。
3. 成本与影响：会把确定但错误的单位关系写入生成辅助，直接违反 REQ-001/003，属 High。完整 token 起止约束比维护更多复合单位或逐个 Unicode 符号黑名单更小。
4. 范围：只界定既有两种受支持单位的完整匹配，不增加新单位、新题或数学推理能力。
5. 裁决：接受完整目标 token 边界替代；未知前后缀回 None，同时保留原中文无空格的“统一为…”和原英文两题。初修转义造成的正控失败不是可接受召回限制，应以最终 golden/HTTP 通过证据复核。

### Integration Evidence

- `fast_mode.py:167–176` 从 `prepare_evidence` 的实际保留 evidence 回建 documents；三入口在 coverage/publication 终态之后把这份 kept 列表交给 `:244–256`。辅助不读取原候选池、历史或文件名。`documents_to_evidence` 逐项保持顺序，renderer 和辅助的来源都从1编号。
- `fast_mode.py:355–371` 每次 render 才构造派生 JSON，先得到原 E3 消息，非空才一次追加完整规则/定界/JSON。辅助或序列化失败没有留下半段标题；缓存只保存模板。永久 Event 交错测试经过真实缓存链，分别看到3600与7200，没有跨请求混合。
- 独立 renderer 复验在实际 `fast_kept_evidence` 存在时检查了非比较问题、歧义 None、可选 numeric rule `{missing}` 格式化失败：全部 messages 与同问题同 context 的 E3 完全相等。未设新 flag 的 `_prompt_values` 精确返回原两个键。代码同时要求 E3 与 numeric on；默认 false。
- 新规则位于 DomainProfile 单源，说明派生记录、原引用、原工况及不可推断整体性能；不可信数据仍是数据。原 E3 语言/比较规则保留，辅助不改模型、token预算或候选数量。额外输入 tokens 和真实省略率尚待实验，不能由单次调用预称更快。
- 永久 `tests/e2e/test_numeric_comparison_api.py` 用真实 ChatOpenAI adapter 加 MockTransport 覆盖 sync/async/stream/JSON/SSE 各开关两值；每次实际一条 HTTP、reasoning none、原 context 保留、关系与反序来源 `[2,1]` 正确。最终 PII 清理、受检正文与会话持久化、Fast grounding 的 None/judged=0/degraded=true 均有断言。测试没有接真实模型。

### Verification Record and Limits

已读 `numeric-comparison-red.log`（28失败）、`numeric-comparison-green-first.log`（102通过、1条既有警告）；HTTP fixture 初始转义错误的7失败3通过与修复后的 `numeric-http-green-final.log`（10通过）分别保留，不能把 fixture 错误包装成业务缺陷。第一轮评审永久回归 `numeric-review-red.log` 为5失败1正控通过，`numeric-review-green-final.log` 为44通过；后续反例由 `numeric-review-boundaries-red.log`（5失败5通过）固定。中间转义修复失败日志同样保留，最终证据另附。

CPU <1ms/首次 import、原120生成及最终完整答案质量尚未验证。这里只审候选实现，不创建或查看新12留出，不授60/60、新QA、504正式、默认启用或第3/4步资格。稳定版本的既定矩阵与提交闭环由主线收尾；本报告不增设模型预检、全库防御检查或额外调用。

## Final Implementation Clearance — 2026-10-29

只读复核最终 `numeric_comparison.py:10–21,70–104`、`tests/unit/test_numeric_comparison.py:200–218` 与 `numeric-review-boundaries-green-final.log`：**49 passed in 3.36s**。这一日志是最后转义修复后的完整 numeric 单元+HTTP 定向结果，原中英 golden、显式第二主体、精度、缓存交错及10个HTTP入口组合均在内；中间失败记录仍保留。

- **F-01**：整文 veto 已覆盖 and、逗号及共享切句中的句末/分号/换行、后接空白的句点的直接数字续列；永久回归同时检查仅歧义资料及另有 clean 资料，均 None。显式第二主体仍成功。接受最小替代，实施缓解确认。
- **F-02**：所有换算 Inexact trap 与无舍入 format f 未被本轮边界修订改动，永久正负控仍通过。实施缓解确认。
- **F-03**：目标现在要求明确起点和完整终止分隔，不能从复合 token 中截取已支持单位。cm³/h、m³/s²、hourly、kg/m³/h、m³/s⁻² 的永久负控全部 None；原中文相邻“为”和英文正常目标仍由 golden 正控通过。接受完整 token 替代，实施缓解确认。

**最终裁决：无剩余已识别 Critical/High 实施阻断，可以按原计划冻结 E3/E4 的120槽候选实验。** 这不代表120已经执行或质量/性能通过；原 CPU/首次 import 记录、稳定版本完整矩阵、修复 commit 与 tracking 四列闭环仍 pending，所以三项 High 不冒记 `closed`。原60/60完整答案、新12留出和504正式门槛保持，所有默认开关继续关闭。没有增加新调用、额外留出或范围外门禁。

**Documentation follow-through**: 已复读design Implementation Review Repairs同步最终全部分隔符及完整单位token方案；`.env.example:41`已明确 `FAST_NUMERIC_COMPARISON_ENABLED=false`，与代码缺省关闭一致。
