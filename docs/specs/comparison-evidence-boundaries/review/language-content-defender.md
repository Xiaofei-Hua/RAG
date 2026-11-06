# Language Content Defender

## Decision

独立核对 REQ-007、design 末节、现有 `answer_language_hint` 及其边界用例：新增 findings 0，可按该最小范围编码。当前 cp01 实测仍失败，Thinking 继续不启动；本结论不替代同三来源真实输出验证。未改源码，未运行测试或模型。

## Facts and Scope

当前 `_UNRESOLVED_REQUEST` 无条件包含词级 `say`，并在主语言识别前返回 None。cp01 原问题的 “and say which has the larger value for each property” 是普通比较内容要求，现有 `_ENGLISH_MAIN` 本可识别其 `Compare the ...` 主句。因此限定豁免直接切中已复现的确定性误判，无需改检索、证据归属或实体规则。

同意仅在未解决语言要求的检测副本中去掉符合条件的 `say`：后接 which/what/whether/how，同一分句不含词级 `in`。保留后续全部文本，沿用现有标点分句边界；其他 `answer/write/language` 等检测仍有效。原问题、显式语言解析、引用与代码块处理、否定/冲突路径及传入模型的内容均不变。未识别语言继续 None，不扩大支持语言清单；同分句的 “say which ... in French” 保持保守结果。

该调整只修语言 hint 的已证实逻辑错误。cp01 的“苇溪风机是 Wickmere 中文译名”在实际输入中没有依据，属于用户可见事实错误；不能先验断言强制英语就能消除它，也不能将其降为措辞问题。认可 critic 的 F-CEB-DEV-01 实质判断及本次设计无新增阻断的结论。

## Validation Boundary

既定定向红绿应覆盖普通内容用法、含 in 的未支持语言、既有否定/冲突/引用，以及 Fast/Deep 的实际提示渲染；不追加通用语言理解门槛。随后只重放同模型/预算、原问题与完整25文档下的 cp01，核对三份实际 kept、两属性换算/85 Pa/引用、正文语言和无据别名。任何实质错误仍保留失败；单题成功后再进行全12开发复验与 Thinking。原 U2 失败记录保留，单次已暴露题重放不构成新盲测、稳定性或默认资格。

## Implementation Review

首轮七行实现确实只改 `unresolved` 检测副本；`text` 与原问题、显式目标解析及后续提示不改。已只读核对 `language-red.log` 的6失败/47通过、`language-green.log` 的90通过；JSON/SSE 多属性 E2E 在真实 adapter 上同时断言正文语言为英语、完整证据进入请求且仅一次生成。没有自行运行测试或模型。

发现一处已批准边界的实现偏差，其他范围一致：

| Field | Finding |
|---|---|
| id | F-CEB-LANG-01 |
| severity | High：critic 模板 §2 的生成热路径具体边界失效；初报 Medium 经量表复核更正，不扩大修复范围 |
| location | core/prompts/answer_language.py:48 |
| symptom | `Compare the rates in French and say which is higher.` 的检测副本会去掉 say，随后由 `Compare the` 推导英语；旧路径因 say 保持 None |
| impact | 同一分句中前置的未支持语言要求会被新提示错误覆盖；这是用户正文语言义务，范围有限但不是内部无影响差异 |
| root_cause | `(?!...\\bin\\b)` 仅检查 say 后的分句后缀，不满足设计“当前完整分句无词级 in” |
| recommendation | 仅将 in 检查收窄到 say 所在完整分句，再去除该 say；不改语言名单或原问题，也不扩通用解析 |
| verification | 已只读核对 `language-review-red.log`：该前置 in 用例真实1失败/45通过；`language-review-green.log`：修复后定向91通过，含原边界和实际提示回归 |
| status | verified-by-test-test_language_hint_is_bounded_and_explicit_instruction_has_priority；修复 commit 待主线程冻结后补入 tracking，不提前标 closed |

## Fix Verification

最新实现用捕获标点的 `re.split` 保留分隔符，先对每个完整分句检查词级 `in`，仅对不含该词的片段替换限定内容用法的 `say`，最后拼回检测副本。前置/后置 in 均保留原 say 和 None 路径；后续文本、原问题及目标语言解析没有被删改。该修复与已批准设计一致，当前未修复实质阻断0，可冻结单题重放。

此确认仅闭合确定性语言边界。cp01 实际别名错误与整答质量尚待同三来源真实重放，不宣称已解决，也不将开发结果升格为默认资格。未自行运行函数、测试或模型。
