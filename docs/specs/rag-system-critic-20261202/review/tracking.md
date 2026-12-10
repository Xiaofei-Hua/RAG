# Findings Tracker

2026-12-02。工作树诊断的六项发现已经修复。修复分支 `fix/retrieval-retained-evidence` 已整合到 main，新增设计评审发现也已闭环。后续的 [Thinking 补检实验](../../thinking-retrieval-progress/validation.md) 单列保守早停的收益与未触发范围。[Critic](critic.md) · [Defender](defender.md) · [修复追踪及回归入口](../../retained-evidence/review/tracking.md) · [实测条件与结果](../../retained-evidence/validation.md)

| ID | Severity | Decision | Original evidence | Fix commit | Post-fix verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|
| F-01 | High | accepted | Fast 裁前 accept，保留下来的证据单测为 weak，仍进入生成准备 | `0144bb4` | 2,048 token 内为截止时间留位，无支撑时普通与流式入口均零次生成 | [最终输入与引用](../../../../tests/e2e/test_retained_evidence_chat.py) | closed |
| F-02 | High | accepted | API-only 配置，双路第一、RRF 为 1/61，查询两轮后拒答 | `e92e311` | 开关默认关闭。开启后可答样本正确值及引用 8/8，错字段和缺项误答 0/16 | [判别预算与失败降级](../../../../tests/unit/test_retained_evidence.py) | closed |
| F-03 | High | accepted | 两轮互补证据，四次查两方，最终覆盖 1/2 | `f5e62b9` | 只补查 B，三次查询后覆盖 2/2，撤回与版本冲突仍生效 | [同范围两轮联合](../../../../tests/unit/test_retained_evidence.py) | closed |
| F-04 | High | accepted | 无 judge 空答和无关答均 18/18，按题得分为 0.7 或 1.0 | `5942e3a` | 空答 18 题全失败，无关答 16 题失败、2 题未评估 | [配对校准与回放](../../../../tests/unit/test_answer_content_eval.py) | closed |
| F-05 | High，结构化索引 | accepted | 真实 Milvus Lite 将区域信息写入，默认向量检索遗漏，产生虚假冲突 | `4c93492` | 同库不同地区兼容，相同地区冲突，旧式记录读回成功 | [实库默认向量搜索](../../../../tests/integration/test_document_manifest_milvus.py) | closed |
| F-06 | Medium | accepted | MMR 多编码一批三段，最终选集与次序一致 | `e7873e1` | 每请求额外编码 3 → 0，重叠与互补组检索 P95 分别为 50.671 → 31.899、49.556 → 31.334 ms | [排序资格与对照](../../../../tests/unit/test_mmr_retained_order.py) | closed |

原评审的定向用例增加两组策略对照后，自动选择与显式 `configured` 均为 64 项通过。六项修复的小矩阵共 48 项通过。[分面验证](../../../../tests/unit/test_facet_support.py) · [真库集成](../../../../tests/integration/test_document_manifest_milvus.py) · [当前复跑命令](../../retained-evidence/validation.md#regression-matrix)
