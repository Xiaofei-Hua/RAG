# Lifecycle Implementation Review

**Reviewer**: 独立 Critic（非 A 组实现者）  
**Review date**: 2026-10-03  
**Target**: A 组 REQ-002/003/004/013/019/020 当前工作树，与 `/tmp/rag-fix-20261003-baseline` 对照；依据 design v2、根/core/tests/web AGENTS 与 Critic 模板。  
**Mode**: 完整 Critic + STRIDE。只读业务代码，仅新增本复评文档。

## Summary

初次独立复核得到 Critical 0、High 2、Medium 0、Low 0。两个 High 均是已有生命周期修复的边界遗漏：父文档残留可被既有离线迁移重新摄入；可选 Redis 客户端构造失败时，列表把未知消息数报告为 0。主 Agent 已分别委派修复；本报告不将委派视为关闭。

后续独立复验已确认 LIF-01、LIF-02 均修复有效，本次生命周期复评没有剩余实现阻塞。LIF-01 包含追查出的同因旧 reindex/BM25 来源残留边界；LIF-02 保留 Redis 不可用与正常 SQLite-only 的区别。正式状态仍为 open（implemented/independently verified，commit pending），不混淆实现阻塞和合并关闭条件。

原审计的主要复现已被修复：主/派生索引失败返回可重试错误并保留 registry；会话删除保留 SQLite 定位；有序合并两个 registry 后分页；活跃上传 lease 阻止超时误回收；chat 代次覆盖流式/普通回复/历史载入；Admin 非 2xx 不改变模式且凭据不进入持久化存储。独立重跑新增后端测试 25 passed，详见验证记录。

## Findings

### LIF-01 — Deleted parent content remains eligible for collection rebuild

- **id**: LIF-01
- **severity**: High — `issue (blocking, must-fix)`。Critic §2 High(a)：常规删除和即时检索路径已正确，但后续现有集合重建这一生命周期边界未闭合；不声称删除后当前集合立即复活。
- **location**: 修订前 `api/routers/documents.py:794-806`；`documents/parent_store.py:103`；`scripts/migrate_embedding_collection.py:47-80`。另见 `documents/markdown_parser.py:932-942` 与 `api/routers/documents.py:685-689` 的来源归属顺序。关联 REQ-002、数据删除/检索一致性。
- **symptom**: 使用真实临时 DocumentRegistry 与 ParentStore，登记一个 indexed 的 removed.txt 并存其全文；调用真实 delete_document，只有外部索引被 fake 为成功：返回 success、registry 剩余 0、parent 剩余 1。随后调用真实 rebuild_collection，并仅替换模型/目标 Milvus：构建成功、inserted=1、indexed_registry_sources=0，removed.txt 被重新摄入。日志 `/tmp/rag-review-lifecycle-parent-probe.log`。
- **impact**: 默认父存储保留已删除全文；运维执行已有离线 embedding 集合迁移后，这些内容进入新集合，后续显式切换集合会重新可检索。这是有条件的复活：需要用户执行现有迁移/切换操作，并非当前热查询立即返回已删内容。
- **root_cause**: 删除成功条件没有包括 parent_store；迁移又把全部父记录都当作可信活跃来源，只校验 active registry 是否有缺失，未排除已经注销的来源。
- **recommendation**: 将父记录删除纳入 registry 注销前的确认步骤，父库失败保持 503 和重试定位；新上传在子段 source 归一化时按确切 parent_id 同步父来源，保持既有引用 ID。历史 Markdown 父来源需按可证明的上传 identity 兼容清理；迁移只摄入能归属到活跃 indexed registry 的父记录，不把孤儿恢复为文档。不得用过宽的 basename 匹配误删或误归属其他来源。
- **verification**: 永久回归覆盖 txt 与 Markdown 上传→删除→ParentStore 不可见→迁移不能复活；父删除失败保留 registry、重复清理幂等；旧绝对临时路径 source、无关相似 basename 及无 active source 的迁移拒绝。补充真实 parser/process 探针显示 children.source=manual.md 而 parents.source=/tmp/md-source-review-*/stable_manual.md，日志 `/tmp/rag-review-lifecycle-md-source.log`；所以只删 filename 不足以兼容旧数据。
- **status**: open
- **evidence_level**: 实际业务函数 + 真实临时 SQLite/BM25 + fake 外部索引/模型；独立复现，非纯静态推测。repair_runtime 修复后已完成下述独立复验。

**Follow-up boundary**：第一版父库修复后，又按既有 `_reindex_all` 的确切 source 构造真实 BM25 旧数据：source 为固定 repo/md/manual.md 完整路径，registry filename 为 manual.md。实际删除返回 success，registry=0、parents=0，BM25 document_count 仍为 1，日志 `/tmp/rag-review-lif01-legacy-sparse.log`。这是同一来源归属遗漏：新 reindex 需统一 child/parent source，删除时同时清理 canonical 名和固定 repo/md/<filename> 的明确旧别名；不允许泛化为任意 basename 匹配。主 Agent 已确认由同一修复负责人继续闭合。

**Independent verification**：最终修复位于 `documents/parent_store.py:49`、`:141`、`:149`，`api/routers/documents.py:696`、`:794`、`:818`、`:883`，`scripts/migrate_embedding_collection.py:47`。父记录按唯一可证明 owner 事务删除；上传与 reindex 根据既有 parent_id 归一化来源；旧 dense/BM25 清理使用 canonical filename 与固定 repo/md 完整路径；迁移排除孤儿/failed，并在没有活跃可信父来源或归属歧义时拒绝建目标。独立重跑 12 条父生命周期永久测试，全部通过，日志 `/tmp/rag-review-lif01-final-green.log`。重建原始探针确认 canonical 删除后 registry=0、parents=0，迁移在创建目标前拒绝；旧 reindex source 且无 file_hash 的删除清理 dense 两个精确别名、BM25 与父行，同时保留 `/unrelated/manual.md` 的父行和 BM25 内容，孤儿不可迁移，日志 `/tmp/rag-review-lif01-probe-verified.log`。SQL trigger 使父删除失败时，503、完整事务回滚、registry 保留、缓存失效，移除故障后重试成功，已由实际 API 永久测试验证。LIF-01 的实现阻塞解除，标记 implemented/independently verified，commit pending。

### LIF-02 — A configured Redis setup failure becomes a known zero count

- **id**: LIF-02
- **severity**: High — `issue (blocking, must-fix)`。Critic §2 High(a) 与会话热路径附加约束：失效边界的完整性标志丢失，违背 REQ-013 的 unknown count=None；不是把正常的 SQLite-only 模式一概判为降级。
- **location**: 修订前 `core/memory/redis_memory.py:155-159`、`:302-356`、`:448-451`。关联 REQ-013、design v2 Session Listing Details。
- **symptom**: 启用可选 Redis 时，注入 redis.asyncio.from_url 抛 ValueError，保留真实临时 SQLite 中的已知 session locator。结果 `_redis_configured=True`、实际 client=None；列表 correctly complete=False/degraded=True，但 message_count=0；另调用 read_messages 得 complete=True/backend=fallback。日志 `/tmp/rag-review-lifecycle-unknown-count.log`。
- **impact**: Redis 中是否仍有消息无法判断时，UI 显示确定的 0 条。相同 read_messages 完整性错误也影响复用该接口的历史读取。触发限定为 Redis extra 已安装且客户端构造异常；未安装 Redis 的正常 SQLite-only 路径不受此发现影响。
- **root_cause**: read_messages 在 primary client 缺失时把该 configured shard 从参与集合删除，再用“成功读取数等于参与数”判断 complete；列表依赖这个错误标志生成数字计数。
- **recommendation**: 保留 configured-but-uninitialized primary 的缺失信息并令 read_messages.complete=False/degraded=True；不要重复读取 SQLite 伪装 primary 成功。列表继续用既有 complete 判定输出 count=None。Redis 未配置或 extra 未安装且明确转 SQLite-only 时，仍可 complete=True。
- **verification**: 永久单元/API 覆盖构造异常与正常 SQLite-only 两种对照，断言前者已知 locator 保留、count=None、历史/列表均 degraded，后者空会话可真实计数 0。已有 socket/read 故障测试不能代替构造失败路径。
- **status**: open
- **evidence_level**: 真实临时 SQLite + from_url 构造异常替身，实际 read_session_list/read_messages 实跑；原 A 实现者修复后已完成下述独立复验。

**Independent verification**：已复读修复后的 read_messages：primary_unavailable 在 client 初始化后读取 `_redis_configured`，因此构造异常仍是缺失分片，而 ImportError 已明确关闭 Redis 配置。独立运行 session 定向测试 14 passed；原始 from_url 故障探针现返回 count=None，list/history 均 degraded=True，日志分别为 `/tmp/rag-review-lif02-green.log`、`/tmp/rag-review-lif02-probe-green.log`。新永久测试覆盖构造失败/缺依赖 × 有/无本地消息，并经过实际 list/history API。LIF-02 的实现阻塞解除，标记 implemented/independently verified，commit pending。

## Coverage and Positive Controls

| Area | Independent review result |
|---|---|
| Document failure/retry | `praise (non-blocking)`：Milvus、BM25 和适用 graph/RAPTOR/visual 清理明确确认，registry 最后注销；主索引变更与派生清理终结均使缓存失效。故障回归包含每个删除阶段及成功重试。LIF-01 补齐父存储边界。 |
| Upload claim/lease | `praise (non-blocking)`：source/hash 双 identity 的 Linux flock 覆盖后台任务，原子 claim 复用失败 ID；定向测试包含两个 registry 实例、独立进程、长任务超过 stale 阈值仍保持排他。未宣称 Windows 原生支持。 |
| Session clear/list | `praise (non-blocking)`：删除先保留 SQLite retry locator，两个内容后端确认后再清 registry；列表合并后分页、时间/标题选择确定、内容读取有 timeout。全部不可用与部分可用分开表示。LIF-02 补齐客户端构造失败。 |
| Chat concurrency | 源码对照确认 send/sendStream/loadHistory 的每次 await 后检查 generation；SSE 指向稳定 assistant ID；旧 catch/finally 不清新 controller 或 loading。newSession/clearMessages 都推进代次并 abort。 |
| Admin credentials | 密钥为组件内存 ref、password 输入，只发同源 helper 构造的请求头；Vite base 被规范为站内路径。POST 仅 response.ok 后更新模式，失败提示可见；没有 localStorage/sessionStorage/URL 密钥写入。 |
| Sessions UI | partial 明示；unknown count 用“暂不可用”；加载/删除失败保留已有列表，不渲染空成功；列表刷新有代次保护。 |

## STRIDE Review

| Category | Result |
|---|---|
| Spoofing | Admin 仍由后端 require_admin 验证，前端持有输入值不构成授权；没有修改鉴权依赖。 |
| Tampering | 上传来源/hash lease 与 claim 防并发身份改写；稳定 assistant ID 和代次阻断旧请求覆盖新会话。 |
| Repudiation | 写失败保持失败状态和重试定位；未完成操作不返回成功。父存储遗漏已通过 LIF-01 补齐并独立复验。 |
| Information Disclosure | Admin key 不持久化且仅同源；已删除父全文再次迁移的生命周期缺口已通过 LIF-01 阻断。 |
| Denial of Service | 已有 backend timeout 保留；长任务锁释放位于后台 finally。审查没有要求新增服务或模型调用。 |
| Elevation of Privilege | 未扩大 admin 端点权限、未扩大工具集合；前端按钮状态不替代服务端授权。 |

## Validation Record

- 只读对照 `/tmp/rag-fix-20261003-baseline` 与当前 API/registry/memory/web 文件；没有修改业务文件。
- 独立后端命令：在隔离副本运行 `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false /home/outsiderzz/.local/bin/uv run --frozen --no-sync pytest tests/unit/test_audit_lifecycle_repairs.py tests/e2e/test_audit_lifecycle_api.py -q`。
- 结果：25 passed, 1 warning in 4.61s，日志 `/tmp/rag-review-lifecycle-critic.log`。warning 为既有 jieba 对 pkg_resources 的弃用提示，非 ResourceWarning。
- 两个失败探针均为隔离临时数据库和 fake 外部依赖，没有真实 Redis/Milvus/模型调用。探针只通过 stdin 执行，未新建业务脚本。
- UI 当前记录为源码独立复核与作者已有四项 Playwright 结果核对；若独立浏览器复跑完成，会在下节明确追加，不将作者运行冒称独立运行。
- 已读取主 Agent 的 `/tmp/rag-fix-20261003-xjiustm7/repair-playwright.log`：完整 UI 初轮为 23 passed / 1 skipped / 2 failed，新增 audit-repairs 四条均通过。两个旧用例分别未填写服务端要求的 Admin key、以及在后台索引处理中立即删除导致 409；主 Agent 正修复测试前置。此项是日志独立核对，并非本 reviewer 自己重跑浏览器，不宣称完整 UI 已绿色。

## Follow-Up Verification

| Finding | Independent permanent tests | Independent original probe | Result |
|---|---|---|---|
| LIF-01 | `tests/unit/test_audit_parent_lifecycle.py` + `tests/e2e/test_audit_parent_lifecycle_api.py`：12 passed, 3 warnings in 6.07s | `/tmp/rag-review-lif01-probe-verified.log`：canonical、旧 reindex 精确别名、无关同名来源保留、无活跃来源拒绝建目标 | implemented / independently verified；实现阻塞解除 |
| LIF-02 | `tests/unit/test_audit_lifecycle_repairs.py` + `tests/e2e/test_audit_lifecycle_api.py -k session`：14 passed, 16 deselected in 2.64s | `/tmp/rag-review-lif02-probe-green.log`：from_url 构造失败产生 count=None，list/history 均 degraded | implemented / independently verified；实现阻塞解除 |

LIF-01 测试均在同一隔离副本、相同 offline/API embedding 环境运行。3 条 warning 为两项既有 Swig DeprecationWarning 与一项 jieba/pkg_resources UserWarning；未新增 warning 忽略规则。最终测试前对 parent_store.py、documents route 与 migration 脚本进行了工作树/副本 SHA-256 一致性核验。本 reviewer 在本轮复核只修改报告，没有修改业务源码。

没有修复 commit；完整测试矩阵与 UI 最终结果由主 Agent 统一执行和归档，本报告不把局部绿色写成全量通过，不编造 closed。
