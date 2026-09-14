# Phase A Defender Results Review

**Review date**: 2026-09-14  
**Artifact**: `docs/research/artifacts/phm-thinking-context-phase-a.json`，SHA256 `f3a75b04da5f4b025a7d4699558b0a84217d69542e166a8717a9c10ce31eb26b`。  
**Method**: 独立只读重算来源SHA、配对、原始JSON及流记录；未修改代码/原始结果、未运行测试、模型、GPU、服务或下载，仅写本报告。

## Result

派生artifact与原始证据一致，本次有界结果审查没有新增 Critical/High。P7在本组工具题上的改善成立，但不能表述为通用质量全面改善：总严格通过仅从17/45到19/45，工具从9/18到18/18，QA从8/27到1/27。

| Input target | P5 tools | P7 tools | P5 strict QA | P7 strict QA | P7 QA output limit |
|---|---|---|---|---|---|
| 4096 | 6/6 | 6/6 | 3/9 | 0/9 | 9/9 |
| 8192 | 2/6 | 6/6 | 4/9 | 0/9 | 9/9 |
| 16384 | 1/6 | 6/6 | 1/9 | 1/9 | 8/9 |

P5的9个工具失败全部没有工具事件，长度分组分别为0、4、5个漏调用；P7全部18个工具案例的名称、参数、返回DTO、跨轮依赖和最终严格答案均匹配计划。工具题仍有既定业务步骤指导，这证明本组工具选择/依赖执行成功，不代表自由规划或原版PHM服务链全部通过。

P7的26个QA失败均只有一次生成，原始停止原因为length、eval_count恰为4096、最终content为空，均是可观测的质量失败0，而不是基础设施unknown。这支持“当前Thinking与4096预算下没有交付可评分最终答案”，不能推断模型不具有相关知识。唯一QA成功为 `multi_hop-s1101-t16384`，3813输出tokens后给出正确JSON。P5的最终答案知识诊断为26/27，但严格QA只有8/27；格式、字段、引用顺序和严格评分不能被知识诊断替代。

## Independent Reconciliation

- 826个来源文件SHA全部匹配；两组corpus各45个唯一ID与completion、结果目录完全对应，均45完成、0未执行、0 unknown，所有结果safe_to_continue=true。完整分母没有因失败缩减。
- 45对case原字节相同，首请求逐字段比较仅think=false/true不同；model、system/user、工具schema、sampling、seed、总窗口和输出预算保持。两组均归档Ollama0.24.0，同一模型alias/digest，resource_scenario为isolated_model。
- 逐案从原始最终JSON与冻结expected按字段、类型、顺序重算严格正确性，并联合完整工具计划/事件及stop核对全部90个主分，全部一致。artifact中90行逐案投影及6行长度汇总，包括实际输入、输出总数、耗时和显存聚合均匹配。
- 逐份重组141个计分请求的NDJSON流，核对response中的content/thinking/tool_calls和终态usage。P5为60次生成、15个工具事件；P7为81次生成、36个工具事件。所有后续messages均由前次实际assistant及对应工具返回组成，Thinking保持，oracle_canary未进入任何请求。
- 逐份检查计分流的2890个显存样本，无null且余量均达门槛。两组计分采样峰分别12482和12491MiB，最小余量分别3821和3812MiB。cleanup档案均记录本次拥有的模型卸载成功及after为空；这是本轮归档证据，不是本审查对当前服务状态的实时检查。

## Four 8K Pairs

`tool_chain-s1101-t8192`、`tool_chain-s2202-t8192`、`tool_chain-s3303-t8192` 与 `tool_single-s3303-t8192` 在旧 `optimization-v2/native-p5-holdout` 中均为0分/0调用；本次新跑P5也均0分/0调用。相同输入的P7分别产生3、3、3、1个合法事件并全部严格通过。

前三案实际顺序均为lookup_asset→read_timeseries→lookup_manual，分处step0/1/2；第四案实际调用lookup_manual。P5原文分别出现null占位、编造4.2/4.5、嵌套null来源对象和编造6天/DOC-2，均没有取得工具回包。P7通过实际事件取得本案DTO后交付正确值与来源。可以称这些配对在本次开启Thinking后转为成功，不能称已永久修复模型机制或证明惩罚参数是旧失败根因。

## Measurement and Interpretation Limits

4K/8K/16K是输入目标。实际首请求输入范围分别为P5的2171–2922、6267–7018、14459–15210，以及P7的2169–2920、6265–7016、14457–15208；同一首请求仅think不同仍可能改变后端模板token开销。包含工具/推理历史后的本组最大输入为P5 15308、P7 15896，不能据此宣布64K实际长输入已验证。

三个单步gpu_peak聚合比完整采样尾部少5MiB：P5 `tool_single-s1101-t4096` step0、P7 `tool_chain-s2202-t16384` step0、P7 `tool_single-s2202-t16384` step1。完整采样的分档峰、两组峰及余量门槛均未改变；容量表述以完整samples为依据，本审查不改冻结代码或raw。

两组按P5后P7顺序，各案仅单次生成试验；同seed不等于GPU位级确定。90次观察来自15个基础场景的三长度配对，不是90个独立业务场景。结果支持继续既定有界消融，不能把工具收益推广为所有QA、所有长度、共享16GB或真实PHM系统能力。新0.34后端未包含在本artifact，本报告不预判其质量；工程测试、后续留出和共享/真实服务验收也不由本次结果审查提前通过。
