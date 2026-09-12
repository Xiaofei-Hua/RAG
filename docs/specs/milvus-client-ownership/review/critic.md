# Critic Report — milvus-client-ownership

**Review target**: `docs/specs/milvus-client-ownership/design.md`，首次设计版本。
**Mode**: 完整 critic，连接生命周期与并发审查。
**Date**: 2026-09-12
**Evidence**: 本工作树源码、锁定 pymilvus 2.5.18 的已安装源码、现有测试与提供的真实服务器日志；只运行无服务的确定性源码调度实验，没有连接 Milvus、加载 embedding 或执行 GPU 任务。

## Summary

- Critical: 0
- High: 2
- Medium: 0
- Low: 0
- Conclusion: 独立 alias 的根因修复方向成立；现设计还需补齐并发初始化所有权与回归测试边界，再进入红绿实现。不能只加入每次 `_connect` 的随机 alias 就判定生命周期修复完成。

## Verified Root Cause

- `api/main.py:402`–`:414` 创建临时 manager、执行 health、最后 close；详细健康接口 `api/routers/admin.py:112`–`:133` 有相同生命周期。
- `.venv/lib/python3.11/site-packages/pymilvus/milvus_client/_utils.py:24` 支持显式 alias；`:36`–`:41` 在默认 URI/auth/db 标识已存在时复用该别名。`MilvusClient.close()` 在 `milvus_client.py:898`–`:899` 直接移除该别名，没有引用计数。
- `/tmp/rag-phm-research/rag-component-server-v2.log:153`–`:165` 显示检索成功后 health manager 关闭；`:168`–`:176` 显示下一查询的 dense/sparse 均遇到 `ConnectionNotExistException`，`:193` 的旧缓存命中说明重复 query 不能作为修复正控。
- **praise (non-blocking)**: 新增 manager 独有 alias 可以隔离健康探针关闭操作；继续 close 临时 manager 比删除清理语句更符合显式生命周期契约。保留 URI、collection、embedding 指纹及错误降级是正确的最小范围。

## Findings

### F-01 — Concurrent lazy initialization loses one independently owned connection

- **label**: issue (blocking, must-fix)
- **id**: F-01
- **severity**: High。依据 critic 模板 §2 High(a)：方案对顺序关闭有效，但并发边界未闭合；随机 alias 会把目前两个 wrapper 复用的底层连接变成两个独立资源，丢失对象导致新增不可清理的连接。触及 `core/AGENTS.md` §3 混合检索连接生命周期，不低于 High。
- **location**: `docs/specs/milvus-client-ownership/design.md:9`；`documents/milvus_db.py:296`–`:300`、`:311`–`:317`、`:328`–`:344`、`:559`–`:569`；`core/retrieval/hybrid_retriever.py:1194`、`:1211`、`:1503`–`:1524`；对应 REQ-001、REQ-002 与根 `AGENTS.md` §7 的单例/并发测试纪律。
- **symptom**: 同一冷 manager 的 dense/sparse 请求分别进入线程；两者都看到 `_client is None` 并进入 SDK 构造。当前 `_connect` 没有同步保护，两次返回先后赋给同一个 `_client`。按设计每次构造不同 uuid alias，先发布的 client 会被覆盖，后续 close 只能关闭最后保留的一个，另一 alias 仍留在 SDK 全局连接表。确定性无服务实验已对未改动 `_connect` 原方法复现“两次构造、只保留一个”的调度，详见下节。
- **impact**: 冷启动或 reset 后可能泄漏连接及 gRPC channel；重连次数增加时资源积累。它与已解决的“另一个 manager 关闭我的连接”不同，但由新独立资源分配方案直接放大，属于本次所有权修复范围。
- **root_cause**: v1 只隔离不同 manager 的 alias，没有保证一个 manager 的连接分配、发布、替换和关闭为单一受控生命周期。
- **recommendation**: 在 `design.md:9` 明确 manager 级生命周期锁；初始化锁后，在 `_connect` 的锁内再次检查 `_client`，保证每个存活 manager 至多发布一条活跃连接。`close` 与 `_reset_connection` 使用同一锁保护客户端移除/替换；reset 嵌套调用 client/_connect 时采用可重入锁或明确的锁内 helper。保留现有 SDK 参数与 query 复用，不在每次检索外层加全局锁。并发 close 与同一 manager 的任意在途 query 是否支持应明确：本修复无需扩展为完整读写事务锁，但 owner 不能宣称任意关闭在途 query 安全。
- **verification**: 永久测试 `test_same_manager_concurrent_first_connect_has_one_owned_alias` 使用 Event/Barrier 与有界等待，确保两个线程尝试首连，断言构造一次、返回相同 client、close 后 registry 无本 manager 残留。增加 `test_reset_and_close_remove_only_owned_alias`，对两个 manager 执行 reset/重复 close/重新连接，断言另一 manager alias 始终存在、本 owner 旧 alias 被回收。禁止 sleep；测试只放 `tests/`。
- **status**: open

### F-02 — Default E2E fakes can hide the connection ownership regression

- **label**: issue (blocking, must-fix)
- **id**: F-02
- **severity**: High。依据 critic 模板 §2 High 的“缺必要回归测试”与 High(a)：计划写了正确 HTTP 顺序，但没有要求该顺序实际经过受影响连接边界；现有 fixture 会让未修复代码也可能通过，无法构成红绿证据。
- **location**: `docs/specs/milvus-client-ownership/design.md:17`；`tests/conftest.py:546`–`:567`；`api/main.py:400`–`:414`；`api/routers/retrieval.py:113`–`:123`；对应 REQ-001、REQ-002、REQ-003，根 `AGENTS.md` §1.1 与 `tests/AGENTS.md` §2、§4。
- **symptom**: 默认 `client` fixture 已把 `get_hybrid_retriever` 替换成固定文档 fake。若测试直接执行“retrieval → /health → 不同 query retrieval”，前后文档可以完全来自 fake，不会查询被临时 manager.close 移除的 SDK alias；即使响应有正文，也没有证明长期 manager 仍能访问数据库。
- **impact**: PR 的 E2E 可呈绿色，但本次实机故障在真实部署依然可复现；缓存或替代检索腿还可能进一步遮蔽断链。
- **root_cause**: 测试设计未限定 fake 的层级，也未要求证明修复前后执行的是同一长期 manager 和健康探针临时 manager 之间的别名冲突。
- **recommendation**: 在 `design.md:17` 明确保留真实 MilvusManager 的 `_connect`/close 与 HTTP health 生命周期，只 fake 最底层 SDK 的 alias registry/查询结果及 embedding 等昂贵依赖。覆写 client fixture 的默认 fake_retriever，使 retrieval 请求确实使用长期 manager；health 的 factory 每次创建另一个真实 manager，二者连接到同一 fake registry。覆盖 public 与 admin health 两条已有关闭路径；每次使用不同 query，并断言发生未缓存的 SDK 查询。
- **verification**: 永久参数化 E2E `test_health_probe_preserves_uncached_retrieval_connection` 在修复前必因别名被移除导致证据丢失而红，修复后返回已知证据并确认 SDK 查询调用。另注入 SDK 不可用，断言 health 明确降级、既有检索安全降级保持、不可用不会被改成可信评分 0；这里不改变既有 API envelope。记录原代码红与修复绿的同一测试命令和失败原因。
- **status**: open

## Deterministic Concurrency Evidence

使用 `uv run --frozen --no-sync python -`，以 AST 从当前 `documents/milvus_db.py` 提取未修改的 `_connect` 方法，在独立命名空间绑定 fake SDK constructor。两个线程通过 constructor 内 `Barrier(2)` 同时完成构造；manager 只含 `_client=None` 和固定无服务 config；所有等待上限为 5 秒。

实际输出：`constructed_clients=2`、`retained_clients=1`、`real_connections_opened=0`。

该实验直接证明现有方法可发生并发覆盖；“改为独立 uuid 后遗留两个独立 alias 中的一个”是基于已核对 SDK 注册/移除行为的推论，不冒充真实 SDK/GPU 压力测试。永久回归应进一步模拟 alias registry，并在补上锁后断言所有权和清理计数。

## Lifecycle and Scope Checklist

| Boundary | Review result |
|---|---|
| 不同 manager、相同 URI | 显式 uuid alias 方向成立，切断默认别名复用 |
| 健康探针关闭 | 探针不调用 `_ensure_collection_loaded`，当前 `_collection_loaded` 保持 false；原 close 的 release_collection 分支不是本次 health 复现路径 |
| 同 manager 并发首次连接 | F-01：必须保证分配/发布唯一及无孤儿 alias |
| reset、重复 close 与重连 | F-01：同 owner 的替换应回收旧 alias，不能触碰其他 owner |
| 数据文件/服务生命周期 | SDK connections.remove_connection 关闭对应 channel；Milvus Lite server manager 按已解析文件路径复用 server，未见该 remove 路径删除数据或调用 release_server。无需迁移数据库 |
| 热路径降级与评分 | v1 保持既有语义；F-02 要求故障注入证明不因修复而伪造评分或向用户抛底层连接异常 |
| E2E 与缓存 | F-02：不同 query 加实际底层调用断言，不能只检查 fake 文档或 HTTP 200 |
| 额外改动 | 不要求改 collection 生命周期、检索融合、embedding、全局 manager 架构或完整事务同步；其他问题必须另行复现后再扩展 |

## Admission Gate

补充 F-01 的生命周期同步设计和 F-02 的测试边界后，可进入红绿实现；最小修复仍集中在 MilvusManager 的连接所有权及针对性测试。两项在独立 defender 裁决、实现和永久回归完成前保持 open，不能因设计接受直接记为 closed。真实复核继续使用“已知证据 → health → 不同 query”的原复现顺序，并分别确认底层检索腿的实际返回，不以旧缓存成功代替。

## V2 Design Admission Review

**Date**: 2026-09-12
**Review target**: 更新后的 `design.md`，含 `V2 Concurrent Ownership`。
**Conclusion**: 可进入红绿实现。已核对 `design.md:13`、`:15`、`:17`，两项设计缺口已有明确处理方案；没有新增设计阻塞。本节为最新设计准入结论，取代初版 Summary 中的待修订结论。

| Finding | V2 resolution | Admission decision | Pending verification |
|---|---|---|---|
| F-01 | 实例 RLock 覆盖 client 获取/首次建立、close 清理与 `_reset_connection` 旧连接关闭/状态替换/重连；锁内 double-check，实际查询不持锁 | 生命周期所有权边界已明确，允许实施。可重入锁支持 reset/client/_connect 的嵌套，且不把查询串行化 | 同 manager 并发首访只构造一次；close 后全部自有 alias 被清理；重连创建新 alias；并发 reset 不丢失另一线程建立的新 client；另一 manager 继续可查询 |
| F-02 | 检索替换件与真实 health 临时 manager 使用同一假 SDK registry，要求在原代码上先红 | 测试将触达真实冲突边界，允许实施 | 对 public/admin health 的不同 query 序列确认发生实际假 SDK 查询；固定证据、失败原因与同一命令的红绿记录，保留 SDK 不可用的安全降级断言 |

F-01/F-02 均仍为 open：设计接受不等于代码正确或回归已通过，tracking 仍需后续实现 commit、执行结果和永久测试。评审阶段仅运行了本报告记录的无服务调度实验，未认可真实部署完成。最小边界保持为 manager 的连接所有权和对应测试，不扩展 collection 状态、检索融合或全局查询锁；owner 仍在停止活动调用后关闭 manager。

## V3 Supplement — Temporary Owners

以下是独立 defender 在 v2 后复现、主任务已纳入 v3 的新增所有权发现。本节补齐其 critic schema；并非要求在已实现 v3 之外扩大范围。

### F-03 — Temporary managers need cleanup when their owner disappears

- **label**: issue (blocking, must-fix)
- **id**: F-03
- **severity**: High。依据 critic 模板 §2 High(a)：独立 alias 取消了默认共享键的连接数上界，现有短命 manager 无显式 close 时会产生逐请求资源积累。此失效由本次新所有权方案放大，属于同一修复范围。
- **location**: v2 `design.md:9` 与 v3 `V3 Temporary Owners`；`api/routers/retrieval.py:135`–`:143`；原 `documents/milvus_db.py:311`–`:320`；对应 REQ-001、REQ-002，`core/AGENTS.md` §3 检索降级及根 `AGENTS.md` §7 回归纪律。
- **symptom**: `/api/retrieval/dense` 每个请求创建临时 manager，路由返回时没有调用 close。defender 使用实际路由、真实 manager 和假 SDK registry 顺序执行两个不同 query：默认 URI alias 在 gc 后保留一个 registry 项，独立 alias 模拟保留两个，close_calls 为 0。并发锁不能解决这一顺序路径。critic 本轮核对路由源码及 finalizer 红测日志，确认该生命周期缺口。
- **impact**: 在独立 alias 全局生效后，常规短请求可不断积累 SDK 注册连接和 channel；修复 health 冲突的同时引入资源泄漏。
- **root_cause**: “非单例、显式 close”是预期使用纪律，但现有实际调用方没有全部执行；v2 未规定 owner 不再存活时的连接回收责任。
- **recommendation**: 已由 v3 采纳：在统一 manager 边界注册 `weakref.finalize`，回调只保留 SDK client，不保留 manager；只关闭该 client 的自有 alias，不执行 release_collection。显式 close/reset 消费登记后清空，重连重新登记。无需逐处扩展业务路由或改变共享 collection 生命周期。
- **verification**: `test_finalizer_closes_only_its_alias_without_retaining_owner_or_releasing_collection` 验证 weakref owner 消失、只关闭一次、无 collection release，以及显式 close 后 gc 不重复关闭；`test_dense_route_releases_temporary_connection_owners` 通过真实 HTTP dense 路由连续不同 query，要求两个独立 alias 最终全部回收。原红证据在 `/tmp/rag-phm-research/milvus-finalizer-red.log`，本轮与主任务均已验证这两项为绿。
- **status**: open

## V3 Implementation Review

**Date**: 2026-09-12
**Review target**: 已实现的 `documents/milvus_db.py`、`tests/unit/test_milvus_connection_ownership.py`、`tests/e2e/test_milvus_health_ownership.py`，以及 v3 design/defender。
**Latest conclusion**: v3 设计准入通过；本次定向实现审查未发现新的 Critical/High 代码阻塞。F-01/F-02/F-03 的实现与七项永久回归已对应，主任务可继续实机复核和既定交付门禁。本节为最新结论，不应把此前仅批准 v2 的记录解释为可以省略 finalizer。

### Implementation Evidence

| Boundary | Inspected implementation | Verified behavior |
|---|---|---|
| 真实 SDK alias 支持 | `documents/milvus_db.py:330`–`:335` 显式传 `rag-<uuid>`；锁定 SDK `_utils.py:24` 消费 alias，`:40`–`:41` 按 alias 查注册表 | 不同 manager 获得不同底层标识；第二个 close 不移除第一个，重连换新标识 |
| 首次建立/获取 | `documents/milvus_db.py:310`–`:313`、`:326`–`:328` 在同一实例 RLock 内检查和发布 | 两线程首访仅构造一个 client；测试用有界 Event 控制竞争并核对实际保留对象 |
| close/reset | `documents/milvus_db.py:346`–`:363`、`:577`–`:585` 同锁清理；reset 的嵌套 client 获取使用 RLock | 并发 reset 不留下替换连接；close 后 registry 清空，再次获取新 alias |
| Finalizer 引用关系 | `documents/milvus_db.py:335` 注册模块级 `_close_owned_client`，参数仅为 SDK client；`:277`–`:281` 无 manager 引用 | owner weakref 变 None；回调不保活 manager，不释放 collection；显式清理消费登记后 gc 不重复关闭 |
| Health E2E | 新测试保留真实 manager 获取/关闭；薄 retriever 和真实 public/admin health 临时 owner 使用同一假 SDK registry | 两条健康接口之后，不同 query 仍访问存活的长期连接并返回已知证据；测试最终 registry 为空 |
| 临时 dense owner | 真实 `/api/retrieval/dense` 路由与 manager 生命周期，search 只替换昂贵数据处理并仍访问 `manager.client` | 连续不同 query 建立两个独立 alias；gc 后两者均清理 |

源码检查确认 finalizer 不使用绑定到 manager 的方法、闭包或 manager 参数；显式 close 保留原先 collection release 行为，而 owner 丢失的兜底回收仅调用 SDK close。未观察到强引用自身、遗漏旧 finalizer 登记或重连复用旧 alias 的实现问题。

### Validation Record

- 主任务原始所有权红测：`/tmp/rag-phm-research/milvus-ownership-red.log`，5 项失败。不同 manager 和两条 health 的失败对应默认 alias 被移除；两项并发测试在旧代码不参与生命周期锁时失败，日志同时显示重复构造/重连。
- 主任务 finalizer 红测：`/tmp/rag-phm-research/milvus-finalizer-red.log`，2 项失败，包括 owner gc 后 SDK close 未执行。
- 主任务绿测：`/tmp/rag-phm-research/milvus-ownership-green.log`，7 passed。
- Critic 独立重跑命令：`EMBEDDING_DEVICE=cpu BGE_M3_DEVICE=cpu RERANKER_DEVICE=cpu uv run --frozen --no-sync pytest tests/unit/test_milvus_connection_ownership.py tests/e2e/test_milvus_health_ownership.py -q`，结果 **7 passed in 4.05s**；日志 `/tmp/rag-phm-research/milvus-ownership-critic-green.log`。没有启动真实 Milvus 或执行 GPU 推理。
- `git diff --check -- documents/milvus_db.py` 通过。

### Remaining Validation Boundaries

- 这七项覆盖成功连接、竞争、清理及原 health 故障的回归，未包含设计原定的 SDK 构造失败/清理失败注入。当前异常路径经源码检查仍包装或吞并为既有安全语义，未发现新增评分代码；此处记录的是故障注入证据缺口，不能把七项绿测描述为已覆盖所有不可用情形。可用定向失败注入补齐 REQ-003，无需扩展检索逻辑。
- E2E 假 SDK 的连接表足以复现所有权冲突，不证明真实 Milvus 数据/collection 状态或 dense/sparse/reranker 均正常。主任务仍须按原序列取得真实健康检查后的新 query 命中证据；旧 query 缓存命中不计。
- 同一 manager 的已返回 client 在活动查询中被显式 close，仍是设计明确不支持的调用方式；该范围没有被本次锁或 finalizer 扩大。
- 当前 F-01/F-02/F-03 不标 closed。复核时 `review/tracking.md` 尚未存在，须补齐归档、真实执行证据及修复 commit 后按合并门禁关闭；本报告没有生成或推断 commit SHA。

## Failure Injection and Real Evidence Follow-up

**Date**: 2026-09-12
**Conclusion**: 原 F-02 要求的不可用/降级永久回归现已补齐，实机原复现序列也已有成功证据。未发现新的 Critical/High 代码阻塞；tracking 与 commit 归档仍由主任务完成，不在本报告推断 closed。

- 已核对 `tests/e2e/test_milvus_health_ownership.py:90`–`:135`：参数化 public/admin health，真实 MilvusManager 调用注入失败的 SDK 构造器；health 返回 degraded，真实 HybridRetriever 的执行结果为 degraded 空证据，HTTP 检索结果经工具归一化后 `retrieval_status=empty_or_unavailable` 且 `score is None`。同时断言没有残留 `_client` 或 finalizer，失败重试使用不同自有 alias。该测试没有用固定文档假装检索成功。
- `/tmp/rag-phm-research/milvus-ownership-complete-green.log` 记录总定向验证 **15 passed in 3.82s**。本次是源码与已有执行结果复核，没有重复运行 GPU 任务。
- 已阅读 `/tmp/rag-phm-research/milvus-real-ownership-v3.json`：两组分别经过 `/health` 与 `/api/admin/health`，before/after/dense 使用不同 query；两组 after hybrid 均返回合成手册的唯一证据与非空 rerank_score，dense 也返回该手册。两种 health 均 healthy。该证据可以支持“健康检查后新检索仍存活”，并且没有依赖旧 query 缓存。
- JSON 的 hybrid 返回证据不单独证明 sparse 腿每次实际命中；报告应保持此颗粒度，不能把融合结果自动表述为所有通道逐一验证。现有原错误表现为连接被 health 删除，独立 dense 成功与两类 health 后新 hybrid 成功已直接覆盖这一原复现。
