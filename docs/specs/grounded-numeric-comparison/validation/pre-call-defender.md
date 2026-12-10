# Pre-call Defender Review — Fast E5 Formal Comparison

**Date**: 2026-10-29
**Reviewed**: formal-protocol-v1.json、原30题开发契约、新12题冻结数据及共享临时controller。共享位置参数/观察器细节见[QA首调用前裁决](../../grounding-source-mapping/validation/pre-call-defender.md)。只读及评审写入，未运行新题模型、检索或测试，未修改业务/HEAD。

## Decision

无新增Critical/High/Medium/Low finding。**当前正式协议及controller设置相符，可在既有先决条件与最终版本冻结完成后执行原504计划。** E5原开发集60/60已由双独立审阅确认；本报告不预判新12、正式252候选槽或10%性能门槛通过，不授默认开启或第3/4步。

## Frozen Inputs and Gates

独立深比较确认：formal前30个完整case等于原formal-corpus-v1，query/manual/sources又与expression-development-v1逐项相同；后12个完整case等于fresh-holdout-v1。57份完整资料恰为原38份加新19份、无同名覆盖，不使用开发重放的手工kept代替正式检索。新12及19份资料也已逐条只读核对，要求的换算、关系、版本、条件、否定、建议强度与信息缺口均有资料依据，未见含混题目或新增强制输出模板。

新12静态审阅没有模型/检索预跑，第一次输出仍在完整504中出现；之后这些题即成为已暴露数据，不能改题迎合结果再称独立留出。输入仅query和正常上传资料，manual_basis、manual_required、keywords及期望来源只供离线判定。

另已复读[第二独立静态审阅](fresh-holdout-v1-second-review.md)，其0 C/H/M/L结论及无改题、0预跑记录与上述独立核对一致；数据第二审条件已完成。该资格不包含模型效果通过。

共42题×两臂×三轮×c1/c4=504用户请求，每臂252；其中新12占144总槽/72候选槽。12个scenario均新进程/存储，每query新session，每scenario一次first pass；顺序9F/E5、E5/9F、9F/E5，先完整c1再c4，所有case_order相同且输出目录唯一。每scenario保留原native短预热一次，12次独立分账。准备失败时保留42槽的文字已修正，实际runner也按完整cases长度产生未执行样本。

候选252条都须逐条满足完整事实、明确关系、范围/版本/条件/建议/否定、引用、语言及额外事实要求，并对同case/round/c无退步。weak、未知、未执行均不是完整答案成功。英文专名/忠实引句/固定引用和应用提示按原语言契约处理，不凭某个中文字新设失败条件。旧unanswerable规则仅识别部分中文词的诊断局限已明示，保留原自动值，由完整人工语义判定质量，不改题语言。

## Factors and Runtime

9F仅共同启用Fast none和citation；E5再启typed comparison、query reread、evidence-led、numeric comparison。这评估的是完整E5组合对同期9F，不能把全部收益归于单个数值helper；两题E4/E5机制诊断已另行归档。两臂均保留原max_completion_tokens=4096，不混入judge/schema/source或全局budget实验。

共享options_for_entry读取common＋arm，并对其余全部FLAGS显式false。原runtime固定general、本地同一0.24 backport/原生引擎及库、T0、独立存储和原检索公共设置；原model factory产生Fast none，不由包装器改响应。26项transport绿包含两协议所有sequence选项，2红证据保留。调用仍走真实API/检索/Generate/输出检查，非开发阶段证据重放。

## Timing and Final Qualification

正式判定按c1/c4分别使用同轮同42题的首受检正文P50/P95，E5相对9F均不得恶化超过10%，判定前不舍入。按冻结(N−1)q线性插值从所有逐槽原始值计算；runner现有nearest-rank summary原样保留为旧诊断，不直接拿来判该门槛。缺值单列None，失败观察耗时不删除；全体与实际生成子集并列，0→1生成和检索成本单列，不能只比较更快成功子集。

所有504槽、实际HTTP尝试/重试、原始usage及完整到达记录保留；模型token缺失不可用字符代填，全部准备调用独立计账。通过本轮才具备后续已定义混合排队与段落重放实验资格，最终上线/默认与第3/4步仍待其原证据。QA36另受M1真实162门槛约束，Fast不借其映射结果替代自身质量。默认OFF。
