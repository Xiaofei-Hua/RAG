# Critic review

评审对象为本目录的 REQ-001 至 REQ-004 与设计中的配置选择、共享生成及验收。2026-12-01，采用完整评审。变更覆盖检索、生成、核验和公开交付热路径。没有提出新数据权限或持久化格式。

## Findings

| ID | Severity and trigger | Location | Symptom | Impact | Root cause | Recommendation | Verification | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High，critic §2 的配置边界和真实入口 | `scripts/control_call_options.py:34`、`scripts/run_acceptance.py:257`、既有独立夹具 driver 的第 223 行 | 正式和留出驱动均在构造子进程时更新 policy_environment，无命令行参数也会写入 22 个显式 false，CPU 运行 policy_environment(SimpleNamespace()) 证实其中 19 个与个人预设 23 项重合。 | 即使 60/36 个请求答对，仍可能只验证配置模式，无法证明正式默认或重现用户入口。 | 原评测器把缺少 CLI 因子解释为显式禁用，自动默认恰好要区分未指定和显式禁用。 | 独立默认运行保留模型路径、隔离库和终端条件，在生成最终子进程环境时排除实验参数注入。configured 保留原布尔值及消融语义。 | 无 selector、无旧项的普通 API 及 CLI 确实选择 K7 的表，再检查 60/36 服务自身的有效策略。显式 configured 空参数可复测旧配置，单独保留显式 false 的试验。 | 需落实到启动驱动及实际子服务。 |
| F-02 | High，critic §2 的模型兼容及缓存边界 | `models/inference_engine.py:7`、`models/llm_models.py:63`、`:163`、`agent/eval/judge.py:415`、`core/fast_mode.py:265` | 同一主进程中，显式传入远端客户端，或在同一本地 Ollama 端点指定不同模型，均可与宿主的默认模型不同。已缓存的 Fast chain 也会保留第一次绑定的模型。 | 自动开启的无思考、token 字段、结构化 judge 和模型缓存可能作用于未验证模型。 | 主机的默认四元组只能描述部署环境，实际客户端还有自己的 model_name、端点及参数；部分工厂和 judge 在调用时自行指定模型。 | 自动或固定个人模式在真实绑定端按模型与端点判定。保留配置模式原先显式允许的能力，以及外部、非 Qwen、未知客户端原有的请求形态。按既有签名/缓存命名空间区分实际 judge/扩写策略。 | 同一进程交替使用默认 Qwen、同端口其他模型、远端自定义实例，捕获实际发送字段或绑定结果，不调用远端。对 llama.cpp、API-only、明确的单项配置各保留既有行为。 | 需由负例覆盖按实例的分派。 |
| F-03 | High，critic §2 的自定义领域与公开配置边界 | `core/prompts/domain_profile.py:357`、`:394`、`core/retrieval/comparison_plan.py:95`、`utils/env_utils.py:115`、`core/retrieval/planner.py:411` | 实际 stock general.yaml 与 DomainProfile.general() 的 chat_keywords、refusal_message 不同。旧比较能力只核对 name、section_template、prompts，改同名 general 的领域词也会通过。请求缺失领域时加载器会返回内置 general。23 个旧预设项里，typed comparison 可接受 yes/1，Fast 比较开关只接受 true。 | 过严的近似会导致真实默认失效，宽泛判定会让自定义运行采用新策略，统一解析布尔还会改变旧消融语义。 | 默认部署资格、单项算法适用范围与请求的领域身份是三个维度。兼容入口同时存在环境变量与运行时有效配置。 | 明确 selector 缺省、personal、configured、未知值四行优先级，写清逐项 false 的作用；用已生效本地 BGE-M3 识别 auto/API-only 及本地路径。定义 stock general 的比对对象与失配回退，避免热路径重复读 YAML。旧 preset 中 23 项与未启用的数字比较、全局 token 兼容等兄弟设置分别对照。 | 用原装 general.yaml、修改提示的同名 profile、修改实际路由语义的同名 profile、显式选择其他/缺失 profile、auto 在 API-only 的配置验证。用 yes 与 true 分别测两个既有解析器，保留 false 和空值原语义。 | 需在设计及回归中固定优先级和适用条件。 |
| F-04 | Medium，critic §2 的 Fast 公开字段与计时契约 | `core/fast_mode.py:53`、`:327`、`:448`、`:508`、`:548`、`api/routers/chat.py:898`、`:1294` | SSE 的无文档 done 省略 retrieval_diagnostics/answer_validation；弱证据保留 diagnostics，直接计算附 validation、自己的耗时及 receipt。模型流先缓冲并核验，只对外发已检查正文。JSON 的空正文走 HTTP 错误、SSE 为空正文发 error。 | 将所有 FastModeResult 字段无条件注入 done 或在首次模型块就发布，会改变客户端观察、提前打点，甚至把草稿公开。 | 真正可共享的是证据准备/终态决定，终态字段和传输计时各有历史契约。FastModeResult 构造时已标记 checked-body。 | 共用准备结果并由各传输投影原有字段，保留真实异步 I/O 与取消。覆盖生成期间耗尽预算、文档撤销与保留证据重编号；保留已核验才发布的顺序。 | 固定时钟分别记录同步、异步 JSON 与 SSE 的空/弱/撤销、直接计算和正常生成。校验 token 合并和 done 正文一致、首正文标记、缺省字段、cancel 后无后发正文，include_sources=false 同时核对历史输出。 | 设计方向可行，按原入口定向复验。 |

## Measurement and disposition

K7 是本次默认化的行为基准，正式 59/60、独立留出 32/36。要求新默认逐题配对，另列纯传输失败、预算终态及未调用的工具。Fast 应保持原研究中正式 30/30；36 个留出按原夹具检查会话、删除、未发布及纠错。原两个含实际工具动作的失败槽仍按已冻结的合同计数。完整吞吐与端到端时延应按相同请求范围报告。源码减码用原先同范围的实数衡量。

截至本次设计审查，未增加 Critical。F-01 至 F-03 需要在实现前补充明确决策或已记录的替代方案。F-04 可在合并时用公开入口的红绿收据关闭。

## Fixed release verification

在 `17035b8` 的正式运行中，Fast 与 Thinking 各自的真实服务报告 `auto`、零项显式实验设置。已载入 Qwen3.5:9b、本地 BGE-M3 与重排器，Ollama 版本与权重在测前测后相同。K7 的 23 项配置逐项得到相同结果，额外固定的 4 个实验均关闭。独立留出驱动的子进程环境也按相同入口重放。正式服务使用 HTTP 身份端点的实测回执，留出配置使用驱动重放记录。详见 `critic-runtime.json`。

| Scope | Qualified | Full response P50 | Full response P95 | Paired K7 P95 |
|---|---:|---:|---:|---:|
| Formal Fast | 30/30 | 5.364 s | 8.689 s | 7.766 s |
| Independent holdout, Fast | 15/16 | 3.860 s | 5.564 s | 5.230 s |
| Independent holdout, Thinking | 17/20 | 11.327 s | 38.829 s | 47.971 s |
| Independent holdout, pooled | 32/36 | 5.564 s | 38.829 s | 47.971 s |

按冻结量表核读全部 Fast 回答的字段、数值、条件、缺项、语言和实际引用。正式 30 对的公开正文与有序文段逐题相同。两条英文缺项回答有原件支持，关键词规则把这两题判为失败。独立 36 槽全部完成传输、夹具操作和会话持久化，逐题合格集合与 K7 一致。两个英文点灯时间缺项回答发布中文弱检索提示，Thinking 的文档加计算器请求和日历操作请求仍未满足。恢复一次 grade 拒绝的补卡费问题按既有语义口径合格，单独按任何拒绝均失败的口径合计 31/36。独立题集未达到第 35 个合格结果。

逐题判定与配对时延在 `quality-fast.json` 和 `quality-holdout.json`。配置、绑定模型、默认验收子环境和数值答案的同步、异步、流式及 HTTP 入口共 38 个定向测试通过。测试清单包括 `tests/unit/test_fixed_rag_architecture.py`、`test_application_defaults_reach_child_without_policy_overrides`、`test_fixed_preset_uses_the_actual_client` 和 `test_plan_uses_zero_models_before_checked_publication`。定向记录为 `critic-fixed-tests.log`。

## Final integration review

同一作用域的生成模板和直接计算必须按同一个实际模型及端点判断。通过 17035b8 的真实同步生成入口进行三组本地复现。远端宿主注入命名的本地 Qwen 时，生成模板命中，直接计算未命中。默认本地宿主注入不同模型并仅显式打开共享生成时，仍进入了宿主自动开启的直接计算。普通本地 Qwen 的两项都命中。修复应令前两例的计算决策分别为真、假，普通本地保持真。现有匿名测试同时覆盖远端宿主的保守回退和显式配置的同引擎本地路径。原始复现在 `critic-integration-red.json`。

评测器两入口共用分数和结果构造后，保留正确的引用 ID、检索文段和实际用于生成的证据。显式空的生成证据与缺失该字段区分处理。单例失败的错误字符串和含评分的总耗时应相同，异步取消仍应传给调用方。该整合方案可执行，以上用例纳入回归复核。

## d935994 paired verification

| Set | Qualified | Full response P50 | Full response P95 | Compared with 17035b8 |
|---|---:|---:|---:|---|
| Formal Fast | 30/30 | 5.518 s | 8.815 s | 各题正文、排序后的证据及合格判定一致 |
| Independent Fast | 15/16 | 3.958 s | 5.971 s | 各题合格判定一致 |
| Independent Thinking | 14/20 | 11.067 s | 180.009 s | 两题遇服务限额，一题引用错配 |
| Independent, pooled | 29/36 | 5.971 s | 180.009 s | 之前为 32/36、38.829 s |

正式 Fast 的两个精确单位换算分别用时 0.290 秒和 0.253 秒，两项都没有调用模型。正式两种模式和 10 个独立留出服务均选用正常启动配置。正式服务的活体回执显示零项显式覆盖。独立运行时在各子进程实际运行期间读取了白名单项的存在状态，10 个均未设置 selector 或任何策略覆盖。

独立留出此次 36/36 完成传输和夹具核查。Thinking 的补卡费、计算器和未上釉试片三个请求约 180 秒后返回限额正文；补卡费和未上釉试片在 17035b8 合格。在同一夹具的运行窗口，系统的 Ollama 日志记录 8 个聊天请求返回 HTTP 500，其中 6 次各用时 60 秒。应用分项记录给出补卡费生成 152.0 秒、计算器请求生成 176.5 秒、未上釉试片评分 174.3 秒。收据能定位到运行时延迟和失败，单次日志不能确定触发原因。

Thinking 的当前人工纠错题另有一项回归。答复给出了旧位置螺纹架和本季暂交的雾蓝台，但含旧位置的句子只引用证据 2。证据 2 只给出本季的勘误，旧位置由证据 1 的交接簿支持。按冻结量表对实际引用的要求，该题不合格。Fast 对同一冲突保留了对应的两个引用。同会话追问、跨会话澄清、撤销、未发布文档的公开正文和持久化结果均通过。独立题集的第 35 个合格耗时无值。

逐题结果为 `final/quality-fast.json` 和 `final/quality-holdout.json`。模型身份三组红例在 d935994 均转绿，见 `final/critic-integration-green.json`。运行时服务时延与实际配置见 `final/critic-runtime-stall.json` 和 `final/critic-holdout-processes.json`。

## 11017c4 mixed evidence and runtime verification

修复从最终保留证据的 `metadata.correction_id` 区分原件与勘误，并在检测前排除 `tool_call_id` 对应的普通工具结果。同步 SDK、其回退链和原生异步生成都使用请求内的提示参数。独立留出中，Fast 与 Thinking 均正确将旧位置螺纹架绑定至原件证据 1，将本季暂交雾蓝台绑定至生效的纠错证据 2。Thinking 的依据段和结论分别核过三个主张，地点、时段与引用一致。

| Run | Formal Fast | Full Fast P95 | Independent Fast | Independent Thinking | Independent full P95 |
|---|---:|---:|---:|---:|---:|
| d935994 repeat | 30/30 | 8.720 s | 15/16 | 17/20 | 41.288 s |
| 11017c4 native | 30/30 | 8.742 s | 15/16 | 16/20 | 43.563 s |

单槽原服务上，正式 Fast 的全部 30 个公开回答及有序文段与 K7 和 d935994 的复测逐题一致。独立留出 36/36 完成传输和夹具检查，本轮无预算终态。全部尝试 P50 为 5.721 秒，31/36 符合独立语义量表。补卡费用问题经历一次 grade 拒绝后恢复了有效答案，把出现任何内部拒绝的回答也剔除时为 30/36。

与 d935994 重复测量和 K7 相比，异会话指代澄清一项从合格变为不合格。目标会话实际为空，回答没有引用其他会话的志愿者或地点；正文只请提交文档或提供其名称、主题，并未询问代词所指人群、具体活动，也没有列出有来源的条件选项。该失败遵循与最初 A 的通用补文档提示相同的冻结判定。独立留出第 35 个合格耗时无值。

独立推理进程启动时设置了 `OLLAMA_NUM_PARALLEL=4`，Ollama 0.24.0-format-backport 对 qwen35 明确记录不支持并行。实际加载、分配和提交均为 `Parallel:1`、`KvSize:4096`。实际启动的两服务都是单槽，本表使用原有服务的结果。逐题收据见 `mixed-native/quality-fast.json`、`mixed-native/quality-holdout.json`、`repeat/quality-fast.json` 和 `repeat/quality-holdout.json`。引擎试验收据在 `parallel-provider/pilot.json`。

## 11017c4 prespecified repeat and transfer

同一提交的预定复跑中，正式 Fast 仍为 30/30，完整回答 P50 为 5.302 秒，P95 为 8.694 秒。独立留出首轮为 31/36、全请求 P95 为 43.563 秒。复跑为 32/36，Fast 15/16、Thinking 17/20，全请求 P50 为 6.388 秒、P95 为 49.290 秒。唯一变化是 Thinking 在空会话中明确追问“他们”指谁和涉及的活动。36 个请求均完成传输，零个以预算耗尽的提示结束。补卡费回答在评分阶段发生一次内部预算拒绝，应用恢复后作答。将含拒绝的请求全部剔除时为 31/36。

本轮 Fast 与 Thinking 均正确绑定原位置、本季暂交位置与各自证据。仍未合格的四个槽位是两种模式的英语弱证据答复、Thinking 未执行所需计算器，以及 Thinking 将外部日历操作当作缺少资料。两轮逐题记录分别见 `mixed-native/quality-{fast,holdout}.json` 和 `mixed-repeat/quality-{fast,holdout}.json`。

新增的两道真实 Thinking 迁移题在修复前后均为 2/2。混合题的原件要求至少提前 18 小时，勘误仅将 2026 年 12 月周二晚双打壁球场的期限改为至少提前 6 小时。两版均保留原件和勘误的编号归属。修复后该答复从 179 字增至 756 字，耗时从 6.238 秒增至 11.236 秒。独立相邻场地夹具中的工作日晚间羽毛球场仍需至少提前 10 小时，两版回答相同，耗时分别为 5.262 秒和 5.270 秒。每题每版各测一次，迁移题未观察到通过数增加。逐主张记录见 `transfer/quality.json`。
