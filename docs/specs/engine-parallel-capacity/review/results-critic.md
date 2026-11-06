# Results Critic — Engine Parallel Capacity v2

**Date**: 2026-11-06  
**Scope**: 独立复核原始 8 个公开终态、完整生成正文、46 条物理 HTTP、arrival/acceptance、同场服务日志与 ps；只读源码核引用展示，未运行模型、GPU 或测试，未读取另一份结果评审。  
**Raw root**: `data/eval/readiness-integration-20261106/engine-parallel-capacity-v2/observed`。

## Decision

**满足本限定诊断的推进条件，可另冻新题/孤立资格验证；不具默认资格。** 两轮 Fast 均改善，中位数下降 **41.30%**，超过冻结 20% 目标；4 个 Fast 完整回答人工通过，未发现候选新增公开事实、条件、出处或可用性退步。Deep 在本轮同新版 N1/N2 全部预算阻断，有效正文均 None；不以旧引擎失败豁免候选，也不把内部正确草稿记为交付。

四场 outer observed/process_exit0，共 8 个真实 API；内层 runner_exit1 来自其既有诊断汇总，manual-only 的 quality_pass=None 不是自动质量 FAIL。v1 准备失败 0 QA 记录另存，未混入本轮指标。

## Observed Latency

| Scene | Fast 有效首正文 | Deep 有效首正文 | 两请求场景完工 |
|---|---:|---:|---:|
| r1 N1 | 43.309891 s | None | 180.037377 s |
| r1 N2 | 24.064907 s | None | 180.107037 s |
| r2 N2 | 23.910475 s | None | 180.035411 s |
| r2 N1 | 38.418378 s | None | 180.082477 s |

同版本配对下降 r1 **44.44%**、r2 **37.76%**；Fast 中位数 **40.864135→23.987691 s**，比值 0.587011。场景完工仍约 180 秒，不能声称整个场景或 Deep 提速，不能以两次重复估业务 P95。

实际 Fast HTTP 到达距 Deep 为 30.022–30.028 秒，应用 semaphore 等待均小于 0.15 ms。Fast 模型 HTTP 首 headers/首 chunk：N1 约 17.386/14.351 秒，N2 约 0.174/0.169 秒；支持额外等待减少，但不是引擎排队时间的精确测量。每个 Fast 均只有 1 次 generation HTTP，无重试。

## Public Quality and Citation Adjudication

- **四个 Fast**：均用中文保留正常连续使用、建议每 120 个日历日；首次从投入使用确认起算，排除出厂/收货/入库；更换探头先校准，从该次完成日重启 120 日。未引入旁证中的计时器或保修事实。
- **r1 N2**：三条同源结论后统一列 `[证据1] (澄晖水质计_Q2维护建议.txt)`；唯一被引用资料完整支持三条，归并出处可明确归属，不因不同于 N1 逐条文件名而判退步。
- **r2 N2**：三处 `[来源=证据1]` 不是完整文件名写法，但实际输入证据1与公开 sources[0] 均为完整澄晖 Q2 维护文档。`ChatView.vue:365` 仅普通 Markdown 渲染，N1 文件名标记也不是专门内联链接；`:543` 保持来源数组顺序，`:260–275` 显示编号、文件名、全文摘录与可下载原件。当前用户可按“证据1”追溯第 1 项，属于可理解的格式差异，无实质出处丢失。
- 后端 `output_guardrails.py:243` 无来源段时直接允许，编号检查仅覆盖其特定来源段语法；因此**没有告警不等于引用已自动核验**。上述判断来自本次原文与实际来源面板契约，未放宽事实来源标准。
- **四个 Deep**：公开内容只有“未能在服务限额内完成”通知，sources 空、action=block、confidence/grounding=None；不是有效答案。内部四个生成稿均给出 600 分钟=10 小时>9 小时、8 W/5 W 条件及不能推断同负载优劣，但均未完成原核验并发布，不能用于算 QA 通过。
- 所有 Fast 保留“尚未完成依据核验”及 AI 参考提示，grounding judged=0/reason=fast_mode、confidence=None；有效首正文只按原 Fast 契约计时，不冒称 NLI 已完成。

## Actual Inputs and Resource Boundary

四场实际 intent、agent、grade、Deep generation、Fast generation 各自完整 payload 逐字段相同；intent/grade 才有 reasoning_effort=none，其余生成/核验保持原 thinking、max_completion_tokens4096、T0。acceptance 完整 17 语料/两题与冻结协议一致，仅 CONTROL 因子开启，应用 concurrency 均为 2。生成输出格式有差异，后续 judge claim 因此不能声称逐条完全相同。

**praise (non-blocking)**：四场 source fingerprint 前后及跨场均为 `58df42dd93298f1b497f`（既有函数包含 HEAD），identity_stable/comparison_eligible 均 true；同 0.40.15、同权重 digest。服务环境除 OLLAMA_NUM_PARALLEL 外相同。日志与 ps 共同确认 N1 `-np1/-c4096`、N2 `-np2/-c8192`，每请求仍 4096，四场均 offloaded **34/34**，无降窗或部分 CPU。

N1 ps size=size_vram=5,506,859,006；N2=5,807,034,858，增加 **300,175,852 字节（286.27 MiB，5.45%）**，这是模型报告驻留而非整卡峰值。日志还显示引擎自动将 `-b/-ub` 从 512 调至 1024；因此归因是同版本 parallel 配置及其自动资源策略的实际效果，不能另称纯 kernel 或排除自动 batch 作用。

## Physical Cost and Remaining Failure

| Arm（两场合计） | 全部物理 HTTP | judge 逻辑/物理 | SDK 重试 | ReadTimeout | 预算取消 |
|---|---:|---:|---:|---:|---:|
| N1 | 22 | 9 / 12 | 3 | 5 | 4 |
| N2 | 24 | 13 / 14 | 1 | 1 | 4 |

共 46 次物理模型 HTTP＝42 次逻辑模型调用＋4 次 SDK 重试；另有协议规定 4 次非题目预热。N2 更快推进到后续核验，实际调用更多，不是“更少模型调用”的收益。所有生成 SSE 都观察到 stop，捕获器的 complete_body=false 不能单独当作生成中断。

N1 judge 响应为 2 个完整 JSON、1 个空 content，其余超时/取消；N2 为 4 个完整 JSON、3 个空 content、2 个截断 JSON，其余超时/取消。标题/引导语仍消耗长核验，N2 也仍有未完成声明；两个槽不能解决核验本身。更多 HTTP completed 或可恢复 bool 不等于全答核验合格，四场最终 block 已保留。缺失 usage、流式 usage 与取消成本不可补零，不能从已返回 token 小计宣称总 token 下降。

本轮支持的是固定混合负载下 Fast 等待改善，保留 Deep 共同不可用和额外驻留/调用成本。按原设计继续有限资格验证合理；不应改门槛、自动扩至 3/4/8 槽、提前替换主服务或把旧 0.24 当性能分母。
