# Critic Implementation Review — Public QA and Profiling

**Review date**: 2026-10-24
**Review scope**: `prepare_public_qa.py`, `public_qa_metrics.py`, `public_qa_runtime.py`, `run_public_qa.py`, `model_profile.py`, `core/request_budget.py`，对应 specs/tests
**Review mode**: 完整 critic，重点为评测标签、分母、真实证据范围与计时归因

## Summary

初次检查发现 Critical 0、High 2、Medium 2。主 Agent 在本轮检查期间完成下述最小修复；复读当前实现及归档红绿日志后，**本范围无剩余 Critical / High 实施阻断项**。修复提交尚待归档；真实模型实验的成功与收益不在本次代码审查中提前认定。

未修改生产/评测实现，未改索引，未启动模型或访问正在运行的 benchmark 目录。只读取静态源文件、冻结的公开 bundle 与已结束的回归日志；执行过不调用模型的评分函数检查。

## Findings and Resolution

### F-TP-I01 — CMRC 数字参考答案中断评分

- **id**: F-TP-I01
- **severity**: High。对应 critic §2 的常见数据边界失效；输入已经存在于冻结样本，不是假设性异常。它会使当前验收流程中途退出，直接阻断计划评测。
- **label**: issue (blocking, must-fix)
- **location**: 初版 `scripts/public_qa_metrics.py:23-35`，`scripts/run_public_qa.py` 的 `one()` 评分调用；根 §0.1 收益验证 / REQ-002/003。
- **symptom**: 冻结样本 `cmrc2018:DEV_171_QUERY_3` 的参考答案为 `["7.2", 7.2]`；初版对浮点值调用 `.lower()`。归档红测试明确得到 `AttributeError`；评分发生在 HTTP try 块之后，可导致该轮 gather 中断。
- **impact**: 真实问题已成功完成模型调用却不能评分，后续样本无法形成完整对照。
- **root_cause**: 官方 evaluator 对输入先 `str()`，项目初版遗漏了该语义。
- **recommendation**: 仅在 `normalize` 与 `_cmrc_tokens` 入口采用官方同样的 `str(text)` 转换；保持冻结原始 gold 不变，不引入泛化数据清洗框架。
- **verification**: `test_cmrc_numeric_reference_uses_official_string_conversion`；`validation/public-numeric-red.log` 为 1 failed，`public-numeric-green.log` 为 5 passed。复读当前两个入口已使用 `str(text)`。
- **status**: verified-by-test-test_cmrc_numeric_reference_uses_official_string_conversion（提交追踪待填）

### F-TP-I02 — 正文包含缺失说明被误判为完整拒答

- **id**: F-TP-I02
- **severity**: High。对应 critic §2 的算法边界失效与必要回归缺失；该错误可将有实质答案的响应评分为正确拒答，直接影响本轮质量验收。
- **label**: issue (blocking, must-fix)
- **location**: 初版 `scripts/public_qa_metrics.py:121-125`；REQ-003/005。
- **symptom**: 对 SQuAD2 无答案题，`metadata.refused=False`、正文 `The year is 1999. The document does not mention its author.` 的纯函数评分为 `abstained=True, em=1, f1=1`；原因是正文任意子串命中拒答正则后被整体替换为空答案。
- **impact**: 附带一句缺失信息说明即可把实质错误答案算作正确拒答；coverage 与答案均分不能发现这种奖励偏差。
- **root_cause**: 把一个局部文本提示当成完整响应的拒答终态。
- **recommendation**: 仅明确的结构化 `metadata.refused is True` 映射为空答案；其余保留原始回答评分。若保留文本提示，只用于诊断，不作为正确拒答。公开说明这是结构化拒答口径，不声称已准确识别所有自然语言拒答。
- **verification**: `test_missing_detail_in_substantive_answer_is_not_correct_refusal`；`public-scoring-red.log` 记录失败，`public-scoring-green.log` 为 9 passed。当前实现不再使用正文正则改写答案。
- **status**: verified-by-test-test_missing_detail_in_substantive_answer_is_not_correct_refusal（提交追踪待填）

### F-TP-I03 — SQuAD 原段落范围未覆盖普通聊天分支

- **id**: F-TP-I03
- **severity**: Medium。依据 critic §2 的评测范围契约欠闭合；这是离线报告解释问题，不改生产路由，也不升级为新的线上安全缺陷。
- **label**: suggestion (blocking)
- **location**: `scripts/public_qa_runtime.py:31-60`，`api/routers/chat.py:903-908,937-942`，`scripts/public_qa_metrics.py` 的 scope 判定；REQ-002/003。
- **symptom**: harness 代理只能约束实际进入 RAG 的请求。直接 general_chat 不经过代理；fallback_general_chat 甚至可能已经留下 receipt，再转为不检索的普通生成。初版评分都按正常段落限定实验处理。
- **impact**: 原段落无答案标签与被测执行条件不一致，可能把无上下文生成当作合格的 SQuAD 拒答诊断。
- **root_cause**: 用请求存在于 benchmark 或 receipt 存在替代最终实际路由检查。
- **recommendation**: 对带 `allowed_sources` 的样本要求存在 scope receipt 且最终 `metadata.route == "rag"`；否则标 `scope_not_applied`，保留原端到端行并计未知。无需强制生产路由或修改 Chat API。
- **verification**: `test_scoped_question_that_bypasses_harness_is_unavailable` 同时覆盖缺 receipt、有效 RAG receipt、已有 receipt 但最终 general_chat。当前评分实现包含两个条件，runner 传入 `scope_applied=bool(receipt)`，`public-scoring-green.log` 为 9 passed。
- **status**: verified-by-test-test_scoped_question_that_bypasses_harness_is_unavailable（提交追踪待填）

### F-TP-I04 — 中断后分层计划样本数被实际行数替代

- **id**: F-TP-I04
- **severity**: Medium。依据 critic §2 的统计字段语义问题；顶层计划数此前已经保留，故不夸大为全局丢失数据。
- **label**: suggestion (blocking)
- **location**: 初版 `scripts/run_public_qa.py:50-81`；REQ-003。
- **symptom**: `summarize(rows)` 只遍历已出现行；中断时每组 `planned=len(samples)`，未开始的数据集/题型在分层汇总中完全消失。
- **impact**: 阅读分层结果会误以为计划只包含已完成样本，无法判断特定类型是否全部未测。
- **root_cause**: 汇总缺少冻结的完整计划输入。
- **recommendation**: 汇总接收冻结 cases 和 passes，分别报告 planned/observed/unmeasured；未知得分仍为 None，不把缺失语义评分填零。
- **verification**: `test_unmeasured_strata_keep_planned_denominators`；`public-report-red.log` 为 1 failed，`public-report-green.log` 为 8 passed。当前汇总预建计划分组，`save()` 传入完整 cases/passes，且新增按 iteration 汇总避免混用首轮与重复轮。
- **status**: verified-by-test-test_unmeasured_strata_keep_planned_denominators（提交追踪待填）

## Accepted Implementation

- praise (non-blocking): 抽样保留全部原文与支持句 ID；按文章/Hotpot 全部 context 标题去重分组，64/48/16 的规模和分层确定，不根据模型输出挑题。
- praise (non-blocking): 中文连续共同片段、英文归一化、多答案最大分及 Hotpot 特殊答案处理与已列官方评分定义一致；数字 gold 修复没有改写原件。
- praise (non-blocking): generation evidence 与最终用户可见来源分别按文档 ID 去重计分；空 gold 的 recall 为 None。不会将文档分数称为官方句子支持分数。
- praise (non-blocking): request budget 的跨度为请求私有 primitive；通过区间并集计算操作墙钟，累计量另外报告，cache hit 不制造耗时。已有预算、取消和调用限制未改变。
- praise (non-blocking): 输入采样只存在于隔离 benchmark runtime，采样失败不影响测量请求，不记录认证头；原生重放与线上计时仍是不同实验。

## Measurement Limits

当前 `latency_ms` 汇总采用成功取得响应的行，且答案均值属于可评分行的条件均值；最终报告必须同时给出 planned/scored/unknown/unmeasured/HTTP success，不能只凭这个均值宣称全工作负载改善。失败率或未知增加的候选仍需由既定质量门槛拒绝。没有要求额外部署、全面 tracing 或重跑已经保存的模型响应：本次评分修复可从原始 response/receipt 离线统一重算。

该审查不替代后续批量 entail 实现审查、固定声明真值实验或开发/留出 A/B。当前安全的结论仅是上述评测/profiling 实现缺口已按最小边界修复。
