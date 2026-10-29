# Implementation Critic — Fast Record Answer

**Date**: 2026-10-29  
**Mode**: 完整critic；实际工作树diff、永久回归、保存的红绿日志与冻结诊断协议只读复核。与P4分开裁决，未以defender结论替代检查。

## Verdict

- 新增Critical / High / Medium / Low：0 / 0 / 0 / 0。
- **E6/E7当前实施无剩余阻断，可在主线完成Ruff及冻结后进入原54槽诊断。** 尚未授予真实质量、性能、默认开启或第3/4步资格。
- 原High F-02的替代已落实并有永久红绿证据；仍保留`defended-with-alternative`，提交四列尚未补齐，不提前标`closed`。

## Findings

无新增未解决finding。临时基线回归中发现的换行转义问题已在本次评审结束前修正，见下方验证记录；没有扩大生产修复范围。

**praise (non-blocking)**：实现把新增字段限制为三个具体赋值入口，并在当前明确版本主体上加局部清除规则；没有把未知归属当作低分支持。compact失败在替换旧规则之前处理，保留原引用、语言和比较路径。

## Implementation Assessment

| Area | Evidence and assessment |
|---|---|
| E6 field ownership | `core/retrieval/comparison.py:119`仅在已建立owner的路径放行硬件型号、固件版本、待机输入功率的原赋值前缀；未创建owner、未从source补主体。原启动字段、完整peer提及、陌生起句、最长主体和属性检查仍在。 |
| F-02 version boundary | 当前owner等于anchor且anchor有唯一明确V版本时，固件字段须完整匹配单个同版本赋值；不同、复合或未知字段清owner并continue。casefold只处理大小写，不转float，V5.20不能等于V5.2；不会把裸版本转给peer。无版本主体保留设计允许的原延续路径。 |
| Unknown and kept evidence | `coverage.mark_facet`仍只在witness成立时保留原有效相关性，否则score=None/content空。永久新负控直接断言该None；原低相关性、缺分数、裁剪后重检和helper异常用例保留。未改阈值、预算、状态或kept范围。 |
| Language | `core/prompts/answer_language.py:21`只将how long纳入原助动词结构；According to、显式语言优先、引句屏蔽、其他语言/不确定None仍使用原控制流。新增正负控覆盖这些相邻边界。 |
| E7 scope and fallback | `core/fast_mode.py:280`同时要求evidence-led和默认false的compact flag。新规则先以既有占位参数局部校验，成功才替换本地rules；缺失、空、未知占位和非法格式继续旧evidence-led，不触发外层无引用回退。关闭或无evidence-led时消息完整相等的回归已保留。 |
| Prompt meaning and generation | 新compact模板将必要事实、答复和引用合写，仍显式保留条件、版本、单位、否定、建议、缺项范围、语言和比较guidance；numeric规则仅增加禁止数据定界符外显。原数值派生、问题复读、/no_think、一次生成和检查后发布均未更改。模板有效性不等于模型已满足这些语义要求。 |
| Default and state | `.env.example`为false，实验FLAGS映射仅新增compact项；没有新shared_state、单例请求状态、持久化或模型调用。E6位于原可选比较/语言辅助路径，E7是独立开关。P4的entail模板变更不会混入本轮Fast全部judge flags关闭的配置。 |

## Verification Read

本评审未运行测试或业务函数，直接读取以下已保存执行结果及对应测试源码：

- `fast-record-answer-local/unit-red.log`：原实现8失败；包含两类字段失联、how long和新提示契约。
- `api-red.log`：4个真实workflow到API的mock后端用例原为weak、4次检索、0生成。
- `f02-red.log`：仅放行字段的naive实现4失败/5通过；不同版本、V5.20、复合和未知字段均能触发错误继承。
- `targeted-green-final.log`：197通过、1条已有jieba警告，3.90s。永久9参数回归同时检查witness及coverage=None；真实ChatOpenAI/MockTransport覆盖JSON与SSE、两类资料，断言2次检索、1次生成、完整实际证据和未测grounding=None。
- 初次`targeted-green.log`的4个失败来自把应用固定未核验提示/免责声明也要求等于模型正文；最终测试允许原发布尾注，未改发布代码或抹去初次日志。
- `record-intro-full-matrix.log`：2482通过、6跳过、3警告，273.10s。此为主线保存的完整矩阵结果，不与197重复相加。Ruff由主线完成后记录。

## Frozen Comparison and Readiness

已静态核对旧E5归档：`comparison-e5.txt`和`answer_language-e5.txt`分别等于当前冻结HEAD的原文件；恢复同时设置comparison模块及numeric模块的静态owner别名，并恢复旧English regex和三条旧提示规则。新临时回归使用历史四个完整实际HTTP payload对象逐字比较，两个旧weak用例要求仍无可生成支持；不是只比较flag名称。

评审过程中临时probe的SSE/context字符串使用了双反斜杠换行，另QA的P1读取未去掉真实结尾LF。主线保存`frozen-probe-first.log`的2失败后修正；当前代码已复读，`frozen-probe-green.log`为30通过、1条jieba警告，3.40s。这修复了冷路径验证，不是生产算法收益。

`pilot-protocol-v1.json`六个完整case对象与原正式42中对应对象相等，57份语料整体未变。当前协议已统一为54请求、9次原短预热、E6/E7各18槽；旧E5没有使用修复后的owner别名或how long规则。E6/E7仅compact一项不同，两类弱拒答恢复造成的0→1生成成本单列。

选择E7仍须两臂完整18/18质量及单次生成/测量可用，再对全18槽client TTFT和唯一generate区间的P50/P95作未舍入四比值≤1.0判断；缺测None、不使用成功子集。随后原42的168对照、新独立留出及同轮9F正式门槛仍待，当前局部绿测不授予上述资格。

F-02当前四列状态：修复位置及意图已明确；naive红与最终绿已读；永久回归已固化；**修复提交待主线记录**。本评审未修改业务代码、原始结果或HEAD，也未调用模型。
