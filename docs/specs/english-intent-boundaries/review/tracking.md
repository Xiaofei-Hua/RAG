# Review Tracking

独立设计与实施 critic/defender 均为 Critical 0 / High 0，无额外未关闭评审发现。实际误路由按已批准需求修复；下表归档实现与验证，不把恢复分类解释为所有答案正确。

| Requirement | Implementation commit | Verification | Permanent regression | Status |
|---|---|---|---|---|
| REQ-001: 英文词内问候不截获问题 | pending-intent | `../validation/red-v3.log` → `green.log`；真实 9/9 rag 且每题 intent=1 | `tests/unit/test_intent_keyword_boundaries.py` | verified-awaiting-commit |
| REQ-002: 保留独立问候和中文行为 | pending-intent | golden / JSON / SSE 合计 13 passed | `tests/fixtures/english_intent_boundaries.json` | verified-awaiting-commit |
| REQ-003: 真实路由、证据及成本分别报告 | pending-intent | `../validation/comparison.json`：共同 7 题证据 recall 0→0.857；后测整体 1 timeout unknown | `tests/e2e/test_intent_keyword_http.py` | verified-awaiting-commit |

补充答案包含率的中文邻接修复归入 `thinking-performance` 的离线指标事项，规范报告统一 v3；它没有改变这里的模型回答或路由。完整矩阵日志在 `../../thinking-performance/validation/final-python.log`。
