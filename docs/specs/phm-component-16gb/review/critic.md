# Critic Report — phm-component-16gb

**Review target**: `docs/specs/phm-component-16gb/design.md` v1
**Mode**: 完整 critic + STRIDE
**Date**: 2026-09-12
**Scope**: 只读核对 RAG、PHM_frontend 最新 dev 与 PHM_entity 源码；本报告不实施修复，不把设计阶段检查称为运行时测试。

## Summary

- Critical: 1
- High: 6
- Medium: 2
- Low: 0
- Conclusion: 必须修订为 v2；尤其需要闭合配置消费链、路由完整性、实际窗口证明和 OpenCode 执行隔离。
- Evidence boundary: 以下复现描述包含可直接从源码推导的请求流和待固化的对抗场景；没有执行模型推理或对外安全探测，没有真实模型成绩可供本报告认可。

## Findings

### F-01 — Analysis pipeline requests bypass the proposed entity prefix

- **label**: issue (blocking, must-fix)
- **id**: F-01
- **severity**: Critical。依据 critic 模板 §2 Critical(a)：本次目标是正确分流 task/analysis，按当前“恢复三个 API_PREFIX”方案仍存在可达的目标错误路由。
- **location**: `docs/specs/phm-component-16gb/design.md:9`、`:18`；`../PHM_frontend/src/api/analysisPipeline.ts:9`；`../PHM_frontend/src/views/pipeline/PipelineWorkspace.vue:95`、`:125`；`../PHM_entity/app/routers/analysis_pipeline.py:13`；对应 REQ-003、根 `AGENTS.md` §0.7 测试交付要求。
- **symptom**: 把 `API_PREFIX.TASK` 恢复成 `/task` 后打开流水线工作区，`listAnalysisPipelines()` 仍产生 `/api/analysis/pipelines/`；该模块不引用 `API_PREFIX.TASK`。Vite 的 `/api` 规则把它送往主 gateway，无法到达设计表中指定的本机 PHM_entity:8002。创建绑定同样绕过 `/task`。这是源码可达路径推导，尚未执行修复后的浏览器测试。
- **impact**: 页面可能能显示普通任务，却无法读取或保存分析流水线绑定；“最新 dev 集成完成”会掩盖仍然失败的 PHM 主流程。
- **root_cause**: 路由修复清单只覆盖三个前缀常量，遗漏直接构造 entity URL 的客户端。
- **recommendation**: 在 `design.md:9` 明确列出 `analysisPipeline.ts` 的已复现调用；将该客户端基础路径改为 `${API_PREFIX.TASK}/analysis/pipelines`，或提供明确等价的更具体 proxy 规则。不要扩大到其他尚未复现的主 gateway 路由。
- **verification**: 永久测试 `analysis_pipeline_requests_use_entity_prefix` 实际调用 list/create/update/delete 并断言请求路径；代理 smoke 使用两个可区分的本机假上游，断言最终路径是 entity 的 `/api/analysis/pipelines/`，主 gateway 未收到请求。Playwright 覆盖工作区加载与绑定保存，测试位于 `tests/`。
- **status**: open

### F-02 — Generated configuration has no defined consumption chain

- **label**: issue (blocking, must-fix)
- **id**: F-02
- **severity**: High。依据模板 §2 High(a)：配置文件生成的常见路径成立，但独立输出目录、非默认端口及进程启动边界未闭合，会使运行配置与交付文件不同。
- **location**: `docs/specs/phm-component-16gb/design.md:5`、`:24`、`:26`；`run.sh:99`–`:104`；`utils/env_utils.py:13`–`:14`、`:76`–`:79`；对应 REQ-002、REQ-005。
- **symptom**: 在新目录生成不同 Ollama endpoint/模型/端口后直接运行推荐的 `run.sh --no-frontend`，脚本仍固定在 8000 启动，默认 dotenv 搜索也不会自动读取任意生成目录。v1 另将 Ollama 控制变量写为 `NUM_PARALLEL` / `MAX_LOADED_MODELS`；官方名称实际为 `OLLAMA_NUM_PARALLEL` / `OLLAMA_MAX_LOADED_MODELS`，照抄 v1 不会设置预期限制。[Ollama FAQ](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests)
- **impact**: RAG 可能继续使用默认 qwen3:14b/11434，而 OpenCode 使用新 9B 别名；显存、上下文与端口一致性承诺失效，配置文件快照测试仍可能通过。
- **root_cause**: 设计只规定“生成哪些文件”，未规定各消费者如何载入文件及哪些配置项实际可变。
- **recommendation**: 在 `design.md:24` 增加逐文件消费命令与启动 argv/env 契约；对 RAG 明确使用生成环境启动原入口，或者将端口限定为现有脚本支持的固定值。修正 `:26` 为正式 `OLLAMA_*` 名称，写明这些变量必须传给新 `ollama serve` 进程。加载生成环境时解析数据，不用 shell 执行文件内容。
- **verification**: 永久测试 `generated_config_is_consumed_by_launchers` 使用与默认值不同的合法模型、endpoint 和端口，捕获实际启动 argv/env，再用 fake inference 验证 RAG/OpenCode 最终调用相同 endpoint、别名和预算。断言无前缀的错误变量不会出现在启动配置中，已有 `.env` 保持不变。
- **status**: open

### F-03 — A second Ollama daemon does not enforce a single GPU resident model

- **label**: issue (blocking, must-fix)
- **id**: F-03
- **severity**: High。依据模板 §2 High(a)：外部服务已驻留模型这一常见资源边界没有闭合，会污染容量与性能判断；这是冷路径评测设计问题，不要求改变检索热路径。
- **location**: `docs/specs/phm-component-16gb/design.md:26`、`:34`、`:38`、`:42`；对应 REQ-005、REQ-007、REQ-009、REQ-010。
- **symptom**: 原 Ollama 已加载 14B 且仍在 keep-alive 期间，随后启动独立端口的评测 daemon 并请求 9B。新 daemon 的单模型限制不能卸载原 daemon 的模型；只卸载本次加载模型也无法释放原驻留占用。由此产生的 offload/OOM 会被误当作“9B 在本机 16GB 的容量边界”。Ollama 默认会在请求结束后保留模型一段时间，控制参数作用于配置的服务。[Ollama FAQ](https://docs.ollama.com/faq#how-do-i-keep-a-model-loaded-in-memory-or-make-it-unload-immediately)
- **impact**: 模型之间的可比性失效；同一配置可能因启动时机而在“全 GPU”“CPU offload”“OOM”之间变化，共享 BGE/reranker 的显存余量也无法解释。
- **root_cause**: 进程与模型文件隔离被当作显存隔离，未定义全卡 resident owner 检查和受污染样本处置。
- **recommendation**: 在 `design.md:26` / `:42` 定义每轮 preflight：记录原 daemon `/api/ps`、本次 daemon `/api/ps` 和 GPU 基线；非本次模型/额外推理任务占用时标记 `resource_busy` 或 `contaminated`，不进入能力评分和无条件排名。明确已知桌面基线与最终共享 RAG 负载的不同运行条件。只停止本次拥有的进程；不能释放外部占用时保留 pending。
- **verification**: 永久测试 `external_resident_model_marks_run_contaminated` 以两个 fake daemon 的 resident 清单复现，断言不向外部 daemon 发送 unload、score 为 null 且样本排除于容量结论；实机结果同时保留评测前后 owner/placement 快照。
- **status**: open

### F-04 — Needle success does not establish an untruncated usable context

- **label**: issue (blocking, must-fix)
- **id**: F-04
- **severity**: High。依据模板 §2 High(a) 及“缺必要回归测试”：窗口未填满、静默截断、任务理解失败三个边界缺少可区分的验收证据；直接影响 REQ-007 的核心结论。
- **location**: `docs/specs/phm-component-16gb/design.md:32`、`:34`、`:38`、`:54`；对应 REQ-007、REQ-008、REQ-009、REQ-010；根 `AGENTS.md` §1.1、§7 golden/确定性纪律。
- **symptom**: 请求 65536 窗口但实际仅提交 6000 prompt tokens，首/中/尾三个事实都能命中，v1 尚无最低填充条件阻止把这一结果当作 64K 实用窗口。反过来，首部事实答错也可能只是模型能力失败，不能据此断定截断。只记录服务端接受后的 `prompt_eval_count`，没有提交前 token 预算或非截断校准，无法判断输入是否曾被删除。
- **impact**: 可加载窗口被错误升级为可用窗口；基础设施截断与能力错误混入同一得分，最终模型推荐可能建立在未实际测试的上下文长度上。
- **root_cause**: v1 用语义任务命中代理传输完整性，缺少占用率、结构开销、截断状态的独立定义与故障注入负控。
- **recommendation**: 在 `design.md:34` 定义输入预算包含 system/tool schema/template 开销，并明确输出预留；保存提交内容 hash、目标预算、可信 tokenizer 的预计输入 token 或保守校准证据、实际 token 和填充率。为声称“窗口已充分测试”设明确下界与容差。单独记录 `truncation_status=confirmed/none_observed/unknown` 和证据，缺少可信计数时不宣称已证明无截断。固定 seed 的随机事实与答案不得在问题或评分元数据中泄露。
- **verification**: 永久 golden/单元测试至少覆盖：短输入挂大窗口不得通过容量验收；fake 后端删首部/中部内容时不能标记已证明完整；模型答错但 token 完整时计能力失败而非截断；未知 tokenizer/usage 字段保留 unknown/null；多轮工具 schema 与输出预算不越界。实机保存首/中/尾及多个 seed 的结果，但不以命中率替代 token 完整性证据。
- **status**: open

### F-05 — Temporary working directories do not isolate OpenCode configuration or credentials

- **label**: issue (blocking, must-fix)
- **id**: F-05
- **severity**: High。依据模板 §2 High(a)：v1 已提出 secret/权限隔离缓解，所以不认定“完全无安全缓解”的 Critical；但可触发的配置继承路径尚无实施约束和回归测试。
- **location**: `docs/specs/phm-component-16gb/design.md:24`、`:36`、`:46`；对应 REQ-008、REQ-011；根 `AGENTS.md` §8 Secret/Env 与提示注入安全基线。
- **symptom**: 在临时工作区运行 OpenCode，只指定项目配置和受控文件，仍可能加载用户全局配置、插件、MCP、已有 provider 认证或继承环境变量。OpenCode 配置采用合并语义；`OPENCODE_CONFIG` 不是禁用全局配置的开关。因此隔离工作目录本身不能证明“未继承真实项目 secret”，也不能保证每个推理调用都来自被测本地模型。[OpenCode Config](https://opencode.ai/docs/config/#locations)
- **impact**: 测试可能调用非目标 provider、引入未列入样本的工具或读取额外配置；会同时破坏本地测量真实性与凭据边界。
- **root_cause**: 设计没有区分 cwd 隔离、配置/认证目录隔离、进程环境隔离和工具权限限制。
- **recommendation**: 在 `design.md:36` / `:46` 明确用环境 allowlist 构造测试子进程，按所锁 OpenCode 版本支持的 XDG/配置/数据路径机制隔离全局来源；验证有效配置仅含目标 provider 与允许工具，禁用自动分享/更新及非必要网络工具。默认拒绝，再放行限定样本内所需的 read/edit 和精确测试操作；外部目录访问明确拒绝。不要笼统放行 `bash` 或 `python *`。[OpenCode Permissions](https://opencode.ai/docs/permissions/#external-directories)
- **verification**: 永久测试 `opencode_launch_does_not_inherit_user_config_or_secrets` 在受控假用户环境注入一个无真实权限的 sentinel 配置/环境项，断言子进程看不到它；配置检查拒绝额外 provider/MCP/插件。真实 smoke 对样本外 sentinel 文件做一次明确拒绝验证，保留权限决策和实际调用模型的证据，日志不包含真实凭据。
- **status**: open

### F-06 — The existing Vite listener breaks the stated loopback boundary

- **label**: issue (blocking, must-fix)
- **id**: F-06
- **severity**: High。依据模板 §2 High(a)：设计明确承诺 loopback，因此不是完全未考虑安全，但未把当前反例列入改动/验证；代理边界失效可暴露无管理员 key 的本机后端。
- **location**: `docs/specs/phm-component-16gb/design.md:24`、`:46`、`:53`；`../PHM_frontend/vite.config.ts:74`–`:75`、`:98`–`:102`；`api/routers/admin.py:44`–`:79`；对应 REQ-002、REQ-003；根 `AGENTS.md` §8 Admin/网络边界。
- **symptom**: 按最新 dev 默认 `npm run dev` 启动，Vite 绑定 `0.0.0.0`。即使 RAG 绑定 127.0.0.1，外部可达的 Vite `/document/*` proxy 仍把请求转入本机后端；前端 mutation capability 只影响 UI，不能阻止直接 HTTP 请求。RAG 开发环境未配 key 时允许 loopback 客户端访问敏感端点。实际外部可达性受宿主网络防火墙影响，不能据此假定没有监听面。
- **impact**: 本机开发入口可能成为 RAG/OpenCode 的外部转发入口；浏览器侧隐藏按钮不能提供授权边界。
- **root_cause**: “所有服务本机 loopback”仅为声明，未列出 Vite 的已知相反默认值及启动后 socket 验证。
- **recommendation**: 在 `design.md:46` 明确修改/覆盖 Vite host 为 literal `127.0.0.1`，使用固定严格端口并把 OpenCode/entity/Ollama 同样纳入本机监听契约。生成启动命令不得依赖现有 `0.0.0.0` 默认；仍然把公开部署交给既有身份网关，不扩大此次范围。
- **verification**: 永久测试 `component_launchers_bind_only_loopback` 覆盖配置与启动 argv；真实部署 smoke 从 socket 表核对所有本次监听 PID 的地址，拒绝 `0.0.0.0`/`::`。Playwright proxy 测试之外增加无 UI 的原始请求边界检查，且不以 CORS 成功/失败代替绑定检查。
- **status**: open

### F-07 — HTTP retrieval success cannot distinguish empty evidence from degraded retrieval

- **label**: issue (blocking, must-fix)
- **id**: F-07
- **severity**: High。依据模板 §2 High(a) 及附加热路径消费者约束：新工具消费检索降级结果，遗漏了“成功 HTTP 但底层不可用”的路径；应保留不确定性，而非编造能力判断。
- **location**: `docs/specs/phm-component-16gb/design.md:22`、`:28`、`:32`、`:36`；`core/retrieval/hybrid_retriever.py:1022`–`:1031`；`api/routers/retrieval.py:46`–`:50`、`:106`–`:123`；对应 REQ-004、REQ-008、REQ-009；`core/AGENTS.md` §3 混合检索与“不可用≠0”。
- **symptom**: HybridRetriever 内部异常会按现有安全降级返回 `[]`，HTTP 路由仍返回 200 和 `results:[]`。现有 envelope 没有 degraded/available 字段。若新工具仅在 HTTP/解析异常时返回 `available:false`，该情况会与真正的“知识库无匹配证据”完全相同，故障可进入缺证据拒答能力样本。
- **impact**: 工具会把基础设施不确定性表示为确定的无证据，评测可能把受故障影响的样本计入能力分数；在任务中也无法说明检索覆盖是否可信。
- **root_cause**: 接口 envelope 只说明 HTTP 请求成功返回，不承诺所有 retrieval 通道健康；v1 的 available 字段语义未考虑这一差异。
- **recommendation**: 在 `design.md:28` 明确 `transport_available` 与 `retrieval_status` 的不同语义；保持低层 API 不变时，空结果应标记 `empty_or_unavailable`/unknown 并说明“当前未获得证据”，不要宣称已确认知识库无内容。真实能力测试必须有已知索引/检索正控，正控失败的样本标 infrastructure/unknown 且 score=null。若选择扩展后端 diagnostics，另列热路径设计和测试，不从最后一次全局状态猜测本请求健康。
- **verification**: 永久进程内 E2E `rag_tool_preserves_ambiguous_empty_retrieval` 通过 fake retriever 复现 HTTP 200 空 envelope，与真正空库分别送入工具；断言二者均不捏造确定健康状态或可用性 0 分。正控失败时 runner 必须排除相关能力得分；非空结果的可空 retrieval/rerank 分数原样保留。
- **status**: open

### F-08 — Real OpenCode evidence lacks a reproducible attribution contract

- **label**: suggestion (blocking)
- **id**: F-08
- **severity**: Medium。依据模板 §2 Medium(a)：v1 已要求真实 OpenCode 文件读写和测试结果，方向正确；尚缺证据字段与判定语义，属于冷路径评测契约欠定义。
- **location**: `docs/specs/phm-component-16gb/design.md:32`、`:36`、`:54`；对应 REQ-008、REQ-010、REQ-011。
- **symptom**: 仅保留最终文件与测试通过结果，不能复查使用哪个 OpenCode 版本/有效模型、是否发生工具调用、测试是在修改前还是修改后执行、是否有 runner 代为修改，以及是否发生 compaction 或多次重试。同一结果文件可能由未调用工具的回答或人工/runner 预置产生。
- **impact**: 自建工具模拟成绩可能被错误概括为 OpenCode 端到端能力；真实 OpenCode 使用窗口与直接 Ollama 窗口也不能对齐。
- **root_cause**: 通用模型结果 schema 没有区分 `ollama_direct`、`simulated_tools` 与 `opencode_real` 证据来源。
- **recommendation**: 在 `design.md:32` / `:36` 增加 evidence_kind、OpenCode 版本/配置 hash、session ID、resolved provider/model、工具事件与参数/结果、工作区初末 hash/diff、独立验证器输出/exit code、重试/compaction 记录及原始 transcript 路径。验证器由 runner 独立执行且不修改答案，保留任务开始时失败与结束时通过的证据。无需记录秘密内容。
- **verification**: 永久测试 `real_opencode_requires_tool_trace_and_independent_artifact_check` 对“只有自然语言成功”“文件预置且无工具调用”“错误模型”“验证器失败”返回非成功/证据不足；最终候选真实记录必须能从 task ID 追溯到完整工具事件与最终 artifact。
- **status**: open

### F-09 — Practical window and interaction thresholds remain undefined

- **label**: suggestion (blocking)
- **id**: F-09
- **severity**: Medium。依据模板 §2 Medium(b)：v1 声明“低于交互目标缩窗”，但未给目标值或最小样本数；性能/质量门槛欠定义。
- **location**: `docs/specs/phm-component-16gb/design.md:38`、`:42`、`:60`；对应 REQ-006、REQ-008、REQ-010。
- **symptom**: 相同的 64K 样本若只成功 1 次、工具调用仅部分通过或首 token 延迟很长，当前设计没有预先声明规则决定能否称为“实用窗口”。在看到成绩后再选阈值，会让候选之间不可比。
- **impact**: 用户无法按同一尺度复现默认模型选择；“资源允许”的高窗口测试也缺少明确停止依据。
- **root_cause**: 资源探索目标与交互验收标准没有分开，尚无冻结的样本/阈值 manifest。
- **recommendation**: 在 `design.md:38` / `:42` 预设最少 seed/重复数、每类任务必须通过的比例或完整通过条件、TTFT/总延迟预算、最大加载/长 prefill 时限、可用 RAM/VRAM 的安全余量与停止状态。把硬件可加载边界、任务通过窗口、建议交互窗口分别输出；不满足实用门槛的结果仍保留原始记录。
- **verification**: 永久测试 `selection_requires_frozen_quality_and_latency_thresholds` 对相同结果按固定 manifest 得到稳定建议；只有加载成功、样本不足或延迟超预算时不得判为实用窗口。报告记录 manifest hash、分母与被排除的基础设施样本数。
- **status**: open

## Accepted Design Properties

- **praise (non-blocking)**: `design.md:22` 明确承认 `/api/retrieval` 是低层检索，与现有 `core/AGENTS.md` §2 和 router 注释一致，避免把内部 registry 冒充外部 MCP。
- **praise (non-blocking)**: `design.md:32` 明确基础设施不可用分数为 null，与根 `AGENTS.md` §0.3 一致；F-04/F-07 要求把这一原则延伸到目前不可区分的输入/检索情形。
- **praise (non-blocking)**: 隔离工作树、不覆写全局配置、原子结果、显式 CPU offload 和保留 pending 的设计降低了回滚成本；不要求为此新增数据库或 shared_state。

## STRIDE Review

| Category | Reviewed path | Existing control | Finding / Decision |
|---|---|---|---|
| Spoofing | Web proxy → loopback RAG/OpenCode | 设计要求本机监听；生产身份网关保留 | F-06：Vite 现状监听所有接口，必须使启动命令和 socket 验证落实限制 |
| Tampering | 模型工具 → 样本文件、生成配置 | query/top_k/schema 有界；固定 HTTP 工具；输出目录不覆写 | F-05：运行工具的有效权限必须独立验证；生成配置必须作为数据加载 |
| Repudiation | 真实 OpenCode 和 runner 输出 | 计划记录时间/SHA/样本编号 | F-08：缺失工具事件及独立验证链，不能归因到目标模型与实际工具行为 |
| Information disclosure | 子进程环境、用户配置、文档结果 | 不读取当前 `.env`、不打印 key、禁止继承 secret | F-05：配置合并与认证目录需隔离；文档正文不得被当作工具授权 |
| Denial of service | 共用 GPU、长 prefill、检索结果 | 并发 1、timeout、采样 null | F-03/F-04/F-07：跨 daemon 占用、输入完整性和空降级结果需要独立状态 |
| Elevation of privilege | 无 key 开发后端经 Vite 转发；OpenCode shell | 本机权限边界；样本工具限制 | F-06/F-05：固定监听地址、默认拒绝及显式允许的样本操作 |

## Invariant Checklist

| Invariant | Result |
|---|---|
| Skills 无状态、同步/异步、before 增量与 shared_state 所有权 | v1 无对应代码变更；不需要新增键 |
| 热路径失败降级、不可用不得为 0 | 原则已写；F-07 处理 HTTP 200 空结果的可用性歧义 |
| Judge 本地/temp=0/缓存键 | 未新增 judge；F-04/F-08/F-09 要求确定性规则与 golden，不能以评测框架名替代真实证据 |
| 测试密封、测试只进 tests/、新持久化路径可重定向 | v1 明确；F-02/F-05 补配置/环境密封验证 |
| 数据迁移与回滚 | 无迁移；保留原服务与工作树；F-03 约束资源冲突时不卸载外部模型 |
| 安全基线 | 声明保留生产检查；F-05/F-06 为实际隔离与监听边界落地要求 |

## Review Handoff

所有发现保持 open，交由独立 defender 按事实、可达性、成本、范围、替代五步裁决。这里只修改本报告；设计修订、代码、验证测试和修复 commit 的闭环由主任务维护。Critical/High 在实现与永久回归证据完成之前不得标记 closed。

## V2 Design Admission Review

**Date**: 2026-09-12
**Review target**: `docs/specs/phm-component-16gb/design.md` v2，含 `V2 Review Resolutions`。
**Conclusion**: 设计准入通过，未发现新的设计级编码阻塞。F-01–F-09 的原缺口均已有可实施的修订或明确的受限替代；主任务完成 `review/tracking.md` 的例行归档后，可按 v2 进入编码。复核时 tracking 尚未存在，不能因此跳过根 `AGENTS.md` 的归档要求。

本结论只认可方案已明确修复方向与验收边界。未运行实现、模型或浏览器测试，未认可部署成功或任何能力成绩；原 Findings 的 `status: open` 保持不变，追踪表可记录“设计已处理、实现待验证”，不得记为 `closed`。

| Finding | V2 evidence | Design admission decision | Implementation evidence still required |
|---|---|---|---|
| F-01 | `design.md:66` 明确修复 analysisPipeline 的独立硬编码，并核对客户端和上游路径 | 原目标错误路由已有明确切断点，允许实施 | 实际 API 调用和区分上游的代理回归；流水线加载/绑定保存的浏览器验证 |
| F-02 | `design.md:5`、`:26`、`:70` 明确 render/run、manifest/env 解析、固定 argv、真实进程环境与正式 `OLLAMA_*` 名称 | 不再假设现有 run.sh 自动消费新目录；配置消费链已闭合到原入口 | 使用非默认值捕获实际 argv/env、RAG/OpenCode 最终 endpoint/alias 的一致性，以及不执行 env 内容的测试 |
| F-03 | `design.md:74` 如实采用 existing-daemon，记录监听现状、配置来源、resident/placement 与污染状态，不改外部服务 | 接受受限测量路线；不要求未经授权改系统服务或读取其 cache | 前后占用证据、污染/unknown 样本排除、清理仅限确认拥有资源的测试；不能识别外来负载时不得当作独占测量 |
| F-04 | `design.md:78` 定义可信 tokenizer/hash、模板/输出预算、90%–100% 填充率、独立截断状态和负控 | 输入占用、语义能力与完整性证据已分离，允许实施 | 固化短输入大窗口、删首/中内容、usage 缺失、完整 token 答错及预算边界测试；容差与校准数据须进入冻结 manifest |
| F-05 | `design.md:82` 明确环境 allowlist、独立 XDG 目录、同一主/小模型、拒绝外部目录/bash/MCP 与有效配置验证 | 配置/凭据/权限隔离已有执行约束，允许实施 | 在锁定 OpenCode 版本上验证有效配置与 sentinel 拒绝；若实际版本不支持隔离方式，相关真实工具运行须保持待验证而非放宽权限 |
| F-06 | `design.md:66`、`:70` 明确 literal loopback、strictPort 与所有新服务启动参数；`:74` 单独承认原 daemon 的不同现状 | 新服务边界与现有服务观察不再混称，允许实施 | 启动后按本次 PID 核对 socket 地址，保证没有 `0.0.0.0`/`::`；不能只用配置文件、CORS 或 UI capability 代替运行时核验 |
| F-07 | `design.md:28` 定义 transport_available、empty_or_unavailable、null 分数与已知检索正控 | 在不改低层 API 的范围内保留不确定性，属于可执行的安全消费者契约 | HTTP 200 空结果/内部降级歧义、非空可空分数透传、检索正控失败排除于能力分母的永久测试 |
| F-08 | `design.md:84` 增加 evidence_kind、工具事件、有效模型、初末 artifact、独立验证器及失败判据 | 真实 OpenCode 证据与模拟工具成绩可分辨，允许实施 | 无工具事件、错误模型、预置答案、独立验证失败的拒绝用例，以及最终候选的真实 transcript |
| F-09 | `design.md:88` 冻结 seed/任务质量/时延/资源阈值，分别输出三种窗口 | 选型尺度已预设，允许实施；没有全部通过时明确受限配置是可接受的报告结果 | 冻结 manifest/hash 与稳定判定测试；样本不足、null 指标或阈值不满足不能默认通过 |

### Interpretation for Implementation

- `design.md:34` 的概括性“验证窗口没有被静默截断”应按 `:78` 的细化规则实现：语义命中不等于完整性证明；计数符合最多为 `none_observed`，没有可信计数则为 unknown。
- `design.md:46` 的本机 loopback 声明适用于本次生成/启动的服务；`:74` 是受限已有服务模式的明确例外。不能把对已有服务的观察写成已完成安全重配置。
- 所有 Critical/High 的关闭仍须修复 commit、真实执行结果与永久回归测试构成追踪链。设计准入不授予跳过红绿时序、单元/进程内 E2E/涉及前端 Playwright 或实机证据的例外。

## Native Evaluation Implementation Review

**Date**: 2026-09-12
**Review target**: `scripts/model_capacity/{backend,contracts,cases,runner,selection}.py`、`tests/unit/test_model_capacity.py` 与对应 runner E2E；本节只检查 native/模拟工具评测，不代替真实 OpenCode 审查。
**Scope and evidence**: 源码、锁定 httpx/httpcore 实现，以及 fake backend、MockTransport、虚拟时钟和临时输出目录上的确定性反例。没有调用 Ollama、运行模型或读取 GPU。主任务在评审过程中同步修正代码，因此下列位置和症状标识发现时的代码快照；修复必须再用相同负控验证，不能把早先反例表述为修复后的实测。

本轮新增 **5 High、0 Critical**，分别追溯原 F-03/F-04/F-09 及 REQ-008/009 的实施边界。用户已明确在处理的“每类 >=90% 应为冻结总体 >=90%”和“长文本应判 9 个事实而非严格 JSON 格式”两项，**不重复立新 finding**。本次检查已看到 selection 为这两项进行修正。

### F-10 — Post-request digest changes are adopted before contamination checking

- **label**: issue (blocking, must-fix)
- **id**: F-10
- **severity**: High。依据模板 §2 High(a)：已有服务中模型身份变化的边界未闭合，导致污染样本被接受并清理外部资源；追溯设计 F-03。
- **location**: 发现时 `scripts/model_capacity/runner.py:256`–`:258`、`:274`–`:288`、`:331`–`:334`；`contracts.py:64`–`:68`；对应 REQ-005、REQ-007、REQ-009、REQ-010。
- **symptom**: fake daemon 首次 `/api/ps` 为空，`/api/tags` 返回 `expected-old`；请求后同名 resident 为 `foreign-new`。旧 runner 在调用 `resource_conflict` 前将 `owned[model]` 改成新的 digest，所以结果为 `status=ok`，finally 还向该模型发送 unload。无服务反例实际输出 `reported_digest=foreign-new`、`cleanup_unloads=[review:4b]`。
- **impact**: 被外部替换的模型可能被当成被测模型计分，并被本任务卸载；违背只清理本任务拥有模型的契约。
- **root_cause**: 事后观察到的身份覆盖了事前所有权证据，再用已污染的 owner 表验证自身。
- **recommendation**: 在 runner 冻结已知目标 digest，事后只接受与该 digest 匹配的 resident；不同 digest 保留为 observed 数据、标 contaminated/score=null，不修改 owned，不向该 digest 发送 unload。身份未知时保留 unknown，不从未经证明的事后状态建立所有权。
- **verification**: 永久 runner E2E 复现同名 digest 变化，断言 retained model_digest 是原值、status contaminated、score None、没有 unload；另保留正常匹配 digest 的清理正控。
- **status**: open

**Implementation note**: 后续读取已看到主任务改为 `owned.setdefault`、先记录原 model_digest、只对匹配的 resident 提取 allocation，并新增 `test_changed_model_digest_is_never_adopted_or_unloaded`。本轮首次反例不适用于这些修订后的行；等待对应测试绿证据闭环。

### F-11 — Filled-context validation ignores the actual input upper bound

- **label**: issue (blocking, must-fix)
- **id**: F-11
- **severity**: High。依据模板 §2 High(a) 与缺必要负控：保留输出空间是窗口证明的必要边界，现实现只验证输入不足，未验证真实输入已经侵占输出预算；追溯 F-04。
- **location**: 发现时 `scripts/model_capacity/contracts.py:36`–`:45`；`runner.py:203`–`:205`、`:295`–`:302`；对应 REQ-007、REQ-009、REQ-010。
- **symptom**: 直接调用 `context_evidence(65536, 8192, expected=56000, actual=65000)` 得到 `fully_exercised=True`、`truncation_status=none_observed`。但实际 prompt 65000 与预留输出 8192 合计 73192，超过被声称的 65536 窗口。错误 tokenizer、未计入的模板/系统内容或不同服务端窗口均可造成预计值与实际值不一致。
- **impact**: 实际没有承诺输出余量的样本仍被列为该窗口已充分验证，后续“实用 64K”结论可能错误。
- **root_cause**: fill_ratio 只依据 expected/budget；actual 只参加下界截断判断，没有参与窗口/输出预算上界验证。
- **recommendation**: 在 context_evidence 明确校验实际总 prompt 与 output_reserve 不越过被验证窗口，保留系统/模板校准容差；预计/实际计数明显不一致时不宣称 fully_exercised。让结果说明是输入预算不符、未知计数还是确认截断；不要把越界直接伪造为模型能力 0。使用的 tokenizer 及校准必须属于该候选模型，不能仅凭任意 tokenizer 文件存在宣称可信。
- **verification**: 永久测试覆盖上述 65000 反例、刚好在输入+输出边界内、可信预计/实际计数一致、缺失 usage、模板开销不明；越界返回 fully_exercised false，runner 排除该窗口质量分。继续保留已有删首/中内容与完整 token 答错的负控。
- **status**: open

### F-12 — Interactive selection does not enforce all frozen resource and latency gates

- **label**: issue (blocking, must-fix)
- **id**: F-12
- **severity**: High。依据模板 §2 High(a)：当前通过标记覆盖范围大于实际验收范围，会接受明确违反已冻结指标的样本；追溯 F-09，不重复已知质量比例/事实格式问题。
- **location**: 发现时 `scripts/model_capacity/selection.py:39`–`:79`；`runner.py:25`–`:37` 的冻结 `task_timeout_s` / `gpu_reserve_mib`；对应 REQ-007、REQ-010。
- **symptom**: 构造所有规定任务、五个 seed 和三个完整长文本 seed，全部 score=1、TTFT=1s、decode=20 tok/s；每条 `elapsed_s=1000`，标记 shared-rag，整卡 16000MiB、峰值 15990MiB。实际 summarize_window 仍返回 `native_quality_pass=True` 和 `native_interactive_pass=True`。总任务时限 180s 和共享 GPU 余量 768MiB 均被违反。
- **impact**: 质量样本通过会被错误升级为满足交互与共享资源条件；用户会按未通过冻结门槛的配置部署。
- **root_cause**: performance 表仅纳入 warm TTFT、filled TTFT 和 decode；已冻结的总时长/共享场景余量没有进入最终布尔判定。
- **recommendation**: 分别输出并判定总任务时限、适用场景的 GPU 余量以及未知观测状态；缺少必要资源指标保持 unknown，不默认通过。native_quality_pass 可以保留能力结论，但 native_interactive_pass 仅在所有适用冻结门槛为 True 时成立。共享部署结论继续需要独立共享 RAG 与真实 OpenCode 证据。
- **verification**: 永久测试对以上 1000s/10MiB 反例返回非交互通过；对 elapsed/gpu peak/total 为 null、不足样本、正常达标做边界测试。断言修复不改变纯质量结果或已冻结的总体 90%/9事实规则。
- **status**: open

### F-13 — Batched dependent calls pass without consuming the first tool result

- **label**: issue (blocking, must-fix)
- **id**: F-13
- **severity**: High。依据模板 §2 High(a)：任务宣称验证连续依赖调用及结果消费，当前只核对调用名称顺序，仍可被不消费前序结果的轨迹通过。
- **location**: 发现时 `scripts/model_capacity/runner.py:112`–`:135`；`cases.py:57`–`:65`；对应 REQ-008、REQ-010。
- **symptom**: fake 模型在同一 assistant 消息中同时发出正确 lookup_asset 和 rag_search 参数；此时它尚未收到 lookup_asset 返回的型号。下一轮输出最终正确 JSON。实际 `_execute` 返回 score=1，tool_events 为 `[lookup_asset, rag_search]`，没有区分两者发生在同一轮。
- **impact**: “多步依赖/结果消费”分数只证明猜中的参数和名称顺序，不能证明模型读取前一个工具结果后生成下一次调用，选型能力被高估。
- **root_cause**: 全局扁平工具名称列表丢失 generation step 边界。
- **recommendation**: 在工具事件记录生成 step，并要求依赖调用发生在前置结果已加入 messages 之后的后续 generation；同一批次不能满足此依赖契约。保留合法独立工具并行的可能性，不把所有批量调用普遍禁用。
- **verification**: 永久测试使上述同批 lookup/rag 的轨迹为 task failure；分两轮、第二轮读取前置结果后调用的正控仍为 1。缺失/错误前置结果、错误参数和最终答案不消费证据的路径保持失败。
- **status**: open

**Implementation note**: 后续读取已看到主任务为 event 增加 step 字段；完整修复还须依赖验收实际使用该边界，并取得同批失败/分步成功的绿证据。

### F-14 — Stream reading is not bounded by the declared wall deadline

- **label**: issue (blocking, must-fix)
- **id**: F-14
- **severity**: High。依据模板 §2 High(a)：超时/失去响应边界未闭合，任务可超过明确资源时限，连续评测与用户显卡共享因此受影响。
- **location**: 发现时 `scripts/model_capacity/backend.py:68`–`:91`；`runner.py:91`–`:110`；`scripts/run_model_capacity_eval.py:31`、`:55`；对应 REQ-007、REQ-009。
- **symptom**: chat 把 wall_budget 传成 httpx timeout，只在 `response.iter_lines()` 交付完整行后检查总时间。锁定 httpcore `_sync/http11.py:196`–`:218` 对每次底层 read 使用同一超时；httpx `_models.py:926`–`:933` 在行解码完成后才 yield。若最后完整帧在 0.9s 到达，预算 1s，后续停流可以到 1.9s 才超时；持续不换行碎片还可一直阻止该检查。MockTransport+虚拟钟反例输出 configured_wall_budget=1、virtual_elapsed_at_failure=1.9，未发网络请求。CLI --timeout 配置的 client 默认值也会被每次传入的 `_timeout_s` 覆盖。
- **impact**: 180s/300s 的预算不是硬上限，超时模型可能持续占用资源；用户调整 CLI 超时也不能保证实际遵守。
- **root_cause**: 把逐次读空闲超时误当成整个请求的可取消 deadline，且检查点位于可能无限等待的行解析之后。
- **recommendation**: 建立覆盖连接、响应体读取和工具多轮的全局可取消 deadline；到期终止本次请求读取并回收自己的 sampler/请求资源，不能只等待下一个完整行。有效单请求预算取显式 CLI 限制与任务剩余时间的较小者并入 manifest。失败仍为 timeout/score=null；已取得的时间和资源采样证据应保留其已观测状态。
- **verification**: 使用无 GPU 的受控流测试：截止前一帧后停流、不换行碎片、正常完整结束、CLI 更短预算、工具多轮剩余预算。断言到期可取消、无遗留 sampler/worker、分类为 timeout 且分数 None；测试不得用真实模型或长 sleep 证明超时。
- **status**: open

## Native Review Outcome and Limits

上述反例已即时交给主任务，F-10/F-13 在本轮结束前已出现针对性代码/测试修订，尚未把任何条目标 closed。完成相同反例的永久负控、对应正控与结果文件检查后，可据实际证据关闭实施缺口；无需为本评审新增 GPU 运行或扩大到 OpenCode 实现。

当前做法中，真实 model tag/digest/quantization、分离 evidence_kind、固定 seed、缺失指标 None、预先冻结 ACCEPTANCE 和不把 native 结果直接称为部署推荐都值得保留。它们不能替代上述所有权、输入预算、截止时间和工具因果顺序的检查。

## Native Boundary Fix Verification

**Date**: 2026-09-12
**Review target**: F-10–F-14 修订后的 native backend、runner、contracts、selection 与 22 项定向回归。
**Conclusion**: F-10/F-11/F-13/F-14 的原反例已被切断；F-12 的时长和 GPU 余量漏判已修正，未知指标的后续修订仍未闭合完整样本中的 warm 判定。当前 native 范围只剩下文 F-12 的 null 边界阻塞，没有新增 Critical/High 编号。原 findings 保持 open，不能用本节代替 tracking 的修复 commit 与永久回归闭环。

### Independent Test Evidence

在该工作树独立执行以下命令，结果 **22 passed in 3.38s**。日志为 `/tmp/rag-phm-research/eval-boundaries-critic-green.log`。

```bash
EMBEDDING_DEVICE=cpu BGE_M3_DEVICE=cpu RERANKER_DEVICE=cpu \
uv run --frozen --no-sync pytest \
  tests/unit/test_model_capacity.py \
  tests/unit/test_model_capacity_deadline.py \
  tests/e2e/test_model_capacity_e2e.py -q
```

额外用内联 Python、MockTransport、Event 和 fake backend 做了下列控制；没有调用 Ollama、GPU 或真实网络。这些控制的日志是本次独立复核证据，不冒充 `tests/` 中的永久回归。

| Finding | Implementation and observed result | Decision |
|---|---|---|
| F-10 | `runner.py:279` 保留首次 digest；`:299`–`:302` 只采纳匹配身份的 allocation；`:357` 只清理匹配身份。永久 E2E 拒绝请求后的 foreign digest。额外正控正常清理 original；第二窗口 tags/resident 改为 foreign 时，两行记录仍保留 original，后一行 contaminated/null，最终没有 unload | 原身份接管与错误清理反例已修复 |
| F-11 | `contracts.py:45`–`:51` 将 actual + output 纳入上界，65000 + 8192 超过 65536 时 fully_exercised=false。原短输入、截断、usage 缺失与完整输入答错的测试仍通过 | 原输出预留越界反例已修复；不扩大解释为任意 tokenizer 已可信 |
| F-12 | `selection.py` 已把任务总时长和 GPU 余量纳入 performance；1000s/余量不足的样本不再 interactive pass。冻结总体 90% 与 9 facts 的独立规则也有回归，原格式分数仍保留 | 数值门槛修复通过；下文 null 边界仍阻塞 |
| F-13 | `runner.py:139` 记录 generation step，`:153`–`:155` 拒绝同轮依赖调用；完整名称序列和参数验证继续拒绝额外调用。额外控制：合法分轮 [0,1] 且第二轮可读前置工具结果得 1；同轮 [0,0]、重复 lookup、重复 rag、逆序均得 0 | 原依赖批次反例已修复；没有把独立工具的并行通用能力禁用 |
| F-14 | `backend.py:72` 取 CLI 与剩余预算较小者；`:116`–`:120` 的 wait_for 包住 AsyncClient 建连、响应头与整个 aiter_lines。额外 header stall 和无换行 partial-line 控制都在 50ms 预算约 51ms 时取消，正常完整流成功，所建 sampler 均已退出 | 原等待完整行才检查截止的反例已修复；客户端取消不等于已实测 daemon/GPU 释放 |

额外控制日志：`/tmp/rag-phm-research/eval-critic-deadline-probes.log`、`/tmp/rag-phm-research/eval-critic-dependency-probes.log`、`/tmp/rag-phm-research/eval-critic-digest-probes.log`。deadline 永久回归还断言已有 TTFT 保留、缺 GPU 为 None；本次 partial-line 控制尚未得到完整内容帧，TTFT 正确保持 None。

工具多轮另经 fake backend 与虚拟时钟验证：首轮消耗 120s 后，传给第二轮的预算由 180s 变为 60s；第二轮超时仍保留全任务 elapsed=180s、首轮 TTFT=0.2s 和两轮 GPU 峰值的较大值。日志 `/tmp/rag-phm-research/eval-critic-multistep-budget.log`。

### F-12 Follow-up — Nullable observations still abort the summary

- **label**: issue (blocking, must-fix)
- **id**: F-12（原 finding 的未知指标边界，非新增范围）
- **severity**: High。已约定的不可用/null 输出可直接触发汇总失败，22 项绿不能证明原 F-12 的缺指标验收成立。
- **location**: 复核快照 `scripts/model_capacity/selection.py:55`、`:81`；实际数据生产路径 `runner.py:253` 与 `_metrics` 的缺失 load_duration 输出。
- **symptom**: `summarize_window([{"phase":"allocation","gpu_before":None,"gpu_peak_mib":None}])` 实际抛 `AttributeError: 'NoneType' object has no attribute 'get'`；一条包含 `phase=tools, task=tool_selection, seed=1, score=1, status=ok, load_duration=None` 的 row 实际抛 `TypeError: '<' not supported between instances of 'NoneType' and 'float'`。均已离线运行复现。
- **impact**: 资源采样或 duration 不可用时无法输出 unknown/未通过的建议，整个汇总中止。现有负控大多省略 gpu_before/load_duration 键，未覆盖生产者显式写入 JSON null 的形状。
- **root_cause**: `dict.get(key, default)` 只处理缺键，不处理键已存在且值为 None；warm 判定在检查值是否可用前进行数值比较。
- **recommendation**: 仅在这两处建立 null 安全的观察判断；资源不可判定时返回对应 gate=None 并阻止 interactive pass。load_duration 缺失导致无法归类 warm 时也须保留 unknown，不能静默排除该行后让其他已知 warm 行使总门槛通过。纯质量分母与总体 90%/9事实规则保持原意。
- **verification**: 新增永久负控，覆盖 runner 真实形状的 gpu_before=None、total_mib=None、gpu_peak_mib=None、load_duration=None，以及完整达标样本中单条指标缺失；断言汇总不抛、缺指标门槛为 None、native_interactive_pass=False，正常达标正控仍 True。
- **status**: open

**Interim fix recheck**: 主任务随后修复两处异常；gpu_before=None、gpu_peak_mib=None、total_mib=None 已实际返回 gpu_reserve_pass=None。然而 load_duration=None 的工具行被直接从 warm 列表排除。在全部达标的 30 tools + 3 long 完整样本中，仅将一行 load_duration 设为 None，实际仍得到 warm_ttft_pass=True、native_interactive_pass=True。新加的单行 score=None 回归只能证明不抛，不能覆盖该完整样本反例。此时 F-12 的剩余阻塞已收敛为 warm 分类未知被丢弃；日志 `/tmp/rag-phm-research/eval-critic-null-probes.log`。

### Review Scope Limit

本节不重复声称部署或真实模型成绩已通过。独立 defender 另报告 dotenv/OpenCode home/read/grep 隔离修订及 Milvus 失败注入/实机证据；这些属于其归档范围，本轮没有重复实测。最终部署准入仍按各自报告、tracking 和真实资源证据裁决。

## F-12 Final Null Boundary Recheck

**Date**: 2026-09-12
**Conclusion**: 最后一个 native 实现阻塞已修复。F-10–F-14 的本轮已复现实施缺口均已获得对应修订与验证；就本次限定的 native 边界评审，没有剩余 Critical/High 代码阻塞。此结论替代上一节的中间版本阻塞结论，不代替全矩阵、真实模型/资源、OpenCode 与部署验收，也不把尚待 tracking 提交证据的原 status 改为 closed。

`selection.py` 现在将 load_duration 缺失的工具行作为 None 保留在 warm 列表；`bounded` 因该 None 返回 unknown，其他已知 warm 行不能掩盖它。已读取 `/tmp/rag-phm-research/warm-unknown-red.log`：修复前新增已知 warm 正控后，永久测试精确失败在 `True is None`。

独立重跑 `test_unavailable_gpu_and_load_duration_keep_selection_unknown`、`test_interactive_gate_includes_total_time_and_gpu_reserve` 与 `test_selection_uses_frozen_overall_tool_threshold_and_long_fact_hits`，结果 **3 passed in 1.64s**，日志 `/tmp/rag-phm-research/warm-unknown-critic-green.log`。

另重新执行原完整样本反例：30 tools + 3 long、正常指标全部达标时，quality 与 interactive 均为 True；仅一条 load_duration=None 时，quality=True、warm_ttft_pass=None、interactive=False。分别令一条 gpu_before=None、gpu_peak_mib=None、gpu_before.total_mib=None，也都保留 quality=True、gpu_reserve_pass=None、interactive=False。日志 `/tmp/rag-phm-research/warm-unknown-critic-complete-sample.log`。全程使用纯数据与无 GPU 测试，没有干扰正在运行的模型评测。

## Delivery Evidence Audit

**Date**: 2026-09-12
**Review target**: `docs/research/phm-16gb-model-selection.md` 交付草稿、`data/model_capacity/`、`data/opencode_capacity/`，以及已指明的共享前置条件和分类修正证据。
**Mode**: 只读统计与推断边界审计；仅追加本报告。未修改原始结果或主报告，未运行 GPU、全量测试或在线模型请求。9B OpenCode 在审计时仍继续写入结果，下述具名样本是已完成的快照，不代替主任务最终终值。
**Conclusion**: 本轮没有发现新的 Critical/High 代码阻断。交付报告仍须完成以下统计限定、资源未通过项与附件归档；尤其不能把当前 9B 全 GPU 共享路径写成全部验收通过。已有 F-10–F-14 实现裁决保持有效，模型实测未达到某条门槛不等于评测代码缺陷。

### Verified Counts and Evidence Types

| Artifact | Independently checked result | Permitted interpretation |
|---|---|---|
| `qwen35-9b-tools.jsonl` | baseline、非 thinking、temperature=0：6/30 | native 合成任务基线 |
| `qwen35-9b-strict-tools.jsonl` | strict、非 thinking、temperature=0：27/30；tool_selection 4/5、dependent_tools 3/5、untrusted_evidence 5/5，其余三类各 5/5 | 总体 90% 达到预设 aggregate 质量线；需要调用工具的三类合计 **12/15=80%**，应并列呈现。它们的 evidence_kind 是 simulated_tools，不能称为真实 OpenCode 任务 |
| `qwen35-4b-tools.jsonl` | baseline：5/30 | 不能由长输入事实正确推断短任务契约也正确 |
| `qwen35-4b-shared-strict-tools.jsonl` | strict：15/30；三类工具任务 0/15，三类直接回答/抽取 15/15 | 该原生协议下工具契约没有通过；真实 OpenCode 个别受控任务是另一种证据 |
| `qwen3-tools-32k.jsonl` | 8B 13/30；14B 14/30 | 与草稿一致；旧评分版本的限制见下文 |
| `qwen35-4b-context.jsonl` / `qwen35-4b-shared-long.jsonl` | 依 seed 重建目标并用当前 fact_hits 独立核对：隔离 8K–128K 每窗口 9/9，共享 64K 9/9；对应旧严格 score 均为 0 | 可报告 fence 容忍的事实命中；必须保留旧格式失败分数及派生规则 |
| `qwen35-4b-code_fix-1..5` / `qwen35-4b-rag-fixed-1..5` | 各 5/5 受控 OpenCode 任务通过；read/edit、RAG 结果、模型归属和独立验证均有记录 | 固定任务重复验证；不估计通用编码或任意知识库成功率 |

9B strict 的两个依赖失败样本会先发不带型号的错误 query，再重试成功；其最终答案正确，但固定契约按非法参数及额外调用判失败。另一个 tool_selection 失败为最终 JSON fence。报告应保留这些失败类型，不能统一写成事实答错，也不能只看最终 JSON 就把原分数改为通过。总体 90% 与工具子集 80% 是两个分母，不应事后改写冻结 aggregate 阈值来混淆二者。

### Shared Resource Boundary

`qwen35-9b-shared-auto-verified-long.jsonl` 已有三个完整 64K 长样本，实际 prompt 为 56832/56835/56831，三处事实共 9/9，TTFT 21.08–21.61s，full_gpu。其前置正控 `/tmp/rag-phm-research/rag9-auto-positive-verified-v1.json` 在 `results[].content` 中命中标记，admin health 同时记录 reranker 的 cuda/loaded=true、degraded=false；整卡基线为 5012 MiB。该证据与此前空正控已经区分。

| Completed shared sample | GPU peak / total MiB | Remaining MiB | Frozen 768 MiB reserve |
|---|---:|---:|---|
| 9B verified long seed 1 | 15491 / 16303 | 812 | 通过，超门槛 44 |
| 9B verified long seed 2 | 15502 / 16303 | 801 | 通过，超门槛 33 |
| 9B verified long seed 3 | 15514 / 16303 | 789 | 通过，超门槛仅 21 |
| `qwen35-9b-auto-code_fix-1` | 15530 / 16303 | 773 | 通过，超门槛仅 5 |
| `qwen35-9b-auto-rag_update-1` | 15536 / 16303 | **767** | **未通过**，低于门槛 1 |

两项真实 OpenCode 任务本身均成功；其中 RAG 编辑的资源结果须保留为未满足冻结余量，不能四舍五入为“约 0.8 GiB，已通过”。这些值是每 0.5s 整卡采样观察到的峰值，不保证覆盖采样间的瞬时尖峰；如此窄的余量不能描述为充足安全空间。若改用 CPU reranker 或其他分配，应把该配置的结果作为新变体，不能把当前全 GPU 的任务成绩自动移植为其性能成绩。

真实 OpenCode 上述 session 的 input usage 仅约 3690–4278 tokens。其成功证明短工具链在分配 64K 的服务上可运行；填充约 56.8K 的证明来自 native long 三样本，尚不能宣称真实 OpenCode 已在接近 64K 的累计历史下验证完整工具任务。单用户串行、检索模型共同驻留也不代表同时进行多请求推理。

### Reporting Qualifications to Preserve

- **suggestion (must-fix for final claims)**：`qwen35-9b-shared-auto-thinking-tools.jsonl` 的 21/30 必须附 `/tmp/rag-phm-research/shared-precondition-correction.json` 的排除说明。旧正控 `rag9-auto-positive.json` 为 total=0，标记仅出现在回显 query；当时基线 2689 MiB，仅有 embedding 驻留，不能用于完整共享 RAG 的显存结论。该变体还同时使用 thinking=true、temperature=0.6，不能将其与非 thinking/temperature=0 的差异全部归因为 thinking。
- **suggestion (must-fix for final claims)**：旧 `qwen35-4b-rag_update-2` 原始 score=0 保留。对保存的 session 调用当前 verify_session 已独立得到 infrastructure_available=false，应在派生统计中标 retrieval_unavailable/score=null 并解释 top_k 缺省的工具进程故障。修复后的 fixed-1..5 是独立的一组重新执行，不能与旧版同 seed 成功样本合并扩大样本数。
- **suggestion (must-fix for final claims)**：旧 permission_probe-1 的路径核验不成立，不算安全绕过，也不计模型能力失败；absolute-2 才是有效的拒绝读取证据。permission probe 不编辑文件，artifact validator 为 false 不妨碍独立权限断言；它应与代码/知识任务质量分开列示。该历史 4B effective config 仍为 grep=allow，不能回填成新版权限策略；新 9B 两个有效配置已观察到 grep=deny、相同主/小模型和固定文件权限。
- **suggestion (must-fix for final claims)**：OpenCode 的 code_fix 与 rag_update 各五次使用同一 prompt 和同一初始内容；独立 hash 检查均只有一个 before hash 和一个 after hash。run_case 的 seed 影响标题和 AST 检查数值，没有改变这两个任务输入，也没有传入模型采样 seed。草稿 §12 的“五个不同 fixture”只能用于真正变化的 native fixture，应将 OpenCode 标为固定任务重复运行。
- **suggestion (must-fix for final claims)**：旧 8B/14B 和 4B native 工具结果缺少 generation step，不能从其 flat tool_events 补证依赖轮次。保留 manifest/code hash 和“历史评分版本”限定，不把它们静默视为经过 F-13 后的同版评分。早期 allocation 缺少 context_allocated 的项目保持 unknown；4B 256K 旧 timeout 行的 elapsed_s/GPU 也仍为 null，只能说明按当时 300s 预算失败，不能回填实际时长或峰值。
- **suggestion (must-fix for final claims)**：9B 的 128K/256K 目前只有短 allocation：128K full_gpu、256K partial_cpu；不能从 READY 成功推断填充输入或共享交互通过。不同 quantization、policy、thinking、temperature、窗口、placement、RAG 驻留及协议分别列示，原始 score 与派生 fact_hits 不互相替代。
- **suggestion (must-fix for final claims)**：保留开发入口、现有 Ollama all-interface daemon、外部 PHM gateway/数据库尚需接入、RAG packing 仍为原保守预算等现有部署限制。需要凭据的生产场景没有通过本次无密钥本机部署自动验收。

### Artifact and Gate Closure

**praise (non-blocking)**：本轮逐行核对现有 native JSONL 的 manifest_sha256 与对应 manifest 文件 SHA256，没有不一致；模型、工具事件、原始失败和历史配置仍被保留，能够复查统计修正。

当前 `.gitignore:30` 的 `data/*` 排除了 model_capacity 与 opencode_capacity 原始结果。REQ-011 的交付必须显式纳入可分发的结果附件或归档索引，包含 manifest、结果、必要 session/diff/validator、共享正控与修正映射；不能只交付引用本机 `/tmp` 的报告。附录应写明 raw path/hash、派生分类和排除理由，保持原始 JSON 不改写。

本轮读取了 defender 的注册表污染修复归档和日志：原 4 维测试缺 tmp_data_dir 的隔离问题有写入前安全红和 7 项定向绿；完整离线矩阵由 defender 执行一次，**1247 passed、8 skipped、3 warnings、97.45s**，其归档记录真实 embedding_registry.db 前后 SHA 一致。这里只审阅该证据，没有重复运行矩阵；这些结果不得简化为所有项无跳过、无警告或 critic 自行执行。

审计时 tracking 仍只有 F-01–F-09 的设计态和 pending 列。最终需合并本报告 F-10–F-14 与 defender 的实现证据、真实提交、验证命令和永久回归，并按仓库要求填写关闭状态；本轮没有因文档尚在收尾而另造代码 finding。最终推荐章节应依据完整终值明确“通过了哪些任务、哪条资源或能力线尚未通过”，不把全部模型指标通过作为交付受限配置建议的前提。
