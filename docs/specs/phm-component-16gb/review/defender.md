# Defender Report — phm-component-16gb

**Review target**: `docs/specs/phm-component-16gb/review/critic.md` 的 v1 发现，以及 design v2 的设计准入复核
**Date**: 2026-09-12
**Method**: 与 critic 独立并行阅读规范、三段式文档和源码，再按五步决策树裁决。
**Evidence boundary**: 源码行号对应 RAG `cfeb8c0` 与 PHM_frontend `e9e2ca6` 基线；设计行号对应受审 v1。本次没有执行模型推理、浏览器攻击或功能测试，不将设计裁决视为实现验证。

## Decisions

9 项均接受，其中 Critical 1、High 6、Medium 2。接受的是各项指出的具体缺口；不要求扩大为后端重写、全局服务修改或新安装器。v2 已补齐核心设计要求，可进入相应阶段的红→绿实现；下文 V2 Admission Review 列出准入依据和必须执行的验证。修复提交与永久测试另由 tracking 追踪，当前没有任何发现可以标记 `closed`。

| Finding | Severity | Decision | Evidence / Rationale | Required v2 revision |
|---|---|---|---|---|
| F-01 | Critical | accepted | `../PHM_frontend/src/api/analysisPipeline.ts:9` 直接构造 `/api` 地址；`:23` 与 `PipelineWorkspace.vue:95` 构成可达调用 | Baseline Findings / Architecture：显式覆盖 analysisPipeline 客户端及上游路径验证 |
| F-02 | High | accepted | `run.sh:99`–`:104` 固定端口；`utils/env_utils.py:14` 不自动消费任意生成目录 | Configuration Consumption：逐文件加载、真实 argv/env、正式 OLLAMA 变量、组件窗口与 RAG packing 的区别 |
| F-03 | High | accepted | v1 `design.md:26` 仅隔离进程/端口，`:34` 只卸载本次模型，无法清除外部显存占用 | Evaluation Runtime / Resource Budgets：模式分开、基线/外来负载/污染分类与样本排除 |
| F-04 | High | accepted | v1 `design.md:34` 没有最小输入占用率或独立截断判定，`:38` 却以窗口梯度作为结论单位 | Context Evidence：占用率、结构开销、可信计数、未知状态与负控 |
| F-05 | High | accepted | v1 `design.md:36` 的临时 cwd 不关闭 OpenCode 全局配置合并；已核查官方配置与权限说明 | OpenCode Isolation：环境/配置/认证目录隔离、默认拒绝、有效模型与工具核验 |
| F-06 | High | accepted | `../PHM_frontend/vite.config.ts:75` 为 `0.0.0.0`；`api/routers/admin.py:74`–`:76` 允许开发 loopback 客户端 | Network Boundary：本次 launcher 的 literal loopback 与启动后 socket 验证 |
| F-07 | High | accepted | `hybrid_retriever.py:1022`–`:1031` 可返回降级空列表；HTTP envelope 不含请求级健康状态 | Retrieval Tool：区分传输和证据状态，空结果保持未知，评测增加检索正控 |
| F-08 | Medium | accepted | v1 通用结果字段不含真实 OpenCode 工具轨迹、有效模型及独立 artifact 校验链 | Evaluation Evidence：区分 direct/simulated/real，保存可复查归因链 |
| F-09 | Medium | accepted | v1 `design.md:42` 使用“交互目标”但未定义阈值，`:38` 未给最少样本数 | Selection Policy：实测前冻结样本、质量、时延与资源阈值 |

## Findings Analysis

### F-01

- **Step 1 — Fact**: 成立。`../PHM_frontend/src/api/analysisPipeline.ts:9` 不引用 `API_PREFIX.TASK`，而 `../PHM_entity/app/routers/analysis_pipeline.py:13` 的真实路由为 `/api/analysis/pipelines`。只改前缀常量不能改变该客户端。
- **Step 2 — Reachability**: `PipelineWorkspace.vue:95` 的列表加载和 `:125` 的绑定创建均调用该模块；Vite `vite.config.ts:80`–`:83` 将其现有 `/api` 请求送往主 gateway，与 v1 `design.md:18` 明确选定的 entity 目标不同。这里证明请求分流不一致，尚未声称已观察到现场 HTTP 404。
- **Step 3 — Cost**: 修改一个客户端前缀、增加调用路径与代理验证，成本低；会影响实际流水线操作。按模板“目标路由缺陷仍可达”的 Critical 评级接受。
- **Step 4 — Scope**: 属于 REQ-003 的 task/analysis 分流。无需因此改写流水线业务逻辑或其他尚未复现的 gateway 接口。
- **Step 5 — Alternative**: 特定 proxy 规则也能修复，但复用 `API_PREFIX.TASK` 更直接，且与现有 task 客户端一致。接受 critic 的首选修复。
- **Decision**: `accepted`。v2 列出 list/create/update/delete 请求与最终 entity 路径；实现必须永久覆盖客户端和两个可区分上游，浏览器验证加载与绑定保存。

### F-02

- **Step 1 — Fact**: 成立。`run.sh:32` 和 `:52` 确实支持 headless，故复用该能力的方向无误；但 `:99`–`:104` 固定 `127.0.0.1:8000`，`utils/env_utils.py:14` 只有默认 dotenv 加载。生成独立文件本身不会改变运行参数。正式服务参数含 `OLLAMA_` 前缀，且须进入服务进程环境。[Ollama FAQ](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests)
- **Step 2 — Reachability**: 在任意新目录生成另一模型/endpoint 后沿用现有默认启动命令即可出现配置未消费；`models/llm_models.py:72`–`:78` 仍读取已载入的默认环境值。配置文本一致并不能证明两个实际消费者一致。
- **Step 3 — Cost**: 启动 argv/env 与文件解析属于冷路径，中等以内成本；错误可能导致同时加载不同模型，接受 High。
- **Step 4 — Scope**: REQ-002/005 直接要求可部署与共享模型，必须补齐消费链；不要求创建第二套依赖安装器。
- **Step 5 — Alternative**: 可以限制固定端口，也可以用解析后的生成环境启动原 `uvicorn api.main:app` 入口；两者都可行，但须明确选定并验证。不得把 `.env` 当 shell 程序执行。
- **Decision**: `accepted`。v2 的消费表和测试应使用非默认模型/endpoint，核验实际启动参数以及既有 `.env` 未变。另明确 `core/context/token_budget.py:51`–`:61` 仍按至少 32K 估算 RAG packing；主任务提出的组件配置最小 64K 可避免把 8K/16K 评测窗口误用于该生产配置。评测 runner 的小窗口仍保留，不能把 Ollama 分配窗口称为 RAG 实际填充窗口。

### F-03

- **Step 1 — Fact**: 成立。v1 `design.md:26` 承诺新 daemon 不修改旧服务，`:34` 又只允许卸载本次模型；在这些条件下，新服务的单模型参数不能约束另一服务已有驻留。进程隔离与共享物理显存是不同边界。
- **Step 2 — Reachability**: 原服务持有 14B 时加载另一个 daemon 的 9B，或任一模式下其他 GPU 任务在测量中进入，均可能改变可用显存与 placement。这里不认定一定 OOM，问题是无占用证据时无法归因容量结论。
- **Step 3 — Cost**: 增加 pre/post resident 与 GPU 基线、污染状态和排除规则是中等成本；可比性受影响，接受 High。
- **Step 4 — Scope**: REQ-007/009/010 的测量真实性要求。不需要取得现有服务 cache 或管理员权限，也不要求停止用户其他服务。
- **Step 5 — Alternative**: 主任务已确认现有服务缓存不可直接复用，拟增加 `existing-daemon` 模式，逐请求传 `num_ctx` 并记录实际 placement。该模式可做受限测量；必须与拥有自有缓存的新 daemon 模式分列，不能把服务配置不可控的运行描述为已执行单模型独立部署。
- **Decision**: `accepted`。v2 应记录服务模式、前后模型清单、GPU 基线、可观测的外来占用及采样不足；`resource_busy`/`contaminated`/unknown 的基础设施样本不进入无条件容量排名，score 为 null。清理仅限明确拥有的模型/进程；无法保证可比性时保留 pending。

### F-04

- **Step 1 — Fact**: 成立。v1 `design.md:34` 已正确要求实际 `prompt_eval_count` 和多位置事实，但未定义充分填充、总输入结构开销或截断证据的判定。记录 token 数是必要条件，单独还不构成完整窗口证明。
- **Step 2 — Reachability**: 小 prompt 配大 `num_ctx` 可同时命中全部事实；完整输入也可能被模型答错。这两个可达情形分别否定“命中即窗口已测满”和“答错即截断”的推理。
- **Step 3 — Cost**: 增加输入 manifest/hash、占用率与截断状态、预算函数和负控为中等成本；错误会改变实用窗口结论，接受 High。
- **Step 4 — Scope**: REQ-007/008/009/010 直接要求真实上下文、输出预留、错误分类和实用窗口。
- **Step 5 — Alternative**: 没有可信 tokenizer 时可保存校准依据和实际计数，明确 `truncation_status=unknown`，仍交付有限的观察结果。不能用字符估计或语义命中替代未知计数。此为接受后的降级定义，不要求先实现所有模型 tokenizer 才能运行任何测试。
- **Decision**: `accepted`。v2 在实测前固定填充率下界和容差；分别验证短输入挂大窗口、删首/中内容、完整输入答错、usage 缺失和多轮工具开销。只有证据支持的窗口才进入相应结论等级，未知基础设施结果不得强制给 0 分。

### F-05

- **Step 1 — Fact**: 成立。v1 `design.md:36`/`:46` 已表达不继承 secret 和限制权限的意图，但没有实施合同。OpenCode 官方明确多个配置来源合并，项目配置还可覆盖 `OPENCODE_CONFIG`；临时 cwd 不能独自关闭这些来源。[OpenCode configuration](https://opencode.ai/docs/config/#precedence-order)
- **Step 2 — Reachability**: 用户全局配置中的额外插件/MCP/provider 与子进程继承的环境项，可以与新项目配置中不冲突的键共同生效。无需读取任何真实凭据即可用无权限 sentinel 验证此路径。OpenCode 大多数工具权限默认允许，因此“仅临时目录”也不足以证明工具白名单。[OpenCode permissions](https://opencode.ai/docs/permissions/#defaults)
- **Step 3 — Cost**: 显式子进程环境 allowlist、锁定版本支持的独立 XDG 配置/数据/缓存目录、默认拒绝和有效配置核验为中等成本；安全与模型归因同时受影响，接受 High。
- **Step 4 — Scope**: REQ-008/011 和根安全基线直接适用，不能推给用户全局配置责任。
- **Step 5 — Alternative**: 受控文件任务可用精确 read/edit 白名单与 runner 独立验证器完成，无需广泛开放 bash/python。权限配置必须在实际锁定的 OpenCode 版本验证；仅增加配置文件或工具说明不构成等价隔离。
- **Decision**: `accepted`。v2 要求 target provider allowlist、禁止额外 MCP/插件/分享/自动更新、拒绝外部目录、sentinel 拒绝证据以及脱敏有效配置检查。`model` 和 `small_model` 显式使用同一 provider/别名；后者是独立的轻任务模型设置，不能假定自动等同主模型。[OpenCode model configuration](https://opencode.ai/docs/config/#models)

### F-06

- **Step 1 — Fact**: 成立。`../PHM_frontend/vite.config.ts:75` 为全接口监听，`:98`–`:102` 把文档请求代理至 RAG；`api/routers/admin.py:66`–`:76` 在开发无 key 时允许 loopback 客户端。前端隐藏 mutation 按钮无法改变原始 HTTP 可达性。
- **Step 2 — Reachability**: 默认启动 Vite 后，外部请求若能抵达该监听，就可由本机 proxy 形成后端 loopback 请求。是否跨宿主防火墙可达尚未实测，因此本裁决只要求消除已知监听面，不声称发生了外部入侵。
- **Step 3 — Cost**: 明确默认 host/严格端口和 argv，核对本次 PID 的 socket，成本低；接受 High。
- **Step 4 — Scope**: v1 `design.md:46` 已承诺本机 loopback；此项是落实既有范围，非增加公开部署认证项目。
- **Step 5 — Alternative**: launcher 显式 `--host 127.0.0.1` 可覆盖现有默认，但须与生成命令和真实 socket 一致。改为 loopback 默认更易防误用；不能以 CORS、UI capability 或未验证的防火墙状态替代。
- **Decision**: `accepted`。v2 区分“本次生成/启动的服务承诺”与“existing-daemon 的实际已观测监听”；对既有服务无修改权限时如实记录，不将其算作已完成安全重配置。

### F-07

- **Step 1 — Fact**: 成立。`core/retrieval/hybrid_retriever.py:1022`–`:1031` 按既有降级契约返回 `[]`，`api/routers/retrieval.py:106`–`:123` 正常序列化该列表，`:46`–`:50` 的响应模型没有请求级 degraded 字段。低层 API 本身没有承诺共享 workflow 的健康/终态语义。
- **Step 2 — Reachability**: 正常空库与底层捕获异常可产生相同 HTTP 200 空 envelope。消费者无法仅凭该 envelope 区分，不能从最后一次全局 diagnostics 或健康检查反推当前请求成功。
- **Step 3 — Cost**: 新工具增加不确定状态、runner 增加正控和排除规则，成本低至中等；涉及“不可用≠0”的消费者语义，接受 High。
- **Step 4 — Scope**: 属于本期 REQ-004/008/009。无需为此扩展后端响应或改 shared_state，从而保留 v1 不动检索热路径的范围。
- **Step 5 — Alternative**: 接受 critic 提出的低层 API 保持不变路线：区分 `transport_available` 与 `retrieval_status`，空结果为 `empty_or_unavailable`/unknown；非空结果只证明本次返回了证据，不证明所有通道正常。
- **Decision**: `accepted`。v2 应将空结果用户语义限定为“当前未获得证据”，而非“知识库已证实不存在相关内容”。评分依赖检索正控，正控失败的结果 score=null；正常无证据拒答可以在确定性工具夹具中测量，但须与真实检索能力证据分开。

### F-08

- **Step 1 — Fact**: 成立。v1 `design.md:32` 有通用模型与样本字段，但没有 OpenCode session、工具事件、有效模型、初末 artifact 和独立验证器的归因链。
- **Step 2 — Reachability**: 预置正确文件、仅自然语言声称成功、另一 provider 完成任务，均可能留下“最终文件/测试通过”的表面证据，尚不能证明目标模型经实际工具完成。
- **Step 3 — Cost**: 运行时保存已有事件与校验结果为中等成本；当前是冷路径证据契约欠定义，保留 Medium。
- **Step 4 — Scope**: REQ-008/010/011 的真实 OpenCode 与可重复交付要求。
- **Step 5 — Alternative**: 可保存原始事件文件的路径/hash及必要归一化字段，避免把整份 transcript 重复塞进每条 JSON；但不能省略原始可复查证据或用模拟工具事件替代。
- **Decision**: `accepted`。v2 区分 `ollama_direct`、`simulated_tools`、`opencode_real`，保存模型归因、工具轨迹、workspace 初末 hash/diff、独立验证器返回码与重试/compaction。运行器只初始化失败夹具和做独立验证，不代替模型写最终答案。

### F-09

- **Step 1 — Fact**: 成立。v1 `design.md:38`/`:42` 说明多样本与交互目标，却没有固定数值或判定 manifest；已有 180s 请求 timeout 不是用户交互验收阈值。
- **Step 2 — Reachability**: 相同的一次 64K 成功或高时延结果，在未定义门槛时可被不同报告者分别称为实用/不实用，不能复现选型判定。
- **Step 3 — Cost**: 冻结 manifest 与判定函数成本低；属于阈值欠定义，保留 Medium，不升级成已发生的模型失效。
- **Step 4 — Scope**: REQ-010 要求实用窗口与负载条件，必须有统一尺度。
- **Step 5 — Alternative**: 可以分别报告加载窗口、任务通过窗口、交互建议窗口，允许不同层级保留有价值的探索结果；这仍需预先固定每一层的门槛，不是看到成绩后选择阈值。
- **Decision**: `accepted`。v2 应在实测前冻结最低样本数、各类任务门槛、TTFT/总时延、加载/prefill 上限和资源停止状态。未达门槛、样本不足及基础设施排除的分母必须可追踪，未知值不能默认满足门槛。

## Out-of-scope Findings

无。没有使用 `acknowledged-out-of-scope` 隐藏上述发现，因此没有需要本报告转出的 backlog issue。未复现的其他 gateway 接口不因 F-01 自动纳入修复。

## V2 Admission Review

**Conclusion**: design v2 可以进入编码和红→绿测试。该结论仅批准设计，不批准合并或宣称交付完成；F-01–F-09 的裁决仍为 `accepted`，实现与永久回归状态继续保持未闭环。

| Finding | V2 evidence | Admission rationale |
|---|---|---|
| F-01 | `design.md` — F-01 and F-06 / Architecture and Interfaces | analysisPipeline 已列入具体客户端改动，entity 最终路径和可区分假上游已有明确验证对象 |
| F-02 | `design.md` — F-02 / Architecture and Interfaces | render/run 消费链、固定 argv、进程 env、原 uvicorn 入口与正式 OLLAMA 参数已定义；64K 组件窗口与 32K RAG packing 已分开 |
| F-03 | `design.md` — F-03 | existing-daemon 的实际全接口监听/不可控资源配置与未来独立服务分开；外来占用、digest 所有权、污染排除及 pending 有明确规则 |
| F-04 | `design.md` — F-04 | 可信 tokenizer/hash、90%–100% 填充、输出和模板预留、三态截断证据及负控已定义；未知计数不能升级为长窗口质量通过 |
| F-05 | `design.md` — F-05 and F-08 | 环境 allowlist、独立配置/认证存储、有效配置验证、provider 限制、主/小模型一致、拒绝外部目录与 shell 已形成实施合同 |
| F-06 | `design.md` — F-01 and F-06 / F-03 | 新启动服务的 literal loopback 与 strictPort 已定义；既有 Ollama 的真实监听被明确保留为受限实测条件，未伪称修复 |
| F-07 | `design.md` — Architecture and Interfaces | transport 与 retrieval 状态已分离，空结果为不确定，正控失败不计能力得分；保留低层 API 和热路径不变 |
| F-08 | `design.md` — F-05 and F-08 | direct/simulated/real 来源、工具轨迹、有效模型与初末 artifact 的独立校验链已补齐 |
| F-09 | `design.md` — F-09 | 最少 seed、质量、TTFT/decode/总时延及 RAM/VRAM 余量在实测前冻结，加载/样本通过/交互推荐三个窗口分别报告 |

实施与追踪时，F-01 的浏览器验证须包含流水线工作区加载/绑定保存，F-06 须核对本次启动 PID 的实际 socket 地址，不能仅检查生成文本或 argv。既有 `0.0.0.0:11434` Ollama 单独记录，不为了通过测试而擅自修改服务。上述要求由本报告的逐项裁决继续约束，不得因设计准入而从任务/回归矩阵删除。

## Remaining Limits and Gate

- v2 设计修订不代表 Critical/High 已闭环；tracking 必须在实现后补齐修复 commit、执行命令/结果及永久回归测试，才能依规更改状态。
- 既有 Ollama 服务模式可以提供有条件的实测数据，不能证明已执行自有 daemon 的限制参数或独占整张显卡；观测不足、占用污染、下载/权限受限仍需明确标注。
- RAG 内部 32K packing 与共享模型 64K 分配、原始 Ollama 大窗口与真实 OpenCode 实用窗口须分别报告。
- 当前 HTTP retrieval 对降级空结果的可观测性有限。保留 unknown 是可实施的安全语义，不能宣称已经修复后端诊断能力。
- 本报告只核对设计与源代码，未认可任何模型速度、容量、任务成绩或真实部署完成状态。官方 OpenCode 文档对应查证日期，具体隔离能力仍须在最终锁定版本验证。

## Component Implementation Review

**Date**: 2026-09-12
**Scope**: `scripts/configure_phm_component.py`、`api/main.py` 的 headless schema 改动、`PHM_frontend:feat/phm-local-deployment` 相对 `e9e2ca6` 的部署差异，以及这些边界的永久回归。本节不代替模型容量 runner 或所有模型结果的专项评审。
**Conclusion**: 本轮独立复现的 F-02/F-05 三个 High 实施缺口已由主任务修复，并通过 defender 的永久回归与锁定 OpenCode 无 GPU 执行验证；该源码范围没有剩余 Critical/High 代码阻塞。运行中的旧 bundle 及历史会话仍须按末节区分，最终合并须补齐 tracking/commit，不能据本结论直接关闭全部模型评测发现。

### Verified Implementation

| Boundary | Evidence | Judgment |
|---|---|---|
| 配置实际消费 | 生成器 `build_launch:193`–`:278` 从 JSON 读取配置，固定 argv/cwd，`main` 使用 `os.execvpe`；RAG 沿用 frozen/no-sync uvicorn，entity 使用 manifest 的已准备 Python | 配置没有停留在示例文本，也没有 `source` 或 shell 拼接；明确 env 的 LLM 地址和 alias 优先于应用默认 |
| 模型与上下文 | 同一 manifest alias 同时用于 RAG `LLM_MODEL`、OpenCode 主/小模型和 Modelfile；组件只接受 65536/131072/262144，RAG 输出 4096、OpenCode 输出 8192 | 配置窗口一致不代表已经填满/通过实际上下文测试，RAG 内部 packing 与容量结论继续分开 |
| 只读工具 | `:164`–`:182` 使用固定 Python/脚本/loopback 地址和 execFile，30 秒/1 MiB/abort；`:314`–`:330` 验证 query/top_k，HTTP 失败返回 unavailable/null；CLI 禁止非 literal loopback origin，HTTP 不信代理 env/redirect | 参数作为 argv 数据传递，模型不能选择命令或上游。证据裁剪、metadata 类型及有限数值检查保留；旧 score=0 不参与可信分数 |
| 工具运行时默认 | `:174` 的 `args.top_k ?? 4` 与 `tests/e2e/test_phm_tool_execution.py` 的实际 Node → Python → HTTP → ASGI 链 | 回归直接执行生成模块，模拟 schema 不替调用方补 default，故能命中 OpenCode 省略 top_k 的真实失效边界；独立重跑通过 |
| API schema | `api/main.py:468` 仅给 headless `/` 信息别名增加 `include_in_schema=False`；`test_headless_and_built_frontend_have_the_same_api_schema` 比较两种构造 | `/api` 与实际 headless 响应保留，未修改启动安全门禁或检索协议，无新增 Critical/High |
| Web 请求分流 | `src/config/endpoints.ts` 的 TASK/RAG/DOCUMENT，`analysisPipeline.ts:10` 的 `${API_PREFIX.TASK}`，`vite.config.ts` 四个环境目标与前缀边界 | client 单元和可区分真实 HTTP 假上游验证 `/task/analysis/pipelines` → entity `/api/analysis/pipelines`，RAG `/document` → `/api`，OpenCode 仅去前缀；其他 PHM `/api` 仍走主业务目标 |
| 浏览器契约 | 新 `tests/e2e_ui/component-pipeline.spec.ts` 在真实页面加载/创建流水线绑定，断言请求路径、body 与无 pageerror | 命中原 F-01 具体调用点。主任务日志记录 Web 55 单元、build 通过、28 Playwright 通过；这些整体结果为主任务执行，本 defender 未重跑完整浏览器矩阵 |
| 实际监听 | 本轮 `ss -ltnp` 观察 Web PID 46443:5173、OpenCode PID 48047:4096、entity PID 46401:8002、RAG PID 180660:8000，均为 `127.0.0.1` | 支持本次组件 loopback 事实；已有系统 Ollama 另行记录，不据此声称系统 daemon 已重配置 |

### F-02 — Implicit Dotenv Reintroduced Old Configuration

- **Step 1 — Fact**: `utils/env_utils.py:13` 的 `load_dotenv(override=False)` 会搜索仓库及父目录；原 launcher 虽过滤继承环境，却没有关闭这条加载链。生成 env 没有覆盖的 key 可以重新进入进程。
- **Step 2 — Reachability**: 无敏感 inline 实验在临时仓库放入合成 `.env`，复制原 env_utils 后用实际 `build_launch` 环境导入：credential sentinel 被读入、reranker 被关闭、domain profile 被改变，生成 alias 仍保持正确。永久测试另加入 `MILVUS_DB_URI=/synthetic-existing-store.db`，并参数化仓库/父目录，修复前均失败；没有连接数据库或接触原存储。该路径可让新组件指回旧数据，不能仅按普通默认值差异处理。
- **Step 3 — Cost**: 锁定 python-dotenv 1.2.2 的 `load_dotenv` 支持 `PYTHON_DOTENV_DISABLED`，成本低；涉及隔离工作区和凭据/持久化边界，维持原 High。
- **Step 4 — Scope**: REQ-001/005/011 和 F-02 的配置实际消费契约；当前实测工作区没有 `.env`，所以该发现不否定已保存的那批测量，只阻止把原生成器宣称为可复用的隔离启动器。
- **Step 5 — Alternative**: 主任务选择在 RAG 生成 env 和 `build_launch:205` 两处显式禁用 dotenv，后一处覆盖旧 bundle 缺少该字段的情况；保留原应用普通入口的 dotenv 语义。该最小替代已落地，无需改全仓配置加载器。
- **Decision**: `accepted`，实施验证通过；永久测试 `tests/e2e/test_component_dotenv_isolation.py::test_component_launch_blocks_implicit_dotenv_configuration`。红日志 `component-dotenv-defender-red.log` 为 **2 failed in 1.60s**，绿色证据见下表。

### F-05 — Legacy Home Configuration Survived XDG Isolation

- **Step 1 — Fact**: 锁定源码 `opencode-v1-src/packages/opencode/src/config/paths.ts:35`–`:39` 无条件发现 `Global.Path.home/.opencode`，不受 DISABLE_PROJECT_CONFIG 控制；`packages/core/src/global.ts:18`–`:20` 使用 `OPENCODE_TEST_HOME ?? os.homedir()`。删除 HOME 环境项仍会回退到操作系统用户 home。
- **Step 2 — Reachability**: 实际 1.18.30 binary 的 `debug config` 在独立 XDG、project config disabled 下，仍合并合成 home 中 disabled MCP sentinel；证据 `/tmp/rag-phm-research/defender-opencode-home-kiutt_72/result.json` 为 `home_mcp_merged=true`。没有创建、读取或覆盖真实用户的 `.opencode`。这证明未开启的 MCP 配置能进入结果，也证明同一入口并未被关闭；不声称测试执行了外部 MCP。
- **Step 3 — Cost**: 给锁定版本设置独立 home 解析路径并验证实际配置，成本低；未知旧 plugin/agent/MCP 可改变模型权限与归因，维持 High。
- **Step 4 — Scope**: 属于原 F-05 的用户配置隔离，不是要求清理用户真实全局配置。
- **Step 5 — Alternative**: 主任务在 `build_launch:256` 使用 bundle 内的 `OPENCODE_TEST_HOME`，不重定义 RAG 所需的 HOME。永久测试用合成 HOME 模拟 OS 回退：去掉保护变量时必须观察到合并，使用生成环境时必须观察不到，且主/小模型与 provider 限制仍正确。
- **Decision**: `accepted`，实施验证通过。该变量是锁定 OpenCode 版本的内部路径覆盖；升级版本须重跑真实负控，不能假定它是稳定公共 API。

### F-05 — Grep Bypassed the Read Denial

- **Step 1 — Fact**: 原生成 permission 拒绝 read `*.env*`，却允许所有 grep。锁定 `tool/grep.ts` 只检查 grep 权限与目录，`packages/core/src/ripgrep.ts:221`–`:231` 使用 `--hidden` 和调用者指定的 `--glob`，不复用 read 的文件拒绝规则。
- **Step 2 — Reachability**: 实际 binary 的 `debug agent build --tool` 直接执行工具，合成 `.env` 同时被 `.gitignore` 忽略：read 返回拒绝，grep(include=.env) 返回 sentinel。`/tmp/rag-phm-research/defender-opencode-home-kiutt_72/grep-result.json` 保存 read exit=1/未泄漏、grep exit=0/返回内容。该命令只执行工具和权限检查，不请求模型、没有 GPU 推理。
- **Step 3 — Cost**: 全局 grep 默认 deny 成本低，避免把明确拒绝读取的文件通过另一个工具送入模型上下文；维持原 High。
- **Step 4 — Scope**: 是 F-05 已选择的权限边界，不扩展为通用 secret 扫描或修改 OpenCode 上游。
- **Step 5 — Alternative**: 主任务改为 `permission.grep=deny`；普通读取继续受 read/外部目录策略约束。若未来需要恢复 grep，应另提供能兑现同等文件拒绝的消费路径，不能仅用 `.gitignore` 替代权限。
- **Decision**: `accepted`，实施验证通过。永久测试先用显式允许的负控证明路径能返回 sentinel，再要求生成策略的 read/grep 均拒绝；不是以“工具不存在”冒充权限生效。

### Test Sealing Repair

独立 Web 定向首次为 **3 passed / 1 failed**：`component-proxy.test.ts` 将 Vite port 设为 0，Vite 8 回退到 5173，strictPort 遇到正在运行的本次 Web 即失败。日志为 `/tmp/rag-phm-research/web-component-defender-current.log`。这是 Medium 测试密封性问题，不是新增业务 High；暂停实测服务会隐藏它。

经主任务明确授权，仅将测试改为真实 Vite middleware 配合 Node HTTP server 的系统临时端口，`component-proxy.test.ts:40`–`:48` 保留实际 HTTP/SSE 代理与 loopback 地址检查，未改前端业务配置。原 Web 5173 一直运行。定向 **4 passed in 443ms**，日志 `web-component-defender-green.log`。

### Independent Verification

最终定向命令：

```bash
cd /home/outsiderzz/Projects/PHM-integration/RAG
PATH=/home/outsiderzz/.local/rag-phm-tools/opencode-v1.18.30:/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin:$PATH \
EMBEDDING_DEVICE=cpu BGE_M3_DEVICE=cpu RERANKER_DEVICE=cpu \
uv run --frozen --no-sync pytest \
  tests/unit/test_milvus_connection_ownership.py \
  tests/e2e/test_milvus_health_ownership.py \
  tests/unit/test_phm_component.py \
  tests/e2e/test_phm_component_e2e.py \
  tests/e2e/test_phm_tool_execution.py \
  tests/e2e/test_component_dotenv_isolation.py -q

cd /home/outsiderzz/Projects/PHM-integration/PHM_frontend
PATH=/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin:$PATH \
npm run test:unit -- tests/unit/component-proxy.test.ts tests/unit/component-routing.test.ts
```

| Evidence | Result |
|---|---|
| `component-milvus-defender-final.log` | **33 passed in 15.06s**，无 skip，含真实 Node 工具和锁定 OpenCode 配置/工具负控 |
| `component-isolation-defender-green.log` | dotenv 两参数 + pinned config 共 **3 passed in 6.29s** |
| `component-grep-defender-green.log` | pinned read/grep 负控 **1 passed in 5.93s** |
| `web-component-defender-green.log` | 实测 Web 占用 5173 时，两个相关文件 **4 passed in 443ms** |

日志均在 `/tmp/rag-phm-research/`。两个 pinned OpenCode 用例在 PATH 无 1.18.30 时显式 skip，不假装验证任意版本；本轮通过指定已安装 binary，四个隔离用例全部真实执行。测试只使用无敏感合成配置/正文，没有修改真实 HOME、系统服务或业务代码；经授权新增一个 E2E 文件、修复一个 Web 测试文件，其他修改均为 defender 归档。

### Remaining Delivery Boundary

- 新代码的准入不自动改变既有 bundle 内容、启动进程或历史 session。早期 `component-debug-8b/debug-config.json`、4B 历史有效配置仍是 grep allow；须生成新 bundle、重启本次 OpenCode 并归档有效配置，才可宣称新权限已部署。原容量/质量记录按当时实际配置保留，不回填成新策略成绩。
- `OPENCODE_TEST_HOME` 的已验证范围为 1.18.30；本报告没有批准不核验版本就运行其他 OpenCode。系统管理员托管配置不是本次用户 home 隔离的测试对象。
- 生成的 formal OLLAMA env 只作用于实际由其启动的 daemon，不能改变现有 11434 服务；当前分配、任务质量与共享负载结论由专项评审/原始数据决定。
- F-01/F-02/F-05/F-06/F-07 的本节实现证据应写入 tracking，但 `closed` 仍需实际 commit 和永久回归四列；本报告不代替新增 native runner findings 的后续修复与准入。

## Offline Matrix Registry Sealing

**Date**: 2026-09-12
**Trigger**: 主任务发现离线矩阵之后，真实新工作区的 `rag_knowledge_base` embedding 记录变为 model=`BAAI/bge-m3`、dimension=4、sparse_enabled=0，真实 RAG 随后按指纹兼容门禁拒绝检索。主任务授权只修复造成写入的测试，禁止改业务代码/运行数据，禁止全量重跑及 CUDA 实例。

### Cause and Minimal Fix

- `tests/unit/test_late_chunking.py::TestAddDocumentsUsesLateChunkDense::test_late_dense_used_instead_of_embed` 原来只为 Milvus URI 使用 `tempfile.mktemp`，保留默认 collection 名、dense_dim=4、enable_sparse=False，且没有请求 `tmp_data_dir`。
- `documents/milvus_db.py:454`–`:461` 的真实 `create_collection` 会调用全局 `embedding_registry.get_registry().register`；`documents/embedding_registry.py:39` 默认路径为 `./data/embedding_registry.db`。Milvus 文件隔离没有覆盖独立 SQLite 注册表，写入参数与实际污染记录完全吻合。
- `tests/conftest.py:168`–`:169` 已在 `tmp_data_dir` 中提供注册表路径重定向，`:222`–`:224` 同时清理旧 singleton。本次复用该既有夹具；Milvus 文件改为 `tmp_path/milvus.db`。没有扩大全局 autouse、修改兼容门禁或重写 registry 实现。
- 同一永久用例在 `create_collection` 前断言默认注册表路径属于测试目录，建立后继续断言实际 singleton 的路径也属于测试目录，且临时记录确实为4维/sparse0；原“late vector 实际写入且未调用 embed_documents”断言保留。它不会通过跳过注册行为来掩盖污染源。

### Red and Green Evidence

先仅加入测试目录前置断言，尚未请求 `tmp_data_dir`，执行：

```bash
cd /home/outsiderzz/Projects/PHM-integration/RAG
PYTHON_DOTENV_DISABLED=1 EMBEDDING_DEVICE=cpu BGE_M3_DEVICE=cpu RERANKER_DEVICE=cpu \
uv run --frozen --no-sync pytest \
  tests/unit/test_late_chunking.py::TestAddDocumentsUsesLateChunkDense::test_late_dense_used_instead_of_embed -q
```

**Red: 1 failed in 1.57s**，`/tmp/rag-phm-research/late-chunk-registry-sealing-red.log` 明确显示路径解析为 `/home/outsiderzz/Projects/PHM-integration/RAG/data/embedding_registry.db`。失败发生在任何 collection 创建和 registry 获取之前，未再次写入真实数据。

补齐夹具和临时 Milvus 路径后，使用同一 CPU 环境执行：

```bash
uv run --frozen --no-sync pytest tests/unit/test_late_chunking.py -q
```

**Green: 7 passed, 3 warnings in 5.23s**，日志 `/tmp/rag-phm-research/late-chunk-registry-sealing-green.log`。警告来自既有 SWIG 类型和 Milvus Lite 的 pkg_resources 依赖，本次未修改 warning 策略。`git diff --check` 通过；测试改动为一个文件9增/3删，未动主任务已修改的 domain/migration 夹具。

**Conclusion**: 已确认的4维注册表污染源已修复，并有写入前的永久隔离断言。定向测试仅在临时文件中使用小型 Milvus Lite 与假 embedding；没有执行模型推理、CUDA 或完整矩阵。没有修复/覆盖真实注册表；其恢复和全量验证窗口由主任务单独安排。本次局部修复不证明所有历史测试都已密封。

## Full Offline Matrix Verification

**Date**: 2026-09-12
**Authorization**: 主任务确认停止 RAG、卸载本次模型并提供完整矩阵窗口后，defender 严格执行一次指定命令；没有追加全量重跑或扩大业务改动。

```bash
cd /home/outsiderzz/Projects/PHM-integration/RAG
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
OPENAI_BASE_URL=http://127.0.0.1:9/v1 \
PATH=/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin:$PATH \
uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ \
  -q -o faulthandler_timeout=45 > /tmp/rag-phm-research/backend-full-final.log 2>&1
```

**Result**: exit=0，**1247 passed, 8 skipped, 3 warnings in 97.45s**。三个 warning 为既有 jieba/pkg_resources、SWIG 类型兼容警告，本次未抑制或改写测试策略。没有失败，因此没有后续代码修复。

| Check | Before | After | Judgment |
|---|---|---|---|
| 真实 `data/embedding_registry.db` SHA256 | `f34cc37f9a9afbf4bcb718faa698381c0ca62c968182bc5dce56b874a50ced2c` | `f34cc37f9a9afbf4bcb718faa698381c0ca62c968182bc5dce56b874a50ced2c` | 与主任务 `registry-before-final-tests.sha256` 一致，完整矩阵没有改写该文件 |
| Ollama `/api/ps` | models=[] | models=[] | 没有新驻留模型 |
| 结束时 GPU 只读观测 | — | 1280 MiB、utilization 0% | 测试进程已正常退出，已通知主任务释放窗口 |

对比与原始证据保存在 `/tmp/rag-phm-research/registry-final-tests-comparison.json`、`registry-after-final-tests.sha256`、`ollama-before-final-tests.json`、`ollama-after-final-tests.json` 和完整日志。真实注册表只读计算 SHA，没有修复或覆写运行时数据。该矩阵通过与前后不变证据补充了上一节定向修复的验证；跳过项和真实模型测试继续按各自已有契约单独报告。
