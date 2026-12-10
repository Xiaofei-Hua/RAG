# Critic Final Review — English Intent Boundaries

**Review date**: 2026-10-24
**Review mode**: 完整独立 critic；已复现热路径路由缺陷的最小实现复评
**Review target**: `core/intent/classifier.py` 实际 diff、单元 golden、JSON/SSE 进程内 E2E、三段式规格与红绿日志

## Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- **Conclusion: 实现复评通过，无新的阻断发现。** 所测关键词捷径缺陷已闭合；真实开发题的路由、答案、证据及耗时结果尚待后续验收，不能提前称其全部改善。

本次仅检查源码、测试和已归档红绿证据；未运行模型、未修改业务文件、未查看或使用留出题目/标签。

## Findings

无新增 finding。没有发现需要借本次修复扩大混合问候策略、修改领域词规则、强制 RAG 或引入新的分类框架的问题。

## Implementation Evidence

- praise (non-blocking): `core/intent/classifier.py:131-134` 仅将 ASCII 聊天关键词改为 `(?<!\w)` / `(?!\w)` 边界，并用 `re.escape(kw)` 处理字面量。Python 默认 Unicode `\w` 使单词内部的 `hi` / `hello` 不再命中，切断 Which、Chicago、this、shipping、shelloworld 的既有错误路径。
- praise (non-blocking): `query.lower()` 仍保留；RAG 关键词仍在聊天词之前判断（123-130），非 ASCII 聊天词仍使用原有子串匹配。独立问候与中文用例的语义没有被整体改写。
- praise (non-blocking): 关键词不确定仍返回 None，`aclassify:206-215` 继续现有预算内模型分类。没有把未命中当作 0 分，也没有为同步 `classify` 新增快捷逻辑。原模型降级与请求预算分支未改。
- 实现仍为小型关键词集合的 O(K×Q) 匹配；新增成本是字面量正则匹配，不新增模型阶段。原先被错误省略的 intent 模型调用现在会发生，因此不能把正确路由承诺为延迟下降。
- 无 shared_state、REST、持久化、权限或 prompt 变更；回滚仍为撤销本单文件修改。安全基线与词表数据模型未改变。

## Verification

| Evidence | Reviewed result |
|---|---|
| `tests/fixtures/english_intent_boundaries.json` | 5 个英文词内部误判案例；4 个独立英文问候（大小写/标点）；2 个中文问候 |
| `tests/unit/test_intent_keyword_boundaries.py:14-17` | 使用真实关键词逻辑断言 shortcut 或 None，不用参考答案构造分类结果 |
| `tests/e2e/test_intent_keyword_http.py:10-32` | JSON/SSE 均执行真实关键词判断；假模型返回 RAG 后，断言模型恰好调用 1 次、最终 route 为 rag、引用包含 git_guide |
| `validation/red-v3.log` | 7 failed / 6 passed：5 个关键词误判，JSON 返回错误 general_chat；SSE 在旧错误分支下未生成 done |
| `validation/green.log` | 13 passed：11 个 golden 参数与 2 个 HTTP 参数全部通过 |

红日志中的 SSE 失败包含旧错误路由触发测试假模型不支持的路径，不能单独当成完整真实模型 SSE 故障证据；确定性根因已有 5 个直接关键词红测试及 JSON 路由红测试支持。当前绿 E2E 额外明确断言 `classify.await_count == 1`，证明两种入口确实越过了原捷径并进入分类链，不只是得到 HTTP 200。

## Acceptance Boundary

该回归证明最小算法修改和进程内两种入口符合设计；假模型指定 RAG 的测试不能证明真实模型必然选择 RAG。后续仅对已定位的 9 个 development 英文题，以 B1、原模型和材料记录最终 route、sources、generation evidence、回答及延迟，保留不可用结果，不将其收益归因于已拒绝启用的批量核验。

全量离线矩阵和真实定向结果在本次审查时仍进行中/待执行，提交与 tracking 闭环也不提前标为完成。已完成的 16 题留出评测未参与本修复设计或本次审查。
