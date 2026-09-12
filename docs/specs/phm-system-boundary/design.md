# Design

## Architecture

所有新增实现和回归位于 RAG。关联源码只读：Web dev、PHM_entity main、data_module main、openarch_algo main。外置 Web Vite 配置导入原 Web 配置，通过 CLI `--config` 被真实进程消费；按路径族区分 RAG `/api/{chat,documents,sessions,feedback,retrieval,admin,...}`、entity `/api/{tasks,analysis,display,...}`，其余 `/api` 保留配置的 PHM 网关，`/instance` 和 `/opencode` 保留原协议语义。路径族来自各服务实际路由，不用字符串包含匹配。端口/loopback 与现有配置约束相同。旧 Web 补丁不应用。

## Corpus

新增 `scripts/phm_system_eval/` 冷路径工具；模块级 `RESULTS_DIR` 位于 RAG data/phm_system_eval，可重定向。独占新输出目录，固定 seed 生成合成设备/架次和符合 Java DTO 字段的时序响应、PHM_entity 任务/分析记录、openarch ModelResult 及维修依据。所有内容标注 synthetic。随机事实要求跨设备 ID、架次、传感器单位、时间范围、算法版本和知识版本关联；过期手册、相似机号与无关序列作为 distractors。

`workspace/` 仅存公开测试数据/可写报告，`oracle/` 在其外且 OpenCode external_directory=deny/read allowlist 不放行；入口提示不包含答案。manifest 记录各输入/真值哈希、tokenizer repo/revision/hash、代码 SHA、目标与实测 token。长历史按预算增长，事实分别放在首/中/尾，至少三个 seed；同 seed 多次运行仅算重复。

## Session and Tool Contract

优先采用“设备→时序→算法→RAG→报告”的完整业务闭环；用户若选择跨仓库代码任务，则增加只读仓库快照与依赖关系用例，仍不修改关联仓库。通过 Web 同源 `/opencode/session`/`prompt_async`/`message` 执行与现有 Web 客户端同路径的真实 session。每轮加入长业务历史并要求执行有依赖的下一步，最终保存报告。记录每轮 system/user/tool/assistant 的实际 API usage（含 cache），不能仅以语料文件 token 代替模型输入。观察真实 summary/compaction 事件与使用前后事实保留；JSON 事实评分与整体流程评分分别报告。

仅开放固定名字的只读业务工具及本次报告 read/edit；工具参数为受约束业务 ID，后端从可信场景配置生成 URL/请求体，禁止任意 SQL/URL/命令。返回值是不可信证据。live 模式按服务现有 API 请求真实数据并记录 request/response hash；replay 模式从有明确标记的合成 HTTP 契约 fixture 返回，同时仍实际执行本机 OpenCode、LLM、RAG 与文件验证。回放响应不是已调用 Java/数据库/算法的证据。

## Availability and Limits

live 前置：显式 gateway、设备/架次与算法实例标识、RAG 正控、OpenCode 就绪以及每个业务端点响应 schema。任一缺失/失败则 live 分数 null，记录 component_status；不自动改为 mock 后继续标 live。仅读 HTTP 失败与模型选择错参数分别归类。当前尚无完整 live 环境，先实施可独立运行的 corpus/replay/OpenCode 极限和 live readiness。

保持已有 768 MiB GPU 余量、3 GiB RAM 起始余量；单 session 串行，不与其他测评并跑。原生模型短任务180s阈值不改；新增 PHM 多轮总预算按轮数明确记录，每轮180s，最长6轮，不用延长原测试阈值掩盖回归。超限历史允许引发真实拒绝/压缩并记录，不能将其丢弃后声明原窗口通过。停止只中止自有 session/进程，模型卸载继续核对先前捕获的 digest。

## Tests and Review

单元覆盖生成确定性、真值隔离、token预算、错误设备/版本/单位、成功/缺失指标、实际使用量与目标长度分离。进程内 E2E 使用不同 fake 上游验证真实 HTTP 契约和失败降级、外置 Web proxy 路由及参数约束。真实 pinned OpenCode 测试记录工具轨迹与长历史；浏览器代理验证脚本只放 RAG/tests/e2e_ui，不写到 Web 仓库。独立 critic/defender 并行评审，Critical/High 闭环后编码。

## Invariants and Rollback

不改 RAG shared_state、热路径评分、生产权限和其他仓库数据模型。新增工具错误沿用不可用≠0；模型可读资料中不含 oracle。配置固定目标，新路径只属于当前评测，不覆写现有 bundle。回滚只撤掉 RAG 外置配置/冷路径工具，Web 源码保持原样。

## Implementation Decisions

PHM_entity 保持原源码，用 `uvicorn --app-dir` 从 RAG bundle 的 `entity-runtime/` 启动，使 SQLite、画布与分析资产也位于 RAG。评测器只在此专用实例创建带 synthetic 标记的任务；模型通过 Web 同源 `/api/tasks/aircraft/{id}` 只读查询。Java/算法回放服务位于 RAG，以真实路径接收 Web 代理后的 HTTP 请求，要求已登记工作区及固定参数。原始响应、可信映射和 evidence_kind 分开归档；CSV 接口不虚构 source 状态，设备/架次与表名的关系来自可信场景映射。

每个历史段先探测一组此前从未询问的事实，再执行业务步骤，两阶段共享 180 秒上限。会话权限 PATCH 追加规则，每次都先追加 `*=deny`，再仅放行当轮工具/报告；探测阶段不开放工具。最多三个历史段、六次 prompt；不将评分结果或真值反馈给模型。记录工具 `state.time.compacted` 和 summary/compaction 事件。完整系统计算 gate 还要求真实算法输入/版本/执行关联，已有 state 响应不能满足。

正式 `canonical` 梯度在 pilot 后冻结：报告权限使用 OpenCode 的 worktree 相对路径；`edit` 和 `write` 都是同一 edit 权限下合法的报告更新，原始工具名仍保留。严格流程仍要求先 read、四个 PHM 业务工具与 RAG 有有效证据，最终十个字段全部正确；另单列最终文件正确率，不因模型省略步骤混为完整通过。提示明确 data_source/algorithm_source 必须使用对应工具 context.source_id、algorithm_version 使用 context.algorithm_version、manual_source 使用手册来源编号，避免表名/文件名也可指称“来源”的歧义。保留此前 pilot 原始数据及更正理由，不纳入正式总体成功率。

## v2 Review Decisions

1. **Read-only Web**：上游 AutoImport/Components 插件默认会写 Web 内追踪的 d.ts。外置配置必须使用上游锁定的同版本插件与相同 resolver 重建这两个插件，声明输出重定向到 RAG bundle；保留其他原插件、alias、base、构建配置。代理族匹配采用 `(?=/|[?]|$)`，包含原始 req.url 的 query 边界；具体族在通用 `/api` 之前。用真实 Vite 请求、生成前后关联仓库 `git diff` 和 d.ts hash 断言验证，不能只检查配置字符串。
2. **Actual request capture**：RAG 内启动只绑定127.0.0.1的固定 Ollama 上游 recorder，OpenCode provider 指向该 recorder。只允许配置模型和 `/v1/chat/completions` 等必要固定路径，拒绝任意 URL、转发重定向和其他模型；不记录 Authorization/header secret。记录实际 messages/tools 请求 hash、内容的本地 tokenizer 估计、原始流式 usage、HTTP/超时/输出截断标记及文件 hash。请求大小有上限，落盘目录0700，文件0600；缺失 usage 为 null，不能采用 OpenCode 将缺失值归0的内部值。
3. **Token semantics**：OpenCode 1.18.30 的 input 不含 cache，用原始 provider usage优先；导出token仅作辅助，已知完整数据时才计算input+cache.read+cache.write。per-role 数量属于本地估计，无法还原服务端模板时不命名actual。同时保留目标历史、估计请求、原始usage、实际num_ctx，缓存不会变成“未入模”。
4. **Retention vs recovery**：每轮先提交禁止额外工具的历史事实检查（由本轮受限权限确保）；随后开放业务工具继续报告任务。前者核验history-only retention，后者核验task recovery。通过实际recorder请求检查原文事实是否仍在messages，结合compaction/summary事件，不能用重取资料后的正确最终答案证明未丢历史。
5. **Full live gate**：Java统一接口可能HTTP200/code200但source失败。live就绪须校验场景要求的source状态、非空必需数据以及设备→架次→时间/单位→算法实例/版本→结果来源关联；trace中每个必需服务均有真实HTTP请求和可验证业务响应才可full_system_verified=true。用户尚未提供测试环境时保持unknown。replay必须携带synthetic来源，禁止混合服务成功掩盖缺失Java/数据库/算法。
6. **Boundary ladder**：目标是历史数据tokens（不是总上下文承诺），预设8K/16K/32K/48K/56K/64K/96K/128K；系统提示、工具及输出另占预算。至少三个seed，首次失败后可在相邻档做细化，保留原梯度和输出空间判定。按需读取文件另列scaling场景，不计为全部文件都入模。
