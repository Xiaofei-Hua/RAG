# Critic Report — Phase A Completed Results

**Review target**: `docs/research/artifacts/phm-thinking-context-phase-a.json`，本轮P5/P7的冻结corpus、registration、manifest、90个result、原始request/response/stream、工具事件及cleanup。
**Review date**: 2026-09-14。
**Method**: 独立只读SHA、JSON与原始流解析，重算严格分、工具协议及分档汇总；没有运行模型、GPU、服务或测试，没有修改代码/语料/结果，也没有重评模型thinking中的潜在答案。只写本报告。

## Summary

- 新增Critical/High: **0**。
- 826份artifact源文件SHA全部匹配，45对输入及初始请求单因素关系成立，未发现分母或主评分错误。
- P7工具题达到本轮18/18，但总体仅19/45，QA为1/27；**Phase A不构成总体能力达标或正式留出通过**。
- 四个旧8K工具失败在本轮off组复现、on组成功，是有限配对观察，不是生产代码缺陷修复或普遍8K问题已解决。后续探索和真正PHM迁移仍按冻结设计执行。

## Frozen Inputs and Complete Denominators

**praise (non-blocking)**: `phase-a-registration.json`在两组开始前存在；其两个corpus manifest SHA均匹配，每组运行manifest保存的corpus副本与原文件一致。登记的focused_eval/focused_cases源码SHA分别匹配两个run的代码快照，没有用运行后的代码替代实际版本。

两组schedule均为45个唯一ID，实际result集合和completion的completed顺序完全吻合，not_executed为空。45对case文件逐字一致；逐对完整比较`request-0.json`，唯一不同顶层值为think=false/true，model、messages、tools、options及case.seed相同。后续请求因模型产生的thinking和工具事件不同而自然变化，不能要求它们仍逐字相同。

每组是15个基础场景×3长度，合计90次观察，不是90个独立业务问题；两组均用已暴露的1101/2202/3303，只能作为探索。18/18工具和41/45总体条件须联合判断且还需真正未暴露留出，不能把本轮工具子集通过替代整体验收。

## Scores Recomputed from Raw Cases

逐案独立解析最终JSON，按原expected精确字段集合、类型和值重算strict_correct，并由真实记录的工具名称/参数、跨step顺序和返回DTO核对tool_events；事件均能在对应原始response的tool_calls中找到。最终主分与完整工具协议、严格答案及done_reason=stop一致。重算artifact各长度的成功数、零调用、QA耗尽、事实诊断、用量与峰值，没有发现不一致。

| Target | P5 strict | P7 strict | P5 tools | P7 tools | P5 QA | P7 QA | P7 QA output limit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4K | 9/15 | 6/15 | 6/6 | 6/6 | 3/9 | 0/9 | 9/9 |
| 8K | 6/15 | 6/15 | 2/6 | 6/6 | 4/9 | 0/9 | 9/9 |
| 16K | 2/15 | 7/15 | 1/6 | 6/6 | 1/9 | 1/9 | 8/9 |
| Total | **17/45** | **19/45** | **9/18** | **18/18** | **8/27** | **1/27** | **26/27** |

P5为45个completed终态；P7为19个completed和26个output_limit，合计完成45项测量，不能写成45个completed终态或45个成功。两组均safe_to_continue=true、主分可得、unknown=0；没有timeout或基础设施异常被改计为质量0分。

### QA: Facts, Citations and Exhausted Output

P5核心事实诊断为26/27，但严格QA仅8/27：18个案例的核心事实字段正确，仍因引用编号/顺序、字段名或类型等严格契约不满足而失分。核心事实诊断显式排除source/sources，不能称这些18案全答案正确或全都只是无害包装差异。唯一核心事实失败为`version_conflict-s2202-t8192`：实际选择旧175天/OLD-99，expected为当前55天/VER-e50df9fe9772，是有效期选择错误，不能归为纯格式错误。

P7的26个QA耗尽均独立检查原始NDJSON：终态done=true、done_reason=length、eval_count=4096，thinking非空且与保存的response一致，最终content为空。它们是在所给每次4096生成预算内未产出最终答案的可观测模型任务失败，计0符合原评分；不是timeout、unknown，也不能说“正确答案只有格式错”。本reviewer没有从thinking抽答案补分，knowledge_correct=0表示最终可交付答案未满足，不证明模型完全没有获得事实。

因此19/45较17/45多两个总体成功掩盖了明显的子任务取舍：工具改善与QA交付下降同时发生。不能把它称为总体可靠性验收通过、充分输出预算下的能力上限或应全局开启Thinking的证据。

## Four Historical 8K Tool Cases

四个旧corpus文件与本轮对应case字节匹配，旧历史result和本轮P5均score0、无工具事件；本轮P7均完整成功：

| Case | Historical / new P5 calls | P7 actual valid sequence |
| --- | --- | --- |
| tool_chain-s1101-t8192 | 0 / 0 | step0 lookup_asset → step1 read_timeseries → step2 lookup_manual |
| tool_chain-s2202-t8192 | 0 / 0 | 同上，均使用该案上一工具返回的型号/架次/参数 |
| tool_chain-s3303-t8192 | 0 / 0 | 同上，均valid=true |
| tool_single-s3303-t8192 | 0 / 0 | step0 lookup_manual，top_k为整数3 |

P5本轮原文分别出现未查询即给出null、猜测峰值/阈值、错误结构或猜测维护周期等表现；不是执行了依赖链却仅最终JSON包装不符。P7的1次或3次调用及最终严格答案均可在原始响应与事件记录中核对。它们是真实模型发出的调用，对接的是受控模拟PHM工具；不称为已运行Java/数据库/算法的真实PHM链。

“四对从零调用失败翻转成功”是准确描述。对外原生流的结构化调用事件为空，不足以独立证明内部从未形成过工具意图或完全排除所有解析器因素；同seed、同请求差一个开关也不能由一次翻转证明普适机制。8K档总体仍是6/15，不应只报告四个改善而隐藏QA下降。

## Usage, Resources and Ownership

P5/P7分别有60/81次计分生成请求，所有step的正整数usage、模型名、digest和65536实配一致；缺样本、采样未完成或显存余量不足的负例没有出现在本批原始采样中。两组确为`isolated_model`，没有共享RAG proof，不作为16GB共享部署验收。

目标4K/8K/16K与实际输入不同：P5首请求范围依次2,171–2,922、6,267–7,018、14,459–15,210；P7依次2,169–2,920、6,265–7,016、14,457–15,208。仅切Thinking也会通过模板改变两个输入token，不能将“相同原始messages”写成“实际token数完全相同”。全部步骤最大实际输入分别15,308/15,896，整卡观测峰值分别12,482/12,491MiB，不能据此推导接近64K全满的质量。

两组preflight均记录空驻留；cleanup均owned=true，前置驻留digest与各案一致、context65536，随后有unload响应且after为空。P5卸载后P7启动，未复用P5未卸载状态为拥有证明。本节确认的是这些持久回执，不进行当前服务状态操作，也不把它们转换为正在准备的0.34后端所有权证明。

顺序P5后P7已经预注册，seed相同但位级确定性未证明。分档耗时中位数可以作为本批观测，不能将模板、输出长度和工作量差异忽略后宣称纯推理速度因果。尤其P7的长QA耗时主要对应完整4096输出，不能与P5短答案当作等输出预算已实际消耗的对等吞吐比较。

## Delivery Interpretation

Phase A artifact内容和原始证据一致，新增C/H为0。主中文报告当前Results仍标待填，本reviewer不把占位视为错误成绩，也没有提前审定完整报告。填入时应同时保留工具18/18、总体19/45、26/27 QA耗尽、P5事实/引用/严格区别及原生模拟工具范围；不得据此宣布总体能力已达标或跳过真实PHM与新留出。

本次没有改变任何原始分数，也不提前关闭其他设计/实现finding。后续后端、背景、引用或预算实验仍按各自冻结协议和完整分母进行。
