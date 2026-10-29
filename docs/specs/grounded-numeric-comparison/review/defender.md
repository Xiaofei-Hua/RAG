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
