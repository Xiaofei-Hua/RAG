# Step 4 — U5 Offline Critic

## Decision

当前路线 **no-go：暂不实现**。保持现有整答评估、PII 与检查后发布契约，只优化生成等待，即使整段生成免费且瞬时完成，全组首受检正文 P50 也只能改善 **12.8%**，达不到既有 30% 目标。该结论不阻塞 U5 的新留出对照或后续独立资格裁决，也不新增交付门禁。

这不是所有流式方案的理论上限。若改成仅先核验并发布独立首段，可省去等待其他 claim 的时间，但这改变发布契约；当前数据没有这种机制的实测收益，本轮不为它追加架构研究或实现。

## Measurement

输入为冻结 eed8f43 的 U5 Thinking 12 个不同开发题、各一次 c1；读取完整 result 的 request_cost.operation_spans 与实际 generation HTTP 到达收据。按原问题匹配 intent→request_budget_start 后关联 HTTP，没有按物理请求序号 zip。12 槽均保留，6 题已零生成，最终均只有 1 个公开正文事件。

定义 T 为 server_ready 首受检正文，G 为本槽实际 generate span 时长；对每槽算 T−G 后再按 linear (N−1)q 聚合。其余证据、正文义务、核验、置信度、PII 和发布成本保持不变；这里连完整生成本身都假定免费，故属于仅生成优化的极乐观上界。

| Metric | Observed | Whole generation made free | Improvement |
|---|---:|---:|---:|
| P50 server checked body | 13.537s | 11.807s | 12.8% |
| P95 server checked body | 18.946s | 14.559s | 23.2% |

客户端首正文对应 P50 13.538→11.808s、P95 18.947→14.560s，结论相同；没有将客户端与 server_ready 混算。

| Case | Checked body | Actual generation | Optimistic checked body |
|---|---:|---:|---:|
| cp01 | 19.308s | 4.071s | 15.236s |
| cp02 | 11.718s | 0.000s | 11.718s |
| cp03 | 11.240s | 0.000s | 11.240s |
| cp04 | 16.585s | 4.688s | 11.897s |
| cp05 | 14.198s | 3.615s | 10.583s |
| cp06 | 12.876s | 0.000s | 12.876s |
| cp07 | 17.094s | 4.094s | 13.000s |
| cp08 | 8.662s | 0.000s | 8.662s |
| cp09 | 18.650s | 4.646s | 14.004s |
| cp10 | 10.707s | 0.000s | 10.707s |
| cp11 | 15.769s | 3.416s | 12.353s |
| cp12 | 9.548s | 0.000s | 9.548s |

有生成的六题 G 为 3.416–4.688s，占各自首受检等待 21.1%–28.3%；其余六题 G=0。实际 SSE 第一 content 在 HTTP 开始后 316–368ms 到达，但只是 `###` 或 `**` 标题标记，不能算独立受检实质段落。最后正文 content 在 3.401–4.671s 到齐，HTTP 完成只再等 10.4–11.5ms，没有可抵达 30% 目标的隐藏收流尾时。

每槽 judge 阶段墙钟为 6.011–11.255s，所有有生成的请求都在生成结束后才开始 judge（间隔 0.25–18.48ms）；最后 judge 到受检正文仅 15.43–26.51ms。judge 的单次 elapsed 含并发排队，不相加当作可节省墙钟。旧 Step4 已读的同一 qwen35 native 单执行位证据仍限制“生成中提交 judge 就免费并行”的假设，本次不改变引擎或执行位。

## Contract Boundary

当前 `agent/skills/generate/skill.py:834–873` 收全正文或生成完整计划，随后补冲突提示、完成整答 grounding assessment、计算 confidence 并检查预算；`agent/harness/orchestrator.py:596–638` 强制输出检查收据，失败/超时仍可替换整个回答，之后才发布；`agent/guardrails/output_guardrails.py:290–365` 在发布前组合全答警示与 PII 脱敏。这些是既有行为，不是新增门禁。整答 assessment 允许既定 unknown/部分未核验状态，不等于每条 claim 原始判分都为真。

独立段落发布需另行定义完整引用、条件与否定的边界，以及后续冲突、整答 block/安全替换、取消、最终 confidence 和 PII 如何作用于已发布内容。只展示标题、无引用草稿或先给比较的一方不能兑现目标；也不能把局部高分冒称最终全答置信度。该设计空间可能比仅消除生成等待更大，本文不声称已证明其不可能或收益上限。

复用旧 C2 Step4 审查的区分：其生成归零 P50 上界为 19.6%，而按前缀核验收据提前发布的 25.6%/25.9% 是不同契约下的乐观重放，不能移植为 U5 实测收益。U5 已消去一半生成，再投入当前第4步缺少足够收益依据；本轮以有证据的 no-go 收口，继续既定配置验收。

本次新增发现 0。未运行模型、测试或编译，未读取新留出题，未改 tracked 文件/协议/HEAD。逐槽原始时长、到达定位与公式见 `critic-metrics.json`。
