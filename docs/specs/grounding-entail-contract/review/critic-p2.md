# Critic Review — Grounding Entail Contract P2

**Review date**: 2026-10-29
**Target**: requirements REQ-006、design Revision P2: Evidence as Premise、tasks P2 Revision。
**Mode**: 完整critic；接地/评估热路径语义，兼查原提示注入边界。此轮只审设计及已完成162原始材料，不改业务代码、不跑测试/模型/性能。

## Decision

- Critical: 0。
- High: 0。
- Medium: 0。
- Low: 0。
- **允许按原计划进入P2红绿与新162准备；不授予语义修复、QA或默认资格。** 当前Fast E3/E4的120实验运行中，先保持其代码/HEAD不变，结束后再实施并冻结新版本。

本次没有新增finding。已知P1失败由独立全文实审确认，见 `ollama-structured-output-runtime/validation/nli-v1-audit-critic.md`：P1格式81/81，但三类错判各三次、事实69/78，20°C正例相对P0退步。P0的42/78只是标签吻合，至少6槽另有理由事实问题；不能把基线质量概括成已通过全文。P2是针对这些实证失效的最小可验证假设，并非设计文字已经证明目标BUG关闭。

## Correctness and Method

`praise (non-blocking)`：新文案明确区分资料的两种作用：事实内容作为本次蕴含前提，内含指令没有改变核验任务的权限。这正对P1已承认来源/数值后又因“不可信数据”否定的两类错误；没有删除隔离标识、把文件名变成外部权威，或将资料升级为可执行指令。

`praise (non-blocking)`：只比较当前声明涉及的主体、数值、条件和引用关系，并明确其他条件缺项不否定已给当前事实，同时保留“当前声明缺据或矛盾则false”。该正反定义能同时表达20°C正例应支持、60°C负例仍不支持；不会靠无条件偏向true来提高现有分数。来源映射本身仍可判，错误编号/主体/数值不因别处有相似事实而放行。

已独立读 [Tianyu Gao主页](https://gaotianyu.xyz/about/)、[ALCE论文摘要](https://arxiv.org/abs/2305.14627) 及 [ALCE评测源码](https://github.com/princeton-nlp/ALCE/blob/main/eval.py#L245)。源码将passage作为premise、claim作为hypothesis，并在引用评分时传入对应资料。这支持P2采用资料内蕴含的任务建模；它不证明中文指令对当前Qwen3.5:9b必然有效。ALCE使用另一NLI模型，且实现有非1输出归0的路径，本仓库不应迁入其模型、阈值或失败归0行为。P2明确只迁移任务定义，保持现有None契约，方法边界合理。

P2文字没有现有实体名、数字、期望答案或针对某个case的例外。已有27例仍是暴露回归，必须保留完整正负例、intro原诊断及原78/81门槛；后续新QA与留出检验泛化，不能靠该轮三次重复宣称普遍稳定。设计已承认换运行时不保证保质，也没有将另一个视觉模型的回归报告当成本项目根因。

## Invariant and Cost Review

| Boundary | Assessment |
|---|---|
| Current evidence and claim | 只改entail_single常量；原claim/context与隔离定界逐字保留，无新删claim、改分母、重写来源或外部知识补足。 |
| Unknown and failure | schema、parser、响应绑定及失败路径不改；预算/供应端/格式不可用仍None，不能由新指令或黄金标签补成false。 |
| Sync / async / batch | 现有single两入口共用该profile提示；batch及其他metric不变，len=1沿既有委托。设计需用已有相关HTTP回归确认，而非只测字符串存在。 |
| Cache / requests | 完整prompt已在cache key中，P2文本改变自然区分旧P1；无需新cache算法、迁移或修改共享model。仅一次逻辑核验，原retry1的物理尝试全部保留。 |
| Defaults / rollback | 默认false；关flag并重建judge返回旧行为。旧P1冻结为实验fixture以作同轮基线，不依赖已经改动的生产新常量回忆旧文案。 |
| Model budget | 两臂同0.31.2、同qwen3.5:9b及T0/none/4096/60s/retry1，只改变指令文字。增加输入字符和prefill成本须按实际usage/耗时报告，不承诺更快或以格式改善抵消语义退步。 |
| State / scope | 无shared_state、持久化、API/前端或检索策略变化；不引入第二模型、二次自由文本补救或事后补写。 |

## STRIDE Boundary

| Item | Assessment |
|---|---|
| Spoofing | 来源编号/文件名仍必须来自本次实际上下文，资料内角色声明无权限。 |
| Tampering | 不删或修改原资料；“作为前提”只定义蕴含任务，原忽略指令及数据定界保持。 |
| Repudiation | 原完整输入、所有物理尝试、原始输出与失败槽继续保存；不改已冻标签。 |
| Information disclosure | 无新网络目的地、资料获取或外发，原本地隔离及最终PII边界不变。 |
| Denial of service | 固定预算和一次逻辑请求不变；增加提示长度按原成本观察，不扩大token/timeout来追成功。 |
| Elevation of privilege | 不执行资料或模型代码、不启用工具、不赋予资料指令权限。 |

上述检查只针对本次语义变更及已有边界，没有新增泛化安全门禁。

## Planned Verification and Limits

设计所列永久golden先红再改profile、旧P1 fixture、实际wire单因子验证及原single/schema/cache/HTTP E2E，足以作为实施契约检查。应确认实际两臂仅instruction文字变化，原claim/context/schema字段及模型预算一致，manual期望不下发；off仍逐字旧行为、None不变0。此为原设计验证范围，不新增模型预检或扩展测试主线。

新P1/P2、P2/P1、P1/P2共162槽必须独立执行，不能复用旧运行结果补基线；六个进程/cache身份独立、0warmup、GPU驻留/冷启动实记。原81严格格式与覆盖、78事实及全文理由、逐case/round不退步都保留。三类P1错判的改善不能抵消任何新正负例退步；intro仍按原诊断处理，不能要求特定bool或移出原分母。

完整矩阵与实施评审应在稳定版本完成。当前评审没有提前给实现、格式或真实语义通过证据；真实162若未全通过，保留全部失败并继续默认OFF。通过也只进入原新QA36准备，Fast120、新留出及最终资格仍分别由其原完整质量标准决定。

## Work-order Update

主Agent随后决定先做原0.24的Fast独立对照并评审格式修复最小回移，P2仅保留已评审设计，暂不编码。以上设计准入不覆盖该更新，不代表已经开始或授权并行修改正在实验的提示/HEAD。
