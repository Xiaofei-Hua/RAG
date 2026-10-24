# Defender Report — feedback-answer-correction

**Review target**: `review/critic.md`（F-01–F-06）及 `design.md` v2
**Review date**: 2026-10-15
**Method**: 独立读取设计和现有代码后，再逐条核验 critic；未实施业务代码、未运行实现测试。

## Decision Table

| Finding | Severity | Decision | Evidence and rationale | Design amendment |
|---------|----------|----------|------------------------|------------------|
| F-01 | High | accepted | v1 删除标点会折叠小数与运算符身份；empty 的独立证据放行使后果可触发，保留语义字符和完整版本 token 为低成本修复 | v2 Normative，line 58/70 |
| F-02 | High | accepted | 提示词无法保证展示冲突；混合 kept-set 一律确定性提示，正确答案子串不作一致性证明 | v2 Normative，line 64/72 |
| F-03 | High | accepted | `agent/skills/retrieve/skill.py:316-319,533-565` 将新增证据送入可选评分；过滤、均分及序列化必须识别人工来源 | v2 Normative，line 62 |
| F-04 | High | accepted | `agent/guardrails/pii.py:146-155` 把不同同类 PII 替换为相同标记；标记不得充当 exact 身份 | v2 Normative，line 58 |
| F-05 | High | accepted | `tests/conftest.py:95-96` 的路径隔离非 autouse；默认热路径新依赖会影响直接构建 workflow 的单测 | v2 Normative，line 62 |
| F-06 | Medium | accepted | v1 的 key 未区分动作；submit/publish namespace、当前状态返回及 CAS 审核可避免阻断发布或重启旧修订 | v2 Normative，line 70 |

## Detailed Reasoning

### F-01

- Step 1 — Fact: 真。v1 `design.md:21` 删除标点，`design.md:25` 允许 exact 解除 empty；`core/retrieval/corrective.py:42-43` 的 empty 本身没有其它身份保护。
- Step 2 — Trigger: “数值1.2如何处理”与“数值12如何处理”的键会相同，前者的人工审核不能证明后者适用。
- Step 3 — Cost: High 影响，保守规范化与标识符回归的修复成本低，必须接受。
- Step 4 — Scope: 属于本功能匹配及独立证据边界。
- Step 5 — Alternative: 无需放宽身份的替代方案；v2 保留运算符、小数及版本分隔符，完整 token 匹配，并拒绝数字/标识差异。
- Decision: accepted；必须固化 `1.2/12`、`A+B/AB`、`<=/>=`、`v1/v10`、`1.2/1.20` 回归。

### F-02

- Step 1 — Fact: 真。v1 `design.md:23-25` 只有生成提示词；`core/retrieval/evidence.py:293-327` 已有实际 kept-set 可作为确定性判断来源。
- Step 2 — Trigger: fake LLM 省略冲突提示即可触发。v2 最初提出的子串免提示仍可被“旧规则30天，现改为60天”触发漏报。
- Step 3 — Cost: High 影响，对混合 kept-set 加固定保守提示成本低，必须接受。
- Step 4 — Scope: 属于 REQ-006 的必现展示与来源契约。
- Step 5 — Alternative: 最终 kept-set 同时有人工与文档时一律显示“可能存在差异”提示；此提示不声称存在已证实的自然语言矛盾。预算移除任一类后同步移除混合提示。提示在输出护栏前加入，结构化 conflict 继续拒答。
- Decision: accepted；已复核 `design.md:64/72` 移除子串免提示条件，并明确混合 kept-set 一律提示。

### F-03

- Step 1 — Fact: 真。`agent/skills/retrieve/skill.py:533-565` 将整批传给 per-doc scoring；`core/retrieval/evidence.py:112-125` 优先把 grade/rerank 数值变成来源概率。
- Step 2 — Trigger: 打开 PER_DOC_SCORING_ENABLED 并令 judge 对纠错返回 relevant=true，入口 score=None 仍可能在下游变为 grade_score。
- Step 3 — Cost: High 影响，稳定类型标记和排除评分的成本低到中等，必须接受。
- Step 4 — Scope: 属于新增人工证据端到端语义，不是既有文档分数重构。
- Step 5 — Alternative: 人工类型不参加文档评分、rerank 筛选与均分；仅决定是否按审核/匹配契约保留。整体 Grade 可路由生成但不能制造文档概率；输出护栏始终必经。v2 已明示 None 与 MCP provenance 保留。
- Decision: accepted；要求“仅纠错评分 None”“加入纠错前后文档均分一致”及 sync/async 回归。

### F-04

- Step 1 — Fact: 真。`agent/guardrails/pii.py:146-155` 的替换标记只保留 kind，无法区分 alice 与 bob。
- Step 2 — Trigger: 同句式两个邮箱或手机号脱敏后键相同；在 exact 放行路径有错误主体泛化风险。
- Step 3 — Cost: High 影响，拒绝含 PII 适用问题进入自动匹配成本低，必须接受。
- Step 4 — Scope: 属于保存脱敏和匹配身份组合边界。
- Step 5 — Alternative: v2 拒绝发生 PII 脱敏的查询及含脱敏标记的适用问题；管理员需独立填写无主体依赖的通用适用问题。无需新增密钥、身份摘要或用户系统。
- Decision: accepted；历史、API 与持久化仍须脱敏，不能仅禁用检索而保留原 PII。

### F-05

- Step 1 — Fact: 真。`tests/conftest.py:58-87` 为 autouse 收尾，但 `:95-96` 的 tmp_data_dir 需显式请求；收尾不等于读写隔离。
- Step 2 — Trigger: 既有单测直接实例化 RetrievalWorkflow，新默认纠错读取会构造 SQLite 单例并读真实目录。
- Step 3 — Cost: High 影响，新模块路径的 autouse 重定向和 reset 成本低，必须接受。
- Step 4 — Scope: 属于新默认热路径依赖的测试密封性，不能仅给新 API 测试加 fixture。
- Step 5 — Alternative: v2 对所有 pytest 重定向纠错模块路径并重置单例；浏览器子进程单独重定向。不开全局禁用开关掩盖功能行为。
- Decision: accepted；回归需不请求 client/tmp_data_dir，并在测试结束关闭连接。

### F-06

- Step 1 — Fact: 真。v1 `design.md:13` 只列内容与关联，未列动作/领域/范围的稳定序列化。
- Step 2 — Trigger: pending 内容向 publish 重试可能被当成已完成的 pending；编辑/停用后重放也可能复活旧内容。
- Step 3 — Cost: Medium 冷路径影响，补定义成本低。
- Step 4 — Scope: 属于 REQ-002/003/008。
- Step 5 — Alternative: submitted/published 动作 namespace，key 纳入 profile/scope/version 和标准化的提交内容/消息关联；重试返回同 ID 当前 revision/status，审核走同 ID 的 CAS，旧 POST 不复活 disabled。
- Decision: accepted；动作独立幂等允许公开提交与管理员发布形成不同记录，同键 active 替换仍须事务化。

## Independent Boundary Checks

| Boundary | Evidence | Required resolution |
|----------|----------|---------------------|
| 原问题与批次预算 | `agent/skills/retrieve/skill.py:111-137,780-804` 的工具 query 可与用户问题不同且一批多次调用 | v2 line 60：内部 workflow 不选纠错，最终合并后仅用 context.question 选择一次；缩窄/不一致范围跳过 |
| 证据截断与 provenance | `core/retrieval/evidence.py:117-122,201-213` 强制4000字符上限；MCP allowlist 为 `:18-47` | v2 line 62：渲染完整超限整条跳过，加入 correction metadata allowlist |
| 自动 FACT 复活 | `agent/memory/lifecycle.py:13-27` 与 `agent/memory/extractor.py:27-36` 会抽取生成答案为无范围 FACT | v2 line 68：最终 generation_evidence 使用纠错时跳过 FACT 抽取；停用后新请求永久回归 |
| 文档被预算挤出 | `core/retrieval/evidence.py:301-310` 可跳过整条文档 | v2 line 64：先保留原始文档；near 不能在全部文档丢失后独立生成 |

## Out-of-Scope Findings

无本轮发现被判为范围外。未新增 issue 或调用外部系统。

## Honest Limits and Gate

- 本报告裁决设计，不能作为实现测试通过或 findings closed 的证据。tracking 必须继续保留实现、验证与永久回归的待办。
- 已再次独立读取 `design.md:64/72`，确认子串免提示条件移除。本轮 Critical/High 的设计修订门禁满足，可以开始编码；实现、验证测试及永久回归闭环仍待后续审查，不标为 closed。
- SQLite 热路径锁等待预算应在实现中有上界并故障降级；候选上限不限制写入数量。本期沿用共享管理员 key，无法识别具体管理员个体。
- 语义相似采用字符规则，只作有文档支持时的参考；不承诺自动证明任意自然语言的一致性或矛盾。
