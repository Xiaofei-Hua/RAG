# Tracking

| Item | Requirement | Decision | Implementation | Verification | Status |
|---|---|---|---|---|---|
| Kept source identity only | REQ-001/004 | critic/defender准入；不使用含历史prepared.context | 9c33c48 | golden、原始红10/相关绿120、HTTP E2E | implemented |
| Empty-context failure receipt | REQ-003 | 复用原全部unknown/None，不造0 | 9c33c48 | test_source_context_preserves_all_claims_and_unknown_on_failure | verified |
| Non-factual lead-in | REQ-005 | 保留原false/分母/.75，不作为新增事实错误 | diagnostic only | 原HTTP与双独立字面裁决 | documented |
| F-01 High entry coverage | REQ-002/004 | critic提出、defender接受，补实际execute及Event交错 | 9c33c48 | mutation 1 failed/1 passed；恢复9 passed | closed |
| Real validation | REQ-006 | 来源NLI后新QA36，不混旧中断run | pending | 15例×2×3协议已冻结 | open |

F-01永久回归：test_execute_passes_current_source_context_to_judge、test_one_generate_instance_interleaves_without_source_or_claim_leaks；修复commit、验证测试、回归测试与裁决均齐全。没有未缓解Critical/High。120相关绿发生在追加入口回归前，9项入口文件绿包含后补3项；不把两个运行数相加当不同测试数。完整矩阵及真实质量尚待执行，默认关闭。
