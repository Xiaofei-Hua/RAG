# Stage 4 Validation

## Red and Green

- 4a 红：`uv run --frozen --no-sync pytest tests/unit/test_async_lifecycle_ownership.py -q`，6 failed，日志 `/tmp/rag-closure-stage4a-red.log`。缺异步接口、吞预算拒绝、取消后 corrections 仍修改状态均已复现。
- 4b 红：`uv run --frozen --no-sync pytest tests/unit/test_memory_vector_reuse.py -q`，15 failed / 2 passed，日志 `/tmp/rag-closure-stage4b-red.log`。覆盖重复编码、坏批次、并发更新删除关闭、min_relevance、singleton reset。
- 定向扩展：`uv run --frozen --no-sync pytest tests/unit/test_async_lifecycle_ownership.py tests/unit/test_memory_vector_reuse.py tests/unit/test_embedding_provider.py tests/unit/test_flagembedding_dependency.py tests/unit/test_request_budget.py tests/unit/test_shared_state.py tests/unit/test_retrieval_optimization.py tests/e2e/test_answer_publication_api.py -q`，150 passed，无 warnings；日志 `/tmp/rag-closure-stage4-expanded.log`。
- Ruff 0.12.12 定向检查修复 1 处 import 排序并 format，未更改锁文件或项目依赖。
- 独立复核补测实际 elapsed deadline 下 worker 仍阻塞的 drain，以及 callback 自身 TimeoutError 区分：`tests/unit/test_async_lifecycle_ownership.py` 8 passed，日志 `/tmp/rag-closure-stage4-deadline.log`。
- 旧记忆/发布兼容：`tests/unit/test_stage23.py tests/unit/test_p2p3.py tests/unit/test_answer_publication.py` 67 passed / 2 个既有 SWIG deprecation warnings，日志 `/tmp/rag-closure-stage4-compatibility.log`。

## Verified Behavior

真实 graph + 进程内 HTTP 验证：同步 before hook 在 worker 阻塞时另一个会话可完成，同会话第二次请求仍等待；取消后旧 worker 完成前不会释放会话锁；after hooks 仅看到已检查正文，before 增量仍跨节点可见。

owned helper 在重复取消时继续 drain，并保留首次终态；预算 stop 独立于 scope owner 的 close。取消响应可能等待同步 callback 结束，这是避免旧线程继续修改请求状态的明确取舍，不声称线程可强杀。

向量缓存按模型实例、明确模型字段及文本摘要隔离；batch/query 的 partial/NaN/zero/维度错误退化到 LIKE。最终 SQL 重读当前行，删除、改文、改类型、降低 relevance 和关闭不会返回旧行。缓存每条向量独立复制，避免 slice 持有已淘汰的大 batch。close 不等待编码锁，正在编码的调用退出前清空。

仅合成数据与 fake embedding 验证工作量；真实质量/成本测量及最终全矩阵归 Stage 6。此阶段无 commit，review finding 不标 closed。
