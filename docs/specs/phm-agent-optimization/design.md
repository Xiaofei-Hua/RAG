# Design

## Version and Basis

v2，2026-09-13。用户已要求根据研究恢复测试优化。依据 docs/research/phm-open-model-tool-use-survey.md，旧草稿的 reasoning_content 假设已纠正为 Ollama reasoning；单纯扩大窗口不能解决已测引用和多步漏调用。

## Stages and Decisions

A. 原生因子对照：同一 Qwen3.5 9B Q4_K_M、64K 总窗口，比较目标输入 4/8/16/32K（记录真实 tokens）。P0 关闭 Thinking、旧采样 1/.95；P1 关闭 Thinking、官方通用采样 .7/.8；P2 开启 Thinking、采样 1/.95。top_k=20、presence_penalty=1.5、生成上限每次 4096、每案 180 秒/6 次生成对三者一致。P0 是同预算重测对照，不假称与旧 1024 输出结果完全相同。只有必要时再冻结 P3 精确任务采样或较大输出预算，不覆盖 P0–P2。

追加探索：P3 精确 Thinking .6/.95/presence=0；P4 仅把 P2 输出预算提高到 8192。若引用边界或推理循环仍失败，P5 在 P1 基础上仅追加通用证据编号说明，P6 在 P2 基础上使用同一说明。说明不读取 case/oracle，不含具体 ID 或正确答案，只解释方括号是边界、返回其中的原始 DOC 编号、按问题要求引用完整来源、取得证据后结束并输出。原 POLICY、语料、真值及严格 grader 不改，新有效 policy SHA 冻结，明确这是提示优化，不能与原始模型能力混写。先对既有 seed 101 探索再决定是否留出验证。

探索先用既有 seed 101 的五类题及 4/16/32K 分辨方向，保留失败；必要的追加探索单独命名。初选后在新 seed 1101/2202/3303 × 五类 × 4/8/16K 共 45 案验证。题型仍为多文档关联、版本冲突、缺证据、八选一工具、三步依赖；沿用严格评分，引用容忍诊断另列。短上下文只减无关填充，不删困难证据或改真值。

B. 系统工具对照：保留既有 raw 工具契约，新增 opt-in 工具独立描述与 compact 回包。先在旧 live seed 的短历史探索，再选择配置以新 live seed 11/22/33 × 4/8/16/32K 共十二案冻结验收。总窗口仍为 64K，实际输入含系统提示/schema/工具返回，不能用历史正文长度充当实际模型输入。现有三轮、每轮 180 秒含探针、原十字段 oracle、实际新算法与完整来源 gate 不变。

同一选定模型依次比较 raw、仅增强说明、增强说明加 compact；每次只改变一个因素。沿用 runner 的逐轮指定工具，结果称为「工作流辅助完成率」，原生五类题的工具选择才用于讨论独立工具能力。live 4K 为显式 opt-in 长度，原 GRADIENT 和默认矩阵保持不变。

C. 替代配置：Gemma 4 12B IT QAT 使用固定独立新版 Ollama；先核对模型/模板、容量与原生协议，再与选定 Qwen 配置做同任务对照。只串行加载模型；不能在当前系统 daemon 上全局改变 KV/Flash Attention。不同后端属于系统配置比较。不能运行的模型记录具体原因，不把其计为模型 0 分。Nemotron/Granite 等仅在第一组不足时进入有理由的下一批，不无目的下载全部模型。

D. 整体入口：除选定实际链，核验原版 Pipeline view/patch/format 的结构化调用与独立 Responses 路径（cron/节点帮助/LLMNode 至少记录实际能运行者），RAG 自身生成路径单列。无法在不改外部源码下闭合的入口记录原因和可复现证据，不悄悄替换实现。既有 Web dev、Entity、Java、算法均使用固定版本。

## Implementation Boundaries

Gemma candidate addendum（REQ-009，2026-09-13）：独立 Ollama 0.34.0、官方 12B IT QAT tag、64K、f16 KV、单并发；新增 g0/g1 明确采样 profile，temperature=1、top_p=.95、top_k=64、presence_penalty=0、output=4096，仅 Thinking false/true 不同。temperature/top_p/top_k 来源为冻结的 Google 12B 模型卡；presence=0 与输出4096 是本轮实验约束；不把 Qwen 的 presence_penalty=1.5 或 top_k=20 默默带入。两个 profile 保持原始 POLICY/工具契约，均可通过新 bundle 显式配置；旧 profile/default 不改变。语料使用 Gemma tokenizer 测实际长度，固定同一探索 seed 的问题/事实，明确不是逐字相同长输入。先验证共享显卡实际装载、usage、完整工具回包；失败保留 null/0 区分。候选比较使用不同 backend，结论归于模型+量化+服务配置，不归于纯权重。新的模型部署不会自动复用已暴露 seed 作为正式留出验收。

Gemma citation addendum（REQ-001/005/009）：g0初步失败集中在把展示标题当来源编号，g1也出现引用错误及输出耗尽。追加g2/g3，仅在g0/g1上添加通用引用与结束指导；保留P5/P6旧字节，针对独立评审发现的旧指导无条件使用复数sources的歧义，新指导明确“用户要求source时保留单个字符串或指定null；要求sources时才用有序字符串数组，不改字段名/类型”。方括号规则只针对文档展示行，工具JSON返回的裸DOC编号仍是合法来源；null仅在题目明确允许时使用。核对完即输出。其余采样、4096输出、64K、180秒/6次生成、原文、工具与严格grader保持。先按旧seed101的4K五题探索，各五案；不读取oracle生成指导，不新增答案或自动修正输出。这是对新候选的新提示实验，不冒称逐字迁移P5/P6。g2/g3与P5/P6一样仅用于原生诊断，部署生成器拒绝，防止将未进入OpenCode的提示当成真实系统配置。代码更改必须等运行中的g1矩阵完成并归档后进行，确保源码快照与实际加载代码一致。若选定新方向，原生新留出seeds4101/4202/4303及PHM新留出seeds41/52/63均须先冻结选择后执行，不能复用本轮已看过的45/12案取得新验收；若探索仍不达条件，如实结束该候选，不反复改旧分母。

Capacity edge addendum（REQ-002/004/007）：已通过的P0 compact配置最多观察到44,468实际输入，追加旧seed1、48K/56K历史两案容量探索，按升序执行；使用相同P0配置、原版业务服务、工具契约和评分，全新Entity/OpenCode状态，不添加引用指导或改输出预算，不重传现有业务表。准备前冻结两案计划，使用现有corpus/live_prepare/runner，不新增执行逻辑。每案后检查实际usage、自动compaction/工具pruning、模型分配和资源完整证据；遇到truncation、未知证据或资源门禁失败停止，后案保持not_executed。若可用但质量失败，保留失败继续下一案。该探索不加入12案holdout，也不能把自动压缩后成功声称为完整长历史保真；明确模型窗口分配与有效可保留历史的差异。Gemma及本轮原生矩阵结束且模型卸载后再运行，避免并发污染。

1. focused_eval 增加可选已校验 profile、长度和 seed 参数，默认旧配置不变。模型总窗口不变；profile 固定 options/think/policy/hash，prepare 与 run 均验证同一冻结协议。原生 Ollama tools 消息保留 thinking；输出 traces、usage、GPU samples、完成/未执行表与独占目录沿用。
2. configure_phm_component 增加可选 Thinking/采样与输出配置，默认旧值不变。OpenCode 配置 interleaved.field=reasoning，能力与 agent 参数必须通过固定 SDK/recorder 回传核验。对应 Modelfile 记录实际采样；不同方案使用不同 alias/bundle，不能覆写历史模型身份。
3. bridge 工具说明可选增强；不把 task、机号或答案硬编码进描述。live bridge 在完成原 HTTP/模型身份校验并保存完整 raw 后才摘要。device 保留业务实体；task 精确匹配注册 task_id 与 workspace；timeseries 保留参数名、单位、完整有效行数、min/max/mean/时间范围；algorithm 保留本次输入 hash、输出行数、有限数值统计、loss 与来源。禁止从 oracle/手册答案生成摘要或直接返回诊断结论。
4. compact 是额外 public view，raw_evidence_sha256 始终指向真实完整 raw。遇到缺列、非有限数、身份不符或未知结构返回 unavailable；不丢弃坏行后称完整成功。现有 live_gate 只匹配 public JSON，因此新增私有 raw 文件 SHA、同 ID/tool/workspace/evidence_kind/context 与输入 hash 校验，从 raw proof 判定完整链；必须通过缺 raw、改 raw、伪造 public 来源负控。
5. 生产 RAG Graph、shared_state、数据库 schema 与权限边界不改变。工具名 knowledge_retrieval/rag_search 的差异作为明确契约核验；若加兼容别名，在 RAG 外置工具包内实现并保留原名，单独测试，不把别名当全 RAG 工作流升级。

REQ-008 naming addendum：PHM Entity 的 workspace 指引明确要求 knowledge_retrieval，而 RAG 当前只生成 rag_search。增加 opt-in `--knowledge-retrieval-alias`，生成与原 rag_search 相同的只读适配内容并只允许该别名工具；默认不增加文件/权限/manifest 字段，保留原工具名和语义。记录选项，独立单元 + 实际 OpenCode 正控验证；既有冻结 holdout bundle 不改。该别名仍只返回 HTTP 检索证据，不能冒充 MCP 内部全工作流或新业务工具。
6. [REQ-011] 为 RAG 增加独立可选 LLM_REASONING_EFFORT（none/low/medium/high；unset 不发字段）。同一 helper 供 ChatOpenAI 工厂和 GenerateSkill 直接 OpenAI 请求使用；非法配置不发送未知参数并记录不含值的告警。配置工具增加可选 --rag-reasoning-effort，独立于 OpenCode profile，manifest 分别记录。未配置的旧请求、流式行为和重试边界保持原样；SDK 错误继续走既有 LangChain/固定文案降级，不增共享状态键。先做真实 RAG baseline，再做单元/进程内 E2E 红绿和同题 HTTP 比较；不因原生诊断失败直接宣称 RAG 已复现。独立评审发现 HTTP thinking 实际走 aexecute/chain.astream，同步 SDK 的空 length 重试不能覆盖它，因此本步采用最小等价方案：只提供并验证独立配置，不承诺或实现自动耗尽恢复；若实际 HTTP 确需该机制，必须另列无公开 token 边界设计，严禁在已发 token 后重试产生第二答案。

## Measurement Integrity

Sampler audit addendum（REQ-001/005，2026-09-13）：固定 Ollama 0.24 源码显示 `ollamarunner` 的 NewSampler 未接 presence/repeat/frequency penalty；本机 journal 实际 Qwen runner 为 `--ollama-engine`。报告须区分请求参数和该后端的有效参数，不能将 API 默认 RepeatPenalty=1.1 直接当作此引擎实际生效。追加两次仅协议诊断的冻结请求：同一既有短探索输入、固定seed、Thinking=false、输出256；A presence=0/repeat=1，B presence=1.5/repeat=1.1，其余相同。只串行加载自有Qwen、保留请求/原始输出/usage/GPU/模型身份；不改任何profile或grader，不加入质量与留出分母。输出相同仅是有限观察，源码调用链才是参数未接入的静态证据，不能宣称已经证实它造成此前全部质量失败。Gemma使用另一后端，仍按系统配置比较。

每次运行前记录 git/code/profile/corpus/model/tokenizer/backend 版本；现有失败保持原字节。探索、预热、协议控制与留出验收分开，不能把失败样本修后替换进旧分母。中途修复基础设施时保留中断系列，新系列重新冻结；外部超时/资源问题为 null，漏调用/错误答案/达到输出或步骤限制为模型任务失败。

manifest 记录 phase、selection 来源与所用 seeds。任何看过结果并用于定位或选择的 seed 均转为探索；继续调整后重新冻结从未用于调参的新 seed，Gemma 的选型同样遵守。原生验收固定 45 案至少 41 案严格通过；系统固定 12 案至少 11 案严格通过、12 案完整链、末轮 36 个事实至少 33 个正确。unknown/未执行不改成 0，但不能缩小预定分母取得通过。

输出上限是每次生成上限，不同方案每案实际生成次数另列。若 Thinking 不完整达到输出限制，先归类再单独扩大预算，不将耗时变化只归因于 Thinking 能力。保持 768 MiB GPU/3 GiB RAM 门槛，出现未知状态停止后续派发。协议测试同样保存 raw，禁止凭看到回答推断字段往返成功。

现有 live runner 的 resource_gate 仅记录而不控制主分，需复现并修复：起始 GPU/RAM、样本完整性、实际 usage、分配与截断门禁不满足时，主分 null、full_system_verified=false、safe_to_continue=false，保留独立业务诊断。修改只影响新运行，不重写历史结果。增加 GPU 缺测、无样本及 usage 未知的进程内负控。

共享资源测量先预热 RAG（BGE-M3 GPU、reranker CPU），验证实际进程身份与正控检索；原生隔离 smoke 只能标 isolated。完整性能测量时不并行跑构建、pytest、下载或另一模型。LLM 内部工具请求释放生成队列后才能再次调用 RAG，避免持有整任务锁。

## Test Matrix

- 单元红→绿：profile 参数校验及历史默认不变；Thinking 真正进入 payload 与消息回传；严格评分/golden 不变；有效输入与模型窗口分开；description/generation golden；compact 数值、身份、缺列/NaN/空数据降级。
- 进程内 E2E：client fixture/mock 单例；真实结构的 HTTP DTO 经 live bridge，raw 保持原数据、摘要和 hash 对应；未知或失败数据不产生成功视图；旧 live gate 与取消隔离保持。
- 真实验证：GPU 原生因子和留出集；固定 PHM 业务链；OpenCode thinking 回传；RAG 自身问答；原版流水线协议和结构化工具路径。
- 最终矩阵：unit/e2e/perf，必要的现有 Web Playwright 代理契约；冻结工作树后执行，数据库前后摘要核验。完整命令/结果和每阶段 commit 归档。

## Security, Invariants and Rollback

不修改用户现有配置，不打印 secret，不新增广泛工具权限或可访问宿主文件的端点。运行只用 loopback 与本项目自有环境/容器，合成数据与 oracle 分离。其他组件源码不改，允许生成独立运行配置。

进程按 boot/PID/start_ticks/cwd/argv 核验，容器按完整 ID/image/label，模型按 alias/digest 归属，保留 system Ollama。默认 raw/non-thinking 行为不变，删除新 bundle 即回滚配置；停止自有服务、保留数据与失败记录。所有新持久化输出路径为模块级属性或显式 CLI 参数，不落生产 data 默认库。
