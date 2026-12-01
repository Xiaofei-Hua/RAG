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
