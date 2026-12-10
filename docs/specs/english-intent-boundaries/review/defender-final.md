# Defender Implementation Review — English Intent Boundaries

**Date:** 2026-10-24
**Scope:** 当前最小业务 diff、golden、单元与 JSON/SSE 回归及已落盘红绿日志。只读源码/证据并写本文件；未运行测试或模型，未修改业务代码，未读取 holdout 题文或标签。

## Decision

**Critical 0 / High 0。Implementation accepted。** 当前变更切断了已定位的 ASCII 问候词内子串匹配路径，保持已批准的边界；可按既定流程完成全量离线矩阵和受影响 development 问题的真实回归。这里不提前接受真实质量、证据召回或耗时收益，也不代替提交闭环。

主代理报告在 16/16 B1 holdout 完成冻结后才修改此代码；本次 review 没有另行读取留出内容，也没有将后续路由修复归因于批量核验。当前设计 `design.md:11` 已明确 B1 定向回归与被拒绝的 batch 实验分离。

## Source Evidence

只读 `git diff -- core/intent/classifier.py` 只有两处变动：`:10` 新增 re 导入，`:131`–`:134` 将 ASCII 聊天关键词改为 `(?<!\w)<escaped literal>(?!\w)`，非 ASCII 仍使用原子串匹配。

`re.escape(kw)` 保留配置词的字面含义；未使用 ASCII regex flag，所以相邻 Unicode 字母/数字/下划线也会阻止词内匹配。query.lower() 保持原样。Which/Chicago/this/shipping 内部 hi、shelloworld 内部 hello 不再是独立问候；HI!、Hello,、Thanks!、Bye. 仍满足边界。

`classifier.py:124` 的领域 RAG 关键词分支仍在聊天分支之前，中文分支仍是 `kw in text`。同步 classify 从 `:143` 起仍直接使用模型；没有给同步入口增添快捷路由。async 在 `:207`–`:209` 只对确定的关键词结果提前返回，其余继续 `:215` 的现有预算化模型调用，未改变预算、失败降级或 confidence 契约。

## Five-step Decision

1. **Fact:** 已读取实际 diff，与“仅 ASCII 聊天词加边界”的设计完全一致。
2. **Reachability:** 旧判断确实会截获普通英文实质词；五个 golden 词内案例的原版失败直接确认该触发。新正负边界阻止这些匹配，返回 None 后仍由现有模型分类。
3. **Cost versus impact:** 少量关键词上的字面正则是最小实现；为消除错误快捷路径恢复模型调用是必要成本，不需要新路由框架或更改检索算法。
4. **Scope:** 保留中文/领域关键词和同步入口，不扩成独立问候加实质问题的全局意图策略，符合批准的修复范围。
5. **Alternative:** 全删英文聊天词或强制英文问题 RAG 都会扩大语义变化；当前方案保留独立问候快捷行为及模型最终决策，接受该实现。

## Verification Evidence

`tests/fixtures/english_intent_boundaries.json:2`–`:12` 固化五个词内负例、四个大小写/标点英文问候、两个中文问候。`tests/unit/test_intent_keyword_boundaries.py:14` 通过真实 keyword classifier 比较 golden 返回值，未 mock 掉被修复的方法。

`tests/e2e/test_intent_keyword_http.py:14`–`:32` 使用真实 IntentClassifier、仅替换模型链；JSON/SSE 分别断言模型被 await 一次、最终 route=rag、有 git_guide 来源。该测试证明两个入口不再被词内 hi 绕过并服从假模型结果，不证明真实模型必选 RAG。

已读 `validation/red-v3.log` 的 **7 failed / 6 passed** 与 `green.log` 的 **13 passed**。红证据细分为五个关键词误判断言、一个 JSON route 断言，以及一个错误 chat 路径下 fake stream 未给 done 的 StopIteration；不能把它们统称七个直接路由断言失败。更早 `red.log` 是测试同名造成 collection error，未作为业务红证据。当前 E2E 先断言 classify.await_count，再解析最终响应，语义更直接。本评审没有重跑这些测试。

## Cost and Acceptance Limits

原错误快捷路由为 0 次 intent 模型调用；修复后受影响问题会进入现有意图模型，且可能进一步走检索/grade/generate/judge。正确恢复既有决策链可能更慢，不能以“多了模型调用”否定正确性修复，也不能预告其降低延迟。

真实回归应对固定的九个 development 问题、相同材料、B1 和四并发记录最终 route、generation evidence、sources、答案质量、未知/限额及耗时。只有这些成品才能说明本次恢复了多少可用检索回答以及代价；新的未知或超时必须原样报告，不能只保留成功题。

全量离线矩阵仍在运行，真实定向回归尚无结果，均不在本次已接受证据范围。没有新增范围外问题或实施门禁；混合问候与实质问题的完整意图策略仍按原设计明确不作本次承诺。

## Critic Cross-review

已独立读回 `review/critic-final.md:7`–`:45`。对事实、可达路径、最小成本与范围的判断一致，接受其“实现通过、真实效果待验收”结论。双方都区分了确定性关键词红测试与旧错误分支的 SSE 假模型失败，没有将 13 个密封测试包装为真实问答质量提升。无待解决的 Critical/High 分歧。
