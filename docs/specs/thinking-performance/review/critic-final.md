# Critic Final Review — Thinking Performance

**Review date**: 2026-10-24
**Review mode**: 完整独立 critic，复核实验结论、评分与热路径契约
**Review target**: 本功能三段式规格、已归档开发集/控制实验/native replay、当前评分/profile/批量核验实现及永久回归

## Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- **Conclusion: 接受保留 B1、拒绝启用 B2/B4 的决策；未发现新的交付阻断。** 本次批准的是已审范围的实现与实验解释，不代表正在进行的留出验收、最终组合测试、提交闭环或独立英文路由修复已经完成。

只读已归档 `public-baseline-dev.json`、`grounding-ab.json`、`native-replay.json` 及相关代码/日志。未查看留出题文或标签，未读取正在运行的实验目录，未启动模型，未改业务代码或索引。

## Findings

无新的阻断 finding。之前的 F-TP-I01/I02/I03/I04 与 F-TP-B01/B02 的实现修复继续成立；其提交与回归关联由既有 tracking 闭环，不重复开新编号。

## Controlled Experiment Decision

从 `grounding-ab.json` 的逐行 `predictions`、`truth`、预算和顺序记录独立复算：8 个来源上下文，每组 4 条声明，共 **32 条不同声明，重复 2 遍**；各配置 16 次测量、64 次声明判定。不能称为 64 条独立控制声明或业务人工标注集。

| Batch size | Measurements | Judge calls | False support / false reject / unknown | P50 (s) | P95 (s) |
|---|---:|---:|---|---:|---:|
| 1 | 16 | 64 | 0 / 0 / 0 | 10.271 | 12.521 |
| 2 | 16 | 32 | 0 / 0 / 0 | 14.274 | 30.264 |
| 4 | 16 | 16 | 0 / 0 / 0 | 10.635 | 31.188 |

- praise (non-blocking): B4 调用减少 75%，但 P50 增加 3.54%；B2 调用减少 50%，但 P50 增加 38.98%。两者均未达到预先声明的 P50 至少改善 15% 门槛，保留默认 1 符合 REQ-005/007。调用数下降不能替代真实延迟收益。
- praise (non-blocking): 每次控制测量 `total=4 / judged=4 / unknown=0`，实际 app judge cache hit 为 0，模型预算无失败或拒绝。配置位置分布为 5/5/6，已消除 B4 固定居中的原始实验缺陷；声明置换也不再允许固定真假交替伪 judge 通过。
- 当前结果只支持这组控制输入上的质量通过与性能门槛失败。provider cache 仍共享，重复观察有关联；16 次测量的 nearest-rank P95 恰为本组最大值，不能解释为稳定生产 SLA。
- B1 原协议包含 rationale，批量协议只返回判定；比较的是整个批量协议的实际表现，不应把差异全部归因于减少 prefill 或调用次数。
- **停止失败候选的完整开发集 A/B 合理。** 应如实记为受控阶段未达门槛而停止，不能把未运行的候选 HTTP/留出 A/B 标成通过，亦不能宣称批量核验普遍无用。锁定 B1 后的留出验收是对保留策略的独立观察。

## Baseline Denominators and Scoring

`public-baseline-dev.json` 已离线使用修订评分器重算，未重放模型或修改原始响应时长：

| Quantity | Observed result | Interpretation |
|---|---|---|
| Planned / observed / unmeasured | 48 / 48 / 0 | 全计划分母保留 |
| Scored / unknown | 34 / 14 | 13 个请求不可用，1 个原段落范围未应用 |
| HTTP success | 48 | 传输与响应结构成功，不是 48 个有效答案 |
| Routes | 39 RAG / 9 general chat | 保留真实产品路由，未为评分强制 RAG |
| Answer EM / F1 | 5.88% / 13.61%，n=34 | 仅可评分回答的条件均值 |
| Answer included | 63.33%，n=30 | 有答案且可评分子集，不是业务准确率 |
| Generation / citation recall | 均 60.00%，n=30 | 文档级指标，不是 Hotpot 官方 supporting-fact 分数 |
| Generation / citation precision | 均 96.30%，n=18 | 仅实际返回文档且有参考证据的子集，须与 recall 一起呈现 |
| HTTP full-response P50 / P95 | 107.263s / 180.019s，n=48 | 包含预算不可用的 HTTP 成功响应，不是成功答案耗时或流式 TTFT |

`public_qa_metrics.py:105-140` 保留结构化拒答、预算异常未知、SQuAD 原段落 receipt 与最终 RAG 路由判断；正文局部“未提及”不能再把实质回答变成正确拒答。CMRC 数字参考答案仍按官方字符串转换；原标签未重写。证据用于生成与最终 citations 分开计算；无参考证据时为 None。

已复读本轮补充的 `run_public_qa.py:50-67,91-101,131` 和 `test_public_qa_reporting.py:13-30`：grounding 汇总使用所有已观察回答，保留不可用回答中的部分核验；无记录与零声明不混淆，未记录不会被当作 0 分。真实开发基线为 **20 个回答有记录 / 28 个无记录；有记录的声明 total=56、judged=56、unknown=0**。`coverage=1.0` 只覆盖这 56 条声明，不能宣称全 48 个回答完成 100% 核验。`public-coverage-red.log`（新汇总函数尚不存在）→ `public-coverage-green.log`（9 passed）支持该最小补充。

这些汇总目前正确保留相应样本量。交付文字须沿用这些限定；不能只挑 EM/F1/precision/coverage 的条件均值掩盖 14 个 unknown 或 28 个没有核验记录的回答。

已进一步复读当前 `results.md:19-32,36-68,86`：质量表显式附实际数量，grounding 说明 20/48 边界，native 重放不冒充队列或优化收益，候选完整 A/B 标明停止，留出与最终组合验证仍标进行中/待补。结论与归档数据一致，未发现把条件均值写成总体结果或把调用减少写成已获得线上加速。

## Profiling and Implementation

- 请求级 spans 继续属于 RequestBudget 私有状态；默认 profiling 关闭。`summarize_spans` 按区间并集报告操作墙钟，同时另列累计耗时，未把并发累计量当作端到端时间。它不覆盖完整 skill、HTTP 返回后处理或准确 provider 队列。
- `baseline-operation-summary.json` 的条件中位数与请求数应一起引用：intent 36.828s（39 请求）、grade 31.522s（34）、judge 22.723s（29）、retrieval 0.606s（37）。这支持继续研究模型往返成本，不能相加还原某一请求耗时，也不证明单独批量 judge 即可改善总体性能。
- `native-replay.json` 为每种 operation 的 first/longest 代表性输入，各两遍，共 24 条成功记录。不是 48 个请求的原位分解；残差继续标为 residual，cached tokens 未知为 null。加载/prefill/decode 与生产操作墙钟是两类实验，不能将二者差额命名为精确 queue。
- 批量功能默认仍为 1；单声明走原路径。最多 16 条声明、并发最多 2、每批最多 4，所有 judge 调用仍走原请求预算。严格整数 ID 与严格 bool、固定结果长度、重复/缺失项为 None、缓存按 prompt 区分及取消传播继续成立。
- 控制实验未证明批量可提升真实回答质量，故保持关闭；无需为挽救失败候选新增解析兜底、调度框架或更多模型负载。

## Verification and Remaining Delivery Work

本次审阅既有永久回归及归档结果，包括 batch 单元 33 passed、相关回归 63 passed、JSON/SSE 批量发布 E2E 4 passed、profile 单元 26 passed / HTTP E2E 4 passed、公开 runtime E2E 6 passed、native 转换 2 passed、控制顺序 2 passed，以及新增汇总 9 passed。未将这些历史定向结果冒充尚未执行的最终组合矩阵；早先 `delivery-python.log` 的 1842 passed 是交付基线证据，不等于本轮所有新文件已最终验收。

按原任务继续归档留出结果、最终合适的组合测试、真实修复 commit 与 tracking 四列闭环。英文聊天词边界是已由公开开发基线复现、已单独设计审查的后续最小修复，应保持独立归因；本性能复评不提前宣称该路由缺陷已经关闭。

## Supplemental Inclusion Metric — Design Recheck

**Review date**: 2026-10-24。独立复核修订的 `design.md:28`、`test_public_qa_benchmark.py:96-102`、`public-inclusion-red.log` 和当前 `answer_scores`。**Critical/High: 0；该最小设计可进入实现。** 当前生产评分代码仍是旧空格匹配，此项不提前标为已修复。

- praise (non-blocking): 红测试直接复现已存在的补充指标漏计：`根据资料，**My Favorite Martian** 是该电影。` 含参考短语，但归一化后左邻中文标点不是空格，旧判断返回 false。修复只作用于 `answer_included`，不重写官方 EM/F1 的归一化、分词、特殊答案或多参考取最大算法。
- 建议中的 `(?<![^\W\u4e00-\u9fff]){re.escape(gold)}(?![^\W\u4e00-\u9fff])` 与所述边界一致：邻接字符若为非汉字的 Unicode 单词字符则拒绝，汉字及非单词字符允许。字面量转义保持参考答案按普通文本匹配，不把它作为正则表达式执行。
- 独立纯字符串检查确认真实形状、`Paris在法国`、`巴黎Paris是法国首都` 匹配；`Parisian`、`éParis`、`Parisé`、`xParis` 不匹配。已写入的永久测试覆盖真实形状、汉字右邻以及两个英文词内反例，范围足够；无需为此扩展语义裁判、翻译答案或混合语言分词系统。
- 包含率仍只表示归一化后的参考文本被提及，不能判断否定、关系错误或回答是否完整；不得把该修正带来的数值上升描述成模型质量提升。CMRC 原有包含判断、unknown/拒答规则和样本分母均不在此次修改范围。
- 统一离线重算所有已保存响应并标记 v3 是合理的修复方式；须让基线、留出及路由回归采用同一补充指标定义。原始模型输出、时长、样本和标签不变，不需要新增模型调用。前文包含率数值为 v2 审查时快照，v3 发布时以统一重算报告为准。

本节仅批准最小设计及测试方向；修复后的绿测试与实际 v3 汇总由后续归档确认，不由本次纯字符串检查替代。

## Supplemental Inclusion Metric — Implementation Accepted

2026-10-24 追加复核：`public_qa_metrics.py:62-74` 的实际修改与已批 regex 一致，仅替换非 CMRC 的补充包含判断；官方 EM/F1、证据、拒答和不可用定义未改。`run_public_qa.py:166` 标记 `public-qa-v3-multilingual-inclusion`，`public-inclusion-green.log` 为 **12 passed**，与前述 1 failed 构成红绿证据。**Critical/High 仍为 0，接受本最小实现，无新增门禁。**

已核对开发、留出、英文回归三个 canonical 报告及 comparison 的 v3 标记和汇总分母（48/16/9）；开发答案/证据/unknown 汇总与本 critic 先前读取的 v2 快照相同。未查看留出题文或标签。更早原始采集报告可能仍用 v2 之前的拒答/范围规则，不能把其差异误归因于本次仅包含率的修正。

对开发基线与英文回归按 ID 独立重算：9 题均由 general_chat 变为 rag、每题 1 次 intent；前后共同可评分 7 题，F1 为 0.0450035→0.1070247，生成证据 recall 为 0→0.8571429，v3 包含计数为 3/7→5/7。已阅读后测原始回答，地理比较确实提及参考地名却没有回答比较结果；当前 English `results.md` 明确说明包含率不等于答对率、旧后测 2/7→v3 5/7 是统计修正，并保留 1 题超时及显著延迟成本。未把这些结果解释为普遍质量达标、严格配对加速或批量收益。

以上验收只使用保存的回答、源码与日志，没有重新生成答案或触发模型。最终组合矩阵与提交闭环以包含本最小修复后的实际归档为准；此前标为进行中的审查段落保留为当时状态记录。
