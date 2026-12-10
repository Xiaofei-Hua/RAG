# Defender Review

评审日期为 2026-12-02。基线为 `46138f4`。评审对象包括本轮设计、根目录与 core 工程契约，以及独立批评者的发现。

## Independent Assessment

| Area | Decision | Evidence and condition |
|---|---|---|
| Hybrid dispatch | accepted | `core/retrieval/hybrid_retriever.py:869`、`:1509`、`:1574` 在顺序、异步、线程三处重复确定三条腿的过滤能力与检索参数。公共部分可以提取为固定次序的通道描述。各入口保留原执行方式和不可用状态。 |
| Generation stores | accepted | `core/retrieval/raptor_store.py:212` 与 `core/retrieval/visual_retriever.py:172` 重复了替换活动版本所需的 SQL。可以共享同一事务内部的发布、状态读取、按来源删除以及过期版本清理。各数据库沿用已有表名与外键。 |
| Session registry | accepted | `core/memory/redis_memory.py:759` 在保存完整消息对时已经支持单语句登记会话。同文件 `:806` 将相同登记操作拆为检查后更新或插入。共享语句须保留创建时间、首次非空标题以及事务所有者。`:846` 的分页列表可以用单条查询取得页内消息计数。 |
| Sync/async intent | accepted | `core/intent/classifier.py:176`、`:227` 具有相同的结果日志、保守兜底和重试策略。仅异步入口先检查关键词。模型调用与退避等待分别保留原同步/异步 API，取消照常向上传播。 |

## Contract Verification

- 顺序路径的过滤排除在 `core/retrieval/hybrid_retriever.py:663` 标记为 `disabled`，并行路径在 `:1560` 和 `:1624` 保留开启通道的初始不可用状态。全局错误时同步分支会按顺序尝试 dense 与 sparse，异步分支返回降级空结果。保持各入口的分数、执行元数据与给下游的诊断。
- RAPTOR 在事务中校验节点溯源。视觉索引先校验暂存文件、原子移动或复用资产，随后切换数据库中的活动版本，再清理文件。共享代码从 SQL 更新起生效。已有重启、失败回滚和资源冲突用例在 `tests/unit/test_retrieval_frontier_raptor.py:22`、`tests/unit/test_retrieval_frontier_raptor.py:83` 与 `tests/unit/test_retrieval_frontier_visual.py:43`。
- SQLite 的兼容分页入口被 `tests/unit/test_audit_lifecycle_repairs.py:75` 直接调用。用户级会话列表另行跨 Redis/SQLite 合并，再按页查询历史。各入口保留自己的分页、分片失败、首次非空标题、重放和独立事务语义。已存在回归位于 `tests/unit/test_session_contract_hardening.py:41` 与 `tests/unit/test_audit_lifecycle_repairs.py:89`。

## Measurement

精确相同的非注释五行窗口在 `core` 与 `documents` 的最大集中点是 hybrid 单文件的 52 个窗口、workflow 单文件的 28 个窗口，以及 RAPTOR 和视觉存储之间的 26 个窗口。窗口有重叠，计数不能换算成可删除行数。交付采用前后非空物理行的实际差异。保留所有可选组件达成 19,602 行的可行性仍须实测。


## Critic Findings

| Finding | Severity | Decision | Evidence and verification |
|---|---|---|---|
| F-SR-01 | Medium | accepted | 复核 `requirements.md:3` 与 `design.md:9`，目标所需净删 19,271 行。窗口统计显示重复集中在有限的子程序。 `core/retrieval/graph_retriever.py:599` 的私有入口只有单元测试直接引用，`tests/unit/test_graph_retriever.py:166` 仍约定其行为。各批将计数与可用候选分开记录，交付按七目录实测并给出距目标行数。 |

## Verified Results

检索、会话和图存储的 14 个业务文件从基线的 6,411 个非空行降至 5,969 个，净减 442 行。逐行按语法树标记文档串、按单独注释行标记注释后，业务代码与声明减少 437 行，文档串减少 3 行，注释减少 2 行。结果包含新增的共享模块。

| Operation | Baseline | Candidate | Coverage |
|---|---:|---:|---|
| SQLite session listing | 每页 80 个会话触发 82 次 SELECT | 2 次 SELECT | 400 个会话，比较 5 个分页边界、旧库迁移与首次非空标题 |
| Graph one-hop scoring | p50 8.629 ms，p95 8.782 ms | p50 1.366 ms，p95 1.515 ms | 3,000 × 128 合成矩阵，180 个邻居各 3 个片段，单线程交替运行 32 轮；12 个含跨源重复实体、过滤与零向量的查询得分和证据相同 |
| Retrieval planning | 9 类查询，64 种开关组合 | 14,592 组逐字段相同 | 覆盖来源健康配置、预算、降级与诊断；额外 100 个开关和词元用例结果相同 |
| Generation publication | 旧库发布后的活动版本 | 旧库可读，故障保留旧版本，重发后新版本可读 | 在 SQLite 切换活动版本时注入异常，覆盖 RAPTOR 与视觉索引、垃圾回收、旧客户端重开与重复删除 |

主干与候选对照的两个新增红例分别记录 6 个会话的 8 次 SQL 查询，以及一次图邻接查询中 2 次相同的矩阵归一化。改动后各批后端单元与进程内 E2E 分别通过 68、82、69、59 项测试，测试集有重叠。覆盖整个工作树的测试由主线程记录。
