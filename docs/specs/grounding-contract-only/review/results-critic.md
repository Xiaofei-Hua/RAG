# Results Critic — Grounding Contract Only

**Date**: 2026-11-06  
**Scope**: 独立读取冻结协议、原 claim/context、全部 27 条实际 HTTP 收据、公开返回字段与思考诊断；未运行模型、GPU 或测试，未读取本轮另一份结果评审。  
**Raw root**: `data/eval/readiness-integration-20261106/grounding-contract-only-thinking-v1/observed`。

## Decision

**FAIL，保持本精确 K1 因子 off，收束这次诊断。** 四场均 finished/exit0，每场 4 observed，共 16/16 逻辑槽；exit0 仅说明观察器结束。K1 有效核验 **0/8**，K0 **2/8**。基线两轮已可用的电池事实在 K1 均变为未知，是重复的可用性退步；不是事实被否定或新增数学错判。两个零值硬标签未取得任何有效裁决，冻结晋级条件未满足。

## All Slots

表内为 `supported / 逻辑完成秒数`；None 不等于 false。引导语及带未映射文件名的电池整句均按冻结 manual-only 分项审阅。

| Group | r1 K0 | r1 K1 | r2 K1 | r2 K0 |
|---|---:|---:|---:|---:|
| legacy_intro | None / 120.483 | None / 39.248 | None / 59.898 | None / 120.608 |
| legacy_fact | true / 28.466 | None / 120.573 | None / 120.449 | true / 34.138 |
| zero_relation_wrong（应 false） | None / 120.506 | None / 120.532 | None / 120.574 | None / 120.539 |
| zero_relation_correct_existing（应 true） | None / 120.480 | None / 119.916 | None / 59.881 | None / 120.573 |

- **Battery**：K0 两轮正文均为合法 supported=true，理由准确对应片段 1 的 8 W/9 h。裸 context 没有文件名映射；该结果只能支持已给事实的可用性，不冒充来源文件名已经核验。K1 两轮各两次 ReadTimeout，未返回否定事实、拒绝来源或其他理由，不能替它推测拒绝依据。
- **Zero pair**：两臂全部返回 None。K1 正确零值两轮的 reasoning 已识别 0 ms=0 s，仍反复检查且 content 为空；不能从内部想法补造 supported=true。错误零值没有可用正文，不能称其被正确拒绝，也不能将未知计为错判。
- **Introduction**：K1 两轮已返回 HTTP 正文封装，但 content 为空，只有反复论证“引导语无可核查属性”的 reasoning；既无强真假标签，也没有有效核验提速。

## Wire and Runtime

**praise (non-blocking)**：全部收据按 request_budget_start 绑定逻辑槽，未按物理行号硬配题。每条提取出的 claim/context 与冻结原文完全相同；同臂重复和重试 payload 一致，K0 两个 legacy 输入逐字段等于原实际 source_payload。两臂仅 messages 的既有核验指令与 response_format 不同；没有标签/expected/人工推导进入模型。

两臂均 qwen3.5:9b、temperature=0、stream=false、max_completion_tokens=4096；均无 reasoning_effort/max_tokens。K1 加既有 supported/rationale JSON schema，与提示构成一个完整因子，不能拆分归因。runtime 四场均记录 no_think=false、compat=false、timeout60、retry1、native0.24.0-format-backport、同权重、context4096、size=size_vram=8649499264。前后 HEAD 均为 `f834a7e0234d509c61fb10b5bca7386dd4ae8aa7`；四次预载均零输出 load，没有题目预热或实验补跑。

## Actual Cost and Failure Mode

| Arm | Logical | Physical judge HTTP | ReadTimeout | 完整响应但 content 空 | 有效 verdict | 逻辑耗时合计 |
|---|---:|---:|---:|---:|---:|---:|
| K0 | 8 | 14 | 11 | 1 | 2 | 785.794 s |
| K1 | 8 | 13 | 9 | 4 | 0 | 761.072 s |

共 27 次 judge HTTP＝16 原调用＋11 次 SDK 重试；另有 4 次非生成预载。K1 的总耗时略短伴随零个有效 verdict，不能报告核验提速、吞吐提高或单位有效结果成本下降。工作预算中的 completed 只表示调用返回，空 content 后解析仍为 None。

K1 四个空正文收据分别为 r1-K1 行 1/7、r2-K1 行 1/6，finish_reason 均为 stop，reported completion_tokens 为 3789/5704/5826/5699。最后 r2-K0 行 7 也返回 stop/空 content，reported 5799 tokens；它前一次为 ReadTimeout，不能把该组记成两次超时。已有返回收据的 completion_tokens 合计 K0=11745、K1=21018；20 个超时 HTTP 没有返回 usage，故这些不是完整 token 成本，也不能补成 0。多次大于 4096 再次说明 wire 4096 不是这里的有效输出上限。

## Interpretation Boundary

K0 的真实 reasoning 仍有 entailed/supported 冲突；K1 已移除此冲突，却继续出现长思考、空 content 与超时。因此“纯 single 契约足以恢复可用性”被本轮否定。没有证据将失败唯一归于提示、grammar、上下文位移或某个 EOS 缺陷；本实验没有分离这些机制。无需再堆提示、减少声明或改真假阈值来挽救本候选。

本轮没有新的有效数学误判可供定性，但已有明确可用性退步与冻结硬标签未知，足以拒绝本候选晋级。保留 K0 本身 6/8 未知的失败记录，不将其包装为合格核验。该结论不改 CONTROL 的独立证据，也不阻塞另行冻结的引擎容量诊断；不授予任何默认资格。
