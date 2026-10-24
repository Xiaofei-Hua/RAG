# Defender Final Review — Thinking Performance

**Date:** 2026-10-24
**Scope:** 已归档 development 基线、完整 grounding 控制实验、原生 replay、相关当前源码和永久回归。只读分析及本评审文件写入；未运行测试/模型，未修改业务代码。未读取正在执行的 holdout 题文、标签或结果。

## Decision

**Critical 0 / High 0。接受拒绝启用 B4/B2、保留默认 B1 的决定。** 当前实现保留既有核验契约，但真实实验没有达到预先声明的延迟门槛。调用更少是成立的成本收益，不能替代实际耗时收益。

既定 `design.md:38` 要求调用数下降至少 40% 且受控 workload P50 改善至少 15%。B4/B2 均未满足第二项，停止失败候选的全量开发集 A/B 合理；无需用更多模型计算挽救已失败的启用条件。结论是“此配置在本次受控工作负载上不启用”，不是“所有场景批量核验均无价值”。

这是有限实施与实验决策接受，不是整个 feature 的合并/提交关闭。B1 留出验收、已独立批准的英文词边界修复及定向结果、最终适当矩阵与提交仍按主流程完成，不能提前记为通过。

## Control Experiment Recalculation

独立解析 `validation/grounding-ab.json` 原始 48 行，对照 `tests/fixtures/grounding_public_controls.json` 和每行 claim_order 验证 truth 一致，按 `scripts/load_test.py:34` 的 nearest-rank 算法重算分位数：

| Batch | Measurements | Unique claims / observations | False support / false reject / unknown | Judge calls | P50 | P95 |
|---|---:|---:|---:|---:|---:|---:|
| B1 | 16 | 32 / 64 | 0 / 0 / 0 | 64 | 10.271 s | 12.521 s |
| B4 | 16 | 32 / 64 | 0 / 0 / 0 | 16 | 10.635 s | 31.188 s |
| B2 | 16 | 32 / 64 | 0 / 0 / 0 | 32 | 14.274 s | 30.264 s |

每个 B 都是八组公开 development 控制上下文各执行两次；32 个唯一声明重复判定，不是 64 个独立标注样本。每行 total=4、judged=4、unknown=0、coverage=1；每组有两真两假。所有行均没有预算 failed/denied/timed_out/cancelled/in_flight/completion_unknown 或应用 judge cache hit。质量通过来自显式真值匹配，并非仅与 B1 一致。

B4 调用减少 75%，P50 **增加 3.54%**，P95 增加 149.08%；B2 调用减少 50%，P50 增加 38.98%。小样本 P95 只作描述性尾延迟，不能当稳定 SLA，但连预定 P50 收益都未出现，足以支持不启用。样本规模不支持“真实所有声明准确率 100%”；这里只能报告这 32 条控制声明未见误判。

F-TP-B01/B02 已在真实实验前修正：位置均衡及 TT/TF/FT/FF 已固化；三个 B 在每个执行位置各出现 5 或 6 次。原文/真值不变、同 case 各 B 使用同排列，report 保留实际顺序。详见 `review/defender-batch.md:54`–`:62`。

## Implementation and Cost Interpretation

`agent/guardrails/grounding_guardrail.py:94`–`:101` 的默认仍为 1，只有 1/2/4 可选；最多 16 条执行但保留全部声明分母。批量按固定长度 ID 映射、严格 bool/未知语义，模型调用走原预算，异步最多两批，取消传播。此前预算、缓存、未知、取消及 JSON/SSE/history 的独立复核仍成立，没有发现新的运行契约阻断。

不自动单条补核是 REQ-006 已允许的有界选择；本次真实控制行全部成功，没有靠 unknown 或降低覆盖缩短时间。B1 原 prompt 要求 rationale，batch 仅返回逐项布尔值；因而这是批量判定协议整体对照，不能声称隔离出了纯 prefill 或网络往返收益。

应用缓存每次新建/禁用，provider prompt cache 共享且无法由现有字段精确量化；顺序平衡缓解固定位置混杂，没有把测试变成严格冷缓存实验。B1 原有两路单条并发也保留；减少模型调用并不必然减少用户等待，这正是本轮真实测量的价值。

已读 `batch-regression-green.log` 的 63 passed、`offline-tools-green.log` 的 14 passed、`batch-control-green.log` 的 9 passed，以及前轮 33 单元、4 进程内 E2E、控制位置最终 2 passed 等证据。它们是不同目标的定向运行，不相加冒称一次完整矩阵。本评审未重跑。

## Development Baseline and Profiling

独立重算 `validation/public-baseline-dev.json`：48 个不同 development 请求、48 个 HTTP 成功、34 个可评分、14 个 unknown（13 request_unavailable，1 scope_not_applied），39 个最终 rag、9 个 general_chat。总体 P50=107.263s、P95=180.019s 是 HTTP JSON 完整响应耗时，包括正常返回的服务限额结果；不是 SSE 首 token 时间，也不是全部正确回答的耗时。

可评分 34 题的 EM=0.0588、F1=0.1361 是条件均值，报告必须同时列出 34/48 和 unknown 分母。公开抽取式参考答案会惩罚自由长答案，混合小语料与原段落范围诊断也不是官方 leaderboard 设置；这些限制不能用来掩盖 14 个不可评分或路由问题。原始逐题结果保留了文档级证据/引用与核验信息，未把未知填成 0 或正确拒答。

`validation/baseline-operation-summary.json` 与逐行 profile 的重算一致：发生该操作的请求中，intent 墙钟中位数约 36.83s（39 请求）、grade 31.52s（34）、judge 22.72s（29）、retrieval 0.606s（37）。这些是不同条件分母的模型操作墙钟，不是完整 skill 阶段，不可相加为一个请求关键路径；仍足以反驳“只要少 judge 调用就必然显著加速全链路”的推断。

`validation/native-replay.json` 是六类操作各取 first/longest、两轮共 24 次，全部无 error；当前 `scripts/ollama_profile.py:99`–`:109` 与该选择口径一致。缓存 token 字段 24 次均未知。代表性 intent/grade 的 residual 显著，而 judge/agent/generate/transform 的多数原生耗时落在 eval 项；只能作为进一步定位线索，不能把 residual 定义为精确服务端排队，也不能据离线代表性重放宣称已测得生产关键路径的 prefill/queue/decode 占比。

## Scope and Remaining Work

同意按照已经批准的 `english-intent-boundaries` 设计独立修复 Which/Chicago 等被 hi 子串截获的路径，保持它与批量实验的代码/结果归因边界。本文不评价该尚未实施的修复效果，不因本轮基线暴露成本而另开通用路由或防御框架。

任务清单应把候选完整开发 A/B 标注为“预设受控收益门槛未达，未执行”，不要写成已完成端到端对照。留出集只验收锁定保留的 B1，不应被包装为 B4/B2 的泛化实验。保留失败候选及真实代价，是符合 REQ-007 的有效实验交付。

## Results and Grounding Summary Re-review

随后只读复核新增 `results.md` 与 `scripts/run_public_qa.py:50`–`:67`、`:91`–`:101` 的汇总补充，结论不变：无新增 Critical/High。grounding 直接汇总所有已观察回答，包括回答评分不可用但保留部分核验记录的行；缺失或 total=None 单独记 unreported，没有补作零条/已核验。

对重新保存的 development 报告独立重算得到 reported=20、unreported=28、total=56、judged=56、unknown=0；`results.md:30` 准确限定 coverage=1 只覆盖这些已报告声明。新增 generation/citation precision 的条件均值均为 0.962963、分母各 18；不能把它外推成全部 48 题的引用正确率。原 EM/F1、34 可评分/14 unknown 与前次读数一致。

`tests/unit/test_public_qa_reporting.py:13` 固化完整、部分、无记录及 total=None 的不同情形；源码中的无记录总数/coverage 仍为 None。`results.md:19`–`:32`、`:48`–`:64` 对条件均值、HTTP 成功、残差、批量协议整体收益和停止失败候选的边界与实际产物一致。留出及最终代码验证仍明示 pending，未被当前结论覆盖。

已读回 `validation/public-coverage-red.log`：新函数不存在导致 1 个 collection error，属于接口尚未实现的红证据，不冒称数值断言失败；`public-coverage-green.log` 为 9 passed。没有自行运行。该小补充的源码/永久回归/归档结果均接受，最终总体矩阵仍待主流程。

## Final Critic Cross-review

已读回 `review/critic-final.md` 的 Summary、Results 复核与 Profiling/Delivery 裁决（`:7`–`:19`、`:57`–`:73`），与本报告对原始行独立重算的证据一致。接受双方 C/H=0、保留 B1、拒绝批量启用且不把条件均值外推的有限结论；该归档不提前关闭后续留出、最终矩阵或独立英文修复。

## Supplemental Inclusion Metric — Design Recheck

2026-10-24：接受 `design.md:28` 新增的最小方案，**Critical 0 / High 0，design gate accepted**。只修补充 answer_included，官方 EM/F1、归一化定义、冻结样本、原始模型回答和未知分母不改。本次未运行模型或测试。

旧 `scripts/public_qa_metrics.py:68` 强制英文参考短语前后为空格；`validation/public-inclusion-red.log` 的 1 failed 直接确认中文正文“根据资料，**My Favorite Martian** 是该电影。”虽然提及参考答案仍被漏计。新方案把汉字作为英文短语的允许相邻分隔，同时把其余 Unicode word 字符视为连续词：Paris在法国可匹配，Parisian 和 éParis 不可匹配；re.escape 维持参考答案的字面语义。`tests/unit/test_public_qa_benchmark.py:96`–`:102` 的真实形状、汉字邻接与两个词内反例直接覆盖这次边界。

按五步裁决：事实有具体红证据；触发来自本次真实回答而非假设风险；一处补充指标条件改动的成本低；属于已实现评测口径的修正；无需扩展语义评分器或调整官方答案指标。允许统一对所有已保存报告离线重算为 v3，但不能只重算修复后的九题或混用新旧包含率。包含率只表示提及参考答案，不证明断言正确，不能借此把官方低 F1 包装为高准确率。

## Targeted Route Comparison — Statistical Boundary

只读 development 基线及 `english-intent-boundaries/validation/public-route-regression.json` 后，独立确认九题最终 route 全为 rag、每题 intent.started=1；修复前同九题均为 general_chat、intent.started=0。前后各八题可评分，但不是同一组八题：前测一个 scope_not_applied，后测一个 request_unavailable，因此共同可评分集合恰好七题。

对共同七题原始 scores 独立重算：generation/citation 文档 recall 均由 0 到 0.857143，答案 F1 由 0.045004 到 0.107025。这个固定交集比较避免把前后不同的可评分集合混为配对提升；仍须同时报告全部九题、8/9 可评分和一个后测未完成，不能宣称九题整体质量已达标。F1/证据数字不依赖本次包含率修正，包含率须等统一 v3 重算后引用。

前测是 48 题混合运行中的九行，后测是独立九题、同为四并发；排队组成和 provider 缓存可不同。后测 P50 138.51s、前测 34.19s 仅是恢复分类/检索后的描述性成本，不是单变量性能加速或精确因果耗时。selection 在修复后结果出现前固定为全部九个 baseline general_chat，未按效果挑成功案例；未读取 holdout 题文或标签。

交叉复读 critic 正式追加 `review/critic-final.md:75`–`:85` 后，双方对最小词边界、四条永久断言及统一离线 v3 的门禁结论一致。critic 的额外纯字符串检查是其证据，本评审未重跑；当前不以设计批准替代实现绿测试或最终重算产物。

## Supplemental Inclusion Metric — Implementation Accepted

已复读 `scripts/public_qa_metrics.py:62`–`:74`，实现与批准方案一致，只替换非 CMRC 的 answer_included 条件；`:75` 起的官方 EM/F1 分词、计数及特殊答案逻辑保持原样。已读 `validation/public-inclusion-green.log` 的 **12 passed**（指标/汇总与范围 E2E），与既有真实形状 **1 failed** 红证据衔接。**Critical 0 / High 0，implementation/verification accepted。** 最终完整矩阵仍由主流程归档。

三个 canonical 报告（development、holdout、英文定向回归）及 comparison 均标记 `public-qa-v3-multilingual-inclusion`。本次只做结构化指标与原响应/耗时相等性核对，没有阅读 holdout 题文/标签，也没有调用模型。

development 的补充包含率仍为 19/30，holdout 仍为 9/14；英文共同可评分七题的前测为 3/7、后测为 5/7。后测此前 2/7 升至 5/7 是相同回答的指标漏计修正，不是新增模型质量提升。共同七题的 F1 0.045004→0.107025 与证据 recall 0→0.857143 未变。

对英文与 holdout 的原运行记录逐行比较，available/EM/F1/grounding/evidence/citation、原响应及耗时均不变；英文仅三条 answer_included 从 false 改为 true。development 原运行记录早于已接受的 v2 拒答/范围修正，不能将其旧评分与 v3 的全部差异归因给本次补丁；此前已独立读取的 v2 canonical 汇总与当前 v3 相同，原响应和耗时也未变。这一证据边界不影响接受源码限定的一处补充指标修复。

正式交叉读回 `review/critic-final.md:87`–`:95`：双方均接受本次实现，官方指标不变、v3 分母与 3/7→5/7 的解释一致，无 Critical/High 分歧。critic 对具体回答语义的额外读取属于其证据；本节采用独立配对数值与已审源码支持结论，不将包含率当作答对率。
