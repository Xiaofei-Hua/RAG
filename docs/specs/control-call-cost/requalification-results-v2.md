# Control Requalification v2 Results

## Decision
2026-11-06，冻结源901b5d79c333aa2e16132af2ece7f11b14642db5，协议control-grade-exploratory-v2-20261106。36个计划SSE请求完整执行，独立critic/defender同意：本默认关闭探索通过，可进入预先冻结的独立留出和混合负载。没有默认启用资格，不将旧D2 v3缺的第三轮补成通过。

## Outcome
| Metric | D2 | C2 | Change |
|---|---:|---:|---:|
| Checked body P50 | 25.5946 s | 8.3715 s | −67.29% |
| Checked body P95 | 36.9910 s | 14.5758 s | −60.60% |
| Total P50 | 25.6129 s | 8.3927 s | 描述值 |
| Total P95 | 37.0121 s | 14.5969 s | 描述值 |
| Complete API requests | 18/18 | 18/18 | 无缺测、超时或取消 |
| Physical model HTTP | 180 | 180 | 调用数量相同 |
| Intent + grade HTTP elapsed sum | 346.2422 s | 26.7865 s | −92.26% |

全部18槽/臂按线性(N−1)q重算，未用旧工具nearest-rank/成功子集；主目标P50比≤0.75与P95保护≤1.05均达到。只有6个不同开发题，重复不是18个独立题，不宣称统计等效或总体风险为零。

真正收益来自控制阶段减少隐藏思考；没有省掉事实、来源、检索或核验。每臂intent/agent/grade/generate各18次、judge108次。D2控制响应36/36含隐藏reasoning，C2为0/36；其他用途参数、模型、预算一致。提供方completion计数1533→1740不代表全部隐藏推理成本，不能宣称token减少；生成usage缺失保持None。

## Quality and Known Limits
主Agent与两位独立Agent核查全部manual、实际intent/grade、36组同ID成功工具收据、最终kept、216项judge及发布结果。两臂各18回答完成明确任务，18配对无新增实质退步：比较明确暮云压力更高；八参数保留运行/建议限定；禁止强度、多来源端子/USB-C范围及正文引用完整。实际生成输入、发布正文及按claim归属的核验输出在18配对中相同。

一个共享非目标评价问题仍在：价格题引导语被判unsupported，六次使grounding成为0.8并实际降低confidence；正文仍正确说明资料未提供价格，没有错拦或额外事实警示。不回填false/分数、不淡化其影响，也不归因CONTROL。另五个配对intent置信估计小幅降低，分类/路由/等级/正文/发布不变；模型数字并非已校准概率，未发现数值差异本身造成错误质量。

## Runtime and Validation
使用恢复的独立namespace rag-ready-20261106，原生0.24.0-format-backport及相同qwen3.5:9b Q4_K_M；实际33/33层GPU、context4096，六场均8,649,499,264驻留字节，无重新卸载/partial-GPU证据。零输出预载和六次原短native预热单列，不算问答成功。应用/存储逐场新建，提供方缓存未清空，结论限当前驻留服务条件。
源码没有变动，复用已归档2587 passed、6 skipped全后端矩阵与控制用途/预算/None/回退测试；没有在真实计时期间跑测试。业务服务、.env与默认开关未改。
实际执行入口为uv run --frozen --no-sync python tests/integration/run_thinking_qa_probe.py --protocol docs/specs/control-call-cost/validation/requalification-protocol-v2.json --output <isolated output>；完整namespace、PATH、HEAD、启动/退出时刻在launcher中，controller exit0。

## Evidence
- [Frozen protocol](validation/requalification-protocol-v2.json)与[冻结runner](validation/requalification-runner-v2.tar.gz)。
- [全槽原始指标](validation/requalification-results-v2-20261106/all-slots-metrics.json)。
- [完整原始数据与复核JSON](validation/requalification-results-v2-20261106/raw.tar.gz)：含所有360 HTTP、6预热、36结果、输入、隔离checkpoint/tool收据、日志及首轮/最终两方审阅，不筛失败。
- [Final critic](review/requalification-v2-final-critic.md)、[Final defender](review/requalification-v2-final-defender.md)。

## Next Decision
封存12题仍未读取。下一步冻结两个模式的精确候选与留出协议，修复已复现的manual-only诊断缺键后验证完整用户质量；随后在真实混合负载中判定调度收益，并按新关键路径重估分段发布。CONTROL之外原失败的联合规划等因子不顺带启用。第3/4步按实际收益和发布边界分别裁决，不再要求消灭全部历史评价缺陷才允许隔离测量。
