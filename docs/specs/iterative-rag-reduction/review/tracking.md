# Review tracking

| ID | Severity | Decision | Implementation | Verification | Regression |
|---|---|---|---|---|---|
| C-01 | Medium | closed | 以相同脚本逐提交、逐目录区分实现、Python 文档串及独立注释。额外登记完整选择或检索调用次数。 | 31 个业务提交的文件差加总与直接读取两棵树一致。另计入共享工作区同时开发的功能。 | [计数与每次变更](../validation/lines.json) |
| C-02 | Medium | closed | 保留旧消息恢复、显式空证据、不可用分数、条件边和公开工具编号的各自语义。 | 重排降级、引用编号和语义记忆三处均以具体用例做了对照。旧存储、生成、流、API 和会话在完整矩阵验证。 | tests/unit/test_shared_state.py、tests/e2e/test_answer_publication_api.py 和冻结版本的全量报告 |

独立评审均未报告 Critical 或 High 项。两项 Medium 的原始发现、局部取舍和证据分别见[批评者记录](critic.md)和[辩护者记录](defender.md)。交付快照的回答质量和时延见[验证报告](../validation.md)。
