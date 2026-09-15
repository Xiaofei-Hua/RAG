# Critic Report — Live Provider Path Recovery

**Review target**: `data/phm_system_eval/thinking-context-v1/live-p0-control` 中 `seed-01-history-4096` 的记录路径修复、原始执行证据和派生结果。
**Review date**: 2026-09-15。
**Review mode**: 冷路径证据恢复与评分不变量审查。
**Method**: 独立只读 SHA、JSON、原始 SSE、会话和业务回执核对，并调用现有纯汇总函数重算；没有运行推理、服务或测试，没有修改代码、原始证据或成绩。只写本报告。核对的代码版本为 `81b662b3486fd881369d9172349aa015ad7b70dc`。

## Summary

- 新增 Critical / High / Medium / Low：**0 / 0 / 0 / 0**。
- **接受该次 4K 执行的明确标记派生结果**：`score=1`、`full_system_verified=true`、最大实际输入 `13256`。它与原始 `measurement_unverified / score=null` 共同构成一项执行的审计记录，不是新增样本或一次成功复测。
- `safe_to_continue=true` 的事后恢复有同次原始完成、资源和桥接证据支持；它只描述该案结束边界，不能代替后续案件的重新核验。
- 本结论只覆盖该 4K、seed 1、P0 案。后续 8K/16K 和 P2 均不在本次审查内；不提前关闭其他设计、实现或验收事项。

## Original Record and Recovery Provenance

**praise (non-blocking)**: 原 `result.json` 没有被成功结果覆盖，目录修复为相对符号链接 `provider -> recorder`，两者解析到同一记录目录。原始空分仍明确表示当时 runner 没有读取到供应端测量证据，未将不可用改计为质量 0 分。

独立核验 [恢复登记](</home/outsiderzz/Projects/PHM-integration/RAG/data/phm_system_eval/thinking-context-v1/live-p0-control/provider-path-recovery.json>) 的 41 项来源 SHA 全部匹配：原结果、12 组 record/request/response 共 36 文件、会话、GPU 样本、最终报告、原始 oracle。另核对 12 份 recorder 内部 request/response SHA，均匹配实际字节。

| Record | SHA-256 | Status / score |
| --- | --- | --- |
| [Original result](</home/outsiderzz/Projects/PHM-integration/RAG/data/phm_system_eval/thinking-context-v1/live-p0-control/cases/canonical/seed-01-history-4096/result.json>) | `4b443b5cb5e46e1c594f225e56b0b7c1572918364efee152d6ffc3eae6abb5e2` | measurement_unverified / null |
| [Recovered result](</home/outsiderzz/Projects/PHM-integration/RAG/data/phm_system_eval/thinking-context-v1/live-p0-control/cases/canonical/seed-01-history-4096/recovered-result.json>) | `12d7539d286187b2a3a461ddd6901cac25b7851897b95b143190fba3d56b34c6` | completed / 1 |

12 次请求的时间戳为 `02:54:29.911120` 至 `02:55:05.430426 UTC`，均早于原结果落盘和 `02:57:35.117734 UTC` 的恢复登记。它们全部属于原会话 `ses_f5d044051ffePo117eF2zD7edF`，能一一匹配原会话中 12 个 assistant 的创建/完成区间、parentID、文本及 tool call ID/名称/参数；没有同会话未选入的额外 provider record。后来其他会话即使写入同一 recorder 根目录，也不属于这 12 条恢复输入。

这些交叉对应支持“恢复同一次执行的证据”，不依赖登记中 `new_inference_executed=false` 的自述，也不把它扩写为整台机器此后没有发生其他推理。

运行登记的 28 份代码 SHA、该案 9 份 corpus SHA 均匹配。除任务要求模型编辑的报告外，工作区输入未变；原始 oracle、原始报告模板及 grader 未变。最终报告逐字等于原模型 `edit` 调用的 `newString`，该调用还能回连原始 SSE，未发现用 oracle 重写答案后补分。

## Independent Derivation and Safe State

以原结果为底，只补入上述 12 条原始记录，用现有 `runner.summarize`、`live_gate.evaluate_live_chain`、`runner.enforce_measurement_gate` 及原始轮次/历史证据重算，所得结果与 `recovered-result.json` 全字段一致。原/新结果只有登记列出的 13 个顶层字段变化；轮次评分、实际答案、耗时、语料/模型身份、GPU 记录和业务工具执行均保持原值。没有改阈值、放宽 JSON 或引用契约，也没有从 thinking 补答案。

恢复前，live chain 缺项恰为 `provider_completed` 与 `usage_verified`；补回记录后，两项均有原始流支持：12 条上游均 HTTP 200、正常完成、usage 可用且各有终止帧。最大实际输入为 13256，配置窗口仍为 65536，原有门禁得出最小输出余量 52280。

安全状态的依据来自恢复前已存在的原始证据：

- 三轮各自的 probe 和 business 共 6 个 prompt 均为 `completed`，都对应自己的 user/parent assistant；没有失败或未确认 abort 被改写成完成。
- 原 readiness 为 ready、RAG 正控通过、bridge safe；结束桥接健康仍 `safe_to_continue=true`，没有原始 harness error。
- 开始和结束的 runtime 记录均 verified，专用容器身份、启动时间和重启计数一致；GPU 采样完整，无缺测。原结果的最终 `safe=false` 来自 provider 缺失触发测量门禁。

因此，解除这一个由记录路径造成的测量阻断有依据。恢复后的 safe 不是新的运行许可，也不能据此豁免下一案的进程、路由、资源和就绪检查。

## Session, Business Chain and Resource Evidence

原会话保存 6 个 user、12 个 assistant。独立重组原始流，确认 7 个实际工具调用：`phm_device`、`phm_task`、`phm_timeseries`、`phm_algorithm`、`rag_search`、`read`、`edit`，均与会话中的 completed 工具事件一致。三次历史 probe 的实际请求均没有工具，业务轮的工具集合按原阶段提供。

四份 PHM 业务 public 回执均可回连同 workspace 的 private 文件及其 SHA，完整投影通过现有 gate 重建核验。Java/Entity 回执 HTTP 200；时序查询前存在实际 sortie 和 mapping 查询，读回 256 行，峰值 11.35。重新计算规范化行 SHA 为 `74b727b8cf8f44ba6e70940f240490944ad8bc14b002a7fe69170879b64224a3`，与算法输入相同。

算法证据包含直接 `POST /instance/syn-analysis-0001/infer` 的 HTTP 200 和完整 256 个输出、0–255 行 ID，其结果与随后 state 一致。前后进程 PID/start_ticks/cwd/argv、原 source SHA、有效 `base.py`/`server.py` SHA 和实际路由一致；connections 响应 SHA 会变化，未将整个响应对象误说成逐字不变。该回执支持本案真实新推理，未以旧 state 单独充当成功依据。RAG、read、edit 同样来自本次模型调用，而非事后补执行工具。

192 个 GPU 样本完整、缺测 0，整卡峰值 14325 MiB、最低余量 1978 MiB，与原结果及派生结果一致；没有为使恢复通过而变更资源阈值。这是采样观测，不能排除采样间隙的瞬时峰值。

## Accepted Scope and Required Interpretation

1. 报告的十项业务字段正确，属于本次原始任务的报告得分。历史问答应另列：三轮事实为 1/1、2/2、3/3，共 6/6，末轮 3/3；但三次答案都带 JSON 代码围栏，**严格 JSON 为 0/3**。恢复没有修改这一结果，不能宣称所有严格问答通过。
2. 目标历史为 4K，实际语料计数 3919；整个请求还含系统提示、工具、业务和会话内容，最大实际供应端输入为 13256。最后一次实际请求仍包含三段历史全文，且没有 compaction。它不能证明接近 64K 的能力；原 `history_truncated=false` 还依赖既有保守检测规则，不是任意服务端截断的数学证明。
3. `full_system_verified=true` 沿用冻结定义：选定 PHM 业务链真实执行，合成测试数据经 Java/DM/Entity/算法及 RAG 产生证据，IoTDB 是本轮旁侧服务。不能扩大为全部 PHM 功能、真实飞行安全性能或未覆盖组件均已验收。任务也包含明确工具与步骤指导，不据此称为无辅助独立规划。
4. 汇总时该案只计一次，并标明采用同次执行的派生恢复结果，提供原 null 与恢复登记链接。原 null 是保留的测量故障记录，不额外计一次质量失败，也不能隐藏成从未发生记录故障。

本次没有新增需按发现 schema 跟踪的 C/H 阻断。接受范围是上述有来源、有边界的 4K 派生结果，不是对后续 8K/16K、P2 或最终整体验收的提前批准。
