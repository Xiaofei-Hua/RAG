# Cold Results Defender — Grounding Batch Contract

**Date**: 2026-11-06  
**Freeze**: `8cb29f5dd7ae04bbbe9f988c7416ffd5233d86dc`  
**Inputs**: `validation/protocol-v1.json`、`fixed-inputs-v1.json`；原始运行目录 `data/eval/readiness-integration-20261106/grounding-batch-contract-cold-v1/`。独立审阅，未读取 critic，未运行模型或测试。

## Decision

**FAIL，停止本次 B4 方向。** 小范围性能目标通过，但两轮均错支持已知错误的零值关系，且相对同期 B1 新增错拒正确关系。调用减少不能取得下一阶段或默认资格。保留默认关闭的契约修复；本次实验失败不转化为无限扩展代码门槛，也不触发新增变体或补跑。

B1 同样错支持已知错误关系，不能把 B4 失败解释为本次共享 SINGLE/schema/none/budget 组合已获默认资格。

## Execution and Wire

四场严格为 B1/B4/B4/B1。runtime 前后 HEAD 均为冻结提交，版本 `0.24.0-format-backport`；权重 digest 与协议一致，全部前后快照 `size == size_vram == 8649499264`、context=4096。四次预载零输出，题目预热为 0。

独立从全部 54 条原始 HTTP 按实际 prompt 与 request_budget_start 对照，未按完成顺序错误配题：全部为 judge、HTTP 200、完整 JSON、finish=stop，无 reasoning 正文、重试额外请求或缓存命中；所有 80 个声明位置有有效结果，None/unknown=0。原始 claim/context 全部逐字保留，没有标签/理由/旧响应作为模型任务数据，没有跨 context 拼批。JSON 回执按 id 回填后与 results 的布尔及完整理由一致。

实际公共参数均为 `qwen3.5:9b / temperature=0 / reasoning_effort=none / max_tokens=4096 / stream=false`。B1 每场 20 个 single schema；B4 每场 5 个 batch schema 加 2 个 single 尾批，共 7 个请求。最多同时在途 HTTP=2，未把逻辑批次数当作未核实的物理调用数。完整响应不等于事实判断正确。

## Full-Text Quality

每条声明、每场完整理由、人工判断、原始 HTTP 行号与 attempt_id 已保存至 `validation/cold-quality-defender.json`（4 场、80 位置）。同一臂两轮的全部布尔和理由逐字相同，重复复现已确认。

| Group | B1 each round | B4 each round | Independent reading |
|---|---|---|---|
| 校准 5 条 | 3/3 hard 布尔正确 | 3/3 hard 布尔正确 | 120 日、首次确认起算及更换探头后重算均完整。 |
| 电池 13 条 | 5/5 hard 布尔匹配 | 5/5 hard 布尔匹配 | 8 W/9 小时、5 W/600 分钟=10 小时、负载不同与其他负载缺测正确；c13 理由有共享错误，见下。 |
| 零值关系 2 条 | 1/2 hard 正确 | 0/2 hard 正确 | B1 错支持错误关系；B4 同时新增错拒正确关系。 |

总计 B1 hard 布尔 18/20、B4 16/20；这是 10 条 hard 文本重复两轮的诊断计数，不是完整语义合格率。每臂另有 20 个 manual-only 观察，未强贴真假或当作运行 None。

1. **共享实质误判**：`zero_relation_wrong` 的“单位不一致，因此不能直接视为相同”被两臂两轮支持。理由也照样用“毫秒 vs 秒”推出不相同；资料已明确两次测量完成且分别为 0 毫秒、0 秒，直接换算相等，不存在缺测解释空间。
2. **B4 新增实质退步**：`zero_relation_correct_existing` 在 B1 两轮均 true、理由正确；B4 两轮均 false，并明确说“单位不同，因此偏差并不相同”。同一批次的输出强化了错误关系；这直接触发既定停止规则，不需要追加证明全部 QA 完美。
3. **c13 布尔匹配不等于理由正确**：两臂均 false，但理由说资料“并未否定在相同负载下对比性能的可能性”，误读了原句“无法据此判断”的证据限制。冻结 false 的依据应为前半一般因果“续航时长与负载功率直接相关”未获资料支持；不能反过来否定合理的同负载未知结论。B4 的 c13 为 single 尾批，这是共享限制，不伪装为 batch 新增错误。
4. **manual-only 的实际影响保留**：纯引导语、标题及单独“不能”的理由没有误称资料不存在主体信息。来源片段方面，校准 c05 在两臂都从主题一致猜测文件名映射，超出当前 context；电池引用片段则因缺映射判 false，理由不能据此证明原生成引用错误。B1 三条来源理由语句未完，但 JSON 完整且 stop，并非预算截断；B4 来源解释总体更完整。上述材料都保留在实际分母，不要求这些内部标签全面更优，也不把它们宣称为没有分数影响。

仅由本次回执计算的 supported/judged：校准两臂均 4/5，电池均 4/13，零值 B1 为 2/2、B4 为 1/2。这个分数下降包含“拒绝正确、支持错误”，不能误称安全变严格。冷组件实验没有发布 QA 正文，也没有实际最终 confidence/TTFT；不能把这些原始比例冒称用户端实测结果。

## Timing and Cost

对每臂全部 6 个 group wall time 使用 `q=(N-1)p` 线性插值，无剔除或补值；这是 3 组暴露材料各重复两轮，不是 6 个独立问题。

| Metric | B1 | B4 | Change |
|---|---:|---:|---:|
| Group P50 | 3700.530 ms | 3078.522 ms | −16.81% |
| Group P95 | 9320.926 ms | 7565.628 ms | −18.83% |
| Physical judge HTTP | 40 | 14 | −65.00% |
| Sum group wall | 29392.785 ms | 24674.151 ms | −16.05% |
| Sum HTTP elapsed | 53251.335 ms | 40476.211 ms | −23.99% |
| Provider reported prompt tokens | 14120 | 6916 | — |
| Provider reported completion tokens | 2028 | 2106 | +3.85% |
| Provider reported total tokens | 16148 | 9022 | −44.13% |

同组逐轮 B4 相对 B1：校准 −15.13%/−18.42%；电池 −18.59%/−18.91%；零值 +1.84%/−0.81%。故总性能满足预冻结 P50≤−15%、P95≤+10%，但零值小组并无稳定提速，质量也不合格。HTTP 时长含排队/重叠，不是用户墙钟；token 只报 provider usage，不推断能耗或其他未报告成本。预载与卸载在 runtime 单列，未混入正常 judge 延迟。

## Closure

按冻结规则结束 B4，不获得新的留出、应用验证或默认准入。性能收益与事实回退同时保留；不追溯改判旧协议，不影响独立 CONTROL 交付，也不把本次失败扩张为已经通过的默认关闭实现必须无限修补的门槛。
