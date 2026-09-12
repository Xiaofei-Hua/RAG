# Design

## Version and Decisions

版本 v2，采纳独立评审 F-01–F-09。用户确认单用户共享 GPU，保留当前改动，在隔离工作区实施。依赖安装复用 `deploy.sh --skip-frontend`；组件启动复用 uvicorn/OpenCode/Vite 原入口，由冷路径配置工具明确加载生成环境，不假定 `run.sh` 会加载其他目录的 env。配置生成、评测、前端修复分别作为可合并 stage。

## Baseline Findings

RAG 当前远端无 `web` 分支，最新相关提交是 `origin/fix/deployment-dependency-closure` 的 `cfeb8c0`。Web 的最新 `origin/dev` 是 `e9e2ca6`。该分支包含新的主业务页面，但把 `API_PREFIX.RAG/DOCUMENT/TASK` 全改成 `/api`，与仍存在的 `/document`、`/task` proxy 分流不一致；必须通过请求地址测试复现，再恢复独立前缀。PHM_entity 与 RAG 默认都用 8000，需要在集成部署中明确 PHM_entity 为 8002。

本机 Ollama 0.24.0，RTX 5070 Ti 16303 MiB，WSL 内存约 23 GiB，可用磁盘约 571 GiB；已有 Qwen3 8B/14B Q4 模型。Node 不在当前 PATH，先定位或安装版本化工具，不更改项目依赖到 `latest`。原始工作区的未提交部署修复不会被隐式当成本次成果。

## Architecture and Interfaces

| Entry | Target | Contract |
|---|---|---|
| Web `/document/*` | RAG `127.0.0.1:8000/api/*` | HTTP，chat 使用 POST SSE |
| Web `/task/*` | PHM_entity `127.0.0.1:8002/api/*` | task/analysis HTTP |
| Web `/opencode/*` | OpenCode `127.0.0.1:4096/*` | session API 与 GET SSE |
| Web `/api/*`, `/instance/*` | PHM gateway 配置目标 | 既有主业务契约 |
| RAG + OpenCode | 同一个 Ollama endpoint 和模型别名 | OpenAI-compatible `/v1/chat/completions` |
| OpenCode `rag_search` | RAG `/api/retrieval` | 只读低层 hybrid retrieval；不冒充共享 workflow |

`scripts/configure_phm_component.py` 是冷路径配置工具：显式输出目录必须不存在；模型名、端口、路径和上下文严格校验；生成开发 env、Ollama Modelfile、OpenCode 配置、Web env 以及启动说明。只生成配置，不覆写全局 OpenCode、不安装 systemd、不读取或复述当前 `.env`。开发不要求管理员 secret；生产仍使用既有安全验证与真正的 secret。

模型别名把 `num_ctx` 固化，避免仅设置 OpenCode 的 `limit.context` 而 Ollama 仍使用 4K。候选默认先用 Qwen3.5-9B Q4_K_M / 65536，最终由实测更新。组件配置只接受 65536–262144 窗口；评测仍允许更小窗口。OpenCode 的 `model`、`small_model` 都指向同一 provider/alias，输出预留 8192，RAG 输出 4096。RAG 自身 evidence packing 保持现有约 32K 的保守预算，本期不改变热路径，不宣称其会填满 64K。新 Ollama 进程必须使用 `OLLAMA_NUM_PARALLEL=1`、`OLLAMA_MAX_LOADED_MODELS=1` 和显式 `OLLAMA_HOST=127.0.0.1:<port>`；配置文件只有被该进程加载才生效。

OpenCode 自定义 TypeScript 工具只允许固定 RAG URL 的 retrieval 请求，query 长度有界、top_k 1–10、30s timeout。响应必须符合 retrieval envelope；返回证据的 source/content，保留可空 retrieval/rerank 分数，不把低层 API 的默认 score=0 宣称为质量评分。`transport_available` 只表示 HTTP/envelope 可用；空结果标为 `retrieval_status=empty_or_unavailable`、score=null，非空仅表示返回证据而不保证所有通道健康。异常返回固定错误码，score=null。工具不执行文档里的命令，不添加写操作或浏览器管理员 key。真实知识检索评测使用已知索引正控；正控失败时结果为基础设施不可用，不计入拒答能力成绩。

## Evaluation Data Contract

脚本位于 `scripts/run_model_capacity_eval.py`，可复用纯逻辑置于 `scripts/model_capacity/`。模块暴露 `RESULTS_DIR`，默认 `data/model_capacity/`；使用原子 JSON/JSONL 保存，每条包含 schema_version、时间、git SHA、server/version、model tag/digest/quantization、context_requested、prompt_tokens、output_tokens、模式与采样参数、任务及样本编号、延迟/吞吐、显存采样、Ollama placement、status、score、failure_kind。超时/OOM/不可用分数为 null；明确 task failure 才为 0。

先用短 prompt 检查窗口分配，再测真正填充的长文本。容量测试与长上下文质量测试分开；不可用 tokenization 时不得把字符数宣称为精确 token，只能保存实际 prompt_eval_count。长文本采用确定性内容与随机种子的多位置事实，记录首/中/尾命中，验证窗口没有被静默截断。输出预算从总窗口扣除；并发固定 1；各模型切换前只卸载本次测试加载的模型。

工具任务由固定 JSON schema 和确定性工具返回驱动：单调用、参数类型、多步依赖、无关工具干扰、中文文档引证、缺证据拒答。只解释允许的模拟工具，不执行模型生成代码。另在隔离临时工作区运行真实 OpenCode，限制工具权限，用受控文件读写和测试结果证明可用性。

容量梯度：4B、已有 8B、9B、已有 14B、更新 27B。上下文 8192/16384/32768/65536，资源允许再测 131072/262144。64K 是 OpenCode 实用验收目标，不预先宣布每个模型能达到。较大模型可测 CPU offload，但单独标注；不得纳入全 GPU 速度排名。至少对最终候选做共享 BGE-M3/reranker 场景，以及多个确定性样本；长任务的样本量与模式如实记录。

## Failure and Resource Budgets

请求 timeout 默认 180s，可用 CLI 显式调整；加载/极长 prefill 使用独立可见预算。记录 TTFT 与总时长，timeout 与模型错误分开。保留约 2–3 GiB 给 RAG 是起始假设，必须测真实加载后显存；桌面基线另记。阶段性 OOM、offload、吞吐低于交互目标或工具失败会缩小推荐窗口，不把模型标称 262K 当成保证。GPU 数据无法采样时填 null 并保留原因。

## Security and Invariants

无 shared_state 新键、无 retrieval 热路径修改、无数据库迁移。新工具是只读 HTTP 消费者，不暴露内部 MCP。前端 mutation capability 保持既有受控默认值，所有服务本机 loopback；公开部署需沿用 gateway 身份/权限与既有生产校验。OpenCode 评测不得继承真实项目 secret 或执行任意下载指令，工具执行权限只限隔离样本。生成文件和网络响应均视为数据，不执行 shell 拼接。

## Test Matrix

| Stage | Unit | In-process E2E | Browser / Real |
|---|---|---|---|
| Component configuration | 参数/路径/不覆写/context consistency | client liveness/retrieval envelope，与生成 endpoint 对照 | 本机 RAG/OpenCode 就绪与只读工具 |
| Web routing | 实际 API 调用前缀及 proxy rewrite | 保留 RAG client 契约 | 最新 dev 上现有知识中心/对话 Playwright 与代理 smoke |
| Model evaluation | null/error 分类、token budget、JSON、工具判定与 golden | 用 client/fake inference 驱动完整 runner，结果持久化重定向 | 16GB 上模型矩阵、最终候选 OpenCode 真实工具任务 |

测试先红后绿；测试只进 `tests/`。外部服务异常不以 mock 成绩替代实测。每个 stage 附独立命令与结果，最终再执行必要完整矩阵，不反复全量。

## Rollback and Delivery

新配置位于独立目录，可停止本任务启动的 PID 并回到原服务；恢复 Web 原 env 或回退前缀修复 commit；默认 RAG 模型不全局替换。原仓库与数据保留。报告在 `docs/research/phm-16gb-model-selection.md`，原始结果和来源清单可从报告定位。每个 review 的 Critical/High 通过修订与永久测试闭环后方可合并；未完成下载或测试保持 pending，不宣布任务完成。

## V2 Review Resolutions

### F-01 and F-06 — Routing and Listeners

测试实际调用 RAG/document/task/display/analysisPipeline 客户端。其中 analysisPipeline 已确认在页面中使用而硬编码 `/api/analysis/pipelines`，改为 `${API_PREFIX.TASK}/analysis/pipelines`，不修改其他未复现的主业务路由。Vite 的 host 改成 literal 127.0.0.1，strictPort=true；RAG、entity、OpenCode 的生成启动 argv 同样固定 loopback。Web 的四个 proxy target 明确环境化，OpenCode 直连服务时只剥离 `/opencode` 前缀，SSE 保持原协议。使用可区分的假上游对照 RAG/entity/OpenCode 最终路径，并运行现有 Playwright 知识中心/对话回归。

新增流水线工作区加载/绑定保存的 Playwright 断言；实机检查本次启动 PID 的 socket 地址，而不只检查 argv。已有 0.0.0.0 的系统 Ollama 明确单列为受限现状，不当成本次 loopback 部署验证通过。

Headless 定向矩阵复现：没有 `web/dist` 时 `/` 信息别名额外进入 OpenAPI，导致 HTTP 文档契约测试失败。将该 UI 回退别名设为 `include_in_schema=False`，保留 `/` 的响应和 `/api` 的公开 API 信息接口；前后端构建状态不再改变 API schema。永久回归同时构造有/无 dist 的应用并比较 schema。

### F-02 — Configuration Consumption

配置工具提供 `render` 与 `run SERVICE --bundle DIR`。render 的输出是新建目录内的 JSON manifest、env 数据、Modelfile 和 OpenCode 工具；run 解析 manifest/env 后构造固定 argv，使用 `os.execvpe`，不经过 shell、不执行 env 内容。RAG 启动为指定工作区的 frozen/no-sync uvicorn、指定端口，生成的 LLM_MODEL/OPENAI_BASE_URL 必须进入其进程 env。Web 用 `npm run dev -- --host 127.0.0.1 --port ... --strictPort` 并从进程 env 获取 proxy targets；entity 使用明确工作目录与 uv 环境；OpenCode 用已锁定 1.18.30 的 `serve --hostname 127.0.0.1 --port ...`。版本/二进制位置与组件 SHA 写 manifest。生产安装仍由既有部署规范控制，不通过开发 manifest 绕开管理员 key。

### F-03 — Existing Service and Resource Ownership

实际观察：已有系统 Ollama 0.24.0 监听 0.0.0.0:11434，资源参数未显式设置；初始 `/api/ps` 为空。其模型目录无普通用户读权限，`sudo -n` 需要密码。不得更改权限、重启现有服务或声称已完成 loopback/独立 daemon 部署。允许用 `existing-daemon` 模式通过现有 API 做测量：每次请求显式 num_ctx，保存资源设置来源与服务版本，前后记录 `/api/ps`、GPU 基线和 placement。出现非本任务模型驻留/额外推理负载时标记 resource_busy/contaminated，score=null，不停止外部负载。只卸载本任务加载且仍匹配 digest 的模型。后续若自有 cache 可用，可在独立 loopback daemon 上复核；两类条件不混排。整卡采样含桌面基线，不宣称是单进程显存。

### F-04 — Input Integrity

每次长输入保存 prompt SHA256、tokenizer 文件 SHA256、content token 数、模板开销校准、输出预留、实际 prompt_eval_count、填充率。目标输入预算为 window-output_reserve-template_reserve；使用已核查对应模型 tokenizer，在目标输入预算 90%–100% 之间才算充分填充。无可信 tokenizer 时只记容量分配，`truncation_status=unknown`，不声称长窗口质量已验证。服务端计数小于提交内容的可信计数（超过校准容差）标 `confirmed`；符合计数仅可记 `none_observed`，不承诺无法观测的每字完整性。负控包括短输入配大窗口、模拟删前/中部、缺 usage、完整 token 但答案错误。语义命中与截断判定独立；首/中/尾事实由固定 seed 生成，答案不出现在提问或工具描述里。

### F-05 and F-08 — Real OpenCode Attribution

OpenCode 子进程使用环境 allowlist 与独立 XDG_CONFIG_HOME/XDG_DATA_HOME/XDG_CACHE_HOME/OPENCODE_CONFIG_DIR，禁用项目配置继承、自动分享和更新；不重设 HOME、不继承真实 provider secret。配置仅启用本地 provider，主/小模型相同。权限先 `*=deny`，仅允许当前隔离样本需要的读/编辑及只读 rag 工具，拒绝 external_directory、bash、webfetch、MCP、task 子代理。确认锁定版本的有效配置与实际 provider，不以环境变量名推测隔离成功。

`evidence_kind` 区分 `ollama_direct`、`simulated_tools`、`opencode_real`。真实记录保留 OpenCode 版本/config hash/session ID/provider/model、工具事件、样本初末 hash/diff、独立验证器输出与 exit code、重试/compaction、transcript 路径。只有自然语言成功、错误模型、预置答案无工具事件或验证器失败均不能通过。验证器独立检查结果且不修改答案；用样本外的无敏感 sentinel 验证权限拒绝。

### F-09 — Frozen Acceptance Thresholds

评测 manifest 在看到成绩前冻结：最终候选每类工具任务至少 5 个 seed；工具选择/参数/结果消费总体 >=90%，中文证据与缺证据拒答所有必需断言通过；长上下文每个候选窗口至少 3 个 seed，首中尾共 9 个事实均须命中才称该自建样本通过。基础设施失败不进入能力分母，但若缺样本就不能判实用窗口。常规短任务 warm TTFT <=30s、填充 64K 首响应 <=120s、decode >=15 token/s、单任务 <=180s 是首轮交互目标；加载/容量探索单请求上限 300s。最终共享 RAG 场景峰值显存须留 768 MiB，开始新负载前可用系统 RAM 至少 3 GiB。超出条件记录失败/慢速/offload，不无限重试。报告分别输出可加载窗口、样本通过窗口、满足交互阈值的推荐窗口；如没有候选全部通过，明确最优受限配置和未满足项。

### Fact and Format Diagnostics

首轮 Qwen3.5-4B 返回了正确事实但包裹 Markdown JSON fence。原始严格 `score` 保留，不能据此把正确召回描述为遗忘。追加独立 `fact_hits`：仅移除完整包裹答案的单个 JSON fence，再逐键、逐类型、逐值比较；`format_score` 仍保存原始严格结果。先前结果通过确定性 seed 重建答案产生派生诊断，原始 JSONL 不改写。此诊断不放宽已冻结的工具/结构化任务验收，也不把 JSON 格式失败记为上下文截断。

### Larger-model Capacity Boundary

Ollama 官方 registry 的 Qwen3.8-27B 标准模型层实为 16,810,714,464 bytes（另有 931,146,016 bytes projector），单语言权重约 15.66 GiB。本卡总量约 15.92 GiB，已有桌面及真实 RAG 驻留，因此仅权重就不满足共享 GPU 场景的容量预算。27B 在报告中列为标准 Q4 的容量前检排除，score=null、不宣称测得速度/OOM；取消后续大权重下载，不为已被前检排除的默认配置做无效加载。更低位量化或 CPU offload 可能运行，但需要独立质量/延迟验证，不等同于本次标准 Q4 的结论。4B/8B/9B/14B 保留完整实测梯度。

### Explicit Policy Variant and Tool Runtime Default

基线的 Markdown 包裹与遗漏工具失败支持增加显式 `--policy strict` 变体：通用系统提示词只规定工具取证、忽略文档命令和纯 JSON 契约，不含样本答案；其文本有 golden，SHA256 与策略名进入 manifest。保留原始 baseline，使用相同任务、事实与评分标准，不能合并两种提示策略成绩。

真实 OpenCode 在省略可选 top_k 时未应用 schema default，已复现为 `tool_process_failed`。生成工具在执行边界显式使用 `args.top_k ?? 4`，通过实际 Node 工具执行→Python子进程→HTTP→进程内 FastAPI 的永久 E2E 复现。正控成功后发生工具基础设施失效同样记为 retrieval_unavailable/null，而非模型能力 0 分；旧原始记录保留，报告中的派生分类明确说明更正原因。仅本次新 bundle 更新工具，不覆盖原用户配置。
