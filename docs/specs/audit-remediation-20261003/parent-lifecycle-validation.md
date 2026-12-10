# Parent Lifecycle Validation

## Scope and Decision

REQ-002 / LIF-01：独立 Critic 用真实临时 registry、parent store 和迁移脚本复现删除成功后父段仍存，随后迁移重新插入已删内容。后续又确认 Markdown 上传父来源是绝对临时路径，旧 `_reindex_all` 使用固定仓库 md 路径且在 BM25 中残留。用户已授权全部修复，主 Agent 同意该同因边界，design v2 的 Parent Lifecycle and Legacy Ownership 已同步。

修复只修改 `documents/parent_store.py`、`api/routers/documents.py`、`scripts/migrate_embedding_collection.py`，保留所有先前改动。没有新增数据库 schema、依赖或修改真实数据；未提交。新增永久测试为 `tests/unit/test_audit_parent_lifecycle.py`（6 项）与 `tests/e2e/test_audit_parent_lifecycle_api.py`（6 项）。经主 Agent 放行，只给既有 `TestEmbeddingCollectionMigration` 两个测试补 active registry fake，保留目标隔离与失败回滚断言。

## Implementation

- 新上传及 reindex 在写主索引前，按本轮 chunks 确切的 parent_id 规范父来源；ID、完整内容和引用保持不变。
- 旧来源仅解析精确 filename、固定 repo/md/filename，或绝对路径的完整 registry_id_filename 分量。碰撞登记名或多个候选时拒绝，不按任意 basename/LIKE 删除。
- 父段删除使用 SQLite 事务，归属或提交失败进入现有 HTTP 503，保留 registry 供重试。主索引每次完成删除立即失效缓存，后续父清理失败不会保留旧版本缓存。
- 旧 reindex 文档的 BM25 与无 hash 的主索引 source 删除增加固定 repo/md 完整别名；新数据使用规范 filename。
- 迁移只接纳明确归属于 indexed registry 的父段。孤儿、failed、processing 不重建，报告排除数与修复归属/重新上传提示；无 active 父段、活跃来源缺失或歧义，在创建目标前失败。正常 active 与旧上传目录数据仍可重建。

## Red and Green Evidence

全部在 `/tmp/rag-fix-20261003-xjiustm7` 执行，以 `/home/outsiderzz/.local/bin/uv run --frozen --no-sync` 和 API embedding/离线环境运行；索引与模型使用 fake，API 使用 client，父段/registry/故障回滚和旧稀疏路径使用真实临时 SQLite / BM25。

| Phase | Result | Log |
| --- | --- | --- |
| Initial regression red | 9 failed | `parent-lifecycle-red.log` |
| Initial fix green | 9 passed | `parent-lifecycle-green.log` |
| Existing boundary check | 21 passed / 3 failed；三项缺 active registry fake，在新安全前置条件处阻止 | `parent-lifecycle-existing.log` |
| Reindex normalization and legacy sparse red | 2 failed / 9 deselected | `parent-lifecycle-reindex-red.log` |
| Legacy hash/source deletion red | 2 failed / 4 deselected；真实 BM25 残留及无 hash 主索引别名遗漏 | `parent-lifecycle-legacy-delete-red.log` |
| Final focused matrix | 44 passed / 3 existing third-party warnings | `parent-lifecycle-completion-green.log` |

最终定向命令：

```bash
uv run --frozen --no-sync python -m pytest \
  tests/unit/test_audit_parent_lifecycle.py \
  tests/e2e/test_audit_parent_lifecycle_api.py \
  tests/unit/test_parent_store_write.py \
  tests/e2e/test_audit_lifecycle_api.py \
  tests/unit/test_rag_core_correctness.py::TestEmbeddingCollectionMigration -q
```

12 项新场景覆盖真实 Markdown 上传规范化、新/旧父段删除、任意同 basename 路径保留、SQLite DELETE trigger 回滚和重试、失败后的缓存版本变化、删除后迁移不复活、未知/failed 排除、正常 active 重建、固定 repo/md 兼容、身份歧义拒绝、reindex 规范化、旧 BM25 和无 hash Milvus 别名清理。AST 与所属文件 `git diff --check` 通过；最终全量矩阵由主 Agent 执行。独立复核由 Critic 归档，未将未创建的 commit/merge 记为 closed。

## Independent Verification

Critic 独立运行 12 项永久测试全部通过（`/tmp/rag-review-lif01-final-green.log`）；另以两组原始探针确认 canonical 删除后迁移不建目标、旧 repo/md 与空 hash 的 dense/BM25/parent 全部精确清理、保留无关路径并拒绝孤儿迁移（`/tmp/rag-review-lif01-probe-verified.log`）。三份业务文件工作树与隔离副本 SHA 一致，LIF-01 实现阻塞解除；状态为 implemented / independently verified，commit pending。
