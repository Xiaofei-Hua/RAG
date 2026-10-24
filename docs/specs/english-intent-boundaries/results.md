# Results

## Fix and Scope

实现与永久回归提交：`19cdc69b9e`。离线补充指标修正另见 `1ff68af1d7`，不改变本次模型回答。

已修复 `Which`、`Chicago`、`Shinoda`、`Hampshire` 等单词内的 `hi` 被当成独立寒暄、跳过现有模型分类的问题。ASCII 聊天关键词使用转义后的 Unicode 单词边界；中文仍使用既有子串匹配，RAG 关键词优先级、同步分类入口及所有模型 prompt 不变。

这是切断已复现错误快捷路径的最小修复，不强制所有英文问题走 RAG，也不扩展含问候和实质问题的混合意图策略。没有新增模型阶段；这些实质问题恢复既有分类和后续检索后可能更慢，不能把原先错误跳过检索的速度当作目标。

## Isolation and Selection

本次修改发生在完整 64 题旧路由测量及批量核验控制实验结束之后。批量方案因未达速度门槛而未启用，本次始终 B=1。真实回归选择开发基线全部 9 个 `general_chat` 问题（8 HotpotQA、1 SQuAD2），保留全部 280 份材料及原始问题，选择记录见 [selection](validation/selection.json)。没有根据修复后的效果挑选案例，也未使用留出题调节修复。

前测来自 48 题混合工作负载的 9 行，后测只运行这 9 题，均四并发、应用新存储、Qwen3:14b/BGE-M3/同一重排模型。两轮的排队组成及提供方缓存可能不同，所以耗时只作描述性成本比较，不是配对性能加速结论。

## Tests and Review

`validation/red-v3.log`：7 failed / 6 passed。五个词内误判单元案例及 JSON 路由错误直接复现；SSE 红测试在误入聊天后由测试替身的错误分支未产生 done，不能将它描述为真实模型流式故障。最初 `red.log` 的同名测试收集冲突已更名解决，不作为业务缺陷证据。

`validation/green.log`：13 passed，包括 11 个 golden 与 JSON/SSE 两种入口。后者明确断言真实关键词分类未截获问题、假模型分类调用一次、最终 route=rag 且返回预期引用。测试只证明已覆盖的确定性路径，不冒称真实模型质量通过。

独立 critic/defender 设计及实现复评均无 Critical/High，见 [critic](review/critic-final.md) / [defender](review/defender-final.md)。含本修复及最终离线指标修复的完整矩阵已通过 1886 项、跳过 6 项真实模型 opt-in、保留 3 条已有依赖警告；包含率修复另有 12 项定向回归并已统一重算，不重新调用模型或运行留出调优。

## Real Regression

9/9 题完整测量完成，全部从 `general_chat` 恢复为 `rag`，每题恰有一次 intent 调用。此前 SQuAD2 题绕过原段落范围，本次执行了范围检索并按原始无答案标签正确拒答。另有一题 HotpotQA 达到 180 秒请求期限，记 unknown；前后均为 8 可评分 / 1 unknown，但未知的是不同问题。

| Metric | Before | After |
|---|---:|---:|
| RAG route | 0/9 | 9/9 |
| Scored / unknown / unmeasured | 8 / 1 / 0 | 8 / 1 / 0 |
| Intent calls | 0 | 9 |
| Model operations | 9 | 73 |
| Judge calls | 0 | 32 |
| Reported grounding answers | 0/9 | 7/9 |
| Reported judged / total claims | unknown | 28/28 |
| Descriptive P50 / P95 seconds | 34.19 / 46.06 | 138.51 / 180.02 |

只在前后共同可评分的 7 题上比较，生成证据 recall 和最终引用 recall 均从 0 提升到 0.857，官方定义 F1 从 0.045 提升到 0.107。所有后测有证据的 7 题，其文档 precision 为 1；这不代表句子级证据或答案均正确。相同问题仍有未能回答的情况，例如东西方地理比较拿到两份材料后仍以缺少经度为由未回答。

整体可评分集合的 F1 为前 0.053（8）/后 0.219（8），后测加入一个正确无答案题，不能直接把该差值解释为所有英文问题质量提升。上述共同集合同时报告以揭示这个组成变化。来源与逐题对照见 [raw regression](validation/public-route-regression.json) / [comparison](validation/comparison.json)。

本次确认的是错误捷径消除、证据使用恢复；额外分类、检索、评分、生成和核验带来明显成本，一题超时仍存在。前后队列组成不同，耗时不作严格因果估计，也没有加速结论。

补充答案包含率已统一按 v3 口径离线重算，共同 7 题前为 3/7、后为 5/7。后测旧空格口径漏计为 2/7，修正该统计问题并不是模型效果改善。官方 EM/F1、证据、原始回答和时间都未变。该指标只表示答案短语出现，地理比较的未回答解释也提及了正确地名，因此不把 5/7 称为答对率。

## Rollback

回滚本功能的单文件修改即可恢复旧关键词策略；无需数据迁移、接口变化或服务配置调整。旧行为已复现错误，正常使用应保留修复。

## Reproduction

工作目录 `/home/outsiderzz/Projects/RAG`，原始执行命令如下。重跑使用新输出目录；定向 bundle 从冻结公开 bundle 按 `selection.json` 的 case_ids 取案例，documents 全部原样保留。

```bash
uv run --frozen --no-sync pytest tests/unit/test_intent_keyword_boundaries.py tests/e2e/test_intent_keyword_http.py -q
uv run --frozen --no-sync python scripts/run_public_qa.py --bundle data/performance-runs/english-intent-development-bundle.json --output data/performance-runs/english-intent-regression-v1 --split development --concurrency 4 --batch-size 1
```
