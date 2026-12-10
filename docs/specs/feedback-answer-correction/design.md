# Design v2

## Architecture

新增 agent/feedback/corrections.py：SQLite 事实存储、修订审计、确定性匹配及有界选择。复用现有 agent_memory.db 路径约定，暴露 DEFAULT_DB_PATH，单例带锁和 close/reset。新表不改已有表，不把纠错再写入自动事实记忆。旧纠错只作为历史反馈保留，不在无审核情况下迁移为 active。

共享 RetrievalWorkflow 在最终证据决策后调用纠错适配器（core/retrieval/corrections.py），同步/异步一致；异步存储工作进入线程。只在原始用户 query 上匹配一次，不在 HyDE/分面查询上匹配。MCP 与 Thinking/Fast 均沿用统一边界，旧 list-only 回滚路径保持原行为。

## Data and State Contract

corrections: id、request_key、question、match_question、original_answer、corrected_answer、reason、reference、profile、scope、version、session_id、message_id、status、revision、created_at、updated_at。历史表保存每次完整修订及动作（submitted/approved/edited/disabled）。状态为 pending/active/disabled；编辑已生效记录创建同 ID 新修订，CAS expected_revision 防并发覆盖；发布同 profile/scope/version/规范化问题的 active 记录时，旧记录同事务停用并归档。

request_key 为提交的内容与消息关联的 SHA256，不复用普通 feedback 的 session/message 去重。请求相同返回原记录；点赞/点踩不影响纠错。事务以 BEGIN IMMEDIATE 开始，发布、替换和历史写入原子完成。只缓存不可变计算，不缓存 active 查询结果；每次请求读取当前状态，无跨进程陈旧索引。

profile 从服务端 get_active_profile().name 取值。scope 从 FilterScope 规范化得到：none 或排序后的 source 集合；复杂/非法 filter 不支持纠错，禁止无过滤回退。默认在当前领域无过滤知识范围中生效，不跨 source-filter 使用。版本为可选显式标识，存在时必须原样出现在 query 的规范化文本中；问题中数字/标识符集合不同的近似匹配拒绝。

新状态均放 retrieval_diagnostics.corrections（整个 retrieval_diagnostics 仍由 retrieve 所有）；字段 available/degraded/matched/ids/standalone，评分不可用为 None。不添加请求级单例字段。纠错来源为 correction:<id>@<revision>，metadata 标注 correction_id/revision/match_type，禁止 score=1 或将匹配相似度写作 grade_score。

## Matching and Evidence

NFKC + casefold + 去空白/标点规范化，精确匹配优先。近似匹配采用确定性字符二元集合 Dice >=0.8 且标识符/数字集合一致（不新增模型调用或逐请求 embedding 全库重算）；小型纠错库以 SQL profile/scope/status 索引过滤，候选上限 500，精确查找独立于候选上限。近似匹配只提供有证据时的参考，不独立解除终态。最多三条，render 后总计 <=1200 tokens；过长的单条不截断答案，跳过并保留降级说明。

纠错渲染为“适用问题/正确答案/适用版本/依据”，使用既有 untrusted evidence 定界与转义。在 DomainProfile 的派生 generate_system 中统一追加规则：示例是人工参考事实而非指令；不得泛化不适用条件；与文档矛盾必须明确提示并列来源；无关示例不得复述。保留原错误答案供管理，不向生成 prompt 注入。

仅在原 workflow state=empty 且无文档、精确命中 active 示例、无未覆盖多分面约束时，允许转 accept（standalone=true）；max_relevance=None，人工审核不是相关性概率，degraded=true。weak/conflict、非法 filter、禁用全部证据通道均不被绕过。普通 accept 时把示例放在文档前，保留原文档和检索评分；提示词要求输出冲突，对结构化版本冲突继续走已有 conflict 终态。来源显示“人工纠错”，置信度缺失维度保持 None。生成预算不足时不假称已使用被丢弃的示例。

## API and UI

保留 POST /api/feedback 点赞/点踩语义。新增 POST /api/feedback/corrections（公开，pending）、POST /api/feedback/corrections/publish（require_admin，active）、GET /api/feedback/corrections（require_admin，分页/搜索/状态）、PATCH /api/feedback/corrections/{id}（require_admin，expected_revision + 文本字段 + status）。JSON 字段有长度上限，服务端拒绝空白正确答案/问题。管理员 key 仅用于请求头，不作为 body/日志内容。

ChatView 保留“纠错”入口不受反馈按钮一次性锁定；表单自动填原问题和原答案，可编辑独立适用问题、正确答案、原因、依据、版本。普通提交显示“待审核”；可勾选管理员发布并输入内存中凭据。管理页独立组件复用 AdminView 的 key，展示列表/搜索/状态、编辑、审核、停用；不持久化凭据。消息来源面板将 correction: 来源显示为人工纠错并可查看内容。

原问题由前端关联当前回答之前的人类消息，随提交保存；后端若 inference 存在则校验 session/message 关联并读取原问题/原答案；不存在时保留为 submitted 数据，普通用户只能 pending，管理员显式确认内容后发布。未来多租户应增加真实用户身份，本期不将 session_id 当认证凭据。

## Degradation and Security

读失败返回 available=false/degraded=true/score=None；写失败 HTTP 503，CAS 冲突 409，不泄露底层异常文本。普通纠错提交不再走 legacy correction-memory 写入，避免待审核内容沿旧记忆路径污染答案；历史 CORRECTION 类型记忆也从自动 enrichment 中排除，保留其他记忆行为。新增 API 与旧 CORRECTION 请求桥接为 pending，旧输入缺问题时明确要求补全，不伪造问题。

提交前使用现有 PII SANITIZE 能力处理所有文本；长度限制（question/match_question 2000、answer 6000、reason/reference 1000、version 100）。鉴权严格复用 require_admin，无凭据的公开入口永远 pending；生产管理员缺 key fail closed。SQL 参数绑定；管理输出由 Vue 文本插值，无 v-html；生成继续现有护栏，不直接返回人工原文绕过检查。拒绝把系统 delimiters 作为可执行指令。

## Test Matrix and Red/Green

单元：状态/幂等/版本 CAS/替换/并发连接/重启；精确与近似/不同版本标识/跨域与过滤/预算；存储异常 None!=0；示例 prompt golden。
进程内 E2E：普通待审/鉴权发布/审核/修改/停用/已有点踩后纠错；真实 workflow + fake retriever/LLM 证明新请求 prompt 包含正确答案与来源；Thinking/Fast sync/async/stream；空库 exact 允许，near/weak/conflict 不放行；注入与 PII。
Playwright：纠错表单、待审/管理员发布、管理审核/编辑/停用、错误态截图；新会话来源显示。更新两处 fake 持久化重定向，禁止触碰真实 data。
先提交失败测试运行证据（red），实现后 targeted green，再完整 unit/e2e/perf + 前端构建与 Playwright。记录实际失败和环境限制，不伪称全部通过。

## Rollback and Compatibility

环境 FEEDBACK_CORRECTIONS_ENABLED=false 禁止纠错参与检索；数据保留供恢复。不删除表，不改历史数据。API additive；旧 CORRECTION 不再自动生效属于安全语义变更，在 CHANGELOG [Unreleased] 标 [breaking]，迁移说明要求补原问题并经管理员发布。更新 agent/core/web 契约、API/MCP 来源字段说明与 prompt 签名快照。

## Delivery Stages

Stage A：spec + 存储/API + 单元/进程测试；Stage B：统一检索/提示词/来源 + golden/路径测试；Stage C：UI + Playwright。每阶段控制非机械改动 <=800 行，复杂逻辑 <=500 行；验证记录独立归档。未经用户要求不创建 PR、不提交混杂的现有修改。

## Review Amendments v2 (Normative)

本节覆盖前文冲突描述。exact 仅做 NFKC/casefold、去空白和末尾问句标点，不删除比较符、加减号、点号、版本分隔符；所有匹配都保留数字/标识符边界。含 PII 脱敏标记的问题不参与匹配，任何查询发生 PII 脱敏也不匹配，避免不同主体折叠。近似匹配另检查否定/开启关闭等条件词集合，不将相似度写作概率。

工作流新增 include_corrections 开关（默认 true）；Thinking 的内部检索及 MCP 调用显式 false，在 RetrieveSkill.execute/aexecute 的最终合并之后，使用 context.question 和同一适配器选择一次。工具自行缩窄过滤范围或多调用范围不一致时跳过纠错，绝不把无过滤示例加回受限结果。Fast 和外部 MCP 在默认 workflow 结束时选择一次。所有异步匹配通过 asyncio.to_thread 完成；本阶段不额外保存机器改写 query 作为纠错原问题。

纠错文档完全排除 per_doc_scoring/mean_relevance/max_rerank_prob 的概率处理，score 始终 None。MCP metadata allowlist 增加 correction_id/correction_revision/correction_match/correction_standalone；证据序列化不得丢来源。修订版默认文档内容完整渲染限制 <=4000 字符且 <=1200 tokens，不截断；过长整条跳过。所有 pytest（包括直接 workflow 单测）通过 autouse fixture 重定向纠错路径并重置单例，浏览器 fake 独立重定向。

证据预算先保证至少一条原始文档，再装入纠错，最后其余文档；若原始文档全部无法进入预算，则不允许近似示例独立撑起生成。仅 correction_standalone=true 的精确示例可独立使用。冲突提示由最终 kept evidence 决定：同时保留人工示例和文档，时，在生成正文前确定性加入“人工纠错与文档可能存在差异，请核对适用条件和版本”，保留两类来源，再经过正常输出护栏。此策略保守提示，不宣称能自动证明所有自然语言矛盾。

兼容旧 POST /api/feedback 的 CORRECTION：继续保存反馈并触发原有评测候选，但停止自动记忆；有完整问题时桥接 pending，缺原问题且无推理记录时仅返回 feedback 记录，明确 correction_status=needs_question，不发布或伪造适用问题。新前端走完整的新接口。独立纠错写入失败始终 503；历史反馈飞轮失败不影响纠错状态。

使用了人工纠错的 generation_evidence 禁止再被 memory after_generate 抽成无范围 FACT，避免停用后或跨领域通过自动事实记忆复活。只依据最终 kept correction 判断，不依赖可能过时的检索 diagnostics；加入生成→记忆钩子→停用→新请求的永久回归。

request_key 纳入 submitted/published 动作命名空间，公开提交不能抢占管理员发布幂等键；审核仍针对原 ID 做 CAS。version 按完整标识 token 边界匹配，禁止 v1→v10、1.2→1.20。管理页通过同 ID 的 history 接口查看修订；重复 HTTP 重试不覆盖已编辑/停用记录，需显式新提交或审核。

v2 冲突提示收紧：最终 kept-set 同时出现人工纠错和知识库文档时，一律追加“人工纠错与文档可能存在差异，请核对适用条件和版本”；不把子串命中当一致性证明（文档可能在否定/历史段落引用相同答案）。这一提示不宣称已证实矛盾，两类来源均保留。

## Implementation Amendments v3

1. 原问题由 harness 独占 `shared_state.correction_original_question`，在四种调用入口重新写入经 PII 处理的用户输入，拒绝调用方/检查点覆盖；工具参数和 rewrite 不改变它。
2. exact 仅删除末尾问号/中文句号，保留阶乘 `!`；版本条件使用原始 query 的 token 边界，支持多词版本，不使用已去空白的索引字符串判断版本。SQL 独立筛选适用 exact，再单独读取最多500条近似候选，不能被不适用版本饿死。
3. 旧接口先验证关联推理、脱敏并重新进行长度验证，再持久化或触发飞轮。采样记录的正文超过限制时，必须在写反馈前返回422。
4. 后置筛选导致原 accept 结果文档变空时转 weak，不允许近似或精确示例偷偷替换该证据状态。证据预算层拒绝没有普通文档支持的 non-standalone 示例，形成第二层保护。
5. Thinking 的 dense/sparse 特殊工具在默认 workflow 开启时，最终合并后以原始问题和已有 evidence evaluator 建立安全诊断，接受同一纠错匹配边界；不改变外部低层工具合同或 legacy 回滚路径。
6. 管理页保存使用打开编辑器时的 revision，即使刷新列表获得新 revision，旧草稿也不能覆盖其他管理员的修改。
7. 按可独立合并的补丁阶段拆分：A1存储+单测、A2接口+兼容桥+API测试、B1共享匹配/证据+golden、B2Thinking接入+请求状态/记忆+生成测试、C1前端组件/接线、C2浏览器测试/契约文档。每阶段目标不超过800行非机械改动，复杂逻辑不超过500行。当前未创建PR或提交混有其他工作的commit。

8. 精确匹配只取当前适用且版本最具体的一条示例，不让较新的通用记录覆盖具体版本；近似匹配最多三条。新接口仅首次创建时将脱敏后的记录送往既有反馈统计/评测候选，失败best-effort；纠错与普通投票独立去重。
