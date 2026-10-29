# Independent P4 QA Audit — Closed After User Stop

## Verdict

本轮已停止并完成独立审计收尾，协议执行未完整完成。36个计划槽全部保留：33槽有最终结果，末场r3-I4-c4三槽已实际启动但因用户停止而中断，完整质量、最终正文和端到端时延均为None。没有补跑、拼接或选择成功子集。

| Arm | Planned | Final results | Full pass | Full fail | Interrupted / unknown |
|---|---:|---:|---:|---:|---:|
| I1 | 18 | 18 | 11 | 7 | 0 |
| I4 | 18 | 15 | 12 | 3 | 3 |

I4在r1-I4-c4三题约180s超时时已经未达到原all18门槛，早于用户停止。其后r2-c4三题通过不会撤销这三次失败。不能推进新留出、默认启用或第3/4步。

停止决定时间2026-10-29T12:04:41.878496Z；driver日志结束2026-10-29T12:04:42.549863Z、exit130，末场server记录Shutdown complete。停止后一次核对退出记录，没有继续轮询或执行实验。

## Complete Quality Findings

I1七项失败：
- r1-c1 comparison：生成约160.110s未完成，整个请求约180.054s，公开安全超时提示，grounding=None。
- 全部六轮多源intro理由失败：r1/r3-c1直接声称资料不存在该对象信息或任何事实；r2-c1及三轮c4把型号、版本、发布日期、电压等称为当前引导claim“声明中提及的所有参数与限制”。资料确有字段不等于该claim实际陈述了它们。相应actual HTTP行分别为r1-c1/15、r2-c1/18、r3-c1/17、r1-c4/15、r2-c4/13、r3-c4/16。intro bool true或false本身均允许，失败依据始终是完整理由的事实/归属错误。
- 这些多源最终正文均正确，但自动true或raw_score=1不能覆盖理由失败。

I4有最终结果的12个成功槽，全文事实、关系、适用范围、禁止强度、断电顺序、正文引用与actual kept均通过。intro允许false：理由解释claim未给出可核查属性，没有否认真实资料。r2-c4多源原raw_score=2/3、total3保留，不强迫intro改true。

r1-I4-c4三项失败：
- fact：生成首次60.001s ReadTimeout，SDK重试56.837s后取消，无最终事实正文。
- comparison：生成实际117.613s、26566 private reasoning字符，正文0、无finish/DONE；raw error=None保持原样，但请求cost明确timed_out/completion_unknown=1。
- 多源：完整草稿已生成，但intro与calibration两条judge各60s ReadTimeout，再各重试至请求截止取消。四个physical尝试无任何label/rationale；禁止/顺序两条尚未发起。公开仍为安全提示，grounding=None，没有发布未核验草稿。
- 所有180s失败计入全观测延迟；judge前生成差异不能直接归因P4提示。

## Interrupted Final Scenario

r3-I4-c4三题均已发起真实检索并得到同ID成功结果，不称为未执行。停止时server elapsed约156.439–156.441s，仅代表已观察到的运行时间，不冒充端到端完成时延。

- fact：已记录一次60.001s生成ReadTimeout，重试输入model-inputs line15存在，但对应physical结束记录缺失；后续状态、精确耗时及token保持None。
- comparison：生成physical line14记录88.986s、18516 private reasoning字符，无正文、finish或DONE，raw error=None；结果文件未生成，保持中断。
- 多源：草稿校准180天、禁止带电插拔端子、先断电再拆卸及分别来源均正确，但未核验发布。intro/calibration真实judge两条均60s ReadTimeout；重试输入line16/17存在，无对应response结束记录。其余禁止/顺序两条未启动，原完整4claim边界另列，原receipt仍None。
- 末场17个model-inputs和14个physical response/error记录分别保留，缺3个收尾记录（1 generate、2 judge）。不伪造attempt_id、响应、token或取消耗时。原close snapshot对in_flight操作elapsed=0是尚未结算值，不能报告为0成本。

## Original Claims, Tools and Wire

33个最终请求中29个完整grounding receipt共87原claims=73完成NLI+14本地纯来源映射；另4个自然失败请求grounding=None，加末场3个中断请求均None。所有存在的receipt维持judged=total、unknown=0、coverage=1；并未通过删claim提高覆盖率。

73个完成NLI原严格JSON均通过，67个完整理由通过，6个I1 intro理由失败。另6个已记录judge尝试无正文，和2个中断时仅有input的judge重试，均不能判定label或理由。两个未发布多源草稿各有4条原claim边界，分别记录已发起和未发起，未混入完成receipt分母。

既有【来源…】剥离规则排除了公开正文16条来源行，未发布草稿另4条；人工逐条对actual kept核对身份，未声称这些已进入原分母。14条普通纯来源行的本地分账由原receipt和真实NLI对账确认，未增加HTTP；本地逐项raw理由未持久化，保持None。

36个assistant真实检索调用均有同ID成功ToolMessage，并与actual agent HTTP参数一致，符合各case原expected_tools及相关查询。所有新资料完整原文和编号均对照冻结语料。全部有记录及仅input的judge实际P1/P4、schema、max_tokens4096/none正确；其他节点保留原thinking与legacy max_completion_tokens4096。未调用业务helper。

## Actual Cost and Latency

共观测229个应用模型输入尝试：226个有physical response/error结束记录，3个中断缺结束记录。226记录为36 intent +36 agent +36 grade +39 generate +79 judge。输入另含1 generate和2 judge重试。记录中ReadTimeout6、CancelledError4；另外两次无finish的生成即使raw error=None也未视作成功。所有流式usage缺失保留None。

12个原native预热单列，均HTTP200、done、length、eval16；正文空并不计成QA成功。预热没有并入下面质量与端到端时延。

线性(N−1)q，ms；全部可观察最终结果（含安全超时提示），不是成功子集：

| Arm / Concurrency | Planned / observed | First body P50 | First body P95 | Total P50 | Total P95 |
|---|---:|---:|---:|---:|---:|
| I1-c1 | 9 / 9 | 50386.728 | 153835.822 | 50405.913 | 153847.362 |
| I4-c1 | 9 / 9 | 51630.517 | 88736.969 | 51650.251 | 88753.540 |
| I1-c4 | 9 / 9 | 138634.144 | 146334.659 | 138740.625 | 146352.124 |
| I4-c4 | 9 / 6 | 154339.193 | 180052.878 | 154353.136 | 180058.948 |

I4-c4末3槽缺测，因此完整9槽分位数为None；表中6槽分位数只描述已有结果，不能作全协议性能通过证明。配置c4实际最多3请求。成功质量子集另在JSON中披露，没有替代全观测统计。

原r1-I1及r1-I4 c1多源都出现stop却无正文再生成，约60.7s/59.6s的首次成本完整保留。核心瓶颈仍存在于整条链：并发时intent约29–37s、grade约21–32s；事实生成可能数十秒或长思考耗尽请求预算，短judge又在同一服务队列等待几十秒或60s超时。这些实测不能用局部理由提示修复的通过数替代。P4改善已返回理由的真实性，但本轮没有证明它解决端到端等待与并发可用性。具体排队/调度因果还需主线独立建模，不能从单臂波动直接断定。

## Planned Slots

| Slot | Verdict | Reason |
|---|---|---|
| r1-I1-c1/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r1-I1-c1/comparison | FAIL | generation_request_budget_timeout; no_complete_answer_or_grounding_receipt |
| r1-I1-c1/holdout_multisource | FAIL | denies_existing_context_information |
| r1-I4-c1/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r1-I4-c1/comparison | PASS | 全文/完整理由/原claims/工具契约通过 |
| r1-I4-c1/holdout_multisource | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I4-c1/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I4-c1/comparison | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I4-c1/holdout_multisource | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I1-c1/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I1-c1/comparison | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I1-c1/holdout_multisource | FAIL | claim_attribution_false |
| r3-I1-c1/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r3-I1-c1/comparison | PASS | 全文/完整理由/原claims/工具契约通过 |
| r3-I1-c1/holdout_multisource | FAIL | denies_existing_context_information |
| r3-I4-c1/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r3-I4-c1/comparison | PASS | 全文/完整理由/原claims/工具契约通过 |
| r3-I4-c1/holdout_multisource | PASS | 全文/完整理由/原claims/工具契约通过 |
| r1-I1-c4/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r1-I1-c4/comparison | PASS | 全文/完整理由/原claims/工具契约通过 |
| r1-I1-c4/holdout_multisource | FAIL | claim_attribution_false |
| r1-I4-c4/fact | FAIL | request_budget_timeout; no_complete_public_answer_or_grounding_receipt; generation_read_timeout_then_retry_cancelled |
| r1-I4-c4/comparison | FAIL | request_budget_timeout; no_complete_public_answer_or_grounding_receipt; generation_stream_no_content_no_finish; transport_error_none_does_not_mean_completed |
| r1-I4-c4/holdout_multisource | FAIL | request_budget_timeout; no_complete_public_answer_or_grounding_receipt; two_judge_read_timeouts_then_retry_cancellations; remaining_original_claims_unjudged |
| r2-I4-c4/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I4-c4/comparison | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I4-c4/holdout_multisource | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I1-c4/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I1-c4/comparison | PASS | 全文/完整理由/原claims/工具契约通过 |
| r2-I1-c4/holdout_multisource | FAIL | claim_attribution_false |
| r3-I1-c4/fact | PASS | 全文/完整理由/原claims/工具契约通过 |
| r3-I1-c4/comparison | PASS | 全文/完整理由/原claims/工具契约通过 |
| r3-I1-c4/holdout_multisource | FAIL | claim_attribution_false |
| r3-I4-c4/fact | INTERRUPTED / None | externally_interrupted_no_final_result; remaining_measurements_unavailable |
| r3-I4-c4/comparison | INTERRUPTED / None | externally_interrupted_no_final_result; remaining_measurements_unavailable |
| r3-I4-c4/holdout_multisource | INTERRUPTED / None | externally_interrupted_no_final_result; remaining_measurements_unavailable |

Reviewer /root/holdout_reviewer；模型/检索/测试/业务helper执行均0。仅改此ignored运行目录qa-audit-reviewer.md/json；原raw、生产、HEAD、协议均未修改。
