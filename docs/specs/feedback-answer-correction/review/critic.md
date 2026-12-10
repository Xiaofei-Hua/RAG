# Critic Report — feedback-answer-correction

**Review target**: `docs/specs/feedback-answer-correction/design.md` v1（54 行版本）及 v2 Normative Amendments、`requirements.md`
**Review mode**: 完整 critic + STRIDE
**Review date**: 2026-10-15

## Summary

- 初审：Critical 0 / High 5 / Medium 1 / Low 0。
- v2复审：未处理的设计级 Critical 0 / High 0；实现验证仍需完成。
- 编码门禁：可按v2进入红绿测试和实现；下列发现保留历史定位，不代表v2仍有同样的设计缺口。
- 实现交付门禁：仍须tracking记录修复、验证、永久回归，不把设计修订等同测试通过。
- Low: 0
- 结论：v2已补齐初审High项的设计约束，本报告不代表实现已经满足这些约束。

## V2 Disposition

| Finding | Normative amendment | Design result | Implementation regression |
|---|---|---|---|
| F-01 | exact保留比较符/加减号/点号/版本分隔符，数字标识符边界，version完整token | 设计已处理 | 相邻数字/运算符/版本不命中 |
| F-02 | 最终kept-set确定性前置冲突提示，保留双方来源并经过输出护栏 | 设计已处理 | fake LLM省略冲突仍有提示，移出预算后不假称引用 |
| F-03 | correction排除per-doc/均分/max-rerank概率处理，score=None | 设计已处理 | 开启评分且judge=true仍不形成纠错概率 |
| F-04 | 含PII占位符或查询发生PII脱敏均不自动匹配 | 设计已处理 | 不同主体不共享exact，安全失效而非身份折叠 |
| F-05 | 所有pytest autouse路径重定向/reset，浏览器独立重定向 | 设计已处理 | 直接workflow测试不访问真实data |
| F-06 | submitted/published动作namespace、审核原ID CAS、旧重试不覆盖编辑/停用 | 已有可行契约 | 稳定序列化应同时纳入profile/scope/version；补跨scope/profile和retry用例 |

v2还补充了Thinking最终合并后使用原始question只匹配一次、混合工具scope收紧时跳过、异步to_thread、证据allowlist与人工内容禁止再次抽为无范围FACT，能够消除初审之外可预见的状态串扰及停用复活旁路。以上判断仅基于设计文字，所有历史finding的`open`状态保留到tracking完成实现验证后统一闭环。

## Findings

### F-01 — Exact normalization collapses semantically distinct questions

- **id**: F-01
- **severity**: High；critic §2 High(a)：精确匹配的边界路径未闭合，且触及 core §3 的证据安全终态。
- **location**: `docs/specs/feedback-answer-correction/design.md:15-25`；REQ-004/005，`core/AGENTS.md` §3 Shared RetrievalWorkflow。
- **symptom**: issue (blocking, must-fix)：发布“数值 1.2 如何处理”的纠错后，在空库询问“数值 12 如何处理”；去标点后的规范化键相同。类似地 `A+B`/`AB`、`x<=5`/`x>=5` 会失去运算符差别。数字/标识符集合检查目前只约束 near，exact 可解除 empty。
- **impact**: 人工答案被应用到不同的条件并被当成独立证据；保留 None 评分不能补救错误的适用性。
- **root_cause**: 匹配身份把语义标点当排版标点删除，且 exact 缺独立的身份约束。
- **recommendation**: 在 design:15/21 定义保守 exact：NFKC/casefold/仅折叠空白，保留运算符、数字小数点、连字符和版本边界；exact 与 near 均核验数字及标识符。版本标识使用完整 token 边界，禁止 `v1` 因包含于 `v10` 而通过。
- **verification**: 在 `tests/unit/` 固化 `1.2`≠`12`、`A+B`≠`AB`、`<=`≠`>=`、`v1`≠`v10`；进程内 E2E 空库错误身份保持 empty，同身份仅空白/NFKC差异仍可命中。
- **status**: open

### F-02 — Conflict display depends solely on model compliance

- **id**: F-02
- **severity**: High；critic §2 High(a)：常见 accept 路径的冲突边界未闭合；涉及生成热路径，不低于 High。
- **location**: `docs/specs/feedback-answer-correction/design.md:23-25`；REQ-006，`core/AGENTS.md` §3 生成及安全终态。
- **symptom**: issue (blocking, must-fix)：同一问题的 active 纠错写“期限 30 天”，文档写“期限 60 天”，原 workflow 为 accept；LLM 仅输出任一答案且省略冲突。现设计只有提示词要求，不保证 REQ-006 的显示行为。
- **impact**: 用户无法知道人工内容与文档不同，可能把答案误认为已被两类来源共同支持。
- **root_cause**: “必须显示”的系统契约委托给不确定生成，缺确定性保底。
- **recommendation**: 在 design:25 定义由保留证据计算冲突提示：无法确定一致时保守显示人工/文档可能冲突；以实际 generation kept-set 决定提示及两类来源，预算丢弃纠错后不得显示已引用。提示必须进入现有输出护栏路径，结构化版本 conflict 保持拒答。
- **verification**: fake LLM 故意省略冲突字样时，Thinking/Fast sync/async/stream 最终仍有提示及双方来源；预算移除纠错后来源、提示同步移除；结构化 conflict 不调用正常生成。
- **status**: open

### F-03 — Downstream scoring can reintroduce probability for correction evidence

- **id**: F-03
- **severity**: High；critic §2 High(d)：新增无分数证据的热路径，缺端到端“不可用≠0/1”的必要契约与回归。
- **location**: `docs/specs/feedback-answer-correction/design.md:17-25`；现有 `agent/skills/retrieve/skill.py:316-327`、`agent/skills/grade/per_doc_scoring.py:132-173`；REQ-007/009。
- **symptom**: issue (blocking, must-fix)：启用 per-doc scoring 后，workflow 插入的 correction Document 也进入 LLM binary grading；仅此信号 relevant=true 会融合为 grade_score=1，随后计入 retrieval 平均相关性。入口禁止写 score=1 不能阻止消费者补值。
- **impact**: standalone 人工审核被转换成概率分数并污染置信度，或被不相关的文档筛选删除，破坏空库纠错的可用性。
- **root_cause**: 设计没有为消费者定义 correction 类型的评分和保留策略。
- **recommendation**: 在 design:17/25 明确 correction evidence 的稳定类型标记；per_doc_scoring、rerank筛选、检索均分、Grade路由和Fast置信度均识别此类型，不把人工审核转成文档概率，不由缺值补0/1；保留已有文档评分语义。同步保留 evidence sanitizer 所需字段。
- **verification**: 开启 per-doc scoring，fake judge 返回 relevant=true；仅 correction 的链路相关性/grade概率保持 None，混合链路的文档均分与加入纠错前一致；关闭评分与同步/异步的证据保留一致。
- **status**: open

### F-04 — PII sanitization leaves match identity ambiguous

- **id**: F-04
- **severity**: High；critic §2 High(a)：PII处理与精确匹配组合后的身份边界未闭合；没有声称设计必然下发原始PII，因此不升级Critical。
- **location**: `docs/specs/feedback-answer-correction/design.md:15-25,39`；`agent/guardrails/pii.py:redact_pii`；REQ-004/005/011。
- **symptom**: issue (blocking, must-fix)：发布“alice@example.com 应用哪个设置”的纠错，保存后变成“[已脱敏:email] 应用哪个设置”。若查询也脱敏，则 bob@example.com 折叠成同一 exact；若查询不脱敏，则原问题永远不能再次 exact 命中。设计没有选择这两者之外的安全契约。
- **impact**: 不同主体的答案互相适用，或已审核纠错无法再次生效；可能通过非PII正文暴露主体相关事实。
- **root_cause**: 安全展示文本和适用性身份共用脱敏后的字符串。
- **recommendation**: 在 design:39 明确保守策略：含PII的适用问题禁止自动检索/standalone，管理员必须另写无PII且不依赖特定主体的适用问题；或使用经过威胁分析的服务端身份摘要并限制范围。不能将通用脱敏占位符作为可独立解除empty的身份。
- **verification**: 两个不同邮箱/手机号的相同句式不得共享 standalone exact；持久化/历史/API返回无原始PII；管理员改写通用适用问题后按其明确范围匹配。
- **status**: open

### F-05 — Default workflow store access expands beyond opt-in persistence fixtures

- **id**: F-05
- **severity**: High；critic §2 High(a)及热路径最低等级：新增默认查询使现有直接workflow单测失去持久化密封性。
- **location**: `docs/specs/feedback-answer-correction/design.md:5-7,45`；`tests/conftest.py:tmp_data_dir`（非autouse）；根 `AGENTS.md` §6/10，`web/AGENTS.md` §3.2。
- **symptom**: issue (blocking, must-fix)：既有单元测试直接创建 RetrievalWorkflow，不请求 tmp_data_dir。即使设计所说“两处fake重定向”已经更新，默认开启纠错读取仍会创建/读取真实 agent_memory.db；真实 active 数据可能改变测试答案。
- **impact**: 测试污染真实库、受个人数据影响、资源连接泄露；不仅是新纠错用例的隔离问题。
- **root_cause**: 原可选冷路径持久化变成默认热路径依赖，但隔离范围仍按client/tmp_data_dir调用者计算。
- **recommendation**: 在 design:45 增加全pytest作用的纠错路径重定向与lazy导入/reset契约，覆盖没有client fixture的单测；浏览器子进程保持独立重定向。禁止通过全局禁用纠错掩盖功能测试。
- **verification**: 不请求client/tmp_data_dir直接运行workflow单测，断言只打开tmp路径；测试前在假真实路径放一条active记录也不能影响结果；浏览器fake同样只访问其进程临时目录，测试结束关闭连接。
- **status**: open

### F-06 — Idempotency key omits operation and publication identity

- **id**: F-06
- **severity**: Medium；critic §2 Medium(a)：冷路径API幂等接口契约欠定义，不影响热路径降级。
- **location**: `docs/specs/feedback-answer-correction/design.md:11-15,29`；REQ-002/003/008。
- **symptom**: suggestion (blocking)：普通POST提交pending后，管理员用相同正文向publish提交；“请求相同返回原记录”若只按内容/消息key，可能返回pending而无法立即发布。不同profile/scope的同内容也不清楚是否共用key；编辑记录后重试最初请求应返回哪个修订也未定义。
- **impact**: 管理员收到成功却仍未生效，或合法不同范围提交被误去重。
- **root_cause**: key描述没有穷举profile/scope/version/操作及revision的身份语义。
- **recommendation**: 在 design:13 定义SHA输入的稳定序列化及范围；公开提交与发布的幂等边界分开，或明确publish对已有pending进行一次事务审核；旧提交重试不得重启disabled或回滚编辑，响应返回当前状态与revision。
- **verification**: pending→同正文publish变active一次；重复publish不新增修订；跨profile/scope不误去重；编辑/停用后旧POST重试不复活或回滚。
- **status**: open

## Invariant Checklist

| Invariant | Result |
|---|---|
| Stateless skills / shared_state shallow merge ownership | 通过：diagnostics仍由retrieve整键生产，请求状态不放单例 |
| Sync/async symmetry | 方向通过：异步存储进线程；实施时须显式传原query，不得新增workflow请求级字段 |
| Fail closed filtering | 通过：仅相同规范化scope；复杂/非法filter不回退无过滤；须覆盖转义source字符 |
| Empty/weak/conflict policy | 条件通过：near不放行、全禁用不绕过；exact身份见F-01/04 |
| None≠0 / safe degradation | 部分通过：读失败有安全降级；下游评分见F-03 |
| Store concurrency and cache invalidation | 方向通过：BEGIN IMMEDIATE + CAS + 无active结果缓存；补充连接锁等待预算以免默认热路径被写事务长期阻塞 |
| Judge configuration | 未新增judge；既有per-doc消费者见F-03 |
| Prompt single source / output checks | 通过：DomainProfile派生 + existing guardrails；golden已列入测试 |
| Test hermeticity | 未闭合：F-05 |

## STRIDE

| Category | Review |
|---|---|
| Spoofing | 公开接口永远pending，require_admin发布；session_id明确不作身份。未来多租户在non-goals内，无额外阻塞项 |
| Tampering | SQL参数绑定、事务/CAS、审计修订正确；普通legacy纠错不再进入memory值得保留。身份折叠见F-01/04 |
| Repudiation | 版本历史保留动作；现有共享admin key不能区分管理员个体，属于明确现有身份模型限制 |
| Information disclosure | 保存与展示PII脱敏、无v-html、key不持久化方向正确；匹配身份见F-04 |
| DoS | 近似候选500/注入1200tokens有界；建议明确SQLite read busy timeout与失败即原RAG预算，公开提交仍受现有请求限制 |
| Elevation of privilege | 公开入口不能status=active，管理严格require_admin；必须验证invalid key拒绝，不能把提交status信任为权限 |

## Positive Findings

- praise (non-blocking)：将历史CORRECTION与新的pending都隔离出自动记忆，切断“未审核先影响生成”的旁路。
- praise (non-blocking)：采用SQLite事务/CAS、发布替换同事务及无active结果缓存，使停用和编辑对下一请求可见。
- praise (non-blocking)：保留文档来源及评分、不把审核当相关性概率、near不能解除weak/conflict/empty，是正确的安全边界；F-01/03旨在使其在身份与消费者层同样成立。

## Review Limits

本轮为设计审查，未实施代码或运行测试；路径行号以v1归档时版本为准。后续tracking须分别记录设计处理与实现验证，不能把修订设计等同于测试通过。
