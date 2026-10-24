# Defender Implementation Review — Public QA and Profiling

**Review date**: 2026-10-24
**Reviewed scope**: `scripts/{prepare_public_qa,public_qa_metrics,public_qa_runtime,run_public_qa,model_profile}.py`、`core/request_budget.py`、相关规格与永久测试。
**Method**: 只读源码、冻结公开数据与主代理已有红绿日志；未运行测试、模型、索引操作或改动业务。真实 baseline 尚在运行，不提前验收测量结果或批量收益。

## Verdict

限定实施接受。真实 CMRC 数值参考导致的崩溃、局部免责声明误判为整答拒绝、SQuAD2 scope 未实际进入检索却计分、分层计划分母缺失等本轮已识别问题，均已得到最小修复及相应红绿证据。可以继续完成真实基线和后续冻结输入实验；默认批大小仍为 1。此次不评判尚未完成的 entail_many 实现或实际收益。

## Independent Findings and Cross-review

| Item | Decision | Evidence | Verification read |
|---|---|---|---|
| F-TP-I01：CMRC 数字参考引发评分异常 | accepted；修复实施接受 | 真实 `cmrc2018:DEV_171_QUERY_3` 的 references 为字符串与浮点数混合；现 `public_qa_metrics.py:17,25` 均先 str 转换，符合官方算法 | `public-numeric-red.log` 1 failed → `public-numeric-green.log` 5 passed；永久 `test_cmrc_numeric_reference_uses_official_string_conversion` |
| F-TP-I02：局部“未提及”误算整答拒绝 | accepted；修复实施接受 | 原版对正文任意位置做 REFUSAL.search，并将整答替换为空；现 `public_qa_metrics.py:105` 仅信任明确 `metadata.refused is True` | `public-scoring-red.log` 2 failed/5 passed → green 9 passed；永久 `test_missing_detail_in_substantive_answer_is_not_correct_refusal` |
| F-TP-I03：SQuAD2 实际 scope 入口 | 最小替代接受 | `ScopedHarness._arguments` 复用 filter；评分同时要求 receipt 与 route=rag，否则 `scope_not_applied`。不强制改变真实产品路由 | 同一 scoring 红绿；`test_scoped_question_that_bypasses_harness_is_unavailable`，既有 JSON/SSE scope E2E |
| F-TP-I04：计划分母与缓存轮次 | 最小修复接受 | `run_public_qa.py:50,160` 按冻结 cases×passes 预建全部分层，区分 planned/observed/unmeasured/scored/unknown；`by_iteration` 避免把首轮与重复轮次混作一个条件 | `public-report-red.log` 1 failed → green 8 passed；`test_unmeasured_strata_keep_planned_denominators` |

### F-TP-I01

1. **Fact**: 独立读取冻结 bundle 发现 `['7.2', 7.2]`。原 normalize 调用 text.lower，官方 [CMRC evaluator](https://github.com/ymcui/cmrc2018/blob/master/baseline/cmrc2018_evaluate.py) 则先 str 转换。
2. **Reachability**: 该题已在正式 64 题内；runner 的评分位于 HTTP try 外，异常会终止 gather 并留下未测题，不是只能构造的输入。
3. **Cost**: 两处官方类型归一化和一条真实样本永久回归即可，无须引入通用校验框架。
4. **Scope**: 直接阻碍这轮公开质量基线和性能实验。
5. **Alternative**: 保持原始参考数据并在 scorer 转字符串优于修改官方内容。源码和 1→5 红绿已核验；早期运行中断保留，不包装成有效基线。

### F-TP-I02

1. **Fact**: 原评分器命中任何“不足/未提及”等片段就把整份答复当作空答案。参考为空时会因此得到 EM/F1=1。
2. **Reachability**: “The year is 1999. The document does not mention its author.” 是给出实质答案后对另一细节保留意见；原逻辑仍会记为正确拒答。该反例已永久固化并出现红证据。
3. **Cost**: 利用生产 metadata 的明确 refused 字段即可；不需要新增分类模型、扩展另一套规则或额外模型调用。
4. **Scope**: 拒答质量直接参与批量策略的效果判据。
5. **Alternative**: 仅 metadata 可能漏记没有设置该标志的自然语言拒绝，但它是稳定、可解释的操作定义；保留原回答，报告这一限制即可。不能用宽泛正文子串来换取高拒答分数。最新实现和 scoring 绿接受。

## Defensible Choices

- **Sample scope**: 独立读取冻结 bundle 为 64 题/280 文档，CMRC 24、Hotpot 24、SQuAD2 16，留出分别 6/6/4。抽样未依赖模型结果，原段落未截断；Hotpot 原句索引保留，但这里只计算文档级证据。全部文章组不复用比最低要求更严格，能作为小规模工程对照，不能代表官方排行榜。
- **Mixed corpus**: 新 design:24 与数据 README:19 已说明 CMRC/Hotpot 检索混合采样 corpus。接受该小语料取舍；design:22 的“各自”应按后续明确说明理解，不为这处旧表述另开实现门禁。SQuAD2 仍必须使用原 paragraph scope。
- **Official answer metrics**: CMRC 中英分词与最长连续共同片段、Hotpot yes/no/noanswer 特例、SQuAD2 多参考最大值与空答案规则已进入 scorer 和小型预期测试。自由长回答会受 F1 惩罚，答案包含率只作为补充。当前 scorer 回归不是对整个官方数据集的认证。
- **Scope bypass**: API 可以把问题路由到 general_chat，harness 代理不一定执行。把这些 SQuAD2 结果记为范围未应用的未知，同时记录 route，是诚实的协议处理；强制所有问题走 RAG 会改变本轮测量对象。该未知比例本身须保留在真实报告，不能隐藏后再宣称拒答准确。
- **Failure accounting**: 分数未知与未执行现在分开显示；每个有效均值附 measured，计划分母固定。质量均值是条件于可评分样本的成绩，必须与 unknown/unmeasured 一起解释；不能单用条件均值选择更快但更常失败的策略。
- **Profiling**: `model_profile.py:17–39` 使用区间并集计算 operation wall，累计时间单列；`RequestBudget` 的 profile 可选且请求私有。并发重叠不加成端到端耗时，缓存命中不冒充模型调用，未 profile 返回 None。已读 profile 26 passed 与 HTTP profile 4 passed 日志；没有重跑。
- **Measurement boundary**: 当前 runner 明确测 JSON 完整响应，不是 SSE 首字；scope 两入口的 E2E 验证不能被称为真实 SSE 性能实测。operation wall 包含被 work 包裹的操作，不等于完整 skill 阶段或 provider 队列；输入捕获只服务隔离公开评测，native replay 需作为另一次实验解释，不能从此报告推断精确 queue。

## Remaining Evidence

没有新增实现阻断。真实 baseline 的完整分母、实际错误/未知分布、模型调用、judge 占比和端到端延迟须等本轮运行结束再评估。本次没有把代码通过或已有 4 题结果当作 64 题质量结论，也没有为性能任务追加通用防御项目。


## Formal Cross-review

已读回独立 `critic-implementation.md:1–79`。F-TP-I01/I02 的事实、已触发红测试与修复范围一致；F-TP-I03/I04 的 Medium 判断合理，前者只约束离线实验有效性，后者此前已有顶层分母，不能夸大为全部数据消失。四项均接受现有最小实现与永久回归，不再新增整改项。修复 commit 及最终真实实验尚待后续归档，本报告不把“实施接受”写作已经取得性能收益或正式 closed。
