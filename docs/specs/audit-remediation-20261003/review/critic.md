# Critic Design Review — Audit Remediation 2026-10-03

**Review date**: 2026-10-03  
**Review target**: `requirements.md`、`design.md` v1，以及评审期间形成的 v2 修订。  
**Review mode**: 完整 Critic + STRIDE。依据根/agent/core/tests `AGENTS.md` 与 `docs/specs/prompts/critic.md`。  
**Scope**: 只评审已批准的 AUD-01..25，不引入研究实验或新服务。设计评审阶段未修改业务代码；放行后的限定实现验收单独记录于末尾。  
**Evidence**: 独立源码核验；必要探针在 `/tmp/rag-fix-20261003-xjiustm7` 运行 `uv run --frozen --no-sync python -`，仅 fake 模型/网络/存储，SQLite 使用内存数据库。

## Summary

| Severity | Findings against v1 |
|---|---:|
| Critical | 0 |
| High | 4 |
| Medium | 0 |
| Low | 0 |

v1 的四个阻塞项集中于修复方案的下游消费、组合路径与执行边界，不是要求扩展功能。已重新读取保存的 v2：工具最终生成路径、派生删除失败保留定位、实际 task/thread 内显式提取 diagnostics，以及 DCR-02 的 raw/effective 分数、assessment 缓存与 output guardrail Action 全文均已纳入。Critic 侧无剩余设计阻塞，可进入已批准范围的红测和实现。

设计放行与实现关闭分开记录：设计修订可以消除编码前阻塞；没有永久红绿测试、实现和修复 commit 的发现仍为 `open`，不得记为已修复。所有测试建议都是接下来实现阶段的验收，不表示本轮已跑完测试矩阵。

## Findings

### DCR-01 — Tool dispatch needs a complete final-answer path

- **id**: DCR-01
- **severity**: High — `issue (blocking, must-fix)`。Critic §2 High(a)：MCP/生成热路径的组合状态未闭合。仅能执行工具，仍不能向用户返回工具结果。
- **location**: v1 `design.md:16`，REQ-006；`agent/skills/agent/skill.py:109-151`、`:220-250`；`agent/skills/generate/skill.py:435-475`；`agent/guardrails/manager.py:99-106`。
- **symptom**: v1 指定“纯普通工具完成后回 agent”。已用真实 AgentSkill、包含 calculator 调用和已完成 ToolMessage(4) 的 SkillContext，以及恒返回 AIMessage(4) 的 fake 模型，独立运行 sync/async：最终都变成“我需要先检索相关文档才能准确回答您的问题……”的安全提示。现有无 tool_call 回答保护不区分工具已执行。同时，混合路径的普通工具结果只在 messages 中，Generate 的结构化证据路径不会消费它。
- **impact**: AUD-06 的普通工具答非所问/拒答行为会在 dispatcher 修好后继续存在；直接放开 AgentSkill 的无工具回答又会绕过只对 generate 生效的输出保护，包括 PII。
- **root_cause**: 设计只定义工具调用与 ToolMessage 配对，没有定义普通工具结果进入最终可信度/输出保护的消费契约。
- **recommendation**: 采用 v2 的最小闭合路径：tools 唯一生产 primitive `tool_evidence`，纯工具 `tools → generate`，混合 `tools → retrieve → grade → generate`，统一经过不可信证据边界与输出保护。失败产生配对错误消息但不生成“成功证据”；本轮有 rag 调用才适用 retrieval weak/conflict 拒答，普通工具成功不得放宽混合检索拒答。请求和每轮 tools 清旧值。每个检索调用独立参数/结果；request filter 是上界，source-set 做交集，空交集 filtered-empty，无法安全求交的表达式 fail closed，不能把未经完整语法校验的 raw 字符串直接拼接。top_k 受服务端预算限制。
- **verification**: 已实证 v1 返回 agent 的缺口。永久 sync/async graph 回归覆盖 calculator→生成 4、两个普通工具、两个不同查询/过滤的检索工具、普通+检索混合、普通失败、混合 weak/conflict、上轮拒答后本轮纯工具、全部 ToolMessage ID 配对，以及工具输出中的指令/PII 仍经边界与输出保护。过滤覆盖交集非空、空、缺省、无效、无法求交，任何分支不得退成无过滤。
- **status**: open
- **design_resolution**: v2 已吸收上述路径与过滤约束；设计可接受，须由测试证明实际实现闭合。

### DCR-02 — Grounding coverage must survive score extraction and cached guards

- **id**: DCR-02
- **severity**: High — `issue (blocking, must-fix)`。Critic §2 High(a) 与热路径附加约束；`core/AGENTS.md` §3 grounding/复合置信度要求降级可见，不能以结果结构变化代替下游语义修复。
- **location**: v1 `design.md:18`、`:25`、`:33`，REQ-014；`agent/skills/generate/skill.py:321-351`、`:1046-1052`；`agent/guardrails/manager.py:124-130`；`agent/guardrails/output_guardrails.py:123-166`。
- **symptom**: 模拟已按 v1 修好的 grounding 结果：`faithfulness=1.0, degraded=True, total=2, judged=1`。实际 Generate helper 仍仅取 `.faithfulness`，复合置信度在 retrieval=.5、intent=.9 时返回 `.78, degraded=False`；OutputGuardrail 复用 cached_faith=1.0 后直接 ALLOW。这是实际下游函数的受控复现，无 judge/模型调用。
- **impact**: 原 AUD-14 的“只审查部分声明却被当成完整满分支持”仍会影响用户可见置信度与输出保护；只让 GroundingResult 多字段不能闭合原问题。
- **root_cause**: coverage/degraded 在浮点 helper 与缓存接口被丢弃；缺失的 effective 分数和已检查但不完整的 assessment 未区分。
- **recommendation**: GroundingResult 保留已判子集 raw 分数；Generate 对 degraded 或 unknown>0 的结果使用 `effective_faithfulness=None`，原 `grounding_faithfulness` 键存 effective 值，现有置信度按 None 降级重分配权重。新增 generate 唯一生产的 primitive `grounding_assessment={raw_score,total,judged,unknown,coverage,degraded}`，在请求/拒答/失败清空。Manager 把 assessment 传给 OutputGuardrail；assessment 存在（包括 raw=None）代表已检查，禁止再调用 judge。部分未知且已判子集无严重不支持时使用现有 SANITIZE，附“部分声明尚未完成依据核验”的说明和完整 metadata；已判子集触发既有 escalate 阈值时保持 ESCALATE，但文案明确已判/未知数量。全部未知保留原 regex 弱策略并输出 degraded metadata，不能宣称完整 grounding。无 hard claims 且 `total=0,degraded=False,raw=1` 保持既有行为。PII 始终继续执行；不新增 Action 枚举。
- **verification**: 下游缺口已实证。永久 golden 必须贯穿 GroundingResult→Generate→shared_state→Manager→OutputGuardrail：全部支持、部分 None、部分异常、已判全部不支持+未知、全部未知、无硬声明；断言 `total=judged+unknown`，partial 的 effective=None/置信度 degraded，raw 分数不变成 0，无二次 judge，告警或升级 metadata 保留，PII 仍脱敏。另测缓存已有不完整 assessment 时不能把 cached raw=1 当完整 ALLOW。
- **status**: open
- **design_resolution**: 已复读 v2 的 Grounding Assessment Contract，raw/effective、缓存存在性与 Action 规则完整纳入；设计可接受，须按此实现并用贯穿下游的 golden 验证。

### DCR-03 — Successful primary deletion is insufficient for success

- **id**: DCR-03
- **severity**: High — `issue (blocking, must-fix)`。Critic §2 High(a)：删除失败/重试路径仍可能丢失定位；涉及数据生命周期与后续检索一致性。
- **location**: v1 `design.md:12-13`，REQ-002/003；`api/routers/documents.py:743-763`、`:482-502`；会话 metadata 删除顺序需遵守“内容确认后注销”契约。
- **symptom**: v1 只明确 Milvus 删除失败返回 503。独立故障探针调用实际 delete_document，Milvus fake 删除成功，BM25.remove_by_source 抛 ConnectionError，内存 registry 原有文档：最终仍返回 `success`、registry.get(id)=None，稀疏后端仍保留该 source。由此可知只改主删除的 except 不足以保证删除成功真实性。Graph/RAPTOR/visual helper 也有吞掉清理异常的静态结构，需先用各自 fake 故障红测确认后修复。
- **impact**: 用户收到成功却可能继续检索到该资料，且 registry 被删除使按 doc_id 重试失去入口。不是要求跨系统强事务；所需的是失败可见和幂等恢复，属于已批准的删除生命周期范围。
- **root_cause**: 成功的提交条件仅覆盖主索引，派生索引失败不可观测；定位 metadata 的移除早于所有必要内容删除确认。
- **recommendation**: 按 v2 明确：主库与适用的 BM25/graph/RAPTOR/visual 清理均确认后才能删除 registry；清理 helper 返回明确成功/失败，不吞状态；任何必要清理失败返回 503 并保留稳定定位。主库已删、后端再失败可以重试，重复删除 0 条应视为幂等成功。主索引变化即失效缓存，最后派生变化也不得留下期间重新缓存的旧结果。会话以已有 SQLite metadata 保留恢复入口，两个内容后端确认后再注销 registry。
- **verification**: 主成功/稀疏失败已实证。永久故障矩阵覆盖主失败、每个适用派生后端失败、registry 删除失败、部分成功后重试、重复清空、query 在删除步骤间重建 cache；只有确认所有必要内容删除后响应 success，失败保留入口。进程内 API 同时断言响应与存储状态，不能只查 status code。
- **status**: open
- **design_resolution**: v2 已明确适用派生索引、失败确认及会话先保留定位；设计可接受。不同可选后端的适用条件和失败红测必须在实现时固定，不能只替换 catch 文案。

### DCR-04 — Diagnostics must be captured in the actual execution context

- **id**: DCR-04
- **severity**: High — `issue (blocking, must-fix)`。Critic §2 High(a)：async/sync fallback 与请求隔离边界未闭合；涉及 shared workflow 降级可观测性。
- **location**: v1 `design.md:19`，REQ-011/017；`core/retrieval/workflow.py:379-418`，尤其 `:388-395`；`core/retrieval/hybrid_retriever.py` execution ContextVar。
- **symptom**: v1 要求 async wrapper “在同一 task 内检索并抓取 execution”，但 sync-only retriever 由 `_call_aretriever` 转入 asyncio.to_thread。探针在父 context 放 `old-parent-execution`，fake sync retriever 在线程写 `new-thread-execution` 后返回一条文档；实际 `_call_aretriever` 返回后父 wrapper 仍读到 `old-parent-execution`。仅在 async wrapper 多一次 get 不能取得线程写入，也不能排除旧状态。
- **impact**: 原 AUD-11 的空/陈旧 diagnostics 在兼容同步 retriever 时仍存在；错误归属、降级与 cache hit 可污染本次 workflow 结果。
- **root_cause**: “同一 async task”不等于实际发布 ContextVar 的线程；此外不清理旧值时，未发布 execution 的兼容实现会继承父请求残留。
- **recommendation**: 按 v2 优先使用显式 `retrieve_with_info/aretrieve_with_info`；兼容 wrapper 必须在实际 task/线程内部完成 set(None)→call→capture→finally reset，并把 docs+execution 一起返回。sync fallback 的整个 capture wrapper 放入 to_thread。聚合逐 query/facet/retry 的结果和异常，不能只取最后一个 context；需要明确 any-degraded、完整/部分 cache hit 与无 execution 的可观测语义。
- **verification**: sync fallback 陈旧捕获已实证。永久测试覆盖原生 async、sync-only、旧签名 fallback、未发布 info、异常、空文档、cache hit、facet 多任务、重试和并发不同 identity；断言无继承旧状态、失败不得报告未降级、task/thread 的 context 恢复。使用 Event/有界等待，不依赖 sleep。
- **status**: open
- **design_resolution**: v2 已写入同 task/线程内清空/调用/capture/reset 与显式接口；设计可接受，聚合字段用黄金断言固定。

## STRIDE Review

| Category | Design control and review result | Required regression |
|---|---|---|
| Spoofing | HTTP 显式 connect 后、request 前检查 actual peer，未知/禁止 fail closed；保留 hostname TLS 和预解析控制。v1 方向已闭合已复现的关闭响应检查消失问题。 | HTTP/1.0/close/keepalive/private peer/getpeername 失败均不得发送 GET；合法 public/TLS 保留 |
| Tampering | 复制缓存对象、完整后端/collection/model/head identity；工具 filter 只能缩窄 request scope；ToolMessage 按调用 ID 对应。 | warm-hit 嵌套修改、不同 identity 隔离、多检索独立参数、过滤交集/非法组合 |
| Repudiation | 删除返回真实失败并保留定位；显式逐执行 diagnostics 支持归因。DCR-03/04 修订必要。 | 失败后记录和恢复入口仍存在；诊断不引用旧请求或最后一个任意子任务 |
| Information Disclosure | SSRF 请求前校验、保留禁重定向/开关；MCP whitelist；tool evidence 属不可信输入；Admin key 内存/同源请求头。 | 私网响应无法读出，MCP 不透传任意 metadata，普通工具最终输出同样经过 PII 检查 |
| Denial of Service | HTTP 1 MiB+1 有界读取；transform 移出事件循环；top_k 有界；模型初始化单次协调。 | 大响应拒绝、并发协程仍推进、冷启动仅初始化一次；不宣称 cancel 可杀线程 |
| Elevation of Privilege | 不改 require_admin，不扩大已注册/启用工具集合；request filter 保留上界，未知工具返回安全错误。 | 无凭据失败、非 2xx 不改 UI 成功态、未授权工具不执行、tools 路径不绕过输出保护 |

## Positive Controls

- **praise (non-blocking)**：requirements 全部以 REQ→AUD 映射给出，tasks 可回指；25 项边界明确，没有把研究实验混入默认修复。
- **praise (non-blocking)**：HTTP 请求前 peer 检查、无 peer fail closed、有界 read 是本轮 SSRF 复现的正确最小切断点，不需要更换整个 HTTP 栈。
- **praise (non-blocking)**：删除失败由成功变可重试失败、评测样本/指标缺失拒绝比较、baseline 初始化显式化，避免以 0 分或静默过滤失败制造绿色门禁。
- **praise (non-blocking)**：v2 的 tools→generate 保留原 AgentSkill 直接回答保护，并为实际工具结果提供统一输出保护，优于直接绕过现有安全门。
- **praise (non-blocking)**：缓存身份不能依赖可能触发模型加载的属性、copy_context 每次独立创建、测试在隔离副本与 fake 依赖运行，这些限制具备可执行性。
- **praise (non-blocking)**：回滚不重新开放 SSRF，缺 commit 不伪造 closed，保留用户原修改，符合本次工作树条件。

## Design Gate and Implementation Handoff

四项发现对应的最小设计修订均已保存至 v2；Critic 已独立复读并确认无剩余设计阻塞。主 Agent 同时确认独立 Defender 核准 v2，因此可按用户已批准范围进入红测和实现；这不表示代码发现已关闭。

接下来每条仍必须有永久测试与红绿证据，尤其跨模块组合：只让新的 dataclass 字段、独立 dispatcher 或 wrapper 单元测试变绿不代表原用户行为闭合。本报告未执行部署、真实模型、真实后端或远端 CI。

## Implementation Verification — Evaluation Scope

以下为设计 v2 放行后，REQ-007/008/014/015/023/024 的实现者验收记录，不替代独立实现复评。DCR-02 已完成实现与限定验证，状态仍为 `open`（implemented/verified，commit pending）。其他 DCR 由相应模块负责人实现，本节不替其宣称完成。

| Requirement | Implementation | Permanent regression |
|---|---|---|
| REQ-007 | `agent/eval/runner.py` 分离原始 retrieval identity 与 generation kept-set；显式 `[]` 不退回 ToolMessage。scorer/judge 使用 kept-set 判生成、原始证据判检索；有 expected IDs 时保留确定性集合指标。 | `test_structured_retrieval_preserves_sources_and_chunk_identity`、sync/async `test_judge_receives_only_generation_kept_set` |
| REQ-008 | `history.py` 保存 case IDs、每指标覆盖与 judge 模式；失败、样本/指标缺失、不可比旧基线使比较失败；全部执行错误的平均值为 None。CLI 普通/门禁失败均非零，缺基线非零；显式初始化要求本轮成功，基线输入与输出同路径直接拒绝并保留文件。 | `test_regression_gate_rejects_incomparable_or_missing_results`、CLI 故障/初始化/路径冲突、`test_admin_history_exposes_missing_scores_and_case_coverage` |
| REQ-014 | Grounding 保留全部 claim 与 judged/unknown/coverage；部分核验 raw 分数保留、effective=None。Generate 发布 primitive assessment；Manager/OutputGuardrail 复用缓存且不二次判定，部分未知附提示、已判严重不支持保持升级、全部未知走既有弱策略，metadata 与 PII 保留。 | `audit_grounding_cases.json` 六种 golden × sync/async，贯穿 Generate→shared_state→Manager after-hook；单独 PII 组合断言 |
| REQ-015 | MemoryStore/EscalationManager 的默认路径在构造时解析模块属性，getter 因此遵从 tmp 重定向。 | 默认构造器路径单测与 escalation pending API 进程内测试 |
| REQ-023 | 两个手动工作流使用 `self-hosted/linux/rag-models`，显式模型配置与 readiness；验证实际 embedding/reranker 可用，生成模型名称存在；eval baseline 从指定成功的默认分支本工作流 artifact 取得，benchmark 对比版本库 baseline；初始化均显式选择。 | 工作流解析断言、缺 embedding 权重拒绝、reranker 降级拒绝/正常通过、CLI 可信摘要初始化与比较 |
| REQ-024 | `pyproject.toml` 中通用 default 在前、ResourceWarning error 在后；本组 SQLite 实例关闭。 | `test_resource_warning_filter_actually_raises` |

### Evidence and Commands

所有运行位于 `/tmp/rag-fix-20261003-xjiustm7` 隔离副本，复用环境且不 sync；每次只复制本组需要验证的文件。通用前缀：

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false \
  /home/outsiderzz/.local/bin/uv run --frozen --no-sync pytest <targets> -q
```

| Phase | Evidence | Result |
|---|---|---|
| Initial red | `/tmp/rag-fix-evaluation-red.log`，本组初版单元/E2E 在修复前执行 | 25 failed / 1 passed；失败覆盖结构化证据、门禁、持久化、warning、CI 与 grounding |
| Corrected grounding red | `/tmp/rag-fix-grounding-corrected-red.log`，将两个硬声明固定为中文句号分句，再于独立 Python 进程加载原审计快照的 grounding 实现 | sync/async 均失败；避免把英文分句 fixture 的问题误算为业务红证据 |
| Baseline collision red | `/tmp/rag-fix-evaluation-baseline-red.log` | 原实现将 .9→.7 覆盖成 .7→.7 并 PASS；永久测试失败后改为拒绝同路径 |
| Readiness red | `/tmp/rag-fix-evaluation-readiness-red.log` | reranker 明确降级仍被 readiness 接受；永久测试失败后加入实际可用结果检查 |
| Combined green | `/tmp/rag-fix-evaluation-green.log` | 140 passed in 2.81s |
| Isolation order | `/tmp/rag-fix-evaluation-isolation.log`，grounding env 测试先运行，再跑本组与 output 用例 | 70 passed in 1.89s |
| Static checks | `/tmp/rag-fix-evaluation-ruff.log`；既有固定 `ruff==0.6.9` 临时 overlay，未改依赖或 lock | 17 个本组 Python 文件 check 全通过，format --check 全通过；git diff --check 通过 |

Combined green 的 `<targets>` 为：

```text
tests/unit/test_audit_evaluation_repairs.py
tests/e2e/test_audit_evaluation_api.py
tests/unit/test_eval.py
tests/unit/test_eval_closure.py
tests/unit/test_grounding_guardrail.py
tests/unit/test_output_guardrail.py
tests/unit/test_eval_flywheel.py
tests/unit/test_public_answer_sanitizer.py
tests/unit/test_rag_core_correctness.py::TestStructuredEvidence::test_generation_confidence_uses_only_token_kept_scores
```

既有测试的四处修正只提高密封性/可比性：context-ID 用例移除会触发真实 intent 分类的无关 query 参数；旧回归比较 fixture 补齐真实 case/coverage；PII 用例使用确定性的 unsupported judge 替身并强断言 ESCALATE；环境 reload 用例结束后恢复模块配置，避免关闭后续测试的 grounding。门槛与安全断言没有放宽。早期扩展旧用例时发现上述未 mock 的 intent 分类尝试并停止该次运行；该未完成运行不计入通过证据，随后消除依赖再运行。

GenerateSkill 与主 Agent 按函数分工协作，本组只修改 grounding helper、对应 sync/async 调用与状态发布/清理；未对共享文件整文件格式化。未修改 AGENTS/CHANGELOG/主 tracking，交由主 Agent 合并。

### Remaining Verification

本组未执行真实模型、生产存储或远端 CI 的验收。最终通过记录中的模型/网络依赖使用替身；readiness 的成功/失败分支由 fake embedding/reranker 验证，真实模型和 GitHub artifact 权限条件需要配置好运行器后执行手动工作流。全项目矩阵、独立实现复评与 commit 由主 Agent 统一记录，本节不据定向绿色结果宣称发现已关闭或已经发布。
