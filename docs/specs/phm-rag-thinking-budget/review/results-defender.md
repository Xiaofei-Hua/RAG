# Defender Report — RAG Requested Budget Results

**Review date**: 2026-09-15  
**Scope**: 本轮原九案、38 次 provider 请求、四次直接 HTTP 字段探针、清理证据及主报告最终表。仅读取 JSON、原响应、日志并做轻量重算；未运行测试、模型或服务，未修改原始数据。

## Decision

新增结果审查 Critical / High 均为 **0**。原九案完整保留，报告的失败、null、实际参数和探索边界有原始证据支持，可以归档。本结论不表示预算传输或 Grade 生产缺陷已经修复，也不构成新的原生或整体 PHM 留出通过。

## Denominator and Answers

独立核对三条件各三个唯一 case 文件及原登记 HTTP payload；各自应用日志仅有三条对应请求完成记录。恢复系列没有重发第一条件，九案没有被成功子集替换。

| Requested condition | HTTP 200 | HTTP 502 | Client timeout | Client elapsed seconds, cases 1 / 2 / 3 | Final provider count |
|---|---:|---:|---:|---|---:|
| high / T1 / B4096 | 2 | 0 | 1 | 26.02 / 6.37 / 180.09 | 16 |
| high / T0 / B8192 | 2 | 1 | 0 | 41.91 / 31.48 / 61.37 | 6 |
| high / T1 / B8192 | 2 | 0 | 1 | 32.11 / 25.56 / 180.10 | 16 |

九条派生行的状态、时延、provider ID、目标事实出现、来源编号出现及文件名出现均按原 case 重算一致。六份可见答案均出现本题登记的目标值，并含来源编号或对应文件名；这不是全文事实无误或新严格评分。T1/B4096 第二案把设备编号标作“设备型号”的额外错误仍在原文，报告已明确举例。

T0/B8192 第一案是已观测 HTTP 502，原响应为“模型未返回可展示内容”；答案不存在，事实/来源保持 null。两个图案分别在 180.0859 / 180.0991 秒客户端超时，body 为空、measurement_available=false。原 case SHA 分别仍为 `c8dd512d…ab4583b` 和 `220e0506…febc56`，未由晚到记录改写。

## Provider and Resource Evidence

38 份原 request/response SHA 与 recorder 回执全部匹配，逐项参数、usage 和时延与最终 artifact 一致。T1/B4096 在原返回/截止时共 14 次，最终 16 次；T0/B8192 为 6 次；T1/B8192 原截止时 15 次，最终 16 次。三个晚到 ID 分别为前者的 `5b893ac74f9144bc9abcdab49fbeb145`、`4f672bf20b0a4d22bfac8dd4a891b301`，后者的 `103727028d7048c1ad7b977ceaa2ffe5`，均没有增添为新的计分案例。

全部实发 reasoning_effort=high，预算键均为 max_completion_tokens；条件 T1/B8192 的最后一次 entailment judge `103727…` 实际 temperature=0，其余该条件 15 次为 T1。报告已保留此例外，不能把条件标签理解为每个内部调用参数完全相同。

36 份非流式 JSON 和两份 SSE 均有终态。独立重组 `aa0fbbfede75496a95ba25ea767d2ec6` / `8d13989f2e794e76ace66c457ff1dcb7`，各有 stop 和一个 `[DONE]`，可见 content 分别为 492 / 772 字符，但均没有 usage。接受本轮派生勘误：finish_reason=stop、final_content_nonempty=true、stream_done_observed=true；输入/输出 token 继续 null。这是补全原流已可观测字段，不是给未知 HTTP body 补答案。

独立汇总九案 **1089** 份 GPU 样本，无缺测，已观测峰值 **14436 MiB**、最低余量 **1867 MiB**；已知 provider 输入 **44–3975 tokens**，另两份流式 usage 缺失。超时案采样止于各自约 180 秒，不能把该窗口的资源数据扩展至全部晚到后台时间；这些是短输入 RAG 流程诊断，不能称为长文容量验收。

## Late Completion and Cleanup

两份原应用日志分别记录唯一未完成 handler 在 **199051.6 / 221535.5 ms** 返回 200；HTTP body 未捕获，原超时和事实 null 不改分。独立核对 27734 / 30085 字节日志前缀 SHA 与最终日志 SHA，以及后者 16 个 provider record SHA。终态证据可以结束“后台是否仍在执行”的未知状态，不能越过原期限算成功。

六个自有 RAG/recorder 进程组的登记 owner 与停止前 owner 一致，boot、PID、start_ticks、cwd、argv 及成员清单匹配。RAG 进程分别为 **79655/831006、86002/953898、88910/985080**（PID/start_ticks），均属于对应自有组，日志有匹配的服务退出记录。17 份逐案 shared 快照均匹配对应进程、BGE-M3 CUDA 配置、CPU reranker 已加载和 Milvus 连接/指纹兼容；第一超时案没有 shared-after-3，未据此捏造完整后置快照或消除原 null。

停止/复核回执记录自有组消失、8000/11436 关闭、原 0.24 服务仍可读且最终模型空驻留。第一条件在检查时已空，不声称显式卸载成功；T0 卸载后的过渡驻留及原控制器错误保留，后续独立空态复核补齐；T1/B8192 的 unload 与最终空态均保留。清理对象没有扩大到原系统 Ollama 服务。

## Direct Transport Controls

四份实发 JSON 与预先冻结登记逐项相同，每份只有一个预算键，其余模型、问题、T0、none、非流式参数相同。八份 request/response SHA 和四份 result 字段均按原字节重算一致：

| Wire budget | Actual completion tokens | Finish | Interpretation |
|---|---:|---|---|
| max_tokens=8 | 8 | length | 本次上限正控成立 |
| max_tokens=32 | 32 | length | 本次上限正控成立 |
| max_completion_tokens=8 | 292 | stop | 超过指定上限 |
| max_completion_tokens=32 | 292 | stop | 超过指定上限 |

四案依次串行，时间区间不重叠；execution-owner 引用前一条件清理 SHA，起始模型为空，版本为 0.24.0。每案前仅有登记 digest，结束显式 unload 后原即时过渡记录与最终空态记录均在。上述直接字段结果证明已测接口的上限约束不同；不计模型质量、不替代 high/8192 的有效预算实验、不泛化到 0.34 实发或两字段同时存在的优先级。

## Adjudication and Evidence Identity

独立核验后读取 `results-critic.md`。对 **F-02（Medium）** SSE 派生勘误的五步裁决为 **accepted**：①原流确有 stop/content/[DONE]；②旧汇总把可观测值留为 null，报告读取可触发信息损失；③补全派生成本小且改善证据准确性；④属于本轮结果范围；⑤只从原字节补全，继续保留缺失 usage，等价且没有重采样或改分。修订已验证，commit/tracking 仍由主线程归档，不提前标 closed。

最终 artifact `phm-thinking-context-rag-budget.json` SHA 为 **`c0d8471a65aab5751caa38b47cbd2f653979aad95b408fc565b894894f108bdb`**；其 **258** 个来源 SHA（合计 2321016 字节）全部独立匹配。主报告最终三条件表、参数例外、来源字段区分和晚到边界已读回核对。既有公开语料、单次固定顺序及 fast/thinking 重复问题不能支撑统计显著性或纯模型因果；本轮不修改旧评分或原失败。
