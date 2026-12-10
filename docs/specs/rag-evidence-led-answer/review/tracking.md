# Tracking

| ID | Severity | Decision | Fix Commit | Verification | Permanent Regression | Status |
|---|---|---|---|---|---|---|
| D-01 / F-01 | High | 仅直接“启动输入功率”+值连接/数字继承主体；拒绝泛化启动 | 56675cc | v1 174 passed；真实缺项capture由weak到accept、两方面均支持；后续全矩阵2305通过 | test_actual_explicit_absence_after_startup_input_power；test_direct_startup_field_does_not_inherit_third_party_absence含已知/未知第三方负例 | closed |
| D-02 / F-02 | High (design) | 英语强提示仅保守高置信句式，不能把拉丁字母或单个Compare/Describe当英语；其他要求通用回退 | 56675cc | 205定向通过；30/30旧E1消息重放；真实质量未授 | test_language_hint_is_bounded_and_explicit_instruction_has_priority中French/Spanish/According to边界；golden/off/cache并发 | closed (implementation boundary only) |
| D-03 / F-03 | High | 严格肯定指令span外的未解释语言要求先veto；两种代码围栏直接回通用 | 56675cc | 原9条red→205通过；中文2条red→全矩阵2305通过；围栏2条red→70通过；两位独立13条纯函数复核 | test_language_hint_is_bounded_and_explicit_instruction_has_priority含13条已复现变体；test_cached_evidence_chain_keeps_language_request_scoped | closed |
| Execution manifest | Medium | 实际上下文与失败均保留，开发语言新门槛不回写旧360 | docs + frozen manifests | v1实际90生成/30未执行，E1 44/60未获资格；v2调用前冻结同30输入 | v1/v2原始载荷与重放记录 | implemented; v2 120 complete, both 44/60 fail |

closed仅指已复现设计/实现边界四列齐全，不等于回答质量通过。E2真实120槽、全新12留出/504正式对照仍待GPU恢复；默认与第3/4步仍未获准。红绿、全矩阵、临时观察器与原始独立probe见validation/local-validation-v2.tar.gz。

| F-04 / D-04 | High | prompt层肯定单属性门控，引用/否定/元语言/多属性只基底，不改共享检索parser | 40a6773 | 初红36 failed→174 passed；元语言2 failed→60 passed；最终后端2331 passed/6 skipped；独立实际30题13/17及E2消息30/30重放 | tests/unit/test_answer_task.py；test_cached_evidence_chain_keeps_language_request_scoped；test_fast_policy_reaches_model_and_keeps_output_checks | closed (implementation only) |

v3全部代码后完整矩阵2331 passed、6 skipped、3 warnings、340.70s，另进程退出SWIG弃用告警。当前Ruff8文件与diff检查通过。默认仍off；真实E3 60/60尚未证明，不把F-04实现闭合当作质量通过。v2真实结果与档案已保存，旧pending文字仅描述当时状态。
