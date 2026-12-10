# Findings tracker

F-01 至 F-06 来自 2026-12-02 的工作树评审。F-07 至 F-10 来自本轮独立设计复核。表中提交均在本地分支 `fix/retrieval-retained-evidence`，每项同时给出测量和永久回归。[验收记录](../validation.md) · [Critic](critic.md) · [Defender](defender.md)

| ID | Severity | Decision | Fix commit | Post-fix verification | Permanent regression | Status |
|---|---|---|---|---|---|---|
| F-01 | High | accepted | `0144bb4` | 截止时间原文可装入时正确进入提示和引用。原文过大时普通及流式入口均零次生成 | [Fast 装包](../../../../tests/unit/test_retained_evidence.py) · [聊天入口](../../../../tests/e2e/test_retained_evidence_chat.py) | closed |
| F-02 | High | accepted | `e92e311` | 开关关闭和开启时，可答样本正确值及引用分别为 0/8 和 8/8。两组各 16 个错字段或缺项样本均拒答 | [预算与降级](../../../../tests/unit/test_retained_evidence.py) · [Fast 和 Thinking](../../../../tests/e2e/test_retained_evidence_chat.py) | closed |
| F-03 | High | accepted | `f5e62b9` | 同范围查询序列为 A、B、B，联合覆盖 2/2。撤回首轮 A 后覆盖降为 1/2 | [两轮联合](../../../../tests/unit/test_retained_evidence.py) · [比较选证](../../../../tests/unit/test_comparison_supported_selection.py) | closed |
| F-04 | High | accepted | `5942e3a` | 无 judge 空答 18 题全部失败，无关答 16 题失败、2 题未评估。事实值、主体或引文交换均失败 | [评分与回放](../../../../tests/unit/test_answer_content_eval.py) · [配对样本](../../../../tests/fixtures/rule_answer_calibration.json) | closed |
| F-05 | High，带版本的索引 | accepted | `4c93492` | Milvus Lite 默认搜索读回地区。不同地区兼容，同地区冲突，旧记录仍可读 | [真实写入和检索](../../../../tests/integration/test_document_manifest_milvus.py) | closed |
| F-06 | Medium | accepted | `e7873e1` | 两个语料组的额外编码均从每请求 3 段降为 0，两组各 48 次测量的来源、分数和最终顺序相同 | [MMR 分支对照](../../../../tests/unit/test_mmr_retained_order.py) | closed |
| F-07 | High | accepted | `0144bb4` | 4,000 字预截断使末尾事实丢失时分数为未知，实际支撑子段能装入时允许生成 | [正文上限和子段](../../../../tests/unit/test_retained_evidence.py) | closed |
| F-08 | High | accepted | `e92e311` | 并发共享一个判别配额。真实服务拒绝连接时仅一次传输尝试，最高分为未知，拒答已保存 | [传输限额和并发](../../../../tests/unit/test_retained_evidence.py) | closed |
| F-09 | High | accepted | `f5e62b9` | 跨轮的同区修订即使落在最终槽位之外，仍在截取前触发 conflict | [联合候选冲突](../../../../tests/unit/test_retained_evidence.py) | closed |
| F-10 | High | accepted | `e7873e1` | 多变体、直接检索、重复父段和并列保留 MMR。交替预热验证直接入口和 workflow 各自返回预期顺序 | [排序资格](../../../../tests/unit/test_mmr_retained_order.py) · [同机消融](critic.md#implemented-shortcut) | closed |
