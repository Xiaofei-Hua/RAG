# Defender Review

## Scope and Decision

评审日期：2026-10-03。独立读取 requirements、design v1/v2、tasks，并对照现有 API、会话、文档、前端和工具生成路径。使用 `docs/specs/prompts/defender.md` 五步决策树；设计评审阶段未修改实现代码。用户已授权全部 25 项修复，无需重新确认已批准范围。

v2 已纳入下表和 Session Listing Details 的全部修订，A 组无剩余设计阻塞，可以进入实现。设计接受不等于缺陷关闭；修复、定向红绿、完整测试矩阵与独立实现复核仍须完成。不新增数据表、外部服务或默认开启的实验通道。表中位置对应审计时源码，修复后的行号以实现交付清单为准。

## Decisions

| ID | Severity | Decision | Evidence and Rationale | Design Revision |
| --- | --- | --- | --- | --- |
| DES-DEF-01 | High | accepted | `api/routers/documents.py:743`、`:482`、`:538`、`:584` 的必要索引清理吞掉异常，Milvus 成功不足以保证所有检索渠道不可见 | v2 Document lifecycle：全部适用清理确认后才删 registry；失败 503，缓存单独失效 |
| DES-DEF-02 | High | accepted | `core/memory/redis_memory.py:212`、`:249` 正常 Redis 保存不写 SQLite registry；先删 Redis registry 再遇 SQLite 失败会失去恢复定位 | v2 Session lifecycle：复用 SQLite session_meta 保留定位；两边内容确认后再删 registry |
| DES-DEF-03 | High | accepted | `core/memory/redis_memory.py:371`、`:737` 只读 SQLite；分别分页后合并无法得到准确去重 total，空返回还会掩盖故障 | v2 补充：轻量 registry 全量合并后分页；仅消息计数限定当前页；结构化 availability 与 partial 状态 |
| DES-DEF-04 | High | accepted | `agent/skills/agent/skill.py:109` 对普通最终回答强制检索；v1 tools→agent 不能完成纯 calculator 回答；生成未消费普通工具结果 | v2 Tool dispatch：tool_evidence 独立所有权，纯 tools→generate，混合检索保留终态门控与调用配对 |
| DES-DEF-05 | High | accepted | `api/routers/documents.py:259` 仅按 120 秒改 failed；允许重试时还必须排除原任务仍工作，避免同一来源并发写索引 | v2 Document lifecycle：原子 claim 与活跃任务保护，保持稳定身份，先受控并发红测 |
| DES-DEF-06 | High | accepted | `core/retrieval/workflow.py:388` 的同步兼容分支经 to_thread；只在外层 coroutine 捕获 ContextVar 仍读不到线程写入 | v2 Cache and diagnostics 已明确同 task/线程清空、调用、捕获、reset，显式回传每项 |

## Five-Step Reasoning

### DES-DEF-01

1. 事实：主索引异常和辅助索引异常当前均可被路由吞掉，最后仍删除 registry。
2. 触发：fake Milvus 删除成功、任一适用 BM25/graph/RAPTOR/visual 清理抛错时，现有实现仍返回成功；永久测试先固定此条件。
3. 成本：现有 helper 传播确认状态并在路由返回 503 即可，成本低于允许残留文档继续召回的影响。
4. 范围：直接属于 REQ-002，不扩展到存储重构。
5. 替代：不引入 tombstone 表；保留既有 registry 定位并允许幂等重试即可。接受修订。

### DES-DEF-02

1. 事实：Redis 正常时 save_exchange 在 Redis 注册后返回，SQLite 元数据可能不存在。
2. 触发：Redis 内容和 registry 先清除、SQLite 内容删除随后失败时，API 虽报告失败，列表已无法发现残余会话。
3. 成本：利用现有 session_meta 临时保留定位并调整删除顺序，成本低。
4. 范围：REQ-003 的可重试失败承诺必须包含定位。
5. 替代：不新建事务协调设施；先保留 SQLite 定位、两边内容确认、registry 最后清理。接受修订。

### DES-DEF-03

1. 事实：原列表只调用 SQLite，正常 Redis 会话缺失；现有前端列表没有检查 HTTP 成功状态。
2. 触发：两库有重叠 ID 或更新时间交错时，先分页再合并会漏项、重复或 total 错误；后端全失败返回空数组会显示“暂无会话”。
3. 成本：保留 tuple facade，增加结构化读取结果，复用现有轻量 registry，无向量或全文扫描。
4. 范围：REQ-013 与 REQ-003 的错误可见性。
5. 替代：按 session_id 合并全量轻量元数据，created_at 取最早有效值、last_active 取最新值、title 取确定性的最新非空值，以 (-last_active, session_id) 排序后分页。total 是成功来源的去重已知总数；单源失败 complete=false/degraded=true，全失败 API 503。仅当前页计算合并消息数；计数不可用用 null，不能伪造为 0。前端明确部分可用并在失败时保留先前列表。接受该最小契约。

### DES-DEF-04

1. 事实：AgentSkill 当前用检索 nudge 限制无工具最终答案；Generate 原本只消费检索证据。
2. 触发：calculator 成功回 agent 仍被强制 rag；混合调用即使计算完成也不会进入生成上下文。
3. 成本：单一普通 tools 节点加请求局部 primitive tool_evidence，成本中等，足以闭合默认工具功能。
4. 范围：REQ-006，不能只验证函数被调用而忽略最终结果。
5. 替代：v2 纯 tools→generate 合理；必须绕开旧轮 retrieval diagnostics/空库拒答但保持 untrusted/grounding/output guardrails。工具证据使用工具来源和 None 分数，不伪造检索分数；混合 weak/conflict 仍拒答。接受。

### DES-DEF-05

1. 事实：超时判断没有任务活跃证据，合法长任务也可被标 failed。
2. 触发：首个任务超过 stale 门槛仍运行，同时重传；不受保护地释放失败身份会启动第二次摄入。
3. 成本：复用 registry 原子更新与既有存储锁，增加受控并发测试，成本可控。
4. 范围：REQ-019 明确要求安全重试，不接受通过删除失败行绕开重复检查。
5. 替代：稳定来源/hash 身份、原子领取、活跃任务不回收；避免新 job 服务或新表。接受，实现中必须以测试确认竞态已闭合。

### DES-DEF-06

1. 事实：asyncio Task/线程对 ContextVar 的写入不会回传调用者，旧 retriever 兼容路径也跨线程。
2. 触发：sync-only retriever 在线程发布 execution 后，外层 wrapper 读到空值或旧值。
3. 成本：调用及诊断捕获在同一执行上下文完成，返回 documents+execution，成本低。
4. 范围：REQ-011，属于现有兼容分支。
5. 替代：v2 优先原生 with_info、兼容 wrapper 清空并 reset 的设计已充分。接受。

## Other Reviewed Boundaries

- HTTP 工具必须在发送任何请求前确认 peer；conn.sock 关闭后检查无法替代。v2 有界读取与标准 TLS 合理，默认关闭保持。
- UI 代次必须覆盖非流式 send、SSE、历史载入及每个 finally；稳定 assistant ID 避免索引复用写入新会话。Admin key 仅内存，失败响应不改变显示模式。
- 结构化原始证据与 generation kept-set 分离、父段 child 回退、MCP 白名单、缓存完整身份/深拷贝均针对已复现根因，没有采用额外默认策略。
- grounding 部分覆盖不能只增加 metadata；v2 effective_faith=None 与输出 guardrail 传播明确，保留未知不是 0。
- 评测必须检查覆盖和失败，无 baseline 非零；真实 CI readiness 无法用 hosted runner 声明本地模型代替。

## Critic Resolution

已收到并独立对照 `review/critic.md`。DCR-01 映射 DES-DEF-04、DCR-03 映射 DES-DEF-01/02、DCR-04 映射 DES-DEF-06；它们的事实与触发均有上述独立核验，接受 v2，设计无剩余阻塞。

DCR-02 裁决为 accepted（High）：事实核验是旧 Generate helper 只返回 grounding.faithfulness，Manager 只传缓存浮点，OutputGuardrail 以该浮点决定 ALLOW；覆盖信息没有消费边界。触发是已判一个支持、另一项未知仍得到 raw=1。仅增 judged/unknown 不改变最终信任，因此成本中等且影响 High，属于 REQ-014。等价替代是 v2 明确的 raw/effective 分离、assessment 缓存存在性和既有 SANITIZE/ESCALATE 传播，不新增 Action、不把未知变 0。v2 已包含该替代的完整落地契约，后续实现仍需贯穿下游 golden 验证。此裁决未把已开始的实现视为独立测试通过。

## Limitations and Follow-Up

正式关闭仍需四列证据，尚无修复 commit。真实 Redis/Milvus 故障恢复、真实模型、远端 CI 未执行，不用 mock 结果宣称已验证部署。未发现需要扩大到已批准 25 项之外的设计变更。

## A Implementation Evidence

设计放行后，本 Agent 承担 REQ-002/003/004/013/019/020。实现审查须由另一 Agent 独立完成，不能以自身 Defender 身份替代复核。跨进程上传 lease 使用部署平台 Linux 的 advisory lock，文件位置派生自 registry 的模块级可重定向 DB 路径；无新表。所有测试在 `/tmp/rag-fix-20261003-xjiustm7` 运行，未操作生产持久化。

| Layer | Evidence | Result |
| --- | --- | --- |
| Backend red | `/tmp/rag-fix-a-lifecycle-red.log` | 原始 20 项故障回归全部失败 |
| Backend green | `/tmp/rag-fix-a-lifecycle-final.log` | 新增 25 项与既有 6 项会话契约，共 31 passed |
| UI red | `/tmp/rag-fix-a-ui-red.log` | 4 项均重现旧响应/凭据/列表错误状态 |
| UI green | `/tmp/rag-fix-a-ui-green.log` | 4 passed，覆盖流/非流/历史竞争、Admin 和会话错误态 |
| Build | `npm run build` | vue-tsc + Vite 通过 |
| Lint | `uv run --frozen --no-sync --with ruff==0.6.9 ruff check`（A 文件） | 通过，未改变项目依赖 |

过程截图：隔离副本 `tests/e2e_ui/screenshots/audit-repairs/`，包含新流隔离、历史隔离、管理拒绝/成功、会话部分可用及删除失败状态。全量矩阵与远端限制由主 Agent 统一汇总。部分索引删除已经成功而其他索引失败时返回 503，保留 registry 供重试；没有宣称跨服务原子回滚。

## A Follow-Up — LIF-02

Critic 独立实现复评发现已配置 Redis 的客户端构造失败时，read_messages 只读取 SQLite，却错误声明 complete=True；列表继而把不完整历史的消息数显示为 0。主 Agent 授权在原 REQ-013 范围内修复，父文档生命周期的 LIF-01 由另一实现者负责，本节不宣称其关闭。

五步裁决：事实由 `redis_memory.py` 的配置标志与实际 shards 数量不一致证实；可触发于 from_url 抛 ValueError，真实临时 SQLite/API 的红测复现；影响为 High 的数据完整性误报，修复成本低；属于已批准的 unknown count 与 partial 契约；无需新状态模型，只保留“已配置但未读到 primary”的覆盖缺口。裁决 accepted。

`core/memory/redis_memory.py:322`、`:329`、`:366` 增加局部 primary_unavailable 标志。仅客户端构造失败保留 primary 缺口；可选 redis 包未安装导致配置关闭时仍为完整 SQLite-only。SQLite shard 始终只读取一次，保留实际可读消息，列表 message_count 为 None。

| Phase | Evidence | Result |
| --- | --- | --- |
| Red | `/tmp/rag-fix-lif02-red.log` | 3 failed / 2 passed；两个构造失败单元场景与实际列表 API 失败，缺依赖对照通过 |
| Green | `/tmp/rag-fix-lif02-green.log` | 14 passed / 16 deselected；所有本组 session 相关测试通过 |
| Static | Ruff 0.6.9 check / format --check | 本次三个 Python 文件均通过 |

永久回归为 `tests/unit/test_audit_lifecycle_repairs.py:168`（构造失败/缺依赖 × 有/无本地消息，同时断言每次操作只读一次 fallback）和 `tests/e2e/test_audit_lifecycle_api.py:47`（真实列表与历史 API 同时暴露 partial，计数为 null）。只同步所属三个文件到隔离副本，未修改父段修复文件。

Critic 独立复验同样得到 14 passed，且原始 from_url 构造故障探针现在输出 count=None、list/history 均 degraded=True；ImportError 配置关闭对照通过。独立日志为 `/tmp/rag-review-lif02-green.log` 与 `/tmp/rag-review-lif02-probe-green.log`。状态 implemented / independently verified，commit pending，不标记四列齐全的 closed。
