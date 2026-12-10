# Implementation Defender — Structural Headings

**Date**: 2026-10-30
**Scope**: 当前未提交实现、永久 unit/golden/API、既有红绿日志及 qa-protocol-v2；独立只读，不运行测试、模型或业务 helper，不改源、HEAD 或未揭留出。

## Implementation Verdict

**0 新实施 Critical / High / Medium / Low。** 可继续原定矩阵与冻结准备；未授真实质量或默认开启。

- `_strip_structural_headings` 对完整原行 fullmatch，仅 1–6 个 # 加空白或成对双星号，剥一个末尾冒号后精确比较六个标签。带事实、否定、条件、引用、实体或未知内容均保留；保留行本身不改，只按原 `\n` 重组，无通用清洗或语义去重。
- `_online_claims` 默认 false 直走原 splitter。过滤抛错时赋值未生效，保留原 answer 后回旧拆分；`_prepare` / `_unavailable` 共用此入口。仅标题无声明沿已有 None/degraded/no_verifiable_claims；max_claims 截断仍使剩余事实 unknown，不伪造支持。离线 `agent/eval/judge.py` 无 diff，预算、批量、取消和 source mapping 未改。
- 独立逐对象比对六份 golden 与曝光原 stream 正文，均逐字相等；old_claims 与实际 47 条输入一致，retained 为按原声明顺序仅减 11 标签的 **36 条**，引用碎片、未知参数标题与重复事实仍保留。没有把并发完成先后误作声明顺序。
- 新 API 四项进入实际 Thinking JSON/SSE 应用链、实际 GroundingGuardrail / LLMJudge，模型返回使用 mock。正文标题保留，事实及引用共 2 次核验；纯标题 0 次、raw_score/coverage 未测及 degraded 保留；SSE 最终正文与持久化一致。mock 全 true 只验证输入、调用和收据，不能证明真实模型的理由正确或整题通过。
- `.env.example` 默认 false，control FLAGS 已接入；CHANGELOG 说明 opt-in 分母变化与回滚。未修改用户 AGENTS 改动。

## Local Evidence

已读 `data/eval/readiness-recovery-20261025/grounding-structural-headings-local/red.log`：**22 failed / 23 passed**，其中 17 unit 行为＋4 API 行为，另 1 个新增 helper 注入接缝缺失不冒称旧行为缺陷；`green.log`：**166 passed / 17.06s**，包含故障回退验证。主线报告 Ruff 通过，本人未重复执行；完整矩阵正在运行，由主线统一归档，不提前记全绿。修复尚未提交，不提前授真实实验结果。

## QA v2 Protocol

与旧 v1 逐对象核对，19 corpus、6 case/manual/tool 契约完全相同；D0/D2、D2/D0、D0/D2 三轮 c1，36 唯一槽、6 原生预热不变。D2 是**完整共享最终生成＋标题过滤的组合**对 D0，不把全组收益归因为过滤单因子。P4、其余思考用途及预算保持；全 18 完整正文、全部实际理由、逐题不退步、P50≤0.75/P95≤1.05、停止后缺槽 None 且不可 PASS 等原判据未放宽。71→60 只是同一旧输出下的条件估算，实际调用按新结果记账，仍可能高于 D0。

复核指出的两处冷路径继承文字已由主线修订并经本人复读：`configuration.prompt_arms` 已为 D2，prerequisites 已明确保留 36 个计划槽、仅未执行/未知字段 None；无剩余协议阻断，不涉及执行逻辑或新门禁。critic 正式实施交叉待其报告；本人独立实施和协议复核已完成，不增加等待或检查要求。
