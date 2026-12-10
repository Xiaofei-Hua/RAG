# Critic Review — Grounding Structural Headings

**Mode:** 完整 critic。**Date:** 2026-10-29。**Object:** requirements/design/tasks 与实际在线 grounding 路径。

## Decision

0 Critical、0 High、0 Medium、0 Low；无设计阻断，可进入红绿实现。该结论不授真实质量、性能或默认开启资格。

已重新读取根、agent、tests AGENTS.md、critic 模板及 core 降级矩阵；独立核对 `agent/eval/judge.py:304–325`、`agent/guardrails/grounding_guardrail.py:129–153` 和两个实际 D1 多源错误理由，并读取首轮六份完整答案及 47 条真实 judge 输入。未运行模型、测试或业务 helper，未读取未揭留出，未改 HEAD/生产。

## Findings

无新增 finding。**praise (non-blocking):** 在原分句前只识别有限纯标签，能切断已复现的无效调用，同时保留实际事实和所有未知形式；比继续追加 judge 提示更直接，且没有新增模型调用。

## Boundary and Evidence

原 D1 六题的 47 个实际核验输入中，可移除项与设计一致：

| Case | 原输入 | 纯标签 | 保留 |
|---|---:|---:|---:|
| fact | 7 | 2 | 5 |
| comparison | 7 | 2 | 5 |
| unanswerable | 7 | 2 | 5 |
| multi_claim | 13 | 1 | 12 |
| negation | 5 | 2 | 3 |
| holdout_multisource | 8 | 2 | 6 |
| Total | 47 | 11 | 36 |

- 过滤对象是原行的 ATX/成对双星号外壳加完整有限标签，不是分句后残片。实际 `原文依据：**` 是旧 splitter 剥掉前星号后的结果，必须从原 `**原文依据：**` 行判定。
- `### 晨星泵参数列表`、带数值/条件/否定/引用/额外文字的标题及正文引用碎片均保留。没有按“看起来像标题”或长度猜测事实，没有扩展为语义去重或原子分解。
- 剩余正文仍交原 splitter，离线函数不改；实现 golden 应证明 36 个保留声明逐字、按原声明顺序相同。异步 HTTP 完成日志可能乱序，不能用完成先后替代声明顺序。完整用户答案和标题不改。
- `_prepare` 与 `_unavailable` 使用同一入口，避免不可用时 total 回到含标签的旧分母。仅标题时现有 `GroundingResult` 已能表达 None/degraded/no_verifiable_claims；筛选异常回旧拆分，不伪造 supported，不将不可用当作 0 或 1。
- 原 max_claims、batch、并发、预算、source mapping、缓存与取消路径保持；移除纯标签只改变保留声明集合，不提高上限或改变正文。无新增 shared_state、持久化、模型参数、PII 或发布顺序。

## Cost and Validation Limit

对这六份固定答案，预计每轮 judge **47→36**、应用 LLM **71→60**；60 仍高于旧短回答的 37，不能据此声称总成本问题已解决。真实生成可能变化，必须按实际保留声明和调用数计账；改分母本身不是整题质量提升。设计已保留完整正文、全部实际理由、多轮 API 与原时延门槛，未要求重跑已证明的独立 NLI192。

只读核对了引用的 [FActScore 实现](https://github.com/shmsw25/FActScore/blob/main/factscore/atomic_facts.py)、[ALCE 评测](https://github.com/princeton-nlp/ALCE/blob/main/eval.py)及 [CommonMark ATX 边界](https://spec.commonmark.org/0.31.2/#atx-headings)：它们提供方法与语法参考，不证明本地标签集合有效，也不要求引入额外模型式提取。采纳依据仍是上述已曝光数据及设计列明的保留/负例回归。

默认 false、原失败实验及未执行槽保留；真实收益与最终资格待实现和独立实审。
