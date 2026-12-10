# Tracking

## Gate

独立 [critic](critic.md) 与 [defender](defender.md) 已核对最小实现及持久红绿/完整矩阵。以下提交已存在、验证与永久回归齐备，两个 High 均 closed，无剩余 Critical/High。原评审保留当时“待提交”的时间点，本表记录最终闭环。

| ID | Severity | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|
| F-01 | High | accepted；调用时仅对 None 解析模块路径，保留显式路径 | `059f427` | 临时 cwd 两默认路径及 HTTP 红 3 failed、显式正控 2 passed → 定向 6 passed；最终全量 1403 passed，memory 物理及逻辑摘要一致 | `tests/unit/test_store_default_paths.py`；`tests/e2e/test_store_path_sealing.py` | closed |
| F-02 | High | accepted；既有小文档用例使用 tmp_data_dir | `059f427` | parent-path-red-v2 真正运行后 1 failed → 定向与全量绿；parent_store 物理及逻辑摘要一致 | `tests/unit/test_rag_core_correctness.py::TestMarkdownHeadingStack::test_small_document_does_not_initialize_embeddings` | closed |

## Evidence

[Runtime archive](../../../research/artifacts/phm-live-runtime-evidence.tar.gz) 中 `phm_system_eval/live-v1/validation/` 保存全部新 stdout、执行元数据、数据库对照、修复前源码和第一轮新写行的元数据。

- `backend-full.log` / `backend-result.json`：1398 passed，但运行数据被写入，不视为密封性通过。
- `store-path-red.log`：3 failed / 2 passed；`parent-path-red-v2.log`：1 failed。`parent-path-red.log` 为选错类名的 collection error，不计入红证据。
- `store-parent-path-green.log`：6 passed / 2 项已有 warning。
- `backend-full-v2.log` / `backend-v2-result.json`：1403 passed / 8 skipped / 3 项已有 warning，107.67 秒；七个主数据库文件的物理 SHA 相同，可读 SQL 表逻辑摘要相同，Ollama 前后无驻留模型。
- Milvus SQL 读取为 OperationalError/null，仅证明物理 SHA 未变；空 checkpoints 的 SQL 摘要不等于有效业务库验证。

模型测量完成后才执行首轮后端回归和本次修复。没有删除历史行、重评模型输出或修改冻结任务/评分脚本，不将两个阶段整个工作树宣称为相同版本。
