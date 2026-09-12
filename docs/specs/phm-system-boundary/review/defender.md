# Defender Review — PHM System Boundary

**Date**: 2026-09-12

**Target**: `requirements.md`、`design.md`（含 `v2 Review Decisions`）、`tasks.md`、`review/critic.md`。

**Scope**: 独立源码评审；只写本报告，未改业务代码、外部仓库、运行时数据，未启动服务或运行 GPU。用户已确认完整实施授权；最新边界为尽量只改 RAG、增加长上下文数据并测量 PHM 系统边界。

## Decision

**v2 可进入编码，没有剩余 Critical/High 设计级阻断。** 外置 Vite、固定上游 recorder、合成契约回放和实际 OpenCode session runner 都能在 RAG 内实现。无需修改 Web、OpenCode、Java、entity 或算法框架源码。

四项 High 均为 `accepted`，设计已修订，**状态仍为 open**。准入不代表实现、真实长历史或完整 PHM live 已通过。tracking 仍须补修复 commit、实际验证和永久回归后才能 closed。缺少场景所需 Java/数据库/算法环境时，可以完成实际 OpenCode/LLM/RAG 的回放测评及 live readiness；完整 live 保持未验证。

## Source Basis

以下路径以 `/home/outsiderzz/Projects/PHM-integration/` 为根；RAG 内路径明确写为 `RAG/`。OpenCode 稀疏源码通过 `git show HEAD:<path>` 读取，行号对应锁定提交，而非另一个版本的在线文档。

| Source | Verified version or boundary |
|---|---|
| PHM_frontend | `e9e2ca6c478a00f1104f5d1375abfb741d92fb05`；本轮读取时 tracked status 无改动 |
| OpenCode | v1.18.30，源码 `3104c1428ec91f809e5ab86631300de41eb6952e` |
| Web installed dependencies | Vite 8.0.16、unplugin-auto-import 21.0.0、unplugin-vue-components 32.1.0；直接读取已安装源码 |
| Java/entity/algorithm | 只读实际 controller、service、DTO 和路由；未将源码存在当作运行环境已就绪 |

## Adjudication Table

| Finding | Severity | Decision | Independent evidence and reason | Design revision | Status |
|---|---|---|---|---|---|
| F-01 | High | accepted | Java 聚合接口确实可返回 HTTP200/code200 和失败 source；算法 state 读取不证明本次计算。必须按场景必需来源与业务关联验证。 | v2 item 5，`design.md:39` | open |
| F-02 | High | accepted | OpenCode getUsage 丢失缺指标信息并扣 cache；session 导出不提供逐角色真实入模量。固定 provider recorder 是范围内的最小补足。 | v2 items 2–3、6，`:36`–`:37`、`:40` | open |
| F-03 | High | accepted | prune 与摘要压缩可使旧证据不再入模，后续工具仍可重新取得。分开历史保留、摘要保留与业务恢复。 | v2 item 4，`:38` | open |
| F-04 | High | accepted | 上游两插件默认写受追踪 d.ts；Vite 原始 URL 首匹配决定上游。只迁移配置位置不足以兑现只读与路由边界。 | v2 item 1，`:35` | open |

## Five-Step Decisions

### F-01 — Required source and result attribution

1. **Fact**：独立核实 `data_module/src/main/java/com/project/phm/controller/UnifiedSortieController.java:122`–`:126` 直接 `ResponseEntity.ok(result)`。`service/UnifiedTimeSeriesService.java:67`–`:75` 即使全部 `data=null` 仍调用 `ApiResult.success`，再附各源 `total` 和 `message`；`:83`–`:102` 可将缺参数或异常变为这种结果。`adapter/dto/ApiResult.java:54`–`:55` 固定业务码 200。`service/UnifiedModelService.java:79`–`:95` 也存在失败源与成功 envelope 共存。
2. **Trigger**：场景要求 local 时序，但该来源不可用，另一个可选来源有数据；仅 schema/HTTP 检查仍会通过。另 `openarch_algo/asgi.py:471`–`:477` 只是读取指定实例 `/state/1`，不能证明刚完成与本次输入对应的推理。`algorithms/framework/base.py:73`–`:77` 的 ModelResult 只有 loss/outputs/ids/description；算法版本需另外关联 `asgi.py:93`–`:107`。
3. **Cost versus impact**：冻结 required sources、正确参数正控及结果关联属于低至中等成本；影响是把不可用或旧结果计为模型能力。接受。
4. **Scope**：这是本次评测的证据契约，应在 RAG runner 与 fixture 验证，不修 Java 聚合策略，也不为外部算法新增字段。
5. **Alternative**：read-only 业务证据闭环是可行范围，但不能拿已存在结果宣称本轮算法计算吞吐已测。v2 的逐服务请求、必需来源及实例/版本/输入关联足以准入；若实际响应无法建立该关联，该项保持 unknown/null。模型主动选择错误设备与正确参数收到错误数据须分别归为能力失败、服务契约失效。

**Decision**：accepted。永久回归至少包含必需源失败、可选源失败、错误/旧结果归属，以及模型错参和服务错数据的区别。replay 中实际 RAG 节点成功不能把合成 Java/算法结果升级为 full live。

### F-02 — Actual request and token evidence

1. **Fact**：`opencode-v1-src/packages/opencode/src/session/session.ts:338`–`:357` 将缺 input/output/cache 归零，`:361`–`:375` 将 cache 从 input 中扣除后分别保存。该结构没有逐角色真实 token 指标。`session/message-v2.ts:521`–`:578` 还会过滤并重排压缩后的模型历史，存储中仍有的内容不保证进入 provider。
2. **Trigger**：大部分输入命中 cache 时，只看 session.tokens.input 会严重低估上下文；provider 未返回 usage 时，其内部零值不能与实际零区分。用导出 messages 累加 token 也会包含已被压缩过滤的旧正文。
3. **Cost versus impact**：RAG 内固定上游 HTTP recorder 是中等成本，能同时解决实际请求、缺值、截断与压缩归因。误报容量会直接损害本次长上下文验收，因此接受。
4. **Scope**：只改变本次隔离 OpenCode provider 的目标地址，转发到固定 Ollama；不需修改 OpenCode 或模型。记录 request 和 raw usage 是测量设施，不改被测请求语义。
5. **Alternative**：仅 export session、仅文本 tokenizer 或仅 Ollama 已分配 num_ctx 都不等价。v2 recorder 为最小可靠方案；正文分角色 token 必须命名本地估计，provider input 与 total/output 分开，缺失/null/无效计数不得替成零。原始 usage 已包含 cache 时不得再次相加。

**Decision**：accepted。验收需包含 cache 占多数、usage 缺失而 session 为零、total 含输出、实际消息已压缩、流中断和 recorder 本身超限。provider 收到完整请求与模型实际处理完整请求仍是两个证据层，应结合原始 usage 和远端事实负控；recorder 限制不能被报告为模型窗口上限。

### F-03 — Retention versus recovery

1. **Fact**：`opencode-v1-src/packages/opencode/src/session/compaction.ts:273`–`:317` 可独立标记 `tool.state.time.compacted`；`session/message-v2.ts:290`–`:296` 将对应正文变成 `[Old tool result content cleared]`，无需新 summary。`tool/registry.ts:154`–`:167` 还会截断自定义工具输出，默认限制见 `tool/truncate.ts:14`–`:15` 的 2000 行/50 KiB。
2. **Trigger**：较早工具返回的关键事实被 prune 或摘要遗漏，随后设备查询/RAG/read 又取回相同事实，最终报告仍正确。若每轮都问同一事实，上轮正确 assistant 答案本身也会将远端事实刷新到近端。
3. **Cost versus impact**：为每轮安排未问过的随机事实、执行禁止重取的 probe、分开最终流程评分，成本低至中等；可切断“恢复成功冒充原历史保留”的有效反例。接受。
4. **Scope**：属于语料、session 编排和评分，不需要禁用上游真实 compaction 或改变业务工具。自动压缩本身是观测结果，不应直接判整体流程失败。
5. **Alternative**：最终 JSON 正确、只有 summary 计数、原文仍在 session 导出均不等价。v2 的无工具 probe 与恢复阶段配合 recorder 可分别证明原文保留、摘要保留、重取恢复；工具初次输出截断与后续 prune 也应独立记录。评分 oracle 不回灌任何下一轮输入，测试事实不得被先前 probe/答案重复暴露后继续算远端保留。

**Decision**：accepted。永久负控要求“历史与摘要均丢事实，重取后答对”得到 retention 失败、recovery 成功；“原文丢失但摘要保留”得到摘要保留；单独 prune 无 summary 仍被捕获。probe 的禁用必须由实际权限和 provider tools 验证。

### F-04 — External Vite and read-only upstream

1. **Fact**：`PHM_frontend/vite.config.ts:1`–`:31` 创建 AutoImport/Components，未设 dts 输出。锁定 `node_modules/unplugin-auto-import/dist/src-VZF9ZhCb.mjs:723`、`:778`、`:828`–`:831` 默认生成 root/auto-imports.d.ts；`unplugin-vue-components/dist/src-S1kwY0Q8.mjs:177`、`:229`、`:598`–`:615` 默认生成 root/components.d.ts。`git ls-files` 独立确认两文件受追踪。Vite `node_modules/vite/dist/node/chunks/node.js:17990`–`:18020` 按原始 req.url 遍历代理并首匹配返回。
2. **Trigger**：真实编译/访问 Vue 页面可触发声明输出，配置在 RAG 并不能迁移其目的地。保留原 `/api` 的靠前插入顺序会吞掉新精确族；只认 `/` 或结束边界会让 `/api/documents?page=1` 落入其他上游。
3. **Cost versus impact**：只重建两个已知插件并指定绝对输出路径，低至中等成本；对用户只改 RAG 的范围和浏览器真实转发有直接影响。接受。无需复制整套前端业务源码。
4. **Scope**：声明、缓存、构建产物重定向属于部署适配必要副作用控制，不改变 Web 业务逻辑。恢复原配置后旧 Web 补丁不能重新应用。
5. **Alternative**：仅比较生成配置字符串、让 Web 文件写入时报权限错误、运行后还原源文件都不等价。v2 保留上游 factory 的其余返回值、用相同锁定插件重建两个声明插件，真实请求后核对源码状态及哈希，是更小且可验收的方案。

**Decision**：accepted。需要实际 Vite 与不同上游的路由回归，覆盖 query、子路径、相似前缀、fallback、OpenCode SSE/API 和 instance rewrite。测试脚本/输出位于 RAG；前后核对外部文件，而非事后恢复来隐藏写入。

## Minimal Implementation Notes

### External Vite

先加载并等待上游 config factory，向其传递真实 command/mode，保留 vue 插件、`@` alias、base、optimizeDeps 和其余构建设置。外置模块应从 Web 锁定 node_modules 解析依赖，避免假定 RAG 目录存在可裸导入的 Vite 包。

两个可替换插件的精确 name 为 `unplugin-auto-import` 与 `unplugin-vue-components`，分别见上述 dist 的 `:947`、`:585`。用同版本 `/vite` 导出与相同 `ElementPlusResolver()` 重建，并设置 `dts` 为 bundle 内绝对路径；不要修改未知内部字段或只更改 name。缓存、构建输出也可重定向到 bundle，保留其他原配置。绑定真实 Web root，CLI 确实消费外置 `--config`；本轮不建议复制前端形成另一份需要维护的源码。

按 `RAG/api/main.py:373`–`:378` 冻结六个族：chat/documents/sessions/admin/feedback/retrieval。entity 为 tasks/analysis/display，来源包括 `PHM_entity/app/routers/tasks.py:9`、`display.py:190`、`PHM_frontend/src/api/analysisPipeline.ts:9`；其余 `/api` 留给明确配置的 PHM 网关。重新构造 proxy 有序映射，具体族在通用 fallback 前。以实际正则能匹配 `/`、`?`、结束且不能匹配相似族为准，区分文档、JS 字符串与 RegExp 的转义层。

`/opencode` 若指向原网关，应保留网关协议；若直连本机 OpenCode，需明确去掉一个前缀。现有 Web 客户端使用该前缀并通过 `x-opencode-directory`/SSE directory query 路由，见 `PHM_frontend/src/api/opencode.ts:53`–`:55`、`:83`–`:127`。两种目标不能由一个模糊 URL 偶然猜测，实际代理回归应断言上游收到的完整路径。

### Real Session and Evidence

| Step | Existing pinned API or source | Implementation evidence |
|---|---|---|
| Create | `POST /session`，`server/routes/instance/httpapi/groups/session.ts:203`–`:206` | 保存自有 session ID、目录、场景、seed、模型配置；每个梯度独立 |
| Submit | `POST /session/:id/prompt_async`，对应 handlers/session.ts:311–329 | 204 只表示派发；保存本轮 user ID/hash，不能当作成功 |
| Complete | `session/prompt.ts:1111`–`:1115` 的 parentID/finish 检查 | 等本轮对应 assistant 终态及 session 状态，区分 tool-calls、错误、等待与部分输出；一轮 probe+恢复共用 180s 预算 |
| Restrict | `PATCH /session/:id`，handlers/session.ts:194–198 | PATCH 会追加合并规则。permission/index.ts:28–36、200–211 为最后匹配胜出；每阶段追加完整 deny 基线后再追加允许项，并做真实负控 |
| Export | `GET /session/:id/message`，handlers/session.ts:106–144 | 不传 limit 返回全部；分页必须消费 X-Next-Cursor，证据导出不得静默截断 |
| Capture | `session/llm/request.ts:187`–`:204` | 非内建 provider 有 `X-Session-Id`/`x-session-affinity`；结合串行请求序号、user/assistant/工具事件关联轮次，单有 session header 不足以分辨所有辅助调用 |
| Abort | `POST /session/:id/abort` | 截止时只取消自有 session，保存未完成原因；轮询/工具/HTTP 等待均耗用同一剩余预算 |

旧 `PromptInput.tools` 可以影响权限，但 `session/prompt.ts:1060`–`:1066` 会替换 session.permission，不宜用部分布尔 allow 代替完整的目录和工具规则。probe 阶段只追加 deny 基线，恢复阶段再追加完整受限白名单，并确认旧 allow 未在 probe 生效。

若使用 `noReply` 注入初始历史，锁定 `session/prompt.ts:1069`、`:1504` 支持该字段；须标明 seeded history，它不是实际执行过的过去业务轮次。不得通过更新消息 API 伪造 assistant/tool 事件或 usage。初始历史、实际执行历史、provider 请求、摘要、截断工具正文和最终报告分别保留哈希与来源。

## Verification Gate

本轮执行的是只读源码和 Git/依赖状态核对，**未执行实现测试**。后续最小矩阵为 RAG 内单元、进程内 HTTP E2E、真实 Vite/浏览器代理验证，以及隔离 pinned OpenCode 的权限/上下文实测。

| Area | Permanent regression or actual evidence required |
|---|---|
| Availability | HTTP200/code200 的必需源失败得 null；可选源失败不错误否定已完整的场景；错参和错数据分别归类 |
| Token | cache、缺 usage、total 含输出、工具截断、prune/compaction、recorder 超时和上限各有负控 |
| Retention | 未被先前提问刷新且不可重取的事实；原文丢失、摘要保留、恢复成功分开评分 |
| Isolation | oracle-only 无敏感 canary 不进入 read/grep/业务工具/RAG/错误输出/recorder；外部目录权限真实执行有效 |
| Routing | 原 Web 保持原样，真实 CLI 消费配置、socket loopback、路由族及 query/rewrite/SSE 通过 |
| Delivery | 8K–128K 的目标与实际入模分别记录；至少三 seed；真实/回放、辅助调用、超时和样本数完整标注 |

## Out-of-Scope Issues

无 finding 被以范围外理由拒绝或延期，也无新外部仓库修复单。缺少 live 测试环境是明确前置条件，不能转成默认为成功的评测数据。

## Finite Boundaries

- “完整 PHM”只能针对冻结的场景及必需服务证据成立；读取既有算法结果不证明本轮训练/推理吞吐，源码和 DTO 匹配不证明达梦/IoTDB 实际被查询。
- raw provider 请求、实际 provider input usage、配置/分配 num_ctx 与事实保留共同约束结论；任一未知须保留未知，不能以本地 tokenizer 精确还原服务端模板。
- 自动压缩后仍完成业务任务是有效结果，但应同时报告原历史已压缩。按需读大文件也有价值，其文件规模不等同一次全部入模。
- 本地 recorder 与运行器本身会增加少量资源和时间开销，需记录失败层与测量条件；本轮没有实际运行，因此不宣称任何新容量或 live 成绩。
- v2 已有可实施的最小缓解；F-01–F-04 在 tracking 中仍待修复提交、验证和永久回归闭环。

## Web and Corpus Implementation Review

**Target**：`scripts/phm_system_eval/web_adapter.py`、`corpus.py`、对应测试与已生成浏览器证据。只改本报告及 `tests/unit/test_phm_corpus_contracts.py`，未修改实现、关联仓库或已有运行时输入。

**Admission**：主 Agent 修复 direct CSV 原始 envelope 后，独立复核 8 项测试通过，当前 Web adapter 与 corpus 没有剩余 Critical/High 实现阻断。F-01 的本项回归已切断；tracking 仍需提交证据，不在此标 closed。旧 24 份 corpus-v1 不能作为修复后输入，须由主 Agent 生成新版本。其他 runner/recorder 与尚待新增的 entity 步骤不属于本轮已验证结论。

### F-01 Implementation Boundary — Direct CSV Is Not an Aggregate Envelope

- **Fact**：红版本 `corpus.py:151`–`:166` 将 `/api/csv/query-timeseries` 的 response 传入共享 `envelope`，额外生成 local/hangxin/sansan。真实 `data_module/.../controller/CsvController.java:595`–`:597` 仅返回 `ApiResult.success(resp)`；`adapter/dto/ApiResult.java:21`–`:31` 的 source 字段为 `NON_NULL`，这条直接 CSV 成功路径实际不包含三者。独立检查已生成 `corpus-v1`，24/24 份均存在该偏差。
- **Trigger**：后续工具若依据 fixture 的 local.success 作统一就绪检查，将把正常真实 CSV 返回误判为缺少必需来源。若回放替真实端点额外添加成功来源，再用它证明 live 兼容，也会掩盖差异。
- **Cost and scope**：只在 corpus 中分开 direct CSV 与 aggregate device 原始 envelope，保留来源归属的可信 context，并按端点类型验证即可；不需要改 Java。成本低，属于原 F-01 的实施边界。
- **Decision**：accepted，实施修复已验证、tracking open。Defender 先写永久失败回归；主 Agent 将 `corpus.py:161`–`:168` 改为真实 code/message/data，`:174` 明确 `trusted_scenario_to_table_mapping`，独立重跑转绿。修复生成器后应生成新语料版本及 hash，不能继续把旧 24 份标作修复后的契约。
- **Regression**：`tests/unit/test_phm_corpus_contracts.py::test_csv_raw_response_matches_direct_java_endpoint` 要求 direct CSV 原始 response 恰为 code/message/data；同文件另两条确认 aggregate device 保留来源状态，以及算法/CSV 的业务关联。

### Verified Corpus Boundaries

`phm_device` 的 aircraftNumber/modelCode/configVersion/source 与 `UnifiedAircraftResponse.java` 字段相符；聚合来源计数符合 `UnifiedAircraftService.java:61`–`:67`。可选源是否成功不能替代 required local 检查。当前 fixture 的可选 `not_requested` 仅是合成消息，后续 validator 不应依赖该字面值推断上游真的未查询。

`phm_algorithm` 的 LOADED、nullable progress、result 列表符合 `openarch_algo/algorithms/framework/server.py:258`–`:262`、`:313`–`:320`。ModelResult 的 loss/outputs/ids/description 符合 base.py:73–77；ids 是数据行下标，见 base.py:55–61。新增永久测试独立核验索引指向 CSV 对应行、结果数值、输入 CSV hash、时间轴/值序列、毫秒单位和设备/架次/实例映射。合法 loss=0.0 是合成已存在结果，未被解释为不可用评分。

CSV 的 airplaneNum/flightNum 虽是请求 DTO 字段，`CsvController.java:595`–`:596` 实际只传 tableName 与 paralist，`CsvService.java:690`–`:695` 按表及列读取，未按设备/架次筛选。故“设备/架次→固定 tableName”的绑定必须来自可信场景配置，不能宣称由该响应重新确认；单位也是场景定义与已固定列名的映射。raw response 与附加 context 不能合并后冒充原始服务字段。

本轮所审 corpus 原始业务 response 只有 Java device、Java CSV、algorithm state，尚无 design Corpus 所述 PHM_entity 任务/分析记录或独立 sortie 查询。该样本可用于这三节点加 RAG 的合成闭环；后续必需服务清单不能把未调用的 entity 或未取得的架次查询计作已验证。主 Agent 已确认将补真实只读 entity 任务步骤，运行数据位于 RAG bundle，Java/算法继续显式 replay；该后续改动未提前算作通过。

既有语料测试验证相同 seed 和不同历史预算时业务证据/真值保持一致，probe 键无重复且值在公开历史只出现一次。它们不证明 OpenCode 实际无法重读历史或 oracle，也不证明 provider 完整入模；这些仍由后续真实权限、recorder 和 session 回归承担。

### Verified Web Boundaries

`web_adapter.py:20`–`:29` 确实调用上游 factory，从上游 package.json 解析锁定依赖，移除两个声明插件并用相同 resolver 重建；声明、cacheDir、build.outDir 均指向 RAG bundle，其他 vue/alias/base 配置保留。绑定 loopback 和 strictPort，重新构造 proxy 顺序，query 使用 `[?]`，避免字符串转义歧义。

entity 的 analysis 仅匹配其实际 pipelines/models/results/alarms 四族，`/api/analysis/infer` 留给 core；这比转发整个 analysis 族更准确。RAG 六族、tasks/display、旧 document/task、direct OpenCode 去一个前缀和 instance 原 rewrite 均与所读源码一致。当前上游三个插件为直接实例；未来上游插件结构/版本变化需重验，本轮没有据假设未来变化新增 finding。

读取 `data/phm_component/phm-system-64k/web-adapter-browser-proof.json`：11 条路径、POST body、SSE 字节及 184 个受追踪文件 hash 不变。独立比较该 bundle 的实际 `web.vite.config.mts` 与当前 renderer 输出，规范化唯一的临时 bundle 路径后完全一致。浏览器运行由主 Agent 完成，本轮未重复启动 Vite 或浏览器；证据证明所列代理行为，不代表全部 Web 业务页面或长会话 UI 已验收。

### Commands and Results

以下命令在 RAG 工作树执行，均未运行 GPU：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest tests/unit/test_phm_system_corpus.py tests/unit/test_phm_web_adapter.py -q
# 5 passed in 2.49s

PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest tests/unit/test_phm_corpus_contracts.py -q > /tmp/rag-phm-research/phm-corpus-contract-red.log 2>&1
# 1 failed, 2 passed in 1.52s；唯一失败为 direct CSV 额外 source 字段

PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest tests/unit/test_phm_corpus_contracts.py tests/unit/test_phm_system_corpus.py tests/unit/test_phm_web_adapter.py -q > /tmp/rag-phm-research/phm-corpus-web-defender-green.log 2>&1
# 主 Agent 修复后：8 passed in 1.57s
```

新增测试通过 Python AST 语法检查，最长行 92 字符。当前 venv 无 ruff 模块，未宣称 lint/format 已通过。测试依赖固定的外部契约而不读取外部仓库，输出只写 pytest tmp_path，可进入离线 CI。

## Bridge and Entity Implementation Review

**Target**：`scripts/phm_system_eval/bridge.py`、`configure_phm_component.py` 的 Entity 启动参数，以及为时间轴与算法行号校验新增的 corpus context。Defender 只新增 `tests/e2e/test_phm_bridge_defender_boundaries.py`、`tests/e2e/test_phm_entity_runtime.py` 并更新本报告；实现修复由主 Agent 完成。未修改外部仓库、运行数据或运行 GPU。

**Admission**：最终独立定向矩阵 **22 passed in 1.79s**。本轮已复现的业务结构、来源、身份与数值边界均被永久回归切断，当前 bridge 和 Entity 启动变更无剩余 Critical/High 实现阻断，可进入真实组件与模型会话验证。F-01/F-04 的 tracking 仍需修复提交及最终验收归档，本报告不将其提前标 closed。该结论不覆盖尚未实际运行的完整 PHM、OpenCode 长会话、live Java/算法计算或真实任务成绩。

### F-01 Implementation Decisions

以下各项均按事实、可触发性、成本、范围、替代方案五步裁决，保留在原 F-01 下，不另造重复 finding。

| Boundary | Fact and trigger | Cost, scope and decision | Verified fix |
|---|---|---|---|
| Nested structure | HTTP200 的 device `local` 为字符串或 CSV `data` 为列表时，原实现触发 AttributeError，返回 500 | 上游字段错误即可触发；逐层检查类型成本低，属于未知结构安全降级，accepted | 对应结构须为 dict/list；返回 `available=false, score=null`，无 500 |
| Algorithm output | `outputs=[null]` 或 `[[null]]` 被当作有效结果；`ids` 超出固定 CSV 行数仍可通过 | 正常响应 envelope 不能证明结果可用；检查既定二维有限数值及行号边界足够，无需更改算法服务，accepted | `LOADED`、非空二维有限数值、输出与 ID 数量一致、整数 ID 位于 `input_row_count` 内 |
| Entity identity | registry 未登记 task_id、response 缺失 task_id 时，`None == None` 被误认为命中；布尔 `true` 可等于整数 1 | 无效或错误任务可被计为成功；只收紧既有 task ID 匹配，成本低且在范围内，accepted | registry 和响应行 task_id 均须为真正 int，且同时匹配任务、设备、实例 |
| Evidence provenance | 仅按 registry mode 写标签，带 replay header 的实际 HTTP 可被标成 live 或 real Entity；replay 未收到 header 也被接受 | 错误代理目标即可造成归属错误；检查实际响应 header 并保存比只写期望标签更直接，accepted | 保存 `upstream_evidence_kind`；replay 非 Entity 必须显式回放 header，live/Entity 拒绝该 header |
| Timestamp identity | CSV 秒级时间戳仍被附上可信毫秒 context，返回 available | 数组形状正确不足以证明时间身份；固定场景已有窗口，增加单位、窗口和递增检查成本低，accepted | corpus 显式 start/end 毫秒窗口；时间戳须为整数、严格递增且处于窗口 |
| Numeric range | JSON 的 `10**400` 是可解析整数，`math.isfinite` 转换触发 OverflowError，使 CSV/算法返回 500 | 已用 HTTP 负控复现；仅在数值验证处将不可表示数值判为不可用，accepted | 有限数值检查捕获该溢出，两个端点均安全降级 |

正控同时保留：正常算法响应仍可用；真实 Entity schema 的任务响应即使位于含 Java/算法回放的场景，也保留 `real_entity_http`，不被错误要求提供合成 header。所有工具响应继续保留 `score=null` 与 `full_system_verified=false`；业务可用性不直接转换为能力评分。

### Verified Business Contracts

固定工具参数先与受信任 registry 对应场景完全比较，再发往固定 loopback Web origin 的既定 method/path/query/body；模型不能通过这些字段指定 SQL、目标 URL 或额外请求路径。HTTP 使用 `trust_env=false`、不跟随重定向及有限超时；工具生成器使用 `execFile`，没有引入 shell 命令解释。回放 handler 只为 replay registry 中实际包含 response 的固定契约提供数据，并在实际 HTTP 上标记 synthetic provenance；corpus 的 Entity task 项没有 response fixture。

独立只读核对 `PHM_entity/app/routers/tasks.py:40`–`:49` 与 `app/schemas.py:63`–`:77`、`:114`–`:128`：真实 `/api/tasks/aircraft/{aircraft_id}` 返回 `initialization_required` 和 tasks，行 ID 字段为 task_id。`app/crud.py:71`–`:88` 会合并设备任务与 global 任务，因此仅凭 tasks 非空不能证明目标设备任务存在。当前 validator 要求注册 task_id、aircraft_id、instance_id 同时匹配，永久正控使用完整 TaskResponse 字段。这里验证所需身份字段，不要求响应必须没有将来新增的其他字段。

device 的必需源计数及匹配的设备/source 行仍是可用条件，HTTP200/code200 本身不足够；既有 `test_phm_business_bridge.py` 的失败来源回归并入本次矩阵。CSV 继续保留真实裸 ApiResult，单位、固定表与设备/架次关联来自可信场景 context；新增时间窗口并未冒充后端提供这些身份字段。算法 input_row_count 与 CSV 相连，读取已有 LOADED 结果不证明本轮执行了计算。

实际 response header 能防止本评测代理配置错误造成的 replay/live 混淆，但不是对上游服务真实性的密码学证明。这里的 `real_entity_http` 只说明所配置的 Entity HTTP 路径及来源检查；独立测试使用 MockTransport，没有据此声称真实 Entity 已完成任务或算法已运行。

### F-04 Entity Runtime Boundary

外部 `PHM_entity/app/database.py:4` 使用相对 SQLite URL `sqlite:///./phm_entity.db`，`app/main.py:18` 在导入应用时创建表；`app/config.py` 的模型/结果目录也使用相对路径。旧 launcher 把 cwd 设为外部 Entity 仓库，正常启动即可在那里生成运行数据。主 Agent 的最小实现将 cwd 改为 RAG bundle 的 `entity-runtime`，由 `uvicorn --app-dir <external-source>` 导入原应用；不需要复制或修改 Entity 源码。

新增永久测试真正执行生成的 uvicorn argv，导入 tmp_path 中的合成外部 app；app 在当前目录创建相对 SQLite 文件并立即退出，因此不绑定端口。断言导入来源仍是外部源码、cwd 和数据库均在 bundle、外部源目录没有数据库、源文件字节不变。用 `git show HEAD:scripts/configure_phm_component.py` 的旧 build_launch 经 AST 提取后替换测试中的 launcher，测试确实失败于旧外部 cwd；该运行是旧提交行为的反事实负控，不冒充编码前已执行的时序证据。

这是对生成命令实际消费和相对数据库定位的验证；测试未启动真实 Entity HTTP 生命周期，也未创建真实任务。实际 `app/crud.py:30`–`:44` 创建任务时会往 work_dir 写 AGENTS.md，主 Agent 已确认将在后续会话输入 hash 中记录该文件；本轮未把该后续证据算作完成。

### Commands and Results

所有命令在 `/home/outsiderzz/Projects/PHM-integration/RAG` 执行，环境前缀为：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest
```

| Arguments after pytest | Result | Log under `/tmp/rag-phm-research/` |
|---|---|---|
| `tests/e2e/test_phm_bridge_defender_boundaries.py -q`，首批负控 | 8 failed, 1 passed in 1.73s | `phm-bridge-defender-red.log` |
| 上述文件加 `tests/e2e/test_phm_business_bridge.py tests/unit/test_phm_corpus_contracts.py -q`，首批修复 | 15 passed in 1.72s | `phm-bridge-defender-green.log` |
| `tests/e2e/test_phm_bridge_defender_boundaries.py -q`，补时间/行号负控 | 2 failed, 10 passed in 2.55s | `phm-bridge-identity-red.log` |
| `tests/e2e/test_phm_bridge_defender_boundaries.py::test_entity_boolean_id_cannot_match_an_integer_task -q` | 1 failed in 1.58s | `phm-bridge-task-id-red.log` |
| `tests/e2e/test_phm_bridge_defender_boundaries.py::test_out_of_range_json_number_degrades_without_http_500 -q` | 2 failed in 1.59s | `phm-bridge-number-red.log` |
| `tests/e2e/test_phm_entity_runtime.py -q`，使用当前 launcher | 1 passed in 2.48s | `phm-entity-runtime-green.log` |
| 同一 Entity 测试，pytest plugin 注入旧提交的 build_launch | 1 failed in 1.76s | `phm-entity-runtime-baseline-red.log` |

全部修复后的独立终验命令：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest tests/e2e/test_phm_bridge_defender_boundaries.py tests/e2e/test_phm_business_bridge.py tests/unit/test_phm_corpus_contracts.py tests/e2e/test_phm_entity_runtime.py -q > /tmp/rag-phm-research/phm-bridge-entity-defender-final-green.log 2>&1
# 22 passed in 1.79s
```

新增 bridge 文件为 15 项、Entity runtime 为 1 项，另包含既有业务 bridge 3 项和 corpus 原始契约 3 项。测试使用 tmp_path、TestClient 和可控 MockTransport，无 Ollama、Milvus、CUDA 或外部数据库依赖。当前 venv 未提供 ruff，本轮不宣称 lint 通过。旧 corpus 输出仍须由主 Agent 按当前 context 重新生成并记录 hash，不能把旧目录中的实例当作最新验证输入。

## Delivery Documentation Audit

**Scope**：只读核对 `docs/deployment/PHM_SYSTEM_EVALUATION.md` 的命令与当前 CLI，以及 `docs/research/phm-system-context-limits.md` 的方法和已完成样本描述。矩阵仍在进行；本轮不重新运行 GPU、服务、runner 或派生分析，不修改原始记录。没有发现需修复的部署命令错误，也没有新增 Critical/High 文档阻断。

### Command Evidence

通过 monkeypatch `ArgumentParser.parse_args`，先调用真实解析器解析文档中的参数，再立即退出，不进入命令体。configure render、corpus、recorder、bridge serve、runner seed-documents、runner canonical matrix、analyze 共 **7 种命令解析通过**，日志为 `/tmp/rag-phm-research/phm-deployment-defender-cli-audit.log`。这验证参数名、取值与子命令，不冒充真实端到端复现；curl 下载、模型 alias 创建和服务启动均未重复执行。

源码核对确认：64K alias 为 `phm-qwen3-5-9b:ctx65536`；现有 Ollama 11434、recorder 11436、bridge 11437 与 runner 固定目标一致。bundle 中 OpenCode baseURL、Web proxy target、RAG COLLECTION_NAME 的修改作用于实际消费的文件；Entity cwd/外部 app-dir 与前项永久测试相符。corpus 的八个预算均为合法 choices；seed-documents 所需 8192 case 包含在生成命令中；每个写入目标使用独立新目录，provider/bridge 子目录不会与预建 registry 根目录冲突。

本地 tokenizer SHA256 与文档的 `5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42` 一致。`corpus-v3` 确有 24 份 manifest；这里的 24 是已生成语料数量，不是已完成或通过的模型样本数。

### Report Evidence and Suggested Precision

读取 `system-v1/cases/canonical/*/result.json` 与 `analysis-progress-2/cases.json` 的已完成记录：16K seed 1/2 的算法参数错误、32K 三份业务成功、48K seed 1 最终探针 60495 tokens 且首中两事实错误/尾事实正确、56K 三份业务失败与实际输入截断证据，均支持当前报告。实际 session/时间窗/最后 user 原文的归属规则与 analyzer 实现相符；独立 seed 分母、回放标注、未知为 null 和完整实机尚未验收均未夸大。

已向主 Agent 发送以下定稿建议，由主 Agent 随最终统计表更新研究报告：

- Web 的“最新 dev”改为已锁定的 `e9e2ca6c478a00f1104f5d1375abfb741d92fb05`，避免暗示持续跟随上游。
- 64K 三个 seed 均为最后业务轮 timeout、score null；最终文件正确性依次为 true/false/true。应明确两份文件正确，不将三个超时都描述为正确文件后的失败。
- 56K 最终探针实际为 48848–49400 tokens，直接给数值，避免与文中 K=1024 的定义混用“约49K”。
- “共享显存较稳”限定本轮 CPU reranker 配置；旧 GPU reranker 条件下 9B 实际剩余 767 MiB、未达 768 MiB 门槛仍须保留，不能用笼统部署结论覆盖。

阶段状态按主 Agent 明确说明记录：9B 的 24 案矩阵正在执行 128K 档；4B 仅完成配置生成和工具依赖安装，尚未开始推理，计划在 9B 结束后串行运行 8K/16K/32K/48K 对照。不能把 4B 的准备工作描述为已开始或已完成模型样本。后续表格应标注最终样本数、不可用分母与资源配置，并链接可分发的原始/派生证据。以上属于报告精度建议，无需为文档审计扩展业务实现。
