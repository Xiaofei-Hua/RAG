# Critic Review — PHM System Boundary

**Date**: 2026-09-12
**Target**: `requirements.md`、`design.md` v1 及审查期间补充的 `v2 Review Decisions`、`tasks.md`。
**Mode**: 完整 critic + STRIDE，聚焦冷路径系统评测及部署配置；不涉及真实维护决策或算法控制执行。
**Scope**: 独立阅读 RAG、锁定 Web/OpenCode、Java DTO/controller/service 和算法框架源码；关联仓库只读。没有运行 GPU、启动其他服务、修改业务代码或关联源码。本次仅创建此报告。

## Decision

**v2 设计准入通过。** 初次核查的四项 High 边界均已被 `design.md:35`–`:40` 的具体方案处理，没有剩余 Critical/High 设计级编码阻塞。可先实施并验证实际 OpenCode + LLM + RAG 的合成契约回放；缺少 Java/数据库/指定算法实例时继续保持 `full_system_verified=false`。

本结论不代表实现已验证，不认可尚未产生的长历史或 live 成绩。四项 findings 的 `status: open` 保留，tracking 应记录“设计已处理、实现待红绿”，不得标 closed。异步轮次、真实权限和输出路径的实施验收列在后文；它们不要求改动任何关联仓库。

## Findings

### F-01 — Schema-valid HTTP responses do not prove the required PHM sources succeeded

- **label**: issue (blocking, must-fix; v2 design addressed)
- **id**: F-01
- **severity**: High。模板 §2 High(a)：常见成功路径成立，但业务失败包装和结果归属边界未闭合，可能违反 REQ-005 的不可用/null 约定；本项属于冷路径评测。
- **location**: v1 `design.md:17`、`:21`；`../data_module/src/main/java/com/project/phm/controller/UnifiedSortieController.java:122`；`../data_module/src/main/java/com/project/phm/service/UnifiedTimeSeriesService.java:53`–`:76`；对应 REQ-004/005/006。
- **symptom**: Java 时序 controller 始终返回 ResponseEntity.ok；service 将各源异常捕获为 `SourceRawResult(null, reason)` 后仍构造 `ApiResult.success(dataList)`。因此 HTTP200、code200、合法 schema、data=[] 与 local/sansan/hangxin 的 total=0/error message 可同时出现。仅做端点/schema 就绪检查会接受没有必需数据的环境。算法 `/state/1` 另只提供当前结果，访问成功本身不能证明它属于本次设备、时间范围、实例/版本或本次算法执行。
- **impact**: 基础设施失效或历史结果可能被归为模型答错，或把部分可用链路写成完整 PHM live 成功；回放/只读结果查询的能力归属也会被扩大。
- **root_cause**: 传输成功、DTO 合法、场景必需来源可用和业务证据关联原先没有分别定义。
- **recommendation**: 冻结每个场景的 required components/sources、可信参数映射和请求/响应关联字段。必需 source 失败、必需证据为空或服务返回与已发送参数不符时，输出 contract/infrastructure 状态及 null。合法的模型错误选参仍按能力失败处理，不以基础设施 null 隐藏。记录各节点为实际执行、读取既有结果或合成回放；只读算法依据不能扩大为已测算法计算吞吐。
- **verification**: 在 `tests/` 固化 HTTP200/code200 但必需 local source 失败、可选未用 source 失败、错误/旧版本结果、模型主动选错相似设备、正确参数却收到错误设备、replay 混入成功 live 节点等负控。只有所有场景必需节点及业务关联有效时才允许 live 标记；缺失环境不得自动切 mock 后保持 live。
- **status**: open

**v2 resolution**: `design.md:39` 已加入 required source、非空必需数据、完整业务关联和逐服务真实请求门禁；`:17` 明确回放不证明 Java/数据库/算法已被调用。按“本场景只读业务证据闭环”的限定准入；训练、计算吞吐或新一次 inference 的归属须有对应执行证据才可另作声明。

### F-02 — Session usage alone cannot supply the promised actual input evidence

- **label**: issue (blocking, must-fix; v2 design addressed)
- **id**: F-02
- **severity**: High。模板 §2 High(a)：真实输入和缺指标边界是本功能的验收前提；错误解释计数会直接改变被报告的系统容量。
- **location**: v1 `design.md:11`、`:15`；`../opencode-v1-src/packages/opencode/src/session/session.ts:338`–`:379`；对应 REQ-003/004/006。
- **symptom**: 锁定 OpenCode 的 getUsage 将缺失 input/output/cache 指标归为 0，并从 inputTokens 减去 cache.read/cache.write 后存入 session tokens.input。它没有按 system/user/tool/assistant 分别返回真实 provider token 数。相同导出 0 既可能是缺失值，也可能被误读为真实零；带 cache 的 64K 请求若只看 input，可被低估为新计算的少量 tokens。导出历史仍存在，也不等于每条内容实际进入最终 provider 请求。
- **impact**: 容量、截断、压缩后有效历史及 role 占比可能失真；未知 usage 被误分类为截断或零输入，不能满足真实入模证明。
- **root_cause**: 把 OpenCode 内部计费/汇总字段当作无损 provider usage 和实际逐角色请求记录。
- **recommendation**: 在 RAG 内提供固定 Ollama 上游 recorder，保存本次实际 messages/tools、请求/响应 hash、原始 usage 及计数来源。provider input 优先；导出只在已知完整时使用 input+cache.read+cache.write，total 含输出不能冒充 input。逐角色 tokenizer 数量标为本地估计；缺失保持 null。recorder 限定 loopback、固定路径/模型和自有目录，不记录认证值，不改变被测请求语义。
- **verification**: 永久负控覆盖 64K 输入中大部分命中 cache、provider 缺 usage 而 session 内为 0、total 含输出、请求内容被上游压缩而历史导出仍完整、recorder 超时/拒绝/断流。确认请求级记录能关联 session/round/generation，失败层可识别，不把 recorder 自身的限制命名为模型窗口上限。
- **status**: open

**v2 resolution**: `design.md:36`–`:37` 已明确 recorder、原始 usage/null、token 来源及 per-role 估计；`:40` 将梯度定义为历史数据 tokens，并为 system/tools/output 另留预算。方案可在 RAG 内实施，不需要改 OpenCode。recorder 的大小上限须容纳预设最大有效请求及序列化开销，超限时记录具体失败层。

### F-03 — Re-fetching evidence can conceal history loss after compaction

- **label**: issue (blocking, must-fix; v2 design addressed)
- **id**: F-03
- **severity**: High。模板 §2 High(a)：历史丢失与恢复的判别缺失，会绕过本任务寻找首个失败点的验收边界。
- **location**: v1 `design.md:11`、`:15`–`:17`；`../opencode-v1-src/packages/opencode/src/session/compaction.ts:273`–`:317`、`message-v2.ts` 的 compacted tool 输出转换；对应 REQ-003/004/006。
- **symptom**: 旧历史的首部事实被压缩/清除，但后续业务工具仍能按设备 ID 再取回同一事实，最终报告正确。只检查最终 JSON 和 summary 计数会把恢复成功误记为历史保留。锁定 OpenCode 还可独立执行 prune，仅设置 `tool.state.time.compacted`，不必产生新的 summary；完整旧工具正文仍可能存在于存储记录，而未进入下一次模型请求。
- **impact**: 无法区分实际上下文保留、摘要保留、检索恢复和最终业务完成；“整体系统在长历史后仍能完成任务”会被错误外推为“原始长历史完整入模且未丢事实”。
- **root_cause**: 业务工具可补回证据，且归档历史与实际 provider 输入不是同一集合。
- **recommendation**: 分离禁止重取的 history-only probe 与正常开放业务工具的 recovery 阶段。前者由实际权限/工具可见性限制，后者保留完整 PHM 工作流。同时记录原文、摘要、pruned tool 状态和 recorder 实际请求，分别给出 verbatim/summary retention、retrieval recovery 和最终流程结果；自动压缩是观测边界，不自动等同业务失败。
- **verification**: 固化“原文和摘要均丢事实，工具重取后答对”负控，必须 history retention 失败而 recovery 可通过；“原文删除但摘要保留事实”应记压缩及摘要保留；单独 prune 无 summary 也须被捕获。每轮使用此前未问过的随机事实，并核对先前 assistant 答案或近期 prompt 未重新引入被测事实；重复回答已经刷新到近期历史的事实，不能证明原始首部事实保留。断言 history-only 阶段即使模型要求 read/RAG/业务工具，也不能获取补充证据。oracle 评分不可把正确答案回灌后续历史。
- **status**: open

**v2 resolution**: `design.md:38` 明确先做受限 history-only，再开放工具测 recovery，并用真实 recorder 请求核对实际可见事实；设计准入通过。实现必须包括独立 prune 标记，不能仅计算 `summary=true` 消息数。

### F-04 — Importing the upstream Vite configuration retains source-writing plugins

- **label**: issue (blocking, must-fix; v2 design addressed)
- **id**: F-04
- **severity**: High。模板 §2 High(a)：外置配置位置正确，但加载原插件后的文件输出边界未闭合，会违反用户已确认的关联源码只读范围。
- **location**: v1 `design.md:5`、`:31`；`../PHM_frontend/vite.config.ts` 的 AutoImport/Components；锁定 `unplugin-auto-import/dist/src-VZF9ZhCb.mjs:723`、`:778`、`:818`–`:831` 和 `unplugin-vue-components/dist/src-S1kwY0Q8.mjs:177`、`:229`；对应 REQ-001/007。
- **symptom**: 两插件在 TypeScript 项目默认开启 dts，按 Web root 输出 auto-imports.d.ts/components.d.ts；这两个文件实际受 Web Git 追踪。仅覆盖 host/proxy 仍保留该写入。另 Vite 按原始 req.url 遍历代理，命中首个规则立即 return；通用 /api 在前或族边界不包含 query 时，`/api/documents?page=1` 可能进入错误上游。
- **impact**: 启动外置适配仍可能改写用户不希望开发的组件，且真实浏览器请求未按业务归属转发。
- **root_cause**: 只迁移配置文件位置，没有迁移原插件输出副作用；代理选择依赖有序匹配及完整 URL 边界。
- **recommendation**: 使用上游锁定的同版本、同 resolver 重建这两个插件，仅将声明输出指向 RAG bundle；保留其他业务配置及原语义。具体路由族先于通用 fallback，明确匹配 /、?、结束边界。缓存/构建等本次生成物也应落自有输出位置；不向关联仓库应用旧补丁。
- **verification**: 在 RAG/tests 中用实际 Vite 和不同 fake 上游验证无 query、query、子路径、相似前缀、fallback、OpenCode 与 instance 路径；启动前后核对关联源码 Git 状态和 d.ts hash。不能只断言导出的配置字符串或靠只读文件权限让插件写入失败。
- **status**: open

**v2 resolution**: `design.md:35` 已明确同实现重建、RAG d.ts 输出、query 边界、优先级及真实 Vite/Git/hash 验证。REQ-001 的部署适配按此必要输出重定向解释，不扩展为修改 Web 业务源码。

## Implementation Verification Notes

- **suggestion (non-blocking)**：session 创建、历史 probe、业务 prompt、generation 与工具事件要有稳定关联。`prompt_async` 的成功回执只表示已接受；每轮等待本轮 user/message 对应的终态，不能拿前一轮已完成 assistant 或 204 当作当前完成。pending tool、权限/问题等待、超时、取消与部分结果要有明确状态；history probe 和业务阶段共同计入本轮 180s 预算，最长六轮的总时限写入 manifest。
- **suggestion (non-blocking)**：受限 probe 和业务恢复切换时恢复完整的有效 session permission 策略，保留 oracle、外部目录及其他工具的 deny。锁定源码 `session/prompt.ts:1060` 的 `PromptInput.tools` 会替换 `session.permission`，不能用部分 allow 当作原白名单恢复。已有 `PATCH /session/:id` 接受 permission（`server/routes/instance/httpapi/groups/session.ts:49`、`:227`），但 handler 实际追加合并规则（`handlers/session.ts:194`），`permission/index.ts:28` 按最后匹配规则裁决。因此每次提交完整 deny 基线及当前阶段白名单，验证最终有效权限，不能假定 PATCH 删除旧规则。串行等待本轮终态后再切换，错误/取消路径也不能遗失原约束。非内建 provider 的原生 `X-Session-Id`（`session/llm/request.ts:198`）可作为 recorder 关联线索，同时保留每轮和每次请求编号；无需记录认证 header。上述稀疏 checkout 未落地文件通过锁定 OpenCode HEAD 的 `git show` 只读核对。
- **suggestion (non-blocking)**：真值隔离原则可行。固定 fixture 另设只存在于 oracle 的无敏感 canary，以锁定 OpenCode 的实际 read/grep/外部目录权限和每个固定业务工具做负控。canary 不得进入可读文件、错误正文、RAG 索引、grader 反馈或 recorder 请求。公开业务证据自然包含可推导答案，不能用“所有答案字符串都不出现”这种错误断言代替 oracle 隔离。
- **suggestion (non-blocking)**：冻结每个工具的 request/envelope/业务标识 schema、必需/可选 source、输出大小和单位/时间规则；fixture 从这些契约生成。最终正确字段、证据来源链、调用依赖及 history-only 结果分别计分，未知基础设施不进入能力 0 的分母。三个不同 seed 才是三份数据变化，相同 seed 重跑只是重复。
- **suggestion (non-blocking)**：每个梯度使用独立 session/输出和可追溯配置；增长原历史、压缩后的请求和按需读取大文件分别命名。仍在运行、样本不足、上下文被 recorder/OpenCode/provider 拒绝或 usage 缺失都保留具体状态。相邻档细化不得覆盖首次失败和原梯度数据。

## STRIDE and Invariants

| Category | Reviewed boundary | v2 control and remaining verification |
|---|---|---|
| Spoofing | PHM 服务、模型与回放身份 | 必需组件逐请求证据、固定模型/provider、synthetic/full_system_verified；F-01/F-02 |
| Tampering | 模型参数、历史及最终报告 | 业务 ID 映射、无任意 SQL/URL/命令、初末 hash、oracle 在外、阶段受限工具；F-03 |
| Repudiation | 实际入模、压缩、结果来源 | recorder 请求/raw usage、工具及 session 关联、manifest/hash；F-02/F-03 |
| Information disclosure | oracle、上游认证及其他工作区 | read allowlist、external_directory deny、固定路径、recorder 不存认证值、0700/0600；实际 canary 负控待实现 |
| Denial of service | 长历史、流读取、串行共享 GPU | 每轮/总预算、请求大小上限、768 MiB/3 GiB、仅取消自有资源；必须区分 recorder 限制与被测系统限制 |
| Elevation of privilege | Web 插件输出和模型工具 | 不修改关联源码、RAG 输出重定向、固定只读工具及报告权限；F-04 |

- **praise (non-blocking)**：v1 已拒绝在 live 缺失时自动转 mock 后保留 live 标记，且明确 actual OpenCode/LLM/RAG 仍可独立运行；没有把等待环境误当作环境已可用。
- **praise (non-blocking)**：全新增实现/fixture/测试位于 RAG，模块级 RESULTS_DIR 可重定向，不新增 shared_state 或更改热路径评分；回滚范围和用户新 steering 一致。
- **praise (non-blocking)**：v2 把原始输入、缓存、摘要保留与业务恢复分别处理，能够如实报告“系统仍能完成任务但原历史已压缩”的有用结果。

## Handoff

交由独立 defender 按五步决策树裁决并归档 tracking。四项 High 已在设计层有明确最小修订，允许按 v2 进入红绿实现；真正 closed 仍需实际修复提交、验证命令和永久回归。关联仓库只读，当前完整 PHM live 环境缺口继续显式保留。

## Recorder and Corpus Implementation Review

**Date**: 2026-09-12

**Target**: `scripts/phm_system_eval/{recorder,corpus,web_adapter}.py`、对应永久测试及 `data/phm_system_eval/corpus-v1`。

**Scope**: 独立阅读实现和锁定 Java/Starlette 源码，只新增 RAG 内测试并更新本报告。没有运行 GPU、启动关联服务、修改实现或关联仓库。Web 实机浏览器验证由主 Agent 完成，本轮不重复声称为 critic 自行执行。

### F-02 Implementation Adjudication — Disconnect Ownership

初始实现的正常请求、缺 usage 和上游等待 deadline 路径成立，但请求/响应中断的所有权边界仍有 High 级缺口（模板 §2 High(a)，仅影响冷路径测量及自有连接，不涉及 RAG 热路径）。以下归入原 F-02 的失败证据验收，不另造重复 finding：

| Reproduced path | Initial symptom | Minimal repair and verified result |
|---|---|---|
| 上传部分 body 后收到 `http.disconnect` | `request.stream()` 抛 `ClientDisconnect`，没有 `record.json`，无法把取消和未运行分开 | 显式捕获并归档 `client_cancelled`、partial request、usage=null；上游零调用 |
| 向下游 `send()` 半途断开 | app 返回时 upstream 未 close，生成器稍后清理报 `Attempted to exit cancel scope in a different task than it was entered in` | response `__call__` 负责终结和清理；生成器内只对下一块 await 设剩余时限，无 cancel scope 跨 yield |
| 下游不读且不发 disconnect | 和上一项相同的资源/归档失效，不能只靠上游读超时处理背压 | response 所有者整体 deadline 包含下游 send，50ms 负控记录 `recorder_stream_timeout`，关闭自有上游并保留已接收部分 |

根因位于红版本 `recorder.py` 的 completion 上传异常处理及 `stream()` 中横跨 `yield` 的 `anyio.fail_after`。取消可能发生于生成器外的 ASGI send；此时生成器内 `except/finally` 不是可靠的响应生命周期终结点。主 Agent 现已将清理移入 `RecordedResponse.__call__` 的 shield finally，归档发生在自有 response/client 关闭后；无正常完成标记的上游 EOF 也归为 `upstream_incomplete`。

**Implementation verdict**：当前上述三条路径已修复，独立永久负控全部通过；本范围没有剩余 Critical/High 实现阻断。F-02 整项仍为 open，后续真实 session 的实际输入关联及提交/回归 tracking 尚未完成。

超时传输的测试直接捕获 ASGI `send` 字节及落盘 `response.body`，不要求中断的流伪造完整 HTTP 结束。Starlette TestClient 在没有最终 `more_body=false` 时不会将内部 BytesIO seek 回首部，`response.content` 因而可能是空；不能把该适配器行为误判为 recorder 已丢部分证据，也不能为使它呈现非空而延长生产 deadline。

### F-01 Implementation Adjudication — Direct CSV Contract

独立核对 `CsvController.java:595`–`:597`，直接 `/api/csv/query-timeseries` 只返回 `ApiResult.success(resp)`；其 `ApiResult` 空 source 字段省略。旧 corpus 复用聚合设备的 envelope，额外提供 local/hangxin/sansan，不能用于要求真实直接 CSV 返回这些字段。

Defender 先写 `tests/unit/test_phm_corpus_contracts.py` 红回归，主 Agent 将原始 CSV response 改为 code/message/data，并把设备/架次到固定 tableName 的关联标为 `trusted_scenario_to_table_mapping`。Critic 独立将该文件纳入最终绿色矩阵。不能把人工附加 context 冒充服务原始字段；真实 CSV controller 不按 airplaneNum/flightNum 筛选，单位与业务归属仍依赖可信场景配置。此项最小修订已验证，F-01 仍等待整体 live readiness/错误来源负控及 tracking 提交证据。

### Verified Evidence and Remaining Scope

- **praise (non-blocking)**：recorder 向固定上游逐字节转发原请求、保存消息/工具的原始 JSON 和 hash，incoming Authorization 不转发也不记录。模型名严格匹配，重定向不跟随；原始 provider input 含缓存，不再减 cache，缺失/布尔/负数计数保持 null。逐角色字段命名为 `role_text_tokens_estimated`，没有把它命名为服务端真实角色 token 数。
- **praise (non-blocking)**：corpus 将业务与历史 filler 的 RNG 分离。独立只读核查旧 `corpus-v1` 全部 24 份 manifest 的逐文件 hash 均匹配；每个 seed 的 scenario、telemetry、两份 manual、初始 report 和 oracle 在八种长度中一致。六个 probe 值互异、在公开历史中各出现一次，oracle canary 不在工作区。历史测量值/目标为 0.9814453125–0.9995574951171875，三个 seed 的本地 tokenizer 标识固定。
- **suggestion (non-blocking)**：旧 corpus-v1 的哈希正确只证明内容未变，不证明旧 CSV envelope 已修复。修复后使用新的独占语料版本及 manifest，保留旧版本的来源；不能覆盖旧原始输入后复用原成绩。
- **suggestion (non-blocking)**：当前语料与 recorder 测试不证明真实 OpenCode 无法读取 oracle，也不证明 history-only 禁工具、compaction/prune 或末端事实入模已通过。后续 runner 必须执行原 F-02/F-03 的真实权限、fresh fact、raw request/usage、终态及负控；实体任务等尚未调用节点继续标未验证，`full_system_verified=false` 不变。

### Commands and Evidence

以下均在 RAG 工作树运行，不使用 GPU。新增永久负控位于 `tests/e2e/test_phm_recorder_boundaries.py`：

```bash
uv run --frozen --no-sync pytest tests/e2e/test_phm_recorder_boundaries.py -q
# 初始 1 failed / 3 passed：上传 ClientDisconnect；phm-recorder-critic-red.log

uv run --frozen --no-sync pytest tests/e2e/test_phm_recorder_boundaries.py::test_recorder_closes_upstream_when_client_disconnects_during_body_send -q
# 新增 send/disconnect 先红：phm-recorder-send-cancel-red.log
# 再加入持续背压参数，两个红用例：phm-recorder-send-deadline-red.log

uv run --frozen --no-sync pytest tests/e2e/test_phm_recorder_boundaries.py -q
# 修复后 6 passed in 1.85s：phm-recorder-critic-boundaries-green.log

PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest tests/unit/test_phm_provider_recorder.py tests/unit/test_phm_system_corpus.py tests/unit/test_phm_corpus_contracts.py tests/e2e/test_phm_recorder_transport.py tests/e2e/test_phm_recorder_boundaries.py -q
# 16 passed in 2.91s：phm-recorder-corpus-critic-final-green.log
```

上述日志均位于 `/tmp/rag-phm-research/`。直接 CSV 的独立 red/green 证据另见 defender 报告及 `phm-corpus-contract-red.log`、`phm-corpus-web-defender-green.log`。`git diff --check` 通过；当前 venv 无 ruff 可执行文件，未宣称 lint/format 已通过。

### Additional Origin Guard

- **suggestion (non-blocking, accepted and verified)**：`create_recorder` 的 `url.username` 真值检查遗漏了空用户名、非空密码的 URL。纯单元负控使用 `http://:synthetic-password@127.0.0.1:11434`，初始未拒绝并创建归档目录；后续 upstream 字段若落盘就会包含该配置值。当前实际使用的无凭据 loopback origin 不受此问题影响。主 Agent 已实施最小修复：在创建目录前使用 `url.username is not None or url.password is not None` 拒绝任何 userinfo。永久用例为 `tests/unit/test_phm_recorder_origin.py::test_fixed_upstream_rejects_password_with_empty_username_before_creating_archive`，初始 1 failed in 2.55s，独立修复后 1 passed in 1.79s；日志 `phm-recorder-origin-{red,green}.log`。命令为 `PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 uv run --frozen --no-sync python -m pytest tests/unit/test_phm_recorder_origin.py -q`。这条额外配置负控单独计数，不重复加入上面一次运行的 16 passed。

## Session and Runner Implementation Review

**Date**: 2026-09-12

**Target**: `scripts/phm_system_eval/session.py`、`runner.py` 及永久负控；锁定 OpenCode `prompt.ts`、HTTP session handler、`tool/tool.ts` 只读核查。

**Decision**: 下述已复现边界经主 Agent 修复后，独立定向矩阵 **20 passed in 1.83s**。当前 session/runner 范围无剩余 Critical/High 实现阻断，可进入真实会话 pilot。这个结论不代表 pilot、长历史或完整 PHM live 已通过；原 findings 仍需提交、实际测量与 tracking 后才能 closed。

### F-01 — Valid Evidence and Failure Attribution

初始 `runner.summarize()` 只按 OpenCode `state.status=completed` 收集工具名，造成三种可复现的 High(a) 冷路径评分失效：bridge 的 `invalid_arguments/available=null` 也满足必需工具；模型 schema 错参被当作基础设施不可用；completed 的非 JSON 输出被忽略后仍算完成，JSON list 则抛 AttributeError。

现已按原始输出语义划分：业务工具只有 `available=true/status=evidence_returned` 才算有效证据，RAG 需要有效 transport/status/非空 results；参数错误单列，未恢复的参数错误不能满足必需工具，也不通过 null 隐藏为基础设施故障。无效结构/不可用结果得到 unavailable，后续真实成功可恢复该工具，同时保留尝试轨迹。错误文本负控依据锁定 `tool/tool.ts:24`–`:32` 的 `InvalidArgumentsError` 模板。

`run_case` 现也在准备/前置异常时归档 `infrastructure_unavailable/score=null/full_system_verified=false`；不会因 Entity 建立请求失败而只抛出异常、留下无状态的案例目录。永久负控直接触发准备阶段 ConnectError，核对返回值和 result.json 一致。

### F-02 — Attributed Turns, Unknown Metrics and Abort

| Boundary | Initial result or reviewed behavior | Final implementation and verification |
|---|---|---|
| 排队 204、idle 与上一轮答案 | 已有代码能等待新 user，而非复用旧 assistant | 进程内 HTTP 负控保持 timeout，不输出旧答案，只请求自有 session abort |
| 外层取消 | 初始不会 abort detached OpenCode 工作 | 已派发请求取消时 shield abort 自有 session，然后重抛 CancelledError |
| deadline 已过 | `max(0.001, remaining)` 仍允许派发新 prompt | 显式进入前及 dispatch 前检查；过期负控为零派发 |
| 消息返回 `[{}]` | 错误处理后再次在最终 text 提取抛 KeyError | 验证 envelope 后才保存 messages，返回 transport_error/空 text 并清理已派发会话 |
| abort 未确认 | 原先不检查 HTTP 状态和 Boolean 响应 | 只有成功 HTTP + JSON true 才 verified；503/false 负控不确认，矩阵停止而不与旧会话重叠 |
| 已知与未知 usage 混合 | 初始丢未知 input/缺 estimate，错误得出 history_truncated=false | 有明确截断则 true；否则任一必要指标缺失为 null；仅全部可判定时为 false |

当前完成判定同时要求本次新 user、对应 assistant parentID、完成时间/finish 和 session idle；没有把 prompt_async 的接收回执当作完成。该归因依赖本评测器独占、串行操作自有 session；没有宣称支持多个控制器同时向同一个 session 写入。

额外源码复核确认：无有效自有 session_id 时不采集 recorder 的 null session 记录；GPU 采样保留缺测数，已知余量达标但存在缺测时 resource_gate=null，已知违规仍可明确 false；未完成 probe 的 strict/fact 指标全部为 null。已知最大 input/最小余量等观测数仍需与完整性 gate 一起解释，不能单独充当完整测量证明。

### F-03 — Mapped Facts and History Claims

初始 `grade_probe` 以 `value in text` 评分，将两字段的答案互换后仍能获得全部 fact_hits。现按解析对象的 key→value 配对判定；合法 JSON 围栏可以事实正确而 strict 格式不通过。新增 swapped-values 负控及原有围栏正控一起通过。

`history_parts_ever_present_in_requests` 已明确改为“曾经出现”，不能表示最后一次请求仍保留全文。当前归档完整 recorder 请求和 compaction/prune 信息，可用于后续逐轮原文/摘要/恢复归因；此字段的 any 结果本身不提供最终保留结论。

各 probe 的六个事实分三次问出，较早轮的成功不等于六个事实都在最大压力的最后一轮被保留。报告须保留轮次、所处历史规模、事实位置及最后一轮的独立结果。业务 `score` 是最终文件/必需工具证据的指标，不替代 history retention、资源、usage 完整性或 full_system_verified。

### Tests and Evidence

新增永久测试仅位于：

- `tests/unit/test_phm_session_critic_boundaries.py`：交换答案、混合未知输入、缺 estimate、无效工具参数及不可解析业务输出。
- `tests/e2e/test_phm_session_critic_transport.py`：排队、外层取消、自有 abort、过期禁止派发、异常消息及 abort 的 HTTP/Boolean 确认。
- `tests/e2e/test_phm_runner_critic_availability.py`：前置失败归档 null、abort 未确认时停止后续案例。

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 uv run --frozen --no-sync python -m pytest tests/unit/test_phm_session_critic_boundaries.py -q
# 初次 4 failed / 3 passed：phm-session-scoring-critic-red.log
# grade_probe/usage 三项在该次加载前已由主 Agent 修订；不将它们冒称为本次红证据。

PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 uv run --frozen --no-sync python -m pytest tests/e2e/test_phm_session_critic_transport.py -q
# 初始 3 failed / 1 passed：phm-session-transport-critic-red.log
# 修复后原四项 4 passed in 2.51s：phm-session-transport-critic-green.log

PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest tests/unit/test_phm_session_evidence.py tests/unit/test_phm_session_critic_boundaries.py tests/e2e/test_phm_session_transport.py tests/e2e/test_phm_session_critic_transport.py tests/e2e/test_phm_runner_critic_availability.py -q
# 含新增 abort 确认/矩阵停止等负控：20 passed in 1.83s
# /tmp/rag-phm-research/phm-session-runner-critic-final-green.log
```

没有运行 GPU、真实 OpenCode 会话或完整 PHM live。只改上述测试和 critic 报告；AST 检查通过，三个文件最大行长均不超过 100。当前报告记录实现准入，未提前关闭原 F-01/F-02/F-03。

## Derived Analysis Review

**Date**: 2026-09-12

**Target**: `scripts/phm_system_eval/analyze.py`，范围仅派生统计。只新增 `tests/unit/test_phm_analysis_critic_boundaries.py` 并更新本报告；没有修改正在运行的 runner、其他实现或原始结果，没有运行 GPU/推理。

**Decision**: 未来请求误配和独立样本分母的两个已复现边界均已修复，最终独立矩阵 **7 passed in 1.91s**。当前新增派生统计模块无剩余 Critical/High 实现阻断；原 F-02/F-03 保持 open，等待 tracking/提交及实际测评交付证据。

### F-02/F-03 — Future Compaction Must Not Reattribute Earlier Probes

- **label**: issue (blocking, must-fix; implementation correction verified)
- **id**: F-02/F-03（原发现的派生统计实施裁决）
- **severity**: High，模板 §2 High(a)：常规短会话匹配成立，但真实长历史压缩会破坏每轮输入/保留证据的归属。本项属于原 F-02/F-03 的派生统计边界，不新增 RAG 热路径风险。
- **location**: 红版本 `analyze.py::analyze_case` 的 `prompt in _text(last_user)`、全案例 `matched[-1]`；锁定 OpenCode `session/compaction.ts:389`–`:435`。
- **symptom**: 压缩逻辑将旧 user 对话序列化到单个新 user prompt，因此未来压缩请求可包含早期完整 probe。初始分析会再次匹配并把未来请求作为早期轮次的最后输入。没有 user 起始时间时也照样输出已验证的输入/工具布尔值。
- **impact**: 每轮真实 input、原历史保留与禁工具证据可能被未来调用覆盖；把后来发生的行为当作较早 probe 已验证的行为。
- **root_cause**: 文本包含关系没有会话和时间窗口约束，完整旧文本也可能只是后续压缩材料。
- **recommendation**: 限定自有 session、该 user.created 到对应非 summary assistant.completed 的可证时间窗，并匹配本次完整 last-user；无法证明窗口或匹配时保持 null。
- **verification**: 新增未来压缩引用、外来 session、缺 user.created 三条永久负控，初始 **3 failed in 1.75s**；修复后连同既有分析测试 **4 passed in 1.79s**。日志 `phm-analysis-attribution-critic-{red,green}.log` 位于 `/tmp/rag-phm-research/`。
- **status**: open；当前实现修正已独立验证，tracking/提交证据仍待补。

真实只读反例来自已完成的 canonical `seed-01-history-49152`：round 1 的 12:27:11 UTC 请求实际 input=18408，round 2 的 12:27:29 请求为 37012；12:28:29 的未来 compaction 请求 input=34855 同时包含两轮全文，旧分析会把两轮都选成 34855。修正后的 `analyze_case` 在原数据上分别返回 **18408 / 37012 / 60495**，每轮只匹配一条，并保留当轮实际消息中的全文/工具证据。没有重写原数据或重跑模型。

### F-03 — Independent Seed Denominator

- **label**: issue (blocking, must-fix; implementation correction verified)
- **id**: F-03（原发现的独立样本分母实施裁决）
- **severity**: High，模板 §2 High(a)：常规三个不同 seed 正确，但重复或缺失 seed 会使完整性统计失真；仅影响冷路径测评派生统计。
- **location**: `scripts/phm_system_eval/analyze.py::summarize_gradient` 的原始行 facts 汇总与 `required_samples * 3` 分母。
- **symptom**: seed 1 重复一次，加 seed 2，得到 unique_seeds=2、missing_samples=1，但旧汇总仍将三个原始行的九个事实计入 expected=9，错误得到 fact_unknown=0。
- **impact**: 重复观测填补了缺失 seed 3 的三个独立事实槽，可能把两份独立样本写成完整的三样本事实验证。
- **root_cause**: 分子取所有原始观测，分母却表示计划的独立样本，计数单位不一致。
- **recommendation**: 在构建 facts 前按已知整数 seed 选取首条观测，并显式输出该策略；未知身份和重复观测仍单列，但不补足独立样本事实。不得按最高得分挑选重复观察。
- **verification**: 重复 seed 永久负控初始 **1 failed / 4 passed in 1.75s**，日志 `phm-analysis-denominator-critic-red.log`；修复后最终 **7 passed in 1.91s**，包含缺 final probe/部分 None、重复 seed 和未知 seed。未知 seed 用例首次运行时修复已生效，只记录绿色补强，不冒称红证据。
- **status**: open；实现修正已独立验证，tracking/提交证据仍待补。

当前实现以 `setdefault` 保留每个已知 seed 的首条观察，并输出 `fact_sample_policy=first_observation_per_known_seed`。重复 seed 负控为 scored=6、unknown=3；仅一个已知 seed 加未知 seed 的负控为 scored=3、unknown=6。business/report 计数仍与 samples 一样统计全部原始观察，unique/duplicate/unknown_seed/missing 单列，不把这两种计数混作同一分母。

已接受的新增字段明确报告 report_scored/report_unknown、final_probe_missing_cases、计划事实数及未知事实数，避免把仅完成部分 probe 的条件准确率写成三个 seed 全部完成。对应“缺 final probe 与部分 None”的永久负控已通过。

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest tests/unit/test_phm_system_analysis.py tests/unit/test_phm_analysis_critic_boundaries.py -q
# 7 passed in 1.91s
# /tmp/rag-phm-research/phm-analysis-critic-final-green.log
```

汇总中的已观察最大 input/最小显存余量不是所有计划样本完整可用的证明；读者需同时看样本覆盖和每案例 unknown/gate。当前分析只列已有结果的梯度，尚未产生结果的更大梯度仍为未测，不得由表中缺行推断通过或失败。模型可读性/保留指标只针对时间窗内的实际请求；没有匹配时保留 null，不用未来请求补足。

**praise (non-blocking)**：修正只重新解释已有证据，未覆盖原始测量。全文存在的布尔值表示该次匹配请求中能否找到逐字原历史，不等于事实语义保留率；最后一轮的三个新事实也不等于全部六个历史事实在最大压力下均已验证。所有派生行保留 `full_system_verified=false`。

## Bounded Delivery Review

**Date**: 2026-09-12

**Target**: `docs/research/phm-system-context-limits.md` 的 9B/4B 数字与结论边界，对照 `data/phm_system_eval/{system-v1,system-4b-v1}/analysis-final` 和原始 result/probe。

**Decision**: 本次有界交付复核没有新增 Critical/High。两张表共 **12 行**的业务 P/F/U、文件正确数、最终事实、实际 input、显存峰值/余量和一位小数耗时均逐字段一致；派生结果与 **36 份**原始 result 的核对无差异。只更新本报告，没有修改代码、主报告、原始数据或运行测评。

### Verified Counts

| Scope | Business P/F/U | Correct files | Final fact contract |
|---|---|---|---|
| 9B，全部 24 案 | 12/9/3 | 15/24 | 各档分母均为 9；与报告八行一致 |
| 9B，共同 8K–48K 四档 | 8/4/0 | 8/12 | 34/36 |
| 4B，已测 8K–48K 四档 | 8/3/1 | 9/12 | 27/36 |

每个已测长度均有三个不同的已知 seed，无重复、缺失或未知 seed。9B 的 72 个 probe 和 4B 的 36 个 probe 在派生明细中各有一条匹配的 provider 请求。36 案 `full_system_verified` 均为 false；9B 的 24 个显存 gate 均为 true，最小余量 2253 MiB；4B 的 12 个 gate 均为 true，峰值 11277 MiB、最小余量 5026 MiB。显存通过没有被写成业务或完整 PHM 通过。

发布用的两份 `summary.csv` 和两份 `cases.json` 与对应 `analysis-final` 文件逐字节一致。4B warmup 原始耗时为 33.13447970800189 秒，与报告单列的 33.1 秒一致；两个实际 recorder 配置的 tokenizer SHA256 相同，alias 分别为 9B/4B 的 ctx65536。

### Verified Interpretation Boundaries

- **praise (non-blocking)**：4B 8K seed 1 的最终输出确为数组，三个值均存在于该案真值中，但没有要求的键值绑定；seed 2 输出确为不完整 JSON。报告将其称作输出契约失效，明确不能据此断言内容完全未记住，没有把 27/36 写成纯语义记忆准确率。
- **praise (non-blocking)**：9B 64K 三案和 4B 48K seed 3 都是第三轮 business timeout，原始 `score=null`。9B 超时案中 seed 1/3 文件正确，4B 超时案文件也正确；报告仅将这些计入文件正确数，未改计完整业务成功或 0 分。
- **praise (non-blocking)**：4B 原始 canonical result 的梯度集合严格为 8192/16384/32768/49152，报告将 56K–128K 明示为未测，没有用此前 native 128K 补充 PHM 会话样本。
- **praise (non-blocking)**：9B 48K seed 1 最终 probe 的 input=60495，三段原文均在实际请求中，两个较早事实为 null、尾部事实正确；该 probe 的 assistant 完成时间为 1789216109192，实际 assistant summary 创建于 1789216109204，摘要确在其后。9B 56K 最终 probe input 范围为 48848–49400；报告没有把 HTTP 原文存在当作服务端完整消费或语义恢复。
- **nitpick (non-blocking)**：9B 48K 的两个早期字段实际输出 null；“未恢复”比“答错”更精确。这不影响命中计数，也不构成新的交付阻断。
- **praise (non-blocking)**：报告首尾均保留 Java/DM/IoTDB/新算法执行未连接的边界，并将 9B 称作受限候选；没有从少量场景或 96K 业务成功推导生产成功率、单调安全窗口或完整自主 PHM 已通过。

本轮仅运行离线 JSON/Markdown 对账和只读原始证据检查，没有重跑 GPU、后端测试或浏览器构建。主 Agent 提供的最终测试矩阵、浏览器、资产 build 和上游类型错误证据不在本次数字复核范围内，未冒称为 critic 本轮独立复跑。原 F-01–F-04 的闭环状态仍按 tracking 的提交与验证列处理。
