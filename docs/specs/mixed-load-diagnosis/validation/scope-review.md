# Step 3 — Minimal Scope Architecture Review

2026-11-06；根目录 `/home/outsiderzz/Projects/RAG-readiness`。只读代码、规范及既有证据；未编码、启动模型或执行测试。以下文件/行号相对此根。

## Scope Decision

**CONTROL-only 已合格本地配置可以进入真实混合负载诊断，不必等待生成/核验全对。** Step 3 是模型调用调度/背压，不是生成契约修复或分段发布。`docs/specs/rag-evaluation-decision-gates/design.md:24–26,38–45` 明确允许隔离设计与语言质量完善并行；历史 U5 未通过不自动否决此精确配置。

原目标见 `rag-readiness-foundations/design.md:62–64`：实测排队占首正文 P95 至少20%或存在明确背压瓶颈，再考虑公平、可取消调度；未来目标为总体P95−20%或吞吐+20%，任一模式P95不恶化超过5%。这些是后续同负载调度对照的目标，不是要求本次8请求立即证明收益或新增上线门槛。`rag-final-qualification/design.md:31` 的失败U5后续大矩阵不必沿用给CONTROL-only。

## Existing Mechanism

| File / line | Observed behavior | Boundary |
|---|---|---|
| `core/request_budget.py:14–27,55–75,110–142` | 请求级 ContextVar、总调用/用途额度、180s默认deadline、operation spans | 是计数与寿命管理，没有跨请求公平队列或模型执行槽调度。 |
| `core/request_budget.py:205–268` | 调用/流整个消费计时，剩余deadline包围异步工作，取消保留 | 阶段墙钟包含SDK、服务等待与推理，不能直接当纯计算或queue。 |
| `agent/guardrails/grounding_guardrail.py:110–127,227–256` | 默认B1、最多16声明；**每次acheck内新建** Semaphore(2)，同答至多两路NLI | 不是进程共享NLI上限；N个并发Thinking理论上可有2N路NLI在途。结果仍按原声明位置合并。 |
| `agent/eval/judge.py:492–526` | 缓存后直接 await_run→llm.ainvoke | 没有Fast/Thinking跨请求优先级；继承原预算、失败和取消。 |
| `scripts/load_test.py:42–63,106–117,165` | 一个全局mode，客户端semaphore限制并发 | `start`在获得客户端槽之后，默认报告不含等待客户端槽的时间。 |
| `scripts/run_acceptance.py:272–281,398–402` | 单场全题同mode，按mode依次启动场景 | `--modes fast thinking`不是同进程混合负载。 |

局部取消/分母已有测试：`tests/unit/test_batched_grounding.py:69–115,125–145`；deadline、提供方关闭、线程仍在途等见 `tests/unit/test_request_budget.py:132–197`。它们不证明跨请求公平、NLI对Fast的阻塞量或真实混合收益；本次无产品修改，不重跑矩阵。

## Native Slot and Head-of-Line

本地源码前缀 `tests/integration/_ollama_runtime_build/ollama-0.24.0/`：

- `server/sched.go:412–423` 明确把 qwen35 的 numParallel 强制为1；不能靠增应用并发宣称同模型并行解码，也不外推到其他runtime。
- `llm/server.go:293,1579–1618,1649–1680` 建立容量1 semaphore；Completion取得后一直持有到整次流完成/返回，等待可随context取消。`runner/ollamarunner/runner.go:926–949` 还有执行序列槽约束。
- 因此已在运行的长judge会阻挡后来同模型Fast生成；同答第二路NLI还可能占据待执行位置，使短请求继续等待。这是已确认的机制可能性，**并非当前真实混合负载中已测得NLI为主因**。本机embedding/reranker共享GPU、预填充缓存、长生成与重试也会影响墙钟。
- 当前代码没有执行中的模型调用抢占；只改变待执行次序不能消除已在运行的长NLI。把每答NLI上限2改1只能是将来待测的局部背压候选，不在本次8槽偷偷实施。

## Minimal Real Entry — Eight API Requests

复用 `tests/integration/run_thinking_qa_probe.py:33–62,92–138` 的controller/runtime包装、隔离存储与抓包，实际启动仍走 `scripts.acceptance_runtime`（`run_acceptance.py:230–248`）。现有CLI原样不能混合；最小冷路径适配只在测试wrapper让 `run_one` 按冻结case的mode发送，并在结果保留每样本真实mode及mixed场景标签，不改变业务路径。

建议冻结原有两题及完整语料：一题Fast、一题Thinking，每场各一次；四场顺序 `r1-C1 → r1-C2 → r2-C2 → r2-C1`，共8真实API。C1串行，C2两题在同一应用进程真实并发；两轮请求先后顺序平衡，记录实际发送时刻。只用已暴露材料，不建新大题集、不称盲测。

两场景固定当前本地 `qwen3.5:9b / native0.24-format-backport / CONTROL=true`；其余未合格因子显式false，B1、原judge思考/预算、生成/检索/PII/发布规则不变。保持已默认的共享检索，不把“实验OFF”误做回滚整个产品。继承原180s请求预算与各用途provider行为；不引入schema、系统契约8槽候选、FAST none、E3、typed、批量NLI或较短输出预算。

每场fresh应用缓存/存储；相同预载与fullGPU/context状态，预载成本单列。串行与混合之间应用工作量相同，但并发负载不同：**这是争用诊断，不是尚不存在的生产调度器A/B收益实验。**

## What Can Actually Be Measured

1. 复用 `tests/integration/qa_transport_probe.py:17–28,39–59,118–152`：物理HTTP purpose、budget归属、起止、首响应/stream chunk、错误和正文；与 `request_cost.operation_spans` 对齐。保留实际messages/kept、生成与NLI输出、重试/取消/未知完成成本。
2. 冷wrapper另记计划入队、取得客户端槽、HTTP发送、终态时间，区分client等待与API服务墙钟。C1若定义为真正顺序到达，就以各题实际释放为起点；若定义为同时到达后排队，必须把该等待单列计入外部总等待。不能用两个定义混算收益。
3. 绘同模型HTTP在途时间线，看Fast generate是否与Thinking judge重叠、C2相比C1在何阶段变慢；核对输入/实际输出工作量是否一致。只有一条非流式HTTP很久才返回，不能据此认定它一直在计算或一直在排队。
4. **当前抓包无精确服务端queue字段**：`llm/server.go:1580` 的日志在Acquire前，`1610–1618`没有取得/释放的成对时间记录。OAI响应不提供native全部分项；即使另得 `total−load−prompt_eval−eval`，也包含模板/采样/传输等余项，不能命名为精确排队（原限制见 `thinking-performance/design.md:34`）。HTTP重叠是竞争线索，既不是精确queue占比，也不是无条件可省时间。
5. 本次可按“存在明确背压/竞争证据”或“未分解、证据不足”收口；不为8槽额外改引擎或增加重放。若下一步确实设计应用准入调度，则在新准入点记录enqueue/acquire/release直接得到**应用队列**等待；不将它冒充原生GPU队列，也不声称本轮已测。

## Quality, Missingness and Stop

每题保留完整正文/依据的实质胜平负与可用性。两配置共享的错误作为非调度目标问题，不要求本实验顺便修复；候选独有变化先记录，再凭相同输入、调用链/预算变化判断归因，不能用“调度不改prompt”自动免责。

原C3 Thinking的180秒安全终态不是有效TTFT，仍None/blocked；本次若复现同样照实保留。缺正文、timeout、取消、未执行都在8个计划槽中；HTTP200/安全消息不计合格完成，不能靠少调用、丢请求或更早限额获得性能通过。同步记录全工作负载makespan、有效完成数和未完成数，不用成功子集P95或总请求数/耗时冒称有效吞吐。

两题各仅四次观察，分位数仅描述；若Thinking无有效完成，其有效P50/P95就是None，不能填180s或零。此时仍可得到排队诊断，不能声称两模式同时获益。C2/C1比值不是正式调度收益；有明确可操作等待再做最小默认关闭调度设计，无足够证据可直接no-go，不扩大到U5全质量或新大矩阵。
