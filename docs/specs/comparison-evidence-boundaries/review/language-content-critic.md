# Language Content Critic

## Decision

独立只读复核 REQ-007、design 的 Followup 及现有语言 helper/边界测试。新增 Critical/High/Medium/Low 均 0；**可按所述最小范围编码**。本结论允许验证修复，不表示 cp01 实测已通过或可启动 Thinking。未执行测试或模型。

`praise (non-blocking)`：实际 cp01 的 “and say which ...” 被 `core/prompts/answer_language.py:17–19,47–48` 的全局 say 命中，导致泛化语言提示；去除该误判直接切中已证实的确定性问题。设计已明确：别名幻觉的唯一因果尚未证实，不以修复 hint 代替完整输出复核。

## Boundary Review

- 仅在未解语言检测的副本中豁免 say + which/what/whether/how，原问题及其后内容完整传给模型；不能删除整分句，从而吞掉 write/answer/language 等真正未解指令。
- 同分句中的词级 `in` 保留保守分支；“say which ... in French” 仍 None。复用既有标点分句边界即可，不扩大语言名单、实体别名或检索/kept规则。其余显式、冲突、否定、引用及代码块判断继续原路径。
- 普通英文 compare 问句在豁免后进入既有 `_ENGLISH_MAIN`；显式中文/西语仍先于问题主语言。Fast/Deep 继续共用 helper 和单一来源提示，不增加调用、重试、预算或发布绕行。

## Verification Scope

既定定向红绿覆盖普通内容用法、带 in 的未支持语言、原有否定/冲突/引用用例及 Fast/Deep 实际渲染即可；没有新增无关矩阵门禁。随后冻结同模型、预算、原问题及完整25文档，对 cp01 只重放一次，核对实际三来源与正文。英语、两属性/换算/85 Pa/引用和无据别名均须检查；任何事实错误仍保留失败。单题成功后再进入既定全12开发与 Thinking，旧 U2 原始失败继续保留，复验不称盲测。


## Implementation Review — 2026-11-06

仅检测副本的修改、原始 text 与显式语言分支保留均与设计一致。已只读核对 `language-red.log`（6 failed /47 passed）和 `language-green.log`（90 passed /1 warning）；新增 Fast JSON/SSE 回归确实核对实际请求含英语提示，既有 None/单次生成断言保留。上述验证没有覆盖下列 in 位于 say 之前的同分句情况，故当前实施结论为 **需一处窄修正**，不是全量重测要求。

### F-CEB-LANG-01 — in 的前瞻未覆盖 say 之前的同分句

`issue (blocking, must-fix)`

- **id**: F-CEB-LANG-01
- **severity**: High。按 critic §2，生成热路径的未支持语言保护边界被放宽；不是仅命名或文档欠定义。
- **location**: `core/prompts/answer_language.py:47–52`；REQ-007/design 明确的“该分句不含 in”豁免条件。
- **symptom**: 对 `Compare the rates in French and say which is higher.`，旧实现因 say 返回 None。新 regex 只检查 say 后是否有 in，会删掉 say；余下未解词检查通过，原 text 命中 `_ENGLISH_MAIN`，最终强加英语。此结论由源码逐分支静态推导，critic 未执行函数或测试。
- **impact**: 本应保持未知并让原问题处理的未支持法语要求被英语 hint 覆盖，违反已审的完整分句保守边界。
- **root_cause**: `(?!...\bin\b)` 仅向 say 后扫描，没有涵盖同一分句的前缀。
- **recommendation**: 只将 guard 收窄为完整分句没有词级 in 时才豁免 say；仍只改检测副本，不删后文、不增语言名单或模型调用。
- **verification**: 加上述同分句前置 in 的直接回归，须仍返回 None；保留已有后置 in 的 None、正常 say which 的英语及显式中文优先断言，按既定定向范围红绿即可。
- **status**: verified-by-test-test_language_hint_is_bounded_and_explicit_instruction_has_priority


## Fix Confirmation — 2026-11-06

已只读确认 F-CEB-LANG-01 修复：先以保留分隔符的 `re.split` 得到完整分句，分句任意位置含词级 in 就完整保留；仅不含 in 时豁免普通 say 内容用法。修改仍局限于未解指令检测副本，原 text、其余词、显式/冲突语言逻辑和后续主语言判断保持不变，没有新增模型或检索行为。

`language-review-red.log` 实证前置 in 反例误返回英语（1 failed /45 passed）；修复后的 `language-review-green.log` 为 91 passed /1 warning，直接反例和已有后置 in、普通内容/显式语言、Fast JSON/SSE 路径均保留。critic 未执行测试或模型。

**当前实施无未修复阻断，可提交并按已审方案进行同题完整三来源真实重放。** 历史 High 1 已有源码和直接回归确认；fix commit 待执行方归档，不提前写流程 closed。F-CEB-DEV-01 的实际生成缺陷仍等待该真实重放，不能用此次定向测试直接宣称修复或启动 Thinking。
