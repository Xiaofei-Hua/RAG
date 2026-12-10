# Legacy Outline Implementation Defender

**Date:** 2026-11-06  
**Decision:** **APPROVED_FOR_BOUNDED_VALIDATION**。无实质发现，实施符合REQ-005；可进入已规划的同0.40.15/N2、H0/H1/H1/H0四API验证，默认保持false。  
**Scope:** 仅独立审阅指定四文件diff、REQ-005设计及红绿日志；未读取另一实施评审，未运行测试、模型或GPU，未修改业务代码。

## Findings

无未解Critical/High/Medium发现。

## Verified Boundaries

- grounding_guardrail.py:27–47仅增加两个完整标题标签、两条逐字引导语；列表编号只在已识别的完整Markdown外壳内用于标签匹配。完整匹配失败时保留原line（:49），没有改写事实或泛删问题。数字小数、未知标题、实质后缀、否定结论和来源后缀均有保留反例。
- 新fixture正文与validation/legacy-outline-draft.txt一致（仅文件结尾换行不同）。retained_claims恰为原9项删除索引0/1/5后的六项，全部文字和顺序不变；保留两方值/负载、10小时>9小时、不能推断同载优劣及完整原因/限制。
- 原开关默认false及异常回旧split_claims未改（grounding_guardrail.py:53–61）；_prepare与_unavailable继续共用_online_claims（:169–177）。无事实时分数/coverage仍None、degraded/no_verifiable_claims；计数0不是0分，也没有伪造supported。
- 单元golden同时覆盖开/关与sync/async，关flag仍核验旧九项；扩展的纯结构用例验证None。已有故障回退、不可用、声明上限测试保留。
- 进程内JSON/SSE用实际LLMJudge构造最终输入，逐条断言六个保留声明而非只检查调用数；同时保留完整用户正文、会话正文和核验收据。纯结构API用例要求零judge与None，未把省调用误作正确事实。

## Validation Evidence

已读取legacy-outline-red.log：8 failed / 51 passed / 84 deselected，失败实际指向旧九项未删、纯结构仍送核验及API对应断言。legacy-outline-green.log记录两个完整测试文件143 passed，22.08s。以上是现有日志核验，不冒称本评审重跑。

这证明输入边界已修，不证明Deep超时已解决。四个真实API仍须保持原180秒预算、完整问题和其他配置，审公开交付及全部实际事实核验；未知/截断/取消如实保留，不能用9→6或内部正确草稿替代最终可用答案。
