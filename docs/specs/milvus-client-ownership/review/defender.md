# Defender Report — milvus-client-ownership

**Review target**: 三段式文档、`review/critic.md` 的发现，以及含 `V2 Concurrent Ownership` / `V3 Temporary Owners` 的设计修订。
**Date**: 2026-09-12
**Mode**: 独立并行源码评审，连接所有权与确定性并发核对。
**Evidence boundary**: 检查本工作树、已安装且与 `uv.lock` 一致的 pymilvus 2.5.18、提供的实机日志；运行四组无服务实验。没有修改功能代码、连接真实 Milvus 或执行 GPU 推理。

## Admission Decision

**可以按 v3 进入红→绿实现。** 独立 alias 切断健康探针关闭长期连接的根因；v2 的实例生命周期锁和 v3 的临时 owner 兜底清理，补齐了该方案直接产生的资源所有权缺口。最小实施边界仍是 `MilvusManager` 的连接分配、替换和释放，以及对应测试，不需要重写检索或修改全局服务。

F-01、F-02、F-03 均为 High，裁决 `accepted`。没有拒绝项，也没有范围外转单。设计准入不等于实现正确；本报告不将任何 finding 标为 `closed`，后续必须补齐 tracking 的修复 commit、验证结果和永久回归测试。

## Verified Root Cause

- `documents/milvus_db.py:928`–`:931` 每次创建新 manager；`core/retrieval/hybrid_retriever.py:567`–`:573` 持有长期 manager；`api/main.py:402`–`:414` 则创建、使用、关闭临时健康探针 manager。
- 锁定 SDK 的 `.venv/lib/python3.11/site-packages/pymilvus/milvus_client/_utils.py:24` 接受显式 alias，`:36`–`:41` 按默认 URI/auth/db 键复用连接；`milvus_client/milvus_client.py:898`–`:902` 的关闭直接删除 alias，后续请求按同一 alias 查找 handler。没有 client 引用计数。
- `/tmp/rag-phm-research/rag-component-server-v2.log:159`–`:165` 是成功检索、探针关闭和健康 HTTP 返回；`:168`–`:177` 的后续不同查询出现连接不存在并返回空证据；`:193` 记录旧 query 缓存命中。因此“健康检查后重复旧 query 成功”不能证明恢复。
- 显式 alias 不改变数据库身份：`pymilvus/orm/connections.py:385` 仍按同一文件启动/取得 Lite URI，`milvus_lite/server_manager.py:29`–`:39` 按解析后的路径复用服务器；`connections.py:299`–`:309` 的 remove 只移除该连接。该关闭路径没有删除数据文件或释放 Lite server 的调用。

## Decisions

| Finding | Severity | Decision | Evidence | Design resolution |
|---|---|---|---|---|
| F-01 | High | accepted | `MilvusManager.client/_connect` 缺少同步；并发首次分配和 reset 均已用 Event/Barrier 与 alias registry 替身复现遗失 owner | `design.md:13`–`:17`：实例 RLock、锁内 double-check、close/reset 同步及确定性回归 |
| F-02 | High | accepted | `tests/conftest.py:567` 默认将整个 retriever 替换为 fake，HTTP 顺序可绕过受影响的 SDK 生命周期 | `design.md:15`、`:29`：真实 manager 生命周期与同一个假 SDK registry、先红后绿 |
| F-03 | High | accepted | `api/routers/retrieval.py:135`–`:143` 的短命 manager 不 close；实际路由连续两次调用在独立 alias 语义下留下两条连接 | `design.md:21`：不捕获 manager 的 weakref.finalize，仅关闭自有 SDK 连接，显式清理复用登记 |

## Findings Analysis

### F-01 — Concurrent Connection Ownership

- **Step 1 — Fact**: 成立。`documents/milvus_db.py:298`–`:300` 与 `:313`–`:317` 两次检查均未同步；`_reset_connection:559`–`:569` 也独立关闭、清空并重建 `_client`。新 alias 每次对应独立资源后，覆盖 `_client` 会失去旧资源句柄。
- **Step 2 — Reachability**: `hybrid_retriever.py:1503`–`:1524` 可并行启动 dense/sparse 腿。独立实验直接使用当前 manager，以两个线程同时进入 fake SDK 构造，得到两个新 alias，最终 close 后仍剩一个。另控制两个 reset 都先关闭旧 client，让第二个在第一个重建完成后清空状态，得到三次构造、最终仍剩一个 alias。均无真实服务且不依赖 sleep。
- **Step 3 — Cost**: 实例 RLock、锁内 double-check、同锁保护 close/reset 是中等以内成本；不解决会随冷启动/重连累积连接，接受 High。只在 `_connect` 加锁、遗漏 reset 的方案仍不足。
- **Step 4 — Scope**: 属于本次新独立资源的分配/发布/替换规则，与 REQ-001/002 直接相关。无需对向量查询全程加锁，也无需全局 singleton 或连接池重构。
- **Step 5 — Alternative**: 稳定的每实例 alias 单独不能保证无并发重复构造；仅锁 close 也不能保护发布。v2 的可重入生命周期锁是直接、可实施的修订，不要求更重的查询事务锁。
- **Decision**: `accepted`。`design.md:13`、`:17` 已覆盖首次建立、获取、close 与 reset 嵌套；可进入实施。永久测试须断言同 manager 只构造一个 client、返回同一对象、重复 close 幂等、重连使用新 alias、其他 manager 不受影响，reset 竞争不能遗失新建连接。

### F-02 — E2E Must Reach the Ownership Boundary

- **Step 1 — Fact**: 成立。`tests/conftest.py:546`–`:567` 的 `client` fixture 把 `get_hybrid_retriever` 整体替换；`api/routers/retrieval.py:113`–`:118` 正好消费该 getter。因此默认 fake 的正文不证明曾访问长期 MilvusManager。
- **Step 2 — Reachability**: 若测试只检查 retrieval → health → 新 query 的 HTTP 200/固定正文，在 health 删除默认 alias 后，后一次仍可由无连接的 fake 返回成功。不同 query 能排除结果缓存，不能排除错误层级的 mock。
- **Step 3 — Cost**: 保留真实 manager 的 `_connect`/close，用共同的假 SDK registry 和受控查询替换昂贵依赖，属于定向 E2E 的合理成本；错误测试会掩盖原实机故障，接受 High。
- **Step 4 — Scope**: 是 REQ-002/003 与红绿时序的必要验证，不需要真实 Ollama/Milvus 才能在 CI 复现。
- **Step 5 — Alternative**: 可以保留薄 retriever 替换件，但其每次请求必须实际使用长期 manager 查询同一假 registry；不能直接返回预制成功文档。health 继续走真实临时 manager 工厂和真实关闭逻辑。
- **Decision**: `accepted`。v2 `design.md:15` 已规定同 registry 和修复前失败，设计可进入编码。永久用例应参数化 `/health` 与 `/api/admin/health`，后者在 `api/routers/admin.py:112`–`:133` 具有同一已确认关闭路径；断言不同 query 实际触发底层查询，并单独注入 SDK 不可用，保留健康降级、空结果的不确定性和可空分数，不修改既有 API envelope。

### F-03 — Temporary Owners Need a Cleanup Path

- **Step 1 — Fact**: 成立。`api/routers/retrieval.py:135` 创建 manager，`:138` 完成查询，`:143` 返回响应，没有 finally/close。`MilvusManager` 与当前 SDK `MilvusClient` 没有自动析构清理该连接的实现。源码另有 `documents.py:305`、`:658`、`:730`、`:797` 的短命 owner，但本裁决的可执行证明只使用已复现的 `/dense` 路径。
- **Step 2 — Reachability**: 独立实验调用实际 `dense_retrieve` 两次，保留真实 manager 生命周期，只替换 SDK 和昂贵 search 数据源；search 仍访问 `self.client.list_collections()`。两个不同 query 均返回证据，close 调用数为 0。默认 URI 语义在 gc 后留一个 alias，独立 alias 语义留两个。该增长不需要并发，v2 的 RLock 无法消除。
- **Step 3 — Cost**: 在统一 manager 生命周期增加一次性兜底释放及定向回归，成本中等；独立 alias 后常规请求会持续积累资源，接受 High。这不是与本次无关的历史泄漏：原共享键把底层连接数限制在同一键，新方案取消了该隐式上界。
- **Step 4 — Scope**: 属于连接 owner 消失后的同一资源责任，不必逐个修改其他未独立复现的业务字段。不能用“调用方应该 close”代替检查当前实际路径。
- **Step 5 — Alternative**: 在所有短命调用点新增 `finally: manager.close()` 也可释放连接，但当前 `close:331`–`:333` 会释放 collection，容易把连接修复扩展为共享 collection 生命周期变更。v3 的 `weakref.finalize` 仅保留 SDK client、仅关闭自有 alias，不捕获 manager、不触发 collection release，能在统一边界处理当前遗漏。
- **Decision**: `accepted`。`design.md:21` 已落实兜底回调的引用边界，以及显式 close/reset 消耗并清除登记、重连重新登记的合同。可进入实施；永久测试除真实 `/dense` 路由连续新 query 后 registry 归零，还须验证 manager 可被回收、finalizer 不保活 owner、不调用 release_collection、不重复关闭已消费登记，另一活跃 manager 的 alias 保留。清理失败应安全处理，不把 finalizer 异常变成请求评分。

## Independent Experiments

以下均使用本工作树的 `uv run --frozen --no-sync python -` inline 实验；引用业务模块时仅为设备解析设置 CPU，没有加载 embedding 或执行推理。没有生成测试脚本、修改业务代码或接触实际向量数据。

| Experiment | Real code retained | Controlled boundary | Observed result |
|---|---|---|---|
| SDK alias and close | 实际安装的 `MilvusClient` 构造、`create_connection`、close、handler 查找 | SDK registry 与 server type 查询替身 | 默认 alias：探针 close 后 primary 不存活；显式不同 alias：primary 存活；全部显式关闭后 registry=0 |
| Concurrent first client | 当前 `MilvusManager.client/_connect/close` | 两线程 Barrier；fake SDK 分别模拟共享/独立 alias | 两组均构造 2 次；共享 alias 在 close 后残留 0，独立 alias 残留 1 |
| Concurrent reset | 当前 manager `_reset_connection` 与 client/close | Event/Barrier 控制第二次清空发生在第一次重建之后 | 构造 3 次，最终 close 后残留 1 个独立 alias |
| Sequential dense requests | 实际 `dense_retrieve`、真实 manager 生命周期 | search 替身仍访问 manager.client；SDK registry 替身 | 两请求均成功且 close_calls=0；gc 后共享 alias=1，独立 alias=2 |

四组实验的真实连接数均为 0。后面三组中的“独立 alias”由 fake SDK 构造行为模拟尚未实现的设计，不能冒称已经验证新代码；第一组则直接核验了锁定 SDK 接受显式 alias 及其关闭语义。正式红→绿测试应在真正变更后重复同一所有权断言。

## Remaining Limits and Tracking

- 健康探针 `_collection_loaded` 保持 false，本次原复现不经过 `release_collection`。v3 兜底清理也不走该分支；本报告未承诺一般跨 manager 的 collection load/release 完全隔离。
- 生命周期锁保证连接拥有者不被并发覆盖。调用方仍需停止使用同一 manager 的已返回 client 后再 close；此设计不保证强制关闭任意在途查询时该查询不中断。
- weakref.finalize 是遗失 owner 的兜底，不能代替仍被长期持有对象的显式生命周期。callback、显式 close/reset 与新连接登记的确切实现需要测试，当前尚无绿测证据。
- 真实复核必须沿用已知证据 → public/admin health → 不同 query 的顺序，并核实 dense/sparse 的实际命中；reranker 与旧缓存成功不能掩盖断链。该实机验证由主任务执行，本 defender 不运行 GPU 任务。
- F-01/F-02/F-03 的接受与 v3 设计准入不解除合并门禁。tracking 必须保留实现和永久回归待完成状态，不能因本评审通过而填写虚构 commit 或测试结果。

## V3 Implementation Review

**Date**: 2026-09-12
**Review target**: 已实现的 `documents/milvus_db.py`，以及 `tests/unit/test_milvus_connection_ownership.py`、`tests/e2e/test_milvus_health_ownership.py` 共 7 个 pytest 用例。本节行号对应实现后源码，前文保留设计阶段基线证据。
**Conclusion**: 当前实现通过源码审查，可继续实机验证；未发现新增 Critical/High 代码缺陷。7 项永久回归独立复跑通过，但尚不能据此关闭全部 High 或批准合并：原 F-02 要求的 SDK 不可用故障注入与降级/可空分数断言尚未落实，tracking、修复 commit 和主任务实机验证也仍须补齐。

### Code Assessment

| Boundary | Implementation evidence | Judgment |
|---|---|---|
| 不同 manager 的 alias | `milvus_db.py:330`–`:335` 每次成功创建独立 `rag-<uuid>`，保留 URI/timeout，并登记该 client 的清理 | 符合已核对 pymilvus 2.5.18 的 alias/close 契约，健康探针不再删除长期 manager 的连接 |
| 并发首次获取 | `:300` 创建实例 RLock，`:310`–`:313` 和 `:326`–`:328` 在同锁内读取并再次检查 `_client` | 防止两个首访线程发布不同 client；可重入避免 property → `_connect` 嵌套死锁 |
| reset/close | `:346`–`:361`、`:577`–`:585` 使用相同生命周期锁，先消费已有清理登记、清空状态，再按需要重建 | 重连不遗失旧 owner；没有给实际向量查询新增全局锁。任意在途查询关闭仍不在承诺范围 |
| finalizer 引用 | `:277`–`:281` 是模块级 callback；`:335` 的参数只包含 SDK client | callback 不捕获 manager，不形成 owner 保活链；GC 路径只 close SDK，不调用 collection release |
| 一次性清理 | `:355`–`:357` 和 `:578`–`:580` 调用并清除 finalizer，重连重新登记 | 显式关闭后回收不会重复关闭同一登记；SDK close 异常在 helper 内被捕获，但失败注入尚需回归验证 |
| 其他契约 | diff 未改 retrieval 路由、query、collection 身份、分数、shared_state、embedding 或数据路径 | 原目标的最小功能边界保持，未扩展为 collection 生命周期或检索逻辑重构 |

### Regression Assessment

| Permanent test | Covered failure boundary | Evidence assessment |
|---|---|---|
| `test_closing_one_manager_preserves_another_connection` | 同 URI 两个真实 manager 的独立注册、关闭隔离、重复 close 与重连 | 检查 registry 中实际 alias 生存及新 alias，不只是匹配配置文本 |
| `test_concurrent_first_access_keeps_exactly_one_owned_client` | 两线程同时首访 | ObservedLock 只负责观察第二线程竞争和控制调度；最终仍断言同一 client、构造一次和关闭后清空资源 |
| `test_concurrent_resets_do_not_orphan_a_replacement_client` | 首个 reset 暂停在 close，第二个 reset 竞争生命周期锁 | 断言最终只剩当前 alias、旧 alias 已消失且最终 close 清空 registry，命中已复现的替换所有权问题 |
| `test_finalizer_closes_only_its_alias_without_retaining_owner_or_releasing_collection` | owner 被回收及显式关闭后再次 GC | weakref 证明 owner 真的消失；`_collection_loaded=True` 仍无 release_collection；closed 列表证明每次登记只清理一次 |
| `test_uncached_retrieval_survives_real_health_lifecycle` 的两个参数 | public/admin health 临时 manager 关闭后，长期 manager 再次查同一 SDK registry | 替换了默认 fake_retriever；薄 retriever 每次实际调用 `retained.client.query()`，health handler 的 finally/close 保持真实。虽替换 `health_check` 的昂贵探测内容，连接所有权失效链没有被 mock 掉 |
| `test_dense_route_releases_temporary_connection_owners` | 真实 `/dense` 路由的短命 manager 连续请求 | search 替身仍访问真实 manager.client；断言两次不同 alias 和 gc 后 registry 为空，直接防止 v3 修订前的顺序泄漏 |

这些用例能够证明本次所有权缺陷，不以模型推理或数据库内容模拟作为部署实测成绩。E2E 两次查询均经过 registry，因而没有旧结果缓存掩盖失效的问题；它不覆盖真实 Milvus 网络/collection 查询语义，后者由主任务实机顺序复核承担。

### Independent Test Result

```bash
cd /home/outsiderzz/Projects/PHM-integration/RAG
EMBEDDING_DEVICE=cpu RERANKER_DEVICE=cpu uv run --frozen --no-sync pytest \
  tests/unit/test_milvus_connection_ownership.py \
  tests/e2e/test_milvus_health_ownership.py -q
```

独立执行结果：**7 passed in 4.45s**。输出保存在 `/tmp/rag-phm-research/milvus-ownership-defender-green.log`；主任务先前提供的 `/tmp/rag-phm-research/milvus-ownership-green.log` 为 7 passed in 5.60s。

已核对红阶段日志：`milvus-ownership-red.log` 有 5 failed，包含探针关闭后第二次检索因 registry alias 消失失败；`milvus-finalizer-red.log` 有 2 failed。并发红测先失败于没有观察到生命周期锁竞争，但日志同时显示两次构造，设计阶段独立调度实验也证明了资源覆盖。finalizer 红测与 `/dense` 红测分别暴露回收未 close 和仍复用默认 alias；绿色阶段继续断言 registry 归零。因此这些日志可作为本次红绿链的证据，不能被概括成真实 SDK 压力测试。

### Remaining High Requirements

| Finding | Current implementation state | Required before closure |
|---|---|---|
| F-01 | 生命周期锁与永久并发/重连回归已通过本次审查 | 在 tracking 记录实际修复 commit、测试命令/结果及永久测试路径；不得用设计准入替代提交证据 |
| F-02 | 原 health → 未缓存检索故障的两个 E2E 已补齐；不可用故障注入仍缺 | 增加永久无 GPU 用例：SDK 连接/查询不可用时 public/admin health 明确降级，真实检索降级保留安全结果和未知 relevance 分数，不将不可用计为可信 0。现有两个健康用例把 health 固定返回成功，不能承担此项；`test_both_primary_channels_disabled_is_safe_and_not_scored_zero` 只覆盖显式关闭通道，也不替代连接故障 |
| F-03 | 临时 owner finalizer 与真实 `/dense` 回收回归已通过本次审查 | 同样补齐 tracking/修复提交；实机确认新 query 的检索连接持续可用，保留临时清理不卸载共享 collection 的限制 |

没有新增 Critical finding。F-02 是原已接受 High 的未完成验证要求，不是新发现的功能错误；当前可以继续真实服务验证，但本报告不批准关闭该项或省略永久故障注入测试。实施审查期间未运行 GPU 推理、未修改业务代码或上述测试文件。

## V3 Failure and Real-Service Supplement

**Date**: 2026-09-12
**Conclusion**: 上节 F-02 的故障注入缺口已补齐，本次限定的 Milvus ownership 实现通过准入；没有仍未满足的 Critical/High 代码或永久回归要求。所有 finding 的 `accepted` 裁决保持不变，状态关闭仍由 tracking 记录真实修复 commit、执行结果和回归路径后完成。

- `tests/e2e/test_milvus_health_ownership.py:90`–`:135` 增加 public/admin 两个参数：真实 manager 的 SDK 构造失败，真实 health 返回 degraded，真实 HybridRetriever 无证据且 execution.degraded，HTTP 空 envelope 经组件工具归一化后为 `empty_or_unavailable`、`score is None`。同时断言失败尝试各用独立 alias，无残留 client/finalizer。这组测试触及原要求的不可用路径，未用固定健康结果代替失败。
- defender 独立执行当前四个单元、五个 Milvus E2E，并连同组件配置、headless、工具 E2E 运行：`EMBEDDING_DEVICE=cpu RERANKER_DEVICE=cpu uv run --frozen --no-sync pytest tests/unit/test_milvus_connection_ownership.py tests/e2e/test_milvus_health_ownership.py tests/unit/test_phm_component.py tests/e2e/test_phm_component_e2e.py tests/e2e/test_phm_tool_execution.py -q`，为 **27 passed, 1 skipped in 3.50s**，日志 `/tmp/rag-phm-research/component-milvus-defender-current.log`。唯一 skip 为 PATH 缺 Node 的组件工具用例，与 Milvus 无关；随后使用固定 Node 24 路径单独执行工具用例为 **1 passed in 2.09s**。主任务提供的 `milvus-ownership-complete-green.log` 为 15 passed in 3.82s，作为独立于本次运行的补充证据。
- 已阅读主任务实机记录 `/tmp/rag-phm-research/milvus-real-ownership-v3.json`：对 `/health` 与 `/api/admin/health` 各执行探针前、探针后不同 query 和 dense 新 query，均返回 total=1 的合成手册证据；探针状态 healthy。记录中的 query 不相同，排除了以同一旧 query 缓存冒充修复的原问题。此为主任务运行、defender 核验的真实证据，不声称本 defender 执行了 GPU 或真实 Milvus 测试。

SDK 构造/检索失败的安全降级已测试；任意 SDK close 自身无法释放连接的内部故障、强制关闭任意在途查询，以及共享 collection 的一般 load/release 语义仍不在本缺陷修复承诺内。没有因假设性的 SDK 清理故障扩大实现边界。
