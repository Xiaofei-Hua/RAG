# Tracking

设计评审独立并行进行，编码前两份报告均已归档。实现复核新增一处真实属性拆分回归，直接红绿后修复；全量v2完成2617 passed/6 skipped/3已知warnings。

| Finding | Severity | Requirement | Decision | Fix commit | Validation | Regression | Status |
|---|---|---|---|---|---|---|---|
| F-CEB-01 | High | REQ-002 | accepted，限制为英文词级and，保留中文原属性整体匹配 | b0bb875f9a7fa6a23eb1563ee58c9f6f6175d7e9 | review-red: 1 failed → review-green: 81 passed | tests/unit/test_comparison_evidence_boundaries.py::test_chinese_attribute_name_is_not_split_on_a_character | closed |

新增英文直接字段续接也仅由witness启用，numeric/condition调用不放宽。defender先前“此记录缺测被scalar解析”疑点已由同原文回放证伪，不扩为泛化跳过否定。

首轮完整矩阵包含7项子进程PATH缺uv、11项共享Deep提示golden未同步，主动中断后记录18失败/750通过/2跳过。两类已分别补PATH与同步已设计的新提示规则，定向81项通过；原失败日志保留，非模型质量结论。全量v2已通过，详见validation/code-validation.md。

## Language Followup
| Finding | Severity | Decision | Fix commit | Validation | Regression | Status |
|---|---|---|---|---|---|---|
| F-CEB-LANG-01 | High | accepted，整个分句词级in检查 | 37e75f370bd46133ee5e8fddf35a69946c65961b | 红1/45→绿91，独立双评审确认 | tests/unit/test_answer_language.py 前置in French用例；JSON/SSE多属性单次生成实际提示 | closed |
| F-CEB-DEV-01 | High | 实际模型别名/语言错误仍需实测 | pending-real-replay | U2已保存11/12，Thinking未测 | 原12题完整义务保留 | open，默认关闭 |
