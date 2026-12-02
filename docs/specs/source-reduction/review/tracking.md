# Tracking

| Finding | Severity | Requirement | Decision | Implementation | Measurement | Status |
| --- | --- | --- | --- | --- | --- | --- |
| F-SR-01 | Medium | REQ-001, REQ-004 | accepted | 逐批保留可独立回滚的合并，使用七目录统一计数 | 本轮从 38,873 个非空行降到 36,125 个。含代码或声明的行净减 2,160，单独注释净减 284，文档串净减 304。距目标还差 16,523 行。 | closed |

设计评审没有 Critical 或 High 项。批评者与辩护者在独立上下文评审了代码可达性、检索结果顺序、回退路径和历史数据。基线合同在变更前采集。Markdown 的递归深度和 PDF 逐页回退在基线可复现失败，永久测试位于 `tests/unit/test_rag_core_correctness.py` 与 `tests/unit/test_pdf_parser.py`。Hybrid 通道状态、旧数据库分页、向量输出列回退、先流式发送后保存及相应异常分支均有用例覆盖。读者可以从实测报告核对实际覆盖与已知模型答错的题目。[验收与源代码口径](../validation.md)
