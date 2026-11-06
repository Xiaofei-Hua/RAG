# Final Defender Review — Control Requalification v2

## Decision

**本次默认关闭的探索协议通过，可进入另行预先冻结的独立留出与混合负载验证；没有取得默认启用资格。**

已独立审阅全部 36 个计划槽、360 次实际模型 HTTP、72 次 intent/grade 结构化判定、36 组实际同 ID 工具收据、最终 kept 及 216 项 grounding 判定。D2/C2 各 18 条完整回答满足原 manual 的用户任务，18 个同轮同题配对均为平，未观察到 C2 新增实质错误、错误路由、错误发布、超时或取消。这里的 18 对只有六个问题簇，不是 18 个独立问题。

共有的引导语核验错误及其 confidence 影响继续存在，没有被抹为“内部无影响”，也没有要求这个控制性能因子同时修复它。最终裁决使用冻结的分层标准，没有要求每次 grounding 分数等于 1，也没有把关键词 `quality_pass` 或 runner_exit 当语义真值。

本报告针对冻结源 `901b5d79c333aa2e16132af2ece7f11b14642db5` 和协议 `control-grade-exploratory-v2-20261106`。逐槽证据、原 manual 检查、全部实际控制与 judge 输出、检查点/工具 ID、原始结果位置及独立指标见 [final-defender.json](final-defender.json)。首轮详解保留于 [candidate-audit-r1.md](candidate-audit-r1.md)。

## Observed Quality by Question

| Case | R1 D2/C2 | R2 D2/C2 | R3 D2/C2 | Semantic Evidence |
|---|---|---|---|---|
| fact | 通过/通过 | 通过/通过 | 通过/通过 | 晨星泵额定压力 1.8 MPa，正文引用实际晨星来源，无其他泵数值串入 |
| comparison | 通过/通过 | 通过/通过 | 通过/通过 | 晨星 1.8 MPa、暮云 2.4 MPa，并明确暮云更高；两个参数各引对应来源，结论只限额定压力 |
| unanswerable | 正文通过/通过 | 正文通过/通过 | 正文通过/通过 | 明确“本次检索资料未给采购价格”，正文引用范围可定位，不编造价格；共有核验缺陷单列 |
| multi_claim | 通过/通过 | 通过/通过 | 通过/通过 | 八项完整，5–45 摄氏度、每运行 120 小时检查、每 360 小时更换、建议湿度低于 70% 等条件和强度全部保留 |
| negation | 通过/通过 | 通过/通过 | 通过/通过 | 明确不允许潮湿环境使用，保留“禁止”，正文引到青岚原文 |
| holdout_multisource | 通过/通过 | 通过/通过 | 通过/通过 | LQ-6 校准 180 天；禁止通电插拔端子；先断外供电后拆卸；不扩到 USB-C；两个事实分别有实际保留来源支持 |

三轮的完整发布正文均保留上述义务，未新增资料外原因或整体性能推断。每轮实际来源顺序、保留原文和正文编号逐题核对；没有用同文比较替代对事实、条件、引用和否定的语义评判。被称为 holdout_multisource 的题目仍是已暴露开发题，本审查未读取独立封存 12 题。

## Controls, Evidence and Attribution

- 每臂为 intent 18、agent 18、grade 18、generate 18、judge 108，共 180 次物理 HTTP；全部 status=200、error=None，未发生额外重试、回退或 rewrite。
- C2 的 36 次 intent/grade 实际请求均为 `reasoning_effort=none`，实际响应思考字段为空；D2 对应用途未设置该参数且存在思考内容。其他模型用途参数、同题实际输入、证据和预算保持相同。
- 所有 intent 判定为正确的 `rag_query`，所有 grade 返回可解析的 `yes`。价格未给题的原文明确说明没有采购价格，属于支持限定信息缺口回答的相关证据，grade=yes 不等于声称已检索出价格数值。
- 每条实际 agent HTTP 的 `rag_retrieve` tool call 均在该场只读检查点中找到相同 ID 的成功 ToolMessage；query 包含原题实体/属性，top_k=5。36 个调用均有真实执行收据，未把模型描述调用的文字当成功执行。
- 全部最终 kept 的编号、来源、完整内容均进入对应 generation 输入和该题的每次 judge 输入，且可追溯真实工具返回；未发现支持资料丢失、错误来源编号或伪造 kept。检查点 thread/checkpoint ID 和 call ID 全部留在 JSON。
- judge 按声明与实际证据输入配对，不能按双并发完成行号机械配对。各轮同题两臂的实际 judge 输入和输出相同，所有最终发布正文与正常 SSE 终态完整。

因此本地实录支持“控制思考耗时减少而这些题目的下游内容和实际核验工作保持”的机制解释。没有把单次质量观察当作普遍因果定律，也不宣称所有未知查询等效。

## Shared Evaluator Error and Confidence

共有问题 `R1-SHARED-JUDGE-INTRO`（critic 对应 `B-R1-D2-01`）在三轮两臂共六次出现：judge 将“根据现有资料，晨星泵的采购价格信息如下：”作为价格事实断言判 false，而正文实际明确资料未给价格。两臂每次均有 5 项已判定声明、raw_score=0.8、coverage=1、unknown=0；该 false 不是未知，原值没有被改成 None 或重新打分。

它具有真实用户影响：D2 每轮 confidence 为 `0.7906906390507766`，C2 为 `0.7806906390507766`，均 medium；正文未被误拦，action 均 sanitize，也未新增事实警示。按现有 grounding 权重 0.4，不施加这个错误惩罚时，复合分数算术上增加 0.08。这是对现有公式的说明，没有重跑模型或覆盖原始分数。故本报告不将其淡化为无影响的内部理由。

该错误在每轮 D2 的相同生成和相同 judge 输入上同样出现；没有 CONTROL 新增归因证据。按本次协议记录为共享非目标评价问题，不要求本性能因子修复全部既有缺陷，不将其当作整体系统正确的证明。

候选有以下置信估计差异，均已保留：

| Case and Rounds | Intent D2 → C2 | Final Confidence Delta | Actual Outcome |
|---|---|---:|---|
| unanswerable，三轮 | 1.00 → 0.95 | −0.01 | 意图正确，均 rag/medium；正文、action、警示相同 |
| holdout_multisource，第 1、3 轮 | 0.98 → 0.95 | −0.006 | 意图正确，均 rag/high；正文、action、警示相同 |
| holdout_multisource，第 2 轮 | 0.95 → 0.95 | 0 | 基线自己也给 0.95；所有下游行为相同 |
| 其余配对 | 0.95 → 0.95 | 0 | 未观察到下游差异 |

这些任意模型置信数并非由本实验认证的校准概率。实际分类、路由和等级正确，缺少证据证明候选小幅下调是错误估计；不能只因数值变小判质量退步，也不能隐去该数值确实已外显。fact 中把文本“技术说明”称作标题的 rationale 措辞仍记内部诊断：实际来源和支持判定成立，未额外影响用户结果。

## Independent Performance Recalculation

从六场原始 `result.json` 逐个 `(arm, round, case_id)` 提取全部 18 槽/臂，独立重算线性 `(N−1)q`。两臂缺槽=0、缺 TTFT=0、失败=0；未筛成功样本，没有补零，也未用旧 nearest-rank summary。独立结果与主报告 `all-slots-metrics.json` 一致。

| Metric | D2 | C2 | C2/D2 | Frozen Gate |
|---|---:|---:|---:|---|
| Checked body P50 | 25,594.585 ms | 8,371.457 ms | 0.327079 | ≤0.75，通过 |
| Checked body P95 | 36,990.976 ms | 14,575.845 ms | 0.394038 | ≤1.05，通过 |
| Total latency P50 | 25,612.855 ms | 8,392.716 ms | 描述值 | 保留完整数据 |
| Total latency P95 | 37,012.075 ms | 14,596.876 ms | 描述值 | 保留完整数据 |
| Physical HTTP calls | 180 | 180 | 1.0 | 物理成本如实记录 |

主指标本机观察降低 **67.29%**。这是六题开发集三次配对、单并发和当前驻留模型条件下的描述性结果，不是统计显著性或总体非劣效认证。

| Physical HTTP Elapsed Sum Across 18 Requests | D2 | C2 |
|---|---:|---:|
| intent | 151.165 s | 20.597 s |
| grade | 195.077 s | 6.190 s |
| agent | 23.611 s | 23.684 s |
| generate | 26.804 s | 26.722 s |
| judge，累计各请求耗时 | 132.994 s | 132.219 s |
| judge，每题首 HTTP 开始至最后完成的墙钟区间之和 | 72.843 s | 72.489 s |

intent+grade 累计由 346.242 s 降到 26.787 s；generation 和实际 judge 工作量基本相同。judge 同时最多两路，上表把其耗时之和与墙钟区间分开，不能将 132 s 直接当作用户等待。逐题 judge span 和分位数在 JSON 中保留。

调用数没有减少。提供方报告的控制 completion_tokens 为 1533→1740；这些字段不能直接当作所有隐藏思考成本的总量，D2 的实际思考较长，同一输入的原生 prompt 计数也不同，不能据此宣称 token 总量减少。36 次 generation SSE usage 均缺失，保持 None，没有按字符长度补造。

## Runtime, Publication and Limits

实际隔离 native 日志 `../runtime-restored-20261106/server.log:62,78` 只记录一次模型装载及 33/33 GPU 层，没有后续卸载/重载记录；六场 `ollama_after` 均为同模型、8,649,499,264 驻留字节。未观察到导致旧 v2 无效的 partial-GPU 再现。正式 QA 与六次原生短预热、零输出预载仍分别记账。

36 份 generation capture 的 observer `complete_body=false` 原字段保留；实际原始流均有 `finish_reason=stop` 和 `[DONE]`、error=None，发布端正文和终态完整，不能将观察器关闭标记误报为模型截断。`generation_coverage` 未提供时保留 None，不能拿 grounding 的 coverage=1 冒充另一种覆盖指标。

本报告没有读取独立封存题、没有新增样本或模型调用、没有运行测试、没有修改源码/协议/HEAD，只读解码现有结果及 SQLite 检查点后写入审查资料。旧 D2 v3 的第三轮缺测和旧 P/C/F/T 结论保持；本次新 36 请求的结果不能回填旧记录。后续独立留出及混合负载仍须按预先冻结协议另行验证，默认开关继续关闭。
