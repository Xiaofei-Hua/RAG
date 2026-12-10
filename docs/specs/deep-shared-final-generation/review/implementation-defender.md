# Implementation Defender — Deep Shared Final Generation

**Date**: 2026-10-29  
**Scope**: 当前生产 diff、共享 builder、永久 unit/API/golden、既有日志；先独立评估再复读 implementation-critic。未运行模型、测试或业务 helper，未读取未揭留出，未改生产或 HEAD。

## Verdict

**新增 Critical/High/Medium/Low 均为 0。** F-01 的设计替代已在实现与永久实际请求回归中落实；修复提交和完整矩阵仍待归档，不提前标 closed。可继续原定验证和冻结准备，不授真实全链路质量、性能、默认或第 3/4 步资格。

## Evidence

- **Fast 提取**：独立 AST 静态比较，`evidence_answer.py` 的 try 主体在仅将原环境读取替成 compact/numeric、将 `_stream_prompt` 替成 fallback 后，与 HEAD 原 `_get_prompt` 完全相同。Fast 包装仍传原配置；没有改中文规则、数值、语言或失败行为。
- **Deep 资格**：独立默认 false；SDK 检查实际 SDK 地址，chain 检查实际 self.llm 地址。本分支使用的 builtin general 模板及 skill 配置吻合、builder 成功才采用新提示与 none；定制、外部、缺规则及关闭状态保留原提示和策略。Deep 不启用 compact、numeric 或 answer_contract，也不改 FAST 环境或公共 profile。
- **真实请求与预算**：两份 golden 的 question/context/完整 messages 逐对象等于冻结 G2。OpenAI/ChatOpenAI＋MockTransport 覆盖 SDK、chain、astream，成功均一次；SDK 保留 max_tokens=6144，LC 保留 max_completion_tokens=4096，未混入预算兼容，模型和温度保持。
- **F-01**：候选 SDK BadRequest 直接调用本次 `_build_generation_chain(no_think=False)`，不新增 SDK 中间重试，不修改缓存 chain。永久测试分别证明 400→fallback 成功/失败均两次请求、完整消息相同且第二次不含 none；再次正常调用仍可用候选策略。长度重生成拒绝为原两次 SDK＋一次局部 LC，普通连接失败沿原候选链，各自预算保持。
- **取消、状态、发布**：真实 RequestBudget 到期后没有 fallback 请求；两个并发问题的证据保持独立。实际 Thinking JSON/SSE API 测试进入 GenerateSkill，生成一次、mock grounding 一次，正文引用保留、PII 去除、unknown raw_score=None；SSE token 与最终受检正文一致。原核验和发布代码未修改。

## Validation and Closure

证据位于 `data/eval/readiness-recovery-20261025/deep-shared-final-local/`。

| Evidence | Independent reading |
|---|---|
| red.log / red-api.log | 原 14 fail 包含 12 unit 和 2 个 API fixture 错误；API 修正后的独立重跑是两个实际缺 none 的有效红。unit 中旧取消 setup 未安装真实 budget，在新实现初绿仍失败，保守不计机制红；其余 11 项 unit 红有效。原日志全部保留。 |
| green-first.log | 97 passed / 1 failed；剩余取消 fixture 问题如实保留，随后仅修测试 setup 为真实 RequestBudget 到期。 |
| targeted.log | 10 文件 **348 passed / 1 既有 jieba warning / 25.05s**，覆盖新 Deep/API 与既有 Fast 路径。 |
| ruff.log | check 通过，7 文件 format-check 通过。 |

F-01 的 `test_rejected_sdk_option_is_not_reintroduced_by_fallback` 与 `test_length_retry_rejection_uses_the_same_local_fallback` 等永久回归已可核实；fix commit 仍 pending，维持 `defended-with-alternative`，由 tracking 在提交及最终验证后完成四列。当前不把定向绿写成完整矩阵通过，也不将外层原失败重试抹成一次调用。

## Cross Review

已正式复读 `review/implementation-critic.md`。其 0 新发现、F-01 实施状态、Fast 提取与 golden 等价、红证据排除范围及 348/Ruff 结论均与本人独立核对一致，无需额外修订或新增门禁。真实 QA 与未揭留出仍待原计划，默认保持关闭。

## Final Closure

后续只读确认 `deep-shared-final-local/matrix.log` 完整矩阵 **2542 passed / 6 skipped / 3 既有 warnings / 252.67s**，修复已提交 `5bd13f8`。结合前述实际请求验证与永久回归，tracking 的 F-01 四列齐，现可 `closed`；先前 pending 为当时状态，保留历史。无新增实施阻断，可依独立 QA 协议冻结 36＋6，真实效果仍待本轮结果，不新增模型预检。
