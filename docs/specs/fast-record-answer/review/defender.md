# Defender Review — Fast Record Answer

**Date**: 2026-10-29  
**Scope**: 本功能三段式、`../../next-stage-notes.md`、冻结 Fast504 原始结果及现有实现；先独立读审，再复读 `critic.md` 并裁决 F-01。  
**Verdict**: 0 Critical、0 High；1 Medium 方法澄清已按设计修订解决。QA36 结束、三段式与评审逐字归档后，可进入 E6/E7 的红绿实现；尚未授予真实实验成功、默认开启或第3/4步资格。

## Independent Assessment

本次独立复读了 `comparison.py`、coverage、语言提示及实际 Fast prompt 组合边界，并从 `fast-numeric-expression-formal-v1-20261029/r1-E5-c1/acceptance.json` 核对四个相关完整答复与有序证据；与完整留出审核中的对应记录相同。本人此前完整审核的旧非比较 204 槽仍保留为 9F 96/102、E5 102/102。比较与新留出的全量裁决引用各自独立报告，不冒称本次重新实审全部 504 槽。新留出 E5 54/72、版本题 6 次逐槽退步以及原性能失败都不能被本设计回写。

### E6: Subject Continuation and Language

真实版本资料以完整的“沙汀接口盒V5.2/V5.7”建立主体，随后出现硬件型号、固件版本，才给连续输出模式和 6/10 路。现实现 `core/retrieval/comparison.py:116` 建立 owner，`:121` 的字段分支不识别这两个字段，`:131` 清空 owner；问题不是文件名推断或版本实体缺失。峦港资料同样在待机输入功率 4.5 W 后明确说未提供额定输出功率，当前 owner 丢失阻断了这条可据以说明缺口的证据。

设计 `design.md:11` 只扩三个字段和既有赋值边界，保留完整实体匹配、peer 切换/提及及归属检查（`comparison.py:92`、`:137`、`:140`）。字段延续本身不直接产出所问数值；仍需所问属性匹配（`:151`）和原相关性分数/阈值（`core/retrieval/coverage.py:38`、`:81`）。因此允许后续“未提供额定输出功率”进入原生成路径，不等于把 4.5 W 当额定输出功率，更不等于缺值变 0。完整真实句序、任意值和错主体/错版本负控已经在 `design.md:27`，无需扩大成通用谓词解析器。

Sable 原问题去掉 According to 前缀后是 `how long does ...`；现 `_ENGLISH_MAIN` 只接受 how 后直接接助动词（`core/prompts/answer_language.py:21`、`:47`）。加入这一有限句型，且保留先处理显式语言、冲突、引句及不确定返回 None 的顺序，符合实际缺陷范围。

原 Cobalt 答复数值关系、单位换算与不同静压限制已经通过冻结事实要求，内部定界符另记呈现缺陷。新规则只能改善后续呈现，不事后改判旧槽，不靠输出后删改或补结论取得通过。

### E7: Compact Evidence Answer

现提示明确要求先依据、再直接回答（`core/prompts/domain_profile.py:70`），正式数据也呈现重复事实。将必要事实、回答和紧邻引用合成一次表达，是有实际成本依据的候选；缩短程度和真实收益仍须测量，不能先声称等价或更快。

`design.md:15` 保留比较 guidance、数值表达式、语言、完整证据和 reread，仅在原 evidence-led 与新默认关闭 flag 同时开启时选紧凑模板，因素隔离合理。现 `_get_prompt` 外层异常会返回 `_stream_prompt, False`（`core/fast_mode.py:378`），因此新模板必须先局部验证并退回旧 evidence-led；设计已明确禁止借此丢掉原引用。实施应按既定 actual-input 回归验证 flag 关闭、无 evidence-led、空/不合法模板时的原引用、语言与编号，不另增生产校验框架。

研究依据的使用也适度：[spaCy 官方说明](https://spacy.io/usage/rule-based-matching)支持对有限、明确结构使用规则，并区分需要统计泛化的复杂任务；[EntityRuler 实现](https://github.com/explosion/spaCy/blob/master/spacy/pipeline/entityruler.py)展示了匹配排序及实体重叠处理。这只是方法启发，不能证明本项目 owner 规则或紧凑答复有效，不需要引入新依赖。

## Critic Adjudication

| Finding | Severity | Decision | Evidence and Resolution |
|---|---|---|---|
| F-01：诊断“不恶化”缺少固定统计量和生成分母 | Medium | accepted；设计已解决 | `design.md:31` 固定各臂 18 槽、完整质量和单次生成前提、首受检正文/生成区间各 P50/P95、线性插值及比值 ≤1.0；缺测 None，不按成功子集选择。原正式 9F ≤+10% 门槛不变。 |

F-01 的五步裁决：原文确实没有定义“不恶化”究竟比较哪个统计量；同一组存在尾部变化或缺测的数据可以因此获得不同结论，触发真实可达。补齐现有选择条件成本低，属于 REQ-006 的实验归因范围；不需要新模型调用、额外实验臂或更宽松阈值。当前修订直接固定原条件，因此接受，不以另一个门槛代替。

旧 E5 基线冻结的实现注意已落在 `design.md:13`：不能只还原 prompt。须保留旧 owner 函数、旧 English regex 和旧 numeric 规则；`core/retrieval/numeric_comparison.py:7` 的静态导入别名也要使用旧函数。首次导入前恢复或同时恢复别名均可，按设计用真实历史 HTTP mock 与旧两弱拒答槽的 0 生成回归核对即可，不追加真实预检调用。

## Experiment Scope and Limits

54 请求的三个臂用于分开识别旧行为、修复收益与压缩提示边际影响；三个已复现规则/呈现修复放在 E6 内，再按对应诊断槽解释贡献，已经足够，不建议拆成更多真实臂。E6/E7 各 18/18 全质量后才比较完整测量；旧 E5 从 0 到 1 次生成的新增回答成本单列。168 请求继续覆盖已暴露 42 题，每臂 84 槽，不能将六题诊断代替完整回归。

18 槽的 P95 仍是小样本描述，选择通过不证明泛化或正式性能。首受检正文不是原生首 token；generate span 是观测区间，不等于纯解码或排队。压缩后任何遗漏条件、否定、建议、版本、缺口范围、关系或附加无依据事实仍按完整答复失败处理。

后续新留出只能在开发资格满足后独立冻结。旧 42 题已暴露；拟议 54 题/648 请求目前是计划，尚未建立或预授通过。最终同轮 9F、c1/c4、原完整质量与 P50/P95 预算仍有效；默认及第3/4步继续关闭。

## Review Activity

仅只读源码、文档、已有原始数据及所列官方研究来源，并写本 ignored 报告；未运行测试、模型或检索，未修改业务、原始实验数据、tracked 文档或 HEAD。无另立的范围外问题或防御门禁。

## Supplemental Adjudication — F-02 Firmware Version Ownership

**Date**: 2026-10-29。本节保留并更新前述初审快照。新增直接反例表明，原先“保持完整 peer 检查”不足以覆盖新固件字段分支；修订前确有 1 项 High。已独立复读最新 REQ-001、`design.md:11`/`:27`、tasks 及 critic 的 F-02 和最终替代裁决。

| Finding | Severity | Decision | Design Resolution |
|---|---|---|---|
| F-02：固件字段延续可把另一版本数值留给原 owner | High | defended-with-alternative；仅设计层面，未 closed | owner==anchor 且 anchor 有唯一明确 V 版本时，新增固件字段只允许唯一完整同版本延续；不同、复合或不可确定则清 owner 并 continue。不转 peer，不由文件名补主体，不把 V5.2/V5.20 数值化合并。REQ-001、`design.md:11`/`:27` 和任务均已写明。 |

### Five-step Decision

1. **事实核验**：`core/retrieval/comparison.py:116`/`:118` 由“某盒V5.2配置记录”建立 owner；`:102` 的 mentions 匹配完整主体“某盒V5.7”，不会被单独的“固件版本为V5.7”命中。原代码在该未识别字段处清 owner（`:131`），拟新增字段若无版本限制就会取消这次清除。因此该问题由本次扩展直接引入，初审不能以既有 peer 检查反驳。
2. **触发可达**：完整反例“某盒V5.2配置记录。固件版本为V5.7。在连续输出模式下，同时输出通道数为10路。”中，新字段与后续“在…”都延续 owner；最后目标属性满足 `:151` 的词项条件，会产出错误 witness。不能期待后续模型自行纠错来证明 coverage 归属正确。这里只做静态控制流推演，没有执行 helper 或测试。
3. **成本与影响**：影响是版本—数值身份错误，High 合理。用新增固件字段内的局部完整 token 比较和一次清 owner 处理，成本小于扩大主体解析或增加模型判断，直接对应真实算法边界。
4. **范围**：属于 REQ-001 已要求的“版本不同不得跨用”；不属于另一个功能，也不涉及硬件型号的通用一致性解析。原无明确 V 版本主体、赋值前缀、peer/陌生主体与相关性阈值保持既定范围。
5. **替代证明**：最新设计对反例识别到 V5.2 与 V5.7 不同后清 owner 并 continue。后续“在…”和属性句没有完整主体，不能重新建立 owner，`:134` 阻止产出该 anchor 的 witness；原 `core/retrieval/coverage.py:54` 随之保留 None，不变成 0。只见裸 V5.7 不足以把 owner 转给 peer。同一唯一完整 V5.2 仍可延续，再经过原属性与 peer 检查；V5.20 不能因前缀或浮点归一被误当 V5.2。该替代已在三段式落盘，接受为设计层面的等价局部缓解。

### Implementation Boundary

永久回归已列完整反例、同版本正控、V5.2/V5.20、复合或不可确定字段、无版本主体及原 peer/陌生主体边界，并要求 witness=false 传递到 coverage=None。后续应在实际新增分支上保留红→绿证据及独立实施复核，再按仓库四列闭环决定是否 closed；当前没有实现提交或运行证据，不能标闭环完成。

E6/E7 共同采用这一修复，旧 E5 继续冻结原 owner 函数及 numeric 导入别名；54/168 对照和既定门槛不变，无需增加真实模型臂或预检。当前无剩余设计准入阻断；主线已报告 QA36 结束，可在逐字归档三段式后进入红绿实现。P4 核验引导语属于另一个待审设计，不纳入本裁决，也不改写 QA 已出现的真实失败。本次仍仅追加本 ignored 报告，未运行模型、测试或修改生产代码及 HEAD。
