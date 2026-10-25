# Tracking

| Item | Requirement | Decision | Implementation | Verification | Status |
|---|---|---|---|---|---|
| Kept source identity only | REQ-001/004 | critic/defender设计准入，不能用含历史prepared.context | pending | golden + sync/async + HTTP E2E + actual NLI | open |
| Empty-context failure receipt | REQ-003 | 复用原全部unknown/None，不造0 | pending | 永久异常回归 | open |
| Non-factual lead-in | REQ-005 | 保留原false/分母/.75，不作为新增事实错误，不重写原门槛 | diagnostic only | 原HTTP与双独立字面裁决 | documented |
| Real validation | REQ-006 | 来源NLI后新QA36，不混旧中断run | pending | 全量原始载荷/输出/质量/耗时 | open |

设计阶段未发现未缓解Critical/High；实现和真实质量仍待验证，默认关闭。
