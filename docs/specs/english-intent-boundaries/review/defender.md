# Defender Design Review — English Intent Boundaries

**Date:** 2026-10-24
**Scope:** 本 feature 三段式、`core/intent/classifier.py`、默认/领域 profile 的关键词与 JSON/SSE 调用入口。只读源码与公开冻结问题，不运行模型或测试。

## Decision

**Design accepted，可在独立 batch 对照完成后进入红测试与最小实现。** 本轮目标是切断已复现的英文词内子串误判，方案没有把所有英文问题强制设成 RAG。未发现需增加的 Critical/High 设计门禁；实现与真实定向回归尚待完成。

三段式将其与批量收益分开，且只对受影响公开开发题回归，符合根 AGENTS §0.1 的算法正确性与成本主线。不能将错误 general_chat 的较短耗时当作可维持的性能优势；修复后的分类/检索成本应与质量改善一起报告。

## Independent Evidence

- `core/intent/classifier.py:120`–`:137` 先检查领域 RAG 词，再以 `kw in text` 检查聊天词。`data/profiles/general.yaml:22` 的 RAG 词为空，`:30` 包含 hi；因此 Which、Chicago、this、shipping 内部的 hi 可直接产生 confidence=0.9 的 general_chat。
- `classifier.py:203`–`:205` 在调用意图模型前返回该快捷结果。JSON `api/routers/chat.py:880` 与 SSE `:1407` 均走 aclassify，故这是两个公开入口共同的可达路径；在没有领域覆盖信号的 general profile 下，上层不会修正为知识检索。
- 冻结 development 问题包括 `hotpotqa:5ae7a8d35542994a481bbdbb` 的 “Which contest…” 和 `hotpotqa:5a85a37d5542997175ce1fe5` 的 Chicago 问题。主代理已报告真实路由观察；本评审独立确认代码原因与样本存在，没有声称自行重跑或提前验收仍在运行的基线。
- `design.md:5` 的 Unicode 单词边界会阻止 hi 匹配上述更长单词；独立 hi、hello、thanks、bye 及标点边界仍可快捷匹配。中文关键词继续原有子串语义，领域 RAG 词的先匹配顺序也保留。

## Five-step Decision

1. **Fact:** 子串条件与默认 hi 配置均在现有代码中，成立。
2. **Reachability:** 普通英文知识问题可在进入意图模型前被分类为聊天，现有 JSON/SSE 都调用此路径；未依赖设想的外部异常。
3. **Cost versus impact:** 仅改变 ASCII 聊天词的匹配条件即可修复；关键词数量很小，正则成本有限。增加一次正确的分类模型调用可能增加延迟，但能恢复既有检索决策过程。
4. **Scope:** 已复现路由算法缺陷属于性能评测暴露的质量问题。按 `design.md:11` 等 batch 对照结束后应用，防止把联合变化误计为批量核验收益。
5. **Alternative:** 删除所有聊天快捷词或强制英文问题进入 RAG 会改变更大范围；当前设计保留快捷问候与模型判断，成本和语义边界更合适。无需新增全局意图框架或通用输入防御层。

## Accepted Boundaries and Verification

`requirements.md:7` 的“返回未确定”应按“没有其他既有有效关键词命中”的情形理解；领域词优先级和中文匹配仍以 `design.md:5` 为准。不需要为了词内 hi 问题改变同步 classify 原本直接走模型的行为。

单元 golden 应断言词内命中消失、大小写/标点下独立词仍命中，以及中文和既有领域优先级不变。JSON/SSE 采用真实 keyword classifier 加假模型，证明 Which/Chicago 进入现有模型分类且服从其结果；不能把 mock 返回 RAG 等同真实模型必然选择 RAG。三段式已覆盖这些验证方向，后续只需落实永久回归与红绿证据。

“Hi, which document…” 之类同时含独立问候和实质问题的意图优先级未在本修复范围内，设计已明确；不是通过本次词边界调整顺便解决的承诺。非 ASCII 配置保留现状。无持久化、共享状态、REST 字段或安全权限变化。

真实定向回归需保留原题、模型与材料，分别记录 route、证据/引用、答案和耗时；只说明受影响题的修复结果，不外推整个公开基准或业务准确率。回滚只撤销该关键词匹配修改，批量开关保持独立。

## Critic Cross-review

独立阅读 `review/critic.md:7`–`:44` 后，确认双方没有剩余设计阻断，接受其 gate。具体事实以 `classifier.py:120`–`:137` 和 `:203` 为依据，而非仅因 critic 结论相同。其“关键词按字面量转义”建议与保持配置词语义一致，属于当前一行匹配方案的直接落实，不扩大范围。

本设计批准只授权既定顺序的红测试与最小实现；不等于实际缺陷已经 closed，也不替代真实定向效果或提交证据。
