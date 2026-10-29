# Implementation Critic Review

## Decision

2026-10-29，完整模式独立实施评审。新增 findings：0 Critical、0 High、0 Medium、0 Low。当前实现没有新增阻断；F-01 的替代已在代码和实际 HTTP mock 中落实。完整矩阵与修复提交仍待归档，因此不提前标记四列 `closed`，也不授真实质量、性能或默认开启资格。

本次只读实际 diff、测试、冻结 golden 和已有日志；未运行测试、模型或业务 helper，未修改生产代码。

## Verification

| 范围 | 独立核对结果 |
|---|---|
| Fast 机械提取 | `evidence_answer.py` 的构造正文与 HEAD 原 `_get_prompt` 在仅替换显式 compact/numeric/fallback 参数后完全相同；Fast 包装仍传原环境选择和 `_stream_prompt`。原可选规则、数值、语言、比较、局部失败行为保持。 |
| Deep 资格 | `_generation_prompt` 先检查独立默认 false，再按实际 SDK 或 LLM endpoint、本分支所用 builtin general 模板与配置判断；builder 未成功时不绑定 none。compact/numeric/answer_contract 均未启用，不改全局 Fast 策略。 |
| 三入口载荷 | 新测试经真实 OpenAI/ChatOpenAI + MockTransport 覆盖 SDK、chain、astream。两份 fixture 的问题、完整 context 与完整 messages 分别等于已冻结 G2；SDK 6144 与 LangChain `max_completion_tokens=4096` 分开保留，T/model 不变。 |
| F-01 | `_invoke_with_reasoning` 的候选 BadRequest 直接进入本次 `_build_generation_chain(no_think=False)`，没有新增 SDK 中间重试。成功/失败均断言两次实际请求、fallback 不含 none、消息完整相同；后续缓存 chain 仍保留候选 none。长度重生成拒绝走同一分支；普通连接异常仍走原候选链。 |
| 请求与状态 | 所有原调用仍经 `work.run`，真实 RequestBudget 到期测试断言不继续 fallback；未扩大预算允许第三次调用。并发两问题分别保留自己的证据。无新 shared_state 键、无共享模型或 profile 写入。 |
| 受检发布 | 两个真实 API JSON/SSE 路径使用实际 GenerateSkill：一次生成、一次 mock grounding，PII 去除，SSE token 与最终正文一致；未知 grounding `raw_score` 保持 None。原核验与发布代码没有改动。 |

**praise (non-blocking):** 去掉 SDK 中间重试后，修复直接落在原失败边界，保留了原入口预算；没有为兼容问题另增模型调用层。

## Evidence and Limits

证据目录：`data/eval/readiness-recovery-20261025/deep-shared-final-local/`。

- `red.log` 原始 14 fail 包括 unit 12 与 API fixture 2；API 的未知构造参数错误不算有效红，已在 `red-api.log` 修正为两个真实缺失 `reasoning_effort` 的失败。
- 初始 unit 12 fail 中，取消测试未安装真实 budget，旧/新实现均会失败，不能计作有效行为反证；其余 11 项 unit 红保留。`green-first.log` 的 97 pass/1 fail 对此如实记录，随后仅把测试改为真实 RequestBudget 到期，没有为测试改生产行为。
- `targeted.log`：10 文件 **348 passed，1 warning，25.05s**，包括原 Fast golden/实际入口、新 Deep 与 API 回归。第三方 jieba warning 保留。
- `ruff.log`：check 通过，7 文件 format-check 通过。
- 完整 unit/e2e/perf 矩阵正在主线执行；本报告不把定向绿改写为完整矩阵通过。新组合真实多轮与未揭留出尚待，默认保持 false。

## F-01 Closure State

设计状态维持 `defended-with-alternative`；实现与永久回归已可核实。对应测试为 `test_rejected_sdk_option_is_not_reintroduced_by_fallback`、`test_length_retry_rejection_uses_the_same_local_fallback`、`test_regular_sdk_failure_keeps_candidate_rules` 与 `test_expired_rejected_request_does_not_call_fallback`。修复 commit 和最终矩阵证据补齐后由 tracking 完成四列闭环。

## Final Closure Verification

随后只读复核 `matrix.log`：**2542 passed、6 skipped、3 warnings，252.67s**；第三方 warning 原样保留。已确认修复提交 `5bd13f8e0ea4fc2ab76df87155e99ab383209eda` 及 tracking 的提交、验证、永久回归和状态列。F-01 可按已归档证据标记 `closed`，前文待补是当时状态；当前没有实施阻断，可冻结真实 QA。真实质量/性能及默认资格仍未授予。
