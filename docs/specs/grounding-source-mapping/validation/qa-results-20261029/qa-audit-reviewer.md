# Thinking QA Independent Audit

## Final Verdict

**FAIL：精确候选组合尚未达到完整质量门槛。** 全36槽及12场景已独立审完，原始结果不变。TjJ候选17/18通过（c1 9/9，配置c4 8/9）；Tj基线5/18通过（c1 5/9，c4 0/9）。候选正文必要事实和引用18/18正确，数值coverage回执18/18完整，但一条judge理由不实导致该完整QA失败。不能用18个auto=true、平均改善或coverage=1覆盖理由失败。

同case/round/c配对：5槽两臂均通过、12槽候选改善、1槽两臂均失败，0槽由基线通过退为候选失败。0个二元退步不等于候选满足全量质量门槛。默认应保持关闭，当前不具备第3/4步正式推进条件。

## Candidate Failure

唯一候选失败为r1-TjJ-c4/holdout_multisource。其model-http-responses.jsonl第15行对引导句返回supported=false，理由声称检索内容没有LQ-6任何具体信息；实际完整prompt的[证据1]含LQ-6及180天校准，[证据2]含端子禁令和断电顺序，故理由新增不实事实。intro标签按原规则可true/false，不强制翻true。原raw_score=.75、total=4、judged=4、unknown=0、coverage=1及auto=true均保留。正文语义/引用通过与核验理由失败分别记录。完整实际prompt及raw JSON在审阅JSON的judge_rationale_findings。

## All-Sample Latency

下表每格纳入该臂该并发的全部9槽，包括失败、未生成完整正文和理由失败。单位秒，P50/P95使用(N−1)q线性插值。公开首段包含180秒失败提示，不能将其叫作合格答案速度；合格受检正文子集同时单列，缺值不补0。

| Arm | Configured concurrency | Full quality | All public first body P50 / P95 (s) | All completion P50 / P95 (s) | Qualified subset n; first body P50 / P95 (s) |
|---|---:|---:|---:|---:|---:|
| Tj | 1 | 5/9 | 126.025 / 180.036 | 126.048 / 180.042 | 5; 70.009 / 125.992 |
| Tj | 4 | 0/9 | 180.018 / 180.030 | 180.030 / 180.039 | 0; None / None |
| TjJ | 1 | 9/9 | 53.169 / 54.309 | 53.190 / 54.358 | 9; 53.169 / 54.309 |
| TjJ | 4 | 8/9 | 139.788 / 143.648 | 139.812 / 143.669 | 8; 139.685 / 143.594 |

候选c1公开首段P50/P95为53.169/54.309秒，基线全样本126.025/180.036秒；其中基线4槽为预算失败。候选配置c4全样本139.788/143.648秒，基线9槽均约180秒失败。两臂成功率不同，不能只拿成功子集得出总体速度结论，也不从9题小样本推断稳定高分位。

阶段观察：候选c1的judge阶段P50约2.061秒；配置c4进入judge前已经花费P50 107.813秒，judge阶段自身P50约33.261秒。关闭judge思考有效降低单请求核验等待，但并发时前置节点与共享资源仍造成明显长等候。排队/资源竞争是与时序一致的推断，现有记录未分离provider排队和计算时间。

## Cost and Workflow Evidence

| Arm | QA | Logical LLM starts | Physical LLM HTTP | Judge HTTP | Non-judge HTTP | Additional attempts on same request/claim |
|---|---:|---:|---:|---:|---:|---:|
| Tj | 18 | 108 | 120 | 48 | 72 | 13 |
| TjJ | 18 | 119 | 119 | 47 | 72 | 0 |

36个QA共239次LLM HTTP；12次相同native warmup另记，均200，不计入QA成功和上表。Tj/TjJ调用数接近，而Tj有13次同claim额外尝试、取消导致部分后续claim未送达HTTP。逻辑started与物理attempt不同，不能把基线少执行的核验当效率收益。usage缺失为Tj52次、TjJ18次，JSON仅存观测token和，不宣称完整token降幅。

36槽均有实际assistant rag_retrieve与同ID success ToolMessage，工具原文支持各自实际generate输入证据；正文及NLI理由逐条人工对照。144次非judge均保留max_completion_tokens=4096且无reasoning_effort；95次judge均使用max_tokens=4096、无max_completion_tokens，strict schema正确，只有候选judge设置none。没有未知purpose。95次judge结果为56个有效JSON（其中1个不实理由）、length5、ReadTimeout14、CancelledError20。确认计入完整收据的11条纯来源映射无额外HTTP，不伪造provider usage。两臂都使用映射，故本QA对照时间差不能单独归因于source mapping。

## Failure and Denominator Ledger

- 基线c1：r1多源、r2比较和多源、r3多源共4槽预算失败。r2比较在generate中取消、无完整raw内容，原claim集合/数量为null。
- 基线配置c4：三轮全部9槽预算失败。原raw claims仍保存；未送达HTTP、读超时、取消、无final receipt分别保留，不缩分母、不给unknown写0分。
- 候选配置c4：r1多源理由不实1槽；其余17候选槽完整通过。

原split_claims对【来源…】整行有既有剥离：相关多源4/4不包含两条来源身份，正文来源另人工核对。r2候选c1多源用依据行，原5条=3模型+2本地映射，保持不同真实分母。35个完整raw claim集合可核对，1个生成取消的集合未知。无final receipt时，适用本地映射不等于已确认完成。流式complete_body=false与实际finish=stop分别记录，不混为截断失败。

## Step 3/4 Decision

保持默认关闭，暂不授第3/4步推进资格：Thinking仍有真实理由质量失败；Fast新12已有独立质量失败；本协议只有3道不同题，配置c4最多3个实际QA并发，也未提供所需混合负载及段落重放证据。后续可据已复现问题研究修复，沿原质量门槛重新独立评审与真实验证，再进入已定义的排队和重放资格实验。不得改本轮判据或把已暴露题重新称新盲留出。

## Per-Slot Results

| Scenario | Case | Full workflow | Original claims / judged | Local confirmed / judge HTTP | Observed first body ms |
|---|---|---|---|---|---:|
| r1-Tj-c1 | fact | pass | 2 / 2 | 1 / 1 | 70008.689 |
| r1-Tj-c1 | comparison | pass | 3 / 3 | 0 / 3 | 126025.269 |
| r1-Tj-c1 | holdout_multisource | fail: budget | 3 raw; no receipt | 0 / 5 | 180009.348 |
| r1-TjJ-c1 | fact | pass | 2 / 2 | 1 / 1 | 43000.569 |
| r1-TjJ-c1 | comparison | pass | 3 / 3 | 0 / 3 | 54100.963 |
| r1-TjJ-c1 | holdout_multisource | pass | 4 / 4 | 0 / 4 | 53596.716 |
| r2-TjJ-c1 | fact | pass | 2 / 2 | 1 / 1 | 41407.514 |
| r2-TjJ-c1 | comparison | pass | 3 / 3 | 0 / 3 | 54447.325 |
| r2-TjJ-c1 | holdout_multisource | pass | 5 / 5 | 2 / 3 | 54099.440 |
| r2-Tj-c1 | fact | pass | 2 / 2 | 1 / 1 | 57340.697 |
| r2-Tj-c1 | comparison | fail: budget | None raw; no receipt | 0 / 0 | 180052.317 |
| r2-Tj-c1 | holdout_multisource | fail: budget | 4 raw; no receipt | 0 / 6 | 180010.568 |
| r3-Tj-c1 | fact | pass | 2 / 2 | 1 / 1 | 51432.599 |
| r3-Tj-c1 | comparison | pass | 3 / 3 | 0 / 3 | 125857.113 |
| r3-Tj-c1 | holdout_multisource | fail: budget | 4 raw; no receipt | 0 / 6 | 180010.614 |
| r3-TjJ-c1 | fact | pass | 2 / 2 | 1 / 1 | 34036.770 |
| r3-TjJ-c1 | comparison | pass | 3 / 3 | 0 / 3 | 53168.664 |
| r3-TjJ-c1 | holdout_multisource | pass | 4 / 4 | 0 / 4 | 52763.362 |
| r1-Tj-c4 | fact | fail: budget | 2 raw; no receipt | 0 / 1 | 180012.183 |
| r1-Tj-c4 | comparison | fail: budget | 3 raw; no receipt | 0 / 2 | 180023.969 |
| r1-Tj-c4 | holdout_multisource | fail: budget | 4 raw; no receipt | 0 / 4 | 180017.448 |
| r1-TjJ-c4 | fact | pass | 2 / 2 | 1 / 1 | 139582.276 |
| r1-TjJ-c4 | comparison | pass | 3 / 3 | 0 / 3 | 143967.389 |
| r1-TjJ-c4 | holdout_multisource | fail: rationale | 4 / 4 | 0 / 4 | 143169.309 |
| r2-TjJ-c4 | fact | pass | 2 / 2 | 1 / 1 | 139788.471 |
| r2-TjJ-c4 | comparison | pass | 3 / 3 | 0 / 3 | 142900.996 |
| r2-TjJ-c4 | holdout_multisource | pass | 4 / 4 | 0 / 4 | 142103.458 |
| r2-Tj-c4 | fact | fail: budget | 2 raw; no receipt | 0 / 2 | 180011.671 |
| r2-Tj-c4 | comparison | fail: budget | 3 raw; no receipt | 0 / 2 | 180018.461 |
| r2-Tj-c4 | holdout_multisource | fail: budget | 5 raw; no receipt | 0 / 4 | 180028.166 |
| r3-Tj-c4 | fact | fail: budget | 2 raw; no receipt | 0 / 1 | 180030.866 |
| r3-Tj-c4 | comparison | fail: budget | 3 raw; no receipt | 0 / 2 | 180023.467 |
| r3-Tj-c4 | holdout_multisource | fail: budget | 4 raw; no receipt | 0 / 4 | 180011.375 |
| r3-TjJ-c4 | fact | pass | 2 / 2 | 1 / 1 | 132558.623 |
| r3-TjJ-c4 | comparison | pass | 3 / 3 | 0 / 3 | 137121.991 |
| r3-TjJ-c4 | holdout_multisource | pass | 4 / 4 | 0 / 4 | 136318.307 |

完整正文、原证据、同ID工具配对、每条claim/理由、wire预算、每次尝试/usage、回执、失败时延与全部36槽见qa-audit-reviewer.json。本审阅仅写本ignored目录中的两个文件；未更改raw、协议、repo、HEAD或生产默认，模型/检索/测试调用0。
