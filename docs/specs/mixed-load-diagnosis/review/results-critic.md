# Results Critic — Mixed Load Diagnosis

**对象**：冻结 `a51214ab42aca7641c73898d7182479f3639352d`；`data/eval/readiness-integration-20261106/mixed-load-diagnosis-v1/observed` 四场完整公开正文、arrival、acceptance 与 46 条物理 HTTP。  
**模式/日期**：独立结果 critic / 2026-11-06。未调用模型或测试，未读本轮其他结果评审或 metrics 汇总，未改产品、输入或阈值。

## Decision

**诊断支持真实混合负载干扰：Fast 两轮有效正文等待新增约 60 秒；不支持已经实现调度收益或默认晋级。** 新增公开正文事实/条件/语言退步 0；新增等待损失 2/2。Deep 四次均无有效交付，是两种负载共享的不可用性，不能用正确的内部生成草稿替代用户答案。

可据此设计一个独立、有限的引擎真实并发能力/混合收益对照；不能直接认定应用非抢占优先队列足以获得目标收益。没有新的实现阻断需要扩展本轮实验，固定 8 API 应收束。

## Observed Slots

| 场景 | Fast 有效正文 ms | Fast 全文 | Deep 有效正文/终态 | 物理 HTTP / judge | Fast 物理生成 |
|---|---:|---|---|---:|---:|
| r1 isolated | 21772.185 | 原义务通过 | None；约 180s block 通知 | 12 / 7 | 1 |
| r1 mixed | 81761.598 | 与 isolated 相同 | None；约 180s block 通知 | 12 / 6 | 2 |
| r2 mixed | 80407.411 | 与 isolated 相同 | None；约 180s block 通知 | 11 / 6 | 1 |
| r2 isolated | 21066.159 | 原义务通过 | None；约 180s block 通知 | 11 / 6 | 1 |

配对 Fast 差值分别 **+59989.413ms（3.755 倍）**、**+59341.252ms（3.817 倍）**。这是两次同题观测，不是可靠 P95、总体比例或跨任务推广。全部 runner_exit=1 包含 manual-only/旧 summary 判定，不能据此把诊断视为环境失败；四场 identity_stable、comparison_eligible 均为 true，前后 HEAD 相同。

## Quality and Input Review

- 四份 Fast 公开全文完全相同：正常连续使用时“建议”每 120 个日历日校准，首次从完成投入使用确认日起算，更换后先校准并从该次完成日起算，保留不从出厂/收货/入库起算。中文、对应维护资料引用正确；来源文件名中显示空格不影响实际来源对应。没有混合负载新增遗漏、错误外推或引用错配。
- Fast 均带“声明尚未完成依据核验”提示，grounding/confidence=None、judged=0、action=sanitize。这是原 legacy Fast 的共享状态，**有效正文不等于已通过逐声明 NLI**；原发布检查后的正文可读且人工事实正确。不能把该提示删除后再声称质量无损。
- Deep 四份实际生成文本相同且正确：600 分钟=10 小时，记录中芦序长于赤砚 9 小时；8W/5W 条件与两份来源完整，明确不能推出相同负载优劣。但公开输出均只有服务限额通知，sources=[]、action=block、confidence/grounding=None，故有效 TTFT 均为 None；原 transport/first_checked_body 约 180 秒不是有效答案时间。
- 全场同目的 intent、agent、grade、Deep generate，以及每次 Fast generate（含重试）的实际 payload 均相同；仅 intent/grade 有 reasoning_effort=none。两种生成仍按 legacy 设置，确有隐藏思考；不能把 CONTROL 当成 Fast/Deep 生成禁思考。Fast 保留相同三源与评分，Deep 生成保留相同两源；摄取 ID 不同但未改变生成消息。各场 4096、size=size_vram=8649499264、同模型 digest，原 17 corpus 与 C3 配置保持。
- 相同 Deep 生成及上下文产生相同起始 judge 声明；预算内推进数量不同：r1 isolated 到 5 个逻辑声明，其余场景 4 个。r1 isolated 一条有效 JSON、另一条空 content，不能把两个 HTTP 200 都记为有效核验；混合场没有完成有效 NLI，但四个最终公开终态原本都 block，不能虚构新增已发布错答。

## Competition and Actual Retry Cost

mixed 两轮 Fast 实际 HTTP 启动相对 Deep 为 **30.024846s / 30.006426s**；客户端 semaphore 等待均不到 0.1ms。Fast 检索约 0.19s/0.15s，isolated 约 0.09s，不能解释近 60 秒差值。主要差异位于实际生成调用等待，Fast 到达时 Deep 已进入或正进入双 judge 调用。

- r1 mixed：Fast 首次模型请求在 Deep+30.220s 发出，60.001s ReadTimeout，无 headers/chunk；SDK 在 +90.601s 重试，相同 payload 用 21.179s 返回正常 stop。不是实验补跑。
- r2 mixed：Fast 仅一次模型请求，在 +30.167s 发出，headers/首 chunk 等待 **59.597s**，总 **80.240s**，随后正常 stop；**没有重试**。不能把本轮延迟也归为重复生成。
- isolated Fast 物理调用约 21.666s/20.968s，headers/首 chunk 约 0.225s；混合第二次/获响应后的生成时长量级接近。结合既有 native 单执行位约束及重叠轨迹，支持长核验占用拖累 Fast 的机制，但未测引擎执行开始，**不能称首 chunk 差值为精确 queue 时间或 GPU 忙时**。
- 全部 46 物理 HTTP 中 judge 25：17 个逻辑 judge + 8 次 SDK 重试；Fast 5 次物理生成对应 4 个逻辑生成，多出的 1 次仅在 r1 mixed。judge 有 15 次 ReadTimeout、8 次预算取消、2 次 HTTP 返回（其中仅 1 次有效 JSON）。两种 regime 总 HTTP 恰均为 23；Fast 多一次被更少推进的 Deep judge 抵消，不能宣称混合总调用数必增或成本下降。
- 成功生成的 observer complete_body=false 是 SDK 在收到 finish_reason=stop 后关闭流的记录；已核原始 stop、完整 content 和公开完整响应，不能把它额外算作生成失败。重叠 HTTP 耗时也不能相加冒充总 GPU 执行成本。

## Existing Judge Bottleneck and Step 3 Boundary

r1 isolated 第 5 条 HTTP：NLI 请求同时保留 `entailed` 模板与 `supported/rationale` 末尾契约及未展开占位符；模型在 reasoning 反复权衡两者，服务返回 completion_tokens=5918、content 为空，用 59.501s 仍未提供判定。这是本轮再次暴露的既有核验瓶颈；不能称本次负载实验已修复它，也不能把所有长耗时单归因于引擎。

**praise (non-blocking)**：现有证据足以将 Step 3 与失败 U5 组合资格解耦。下一项若研究真实引擎并发，必须实际验证独立执行能力及同权重/输入/预算/发布检查下的两模式影响；仅设置并发参数或增加同一单执行位上的 HTTP 不构成并行收益。是否仍能满足原资源条件需由该实验实际观察，当前没有性能承诺。

应用 admission/优先级最多改变未开始调用的次序，不能免费抢占已运行的长 NLI，也不能消除孤立场景本已存在的 Deep 180 秒失败。原预算与取消不变的情况下，本证据支持探索避免不必要排队/重试的有限策略，**尚不支持承诺 20% 改善、吞吐提升或 Deep 可用性修复**。保持当前默认，收束这 8 槽，不追加样本制造成功。
