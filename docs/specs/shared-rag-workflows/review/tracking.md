# Review tracking

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001/002 | defended-with-alternative | Review decisions 1 | 14cf9bc、9827239、603261e | JSON/SSE 前缀与历史回放 | test_audit_stage1_sse.py、test_answer_publication_api.py | closed |
| F-02 | High | REQ-002 | defended-with-alternative | Review decisions 2 | c881475、35ea407 | 运行同步 stream 和异步同会话取消/恢复 | test_answer_publication_checkpoint.py、test_async_lifecycle_ownership.py | closed |
| F-03 | High | REQ-003 | accepted | Review decisions 3 | d36c6ce、e3485b9、14d1d99 | 原件不足/成功工具/失败工具/不同语言变体 | test_audit_tool_api.py、test_answer_publication_api.py | closed |
| F-04 | Medium | REQ-002/004 | accepted | Quality、Verification | 729200f、9dccc57 | 在线与离线 judge 的缓存、预算与调用数 | test_judge_budget_policy.py、test_batched_grounding.py | closed |

上述四项的永久回归在固定离线配置下合并执行 223 passed，原始结果见 `retrieval-candidate/review-regressions-offline.log`。36 槽 75c0ad0 独立评审另核验本轮工具 ID、checkpoint 操作数和发布来源。

| ID | Severity | Requirement | Decision | Implementation | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|
| F-05 | High | REQ-002/003 | accepted | 88ffdb0 由 rewrite 写 reducer，harness 每轮清空 | 06ab6af 上实际图缺失来源而红；带 SQLite checkpoint 的首轮改写和下一轮清除、发布定向 63 项绿 | 641db8a `test_rewritten_source_refusal.py` | closed |
| F-06 | Medium | REQ-003 | accepted | 88ffdb0、ddb4b56 提取完整文件名并采用已发布的原始大小写 | 中文近名、英文前后缀、扩展名冲突与同名大小写反例通过。针对两个实际发布的大小写变体，独立核验依次为 False / True | `test_named_receipt_never_substitutes_a_similar_filename` | closed |
| D-01 | High | REQ-003 | accepted | 14d1d99 复用上传 chunk_identity，对有序 manifest 验证实际保留内容 | 55 字符原文与同 ID 的 13 字符前缀原均判完整，修复后 True / False；Milvus/发布定向 82 项绿 | `test_only_a_fully_read_named_record_can_skip_another_search` 的 storage_prefix、legacy_id 变体 | closed |

88ffdb0 的工具收据指明实际执行的算式和返回值。保留外部可观察语义的回归 `test_document_execution_receipts.py` 经完整 HTTP 工具消息与原件来源核对，覆盖成功、工具失败、证据不匹配和复合请求。该方案由模型组织原件说明，工具说明在 grounding 前加入，两者均通过通常的验证与公开边界。用户数量和原文单位归属仍影响整题语义评分。
