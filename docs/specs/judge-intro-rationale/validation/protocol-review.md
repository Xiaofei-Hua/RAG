# Protocol Review

## Verdict

PASS（首调前协议静态审阅，2026-10-29）。当前 nli-protocol-v1.json 与本 feature 的 design.md 一致；本次发现的继承旧臂名/旧分母已在首调前修正。此结论只批准协议口径，不证明 P4 的真实质量或性能，不替代原定实施评审、测试矩阵、后续 QA36 和独立新留出门槛。

Reviewer: independent /root/holdout_reviewer。仅只读材料并写本审阅报告；真实模型、检索、测试调用均为 0，未改协议、业务代码或 HEAD。以下复核使用现存日志，未重跑。

## Scope and Evidence

核对本设计、当前协议、grounding-source-mapping/validation/nli-protocol-v1.json、原 QA36 r1-TjJ-c4/thinking-c4/model-http-responses.jsonl 第 15 行、冻结 P1 文本、NLI/QA 探针相关代码及既有复放日志。本轮全部旧问题均已暴露；新增 5 条是已知失败的复现及同上下文事实对照，不宣称独立留出。

- 原 27 个 case 的完整 JSON 对象与旧协议逐项相等，包括 claim、contexts、kept evidence、原标签、人工要求及旧 QA 关联；没有只保留摘要或重新选择成功样本。
- 新 actual_multisource_information_intro 的 claim 和 context_blob 与第 15 行原实际 HTTP 的明确分隔内容逐字相等。完整两份岚桥资料及来源/编号仍在；新增 5 条共用该完整 context，没有额外套来源包裹或截去反例。
- 4 条事实对照标签可由原文独立判断：180 天得到支持；90 天矛盾；“资料未提供任何具体信息”矛盾；不存在的鹭湾 LB-8 的 180 天主张缺支持。缺支持不等于现实属性不存在。
- 原引导语与新“相关信息如下”共 2 条非命题项，均没有强制 true/false 标签，但必须实际返回可解析 bool、严格 JSON 与完整且忠实的理由；不可返回 unknown，也不可用“无具体属性”偷换为“资料没有该对象信息”。带数字/主体/否定的 4 条控制仍按事实核查。

## Schedule and Contract

32 唯一 case × 2 臂 × 3 轮 = 192 逻辑槽；每臂 96。其中 30 事实 × 3 = 90，2 引导语 × 3 = 6。四个纯来源映射 case 两臂均适用，每臂 12 本地槽、84 预期模型 HTTP，合计 24 本地 + 168 HTTP（不含 SDK 重试），0 预热。三轮顺序为 I1/I4、I4/I1、I1/I4，每轮 case 顺序完整一致；不是抽样或成功后补跑。

I1/I4 来源上下文、来源映射、token 兼容和 no-think 因子相同，只改变 P1/P4 指令。baseline_instruction 等于冻结 P1 去除文件末尾换行后的正文。P4 与设计中的新增理由规则一致。两臂均为 qwen3.5:9b、同 backport、T0、4096，wire 只用 max_tokens，max_completion_tokens 缺席，reasoning_effort=none、60 秒、SDK 重试 1、原 failure threshold 5、batch/concurrency 1。不新增额外判断调用或解析修补；独立进程/缓存及实际 prompt 身份防止两臂互用判定。

通过要求明确覆盖 I4 全部 96 槽：90/90 原事实标签与完整真实理由、6/6 引导语合法 bool 与真实理由、84/84 实际模型严格原 JSON、12/12 本地完整语义；逐 case/round 无退步。严格格式从完整原始 message.content 直接解析，不能去围栏、取子串、修 JSON 或把字符串转 bool。生产原 parser 的可用结果与离线格式分账，不用格式成功挽救错误理由。

## Raw Records and Missing Data

协议要求保留每个计划槽、完整 claim/context、实际 payload/raw/attempt/usage、原 parsed verdict/rationale、unknown/熔断/取消/未执行和全部重试。模型调用不存在时 latency/usage 为 null，纯本地 raw 为 not_applicable，不能伪造模型 JSON 或 0 token。逻辑/模型/本地耗时及 P50/P95 分开，线性 (N-1)q 不变；不选择成功子集、不把 None 改为 0。

NLI 通过只允许进入同条件 QA36，随后仍需独立新留出；不得据此默认启用或宣告第 3/4 步具备条件。

## Findings and Resolution

| ID | Severity | Location | Symptom / Impact | Cause | Recommendation | Verification | Status |
|---|---|---|---|---|---|---|---|
| NLI-P01 | High | protocol required_observations / raw_format_adjudication / adjudication | 首版仍写 162 槽、M1 69/81、原 26 事实及单一 intro，与新 192/84/96/30/2 口径冲突，会留下错误验收分母。 | 从旧协议继承文字。 | 首调前统一为当前两臂与全部新旧 case；不改阈值或原标签。 | 复读已改为 192、I1/I4 各 84 模型 + 12 本地、30 事实与两个 intro；原 27 对象仍完全相等。 | Resolved before first call |
| NLI-P02 | Medium | tests/integration/run_thinking_qa_probe.py frozen I1 instruction | QA 入口曾用字面反斜线+n 的 rstrip，保留 P1 文件末尾真实 LF，无法逐字复放基线。NLI 入口自身正确。 | 转义字符错误。 | QA 入口恢复真实换行剥离，并保留实际基线文本回归。 | 静态 AST 已是实际换行参数；现存 frozen-probe-first.log 保留失败，frozen-probe-green.log 30 passed（含 test_qa_frozen_p1_has_exact_original_instruction；另有 1 项既有 jieba warning）。本 reviewer 未运行测试。 | Resolved before first call |

复放日志位于 data/eval/readiness-recovery-20261025/fast-record-answer-local/。当前无剩余协议阻断。原定实施评审和完整测试矩阵仍由主线验收；本报告不把一份 30-test 复放日志当作完整矩阵完成证据。
