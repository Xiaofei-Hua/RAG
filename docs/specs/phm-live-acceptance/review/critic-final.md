# Critic Final Review — PHM Live Results

**Date**: 2026-09-13。
**Target**: `docs/research/phm-live-context-results.md`，三个完整 live 系列的 `analysis-final`、原始 result/probe，以及 `supplemental-diagnostics`。
**Mode**: 有界、只读交付统计审计；不重新执行模型、服务、测试或重型归档。

## Decision

**新增 Critical: 0；High: 0。当前报告的数字、主要归因和受限推荐与所核证据一致，无实质统计阻断。** 本轮只写本报告，没有改评分、原始数据、业务代码或其他文档。工程验证、可下载归档及提交闭环仍由主 Agent 完成，本结论不提前把这些工作标为通过。

## Independently Reconciled Results

| Complete series | Cases | Business P/F/U | Correct report | Full chain | Final object-field hits |
|---|---|---|---|---|---|
| `run-9b` | 24 | 11 / 10 / 3 | 14/24 | 15/24 | 45/72 |
| `run-4b-64k-recovery` | 12 | 7 / 5 / 0 | 9/12 | 8/12 | 27/36 |
| `run-4b-128k` | 15 | 8 / 7 / 0 | 10/15 | 8/15 | 41/45 |

- 从 51 份原始 result 独立汇总，再逐项比较 analysis case/summary：score、终态、报告、full、事实命中、summary/truncation、实际输入最大值、elapsed 中位数及显存峰值/余量一致。报告中 **34 行分档数据**全部匹配，耗时按一位小数显示正确。
- 两组共同档位保留全部 seed：8/16/32/48 的 9B 为 5/6/1、4B64 为 7/5/0，均 12 案；8/32/64/96/128 的 9B 为 9/6/0、4B128 为 8/7/0，均 15 案。四行的报告、full、事实分子与 36/45 固定事实分母也一致，没有用不同档位的总体百分比替代共同档位比较。
- 9B 三案业务 timeout 均保留 score=null/full=false；其中存在报告已正确但会话未在预算内结束的案，未被补算成功。这些案的末轮 probe 已完成，故保留其已观测事实命中合理，不把后续业务超时倒推成 probe 零分。
- 51 案的已保存 runtime 前后 verified、模型归属、resource_gate、实际窗口分配与 full_gpu 字段一致。这里是对记录的核对，没有重新探测当前服务；不能据此认证所有 PHM 功能或生产运行。
- 旧 `run-4b-64k` 两成功、一缺终态及其余九未执行，和 9B baseline pilot 均未进入上述 51 案。恢复整组 12 案独立统计，没有挑选旧/新较好尝试。

## Diagnostic Integrity and Attribution

独立按原始 probe 文本、冻结 truth 和 result 重算补充诊断；三份诊断共 **153 项输入 SHA** 均匹配，配方 SHA 为 `187fdaa5564b30584601aab3957f71e740309e78158604dd925307475dfd6036`。诊断中的 score_unchanged、full 标记和 primary_final_fact_hits 与原始记录一致，没有修改主分数。

| Series | Completed final response shapes | Correct-value string presence | Primary field hits | Report differs only by source-git prefix |
|---|---|---|---|---|
| 9B/64K | 24 objects | 46/72 | 45/72 | 4 cases |
| 4B/64K recovery | 10 objects、1 string array、1 single-object array | 33/36 | 27/36 | 1 case |
| 4B/128K | 15 objects | 41/45 | 41/45 | 0 cases |

4B64 的 `seed-02-history-8192` 数组确按请求字段顺序包含三个正确值；`seed-02-history-32768` 的单元素数组内对象也逐字段正确。这两案的六个字段失分可以归为包装不符，不能称六个事实都遗忘。其余三个期望值未出现在末轮文本；字符串存在仍不等价字段关联正确。

9B 的 `seed-01-history-98304` 原文确把 dispatch 值放在 handover 字段，calibration=null，dispatch 字段使用业务 data_source；字段为 0/3，同时报告/业务/full 通过、history_truncated=true、summary 为空。报告将其描述为截断与业务完成并存、字段错配/缺值，没有把此案全部归因于摘要或宣称可靠保留 96K。

9B 8K 的算法参数错误且无成功算法回执、另案只缺版本前缀，以及 16K 正确文件后的业务超时，均与原始结果一致。手册来源例的具体事实是把文件名写入应填写正文来源编号的字段。4+1 个仅缺版本前缀的报告还可能存在工具缺失，不能直接加到业务通过数；报告已经保留此限制。

## Recommendation and Full-Chain Boundary

- **praise (non-blocking)**：4B128 的 96K 档确为事实 9/9、业务 2/3、最大实际输入 122,520；128K 档三案都有截断，事实 6/9、业务 1/3。报告明确“模型总窗口≠可用业务历史”，没有据三个 seed 命名可靠上限。
- **praise (non-blocking)**：报告承认共同短档位 4B64 业务通过多于 9B；9B 默认建议是结合前序较多任务类别和人工校验的工程取舍，不是本次 live 全面胜出。前序工具基线自身也未达到自主工具验收线，报告没有把它改称验收通过。
- **praise (non-blocking)**：末轮字段命中与自由文本记忆、格式、报告正确、工具完整及 full 分开；三组没有某一档同时取得完整业务、全部事实与输出契约通过，不能只选一项优势宣布整体通过。
- **Required retained boundary**：51 案中 full=true 共 31 案，只说明这些案的选定 Web/OpenCode/Entity/Java→DM/新统计推理/RAG/报告链证据齐全。IoTDB 为旁路服务；不代表 IoTDB 时序吞吐、所有页面/算法、实时采集、多用户、真实诊断准确性或生产可用性。
- **Required retained boundary**：9B 与恢复 4B 跨启动时段，Entity 任务列表随固定顺序增长，实际模型输入和缓存状态不完全相同。报告已明确是系统配置比较；不得将耗时/显存/通过率差额全归因于参数规模，也不得将三个语料 seed 外推为多业务域模型排名。

## Concrete Completion Items

以下是主 Agent 正在完成的交付项，不属于本次新增代码 C/H，也未在本审计中执行或判定完成：

1. 在 Engineering Validation 填入**本轮实际**后端、浏览器及构建命令、退出结果、计数和持久日志链接；上游已知类型检查问题须保留真实状态，不能以资产构建成功覆盖。
2. artifact index 提供最终可用归档与 SHA/文件清单，包含三个完整系列、旧部分系列与中断侧记、pilot、冻结协议/语料、provider/工具原文和诊断配方。归档排除凭据、物理数据库卷及用户配置；本报告未验证尚未生成的包或下载链接。
3. 保留旧 `/tmp` 原 stdout 遗失清单与历史评审记录；新绿日志注明新时间并持久保存，不伪造历史红日志或声称旧链接仍可下载。
4. 最终说明自有服务保留/停止状态与核验依据，并完成 F-01–F-03 的修复提交、永久回归及 tracking 关联；本数据审计不代替这些合并门禁。

当前统计和解释可用于交付文本；补齐上述实际工程与归档证据后，再宣布整个交付完成。
