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
