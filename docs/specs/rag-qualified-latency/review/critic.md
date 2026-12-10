# Critic Review

## Implementation review

原、新证据装包在 27 类输入、1,054 个预算实例上，完整提示、八个返回字段和可见性调用次序一致。20 组来自 Fast 实际返回的三段原文，在预算 2048 下单组打包的线程 CPU 时间为 26.20 和 5.81 微秒。12 条均入选时转义字段调用数从 180 次降至 24 次。

BM25 最终实现通过 1,728 组精确分数、顺序和文档对象对照。独立打乱 100 次增删和清空，再检查 2,000 次查询及 676 个旧代观察点，结果一致。共享方面选择的 120 个原/新对照覆盖同步执行、异步乱序完成、空回包、重复、降级和取消。Thinking 检索技能的 540 组对照保留外部结果、状态、日志和调用次序；异步检索每次进入该分支只读取一次环境开关。

广义候选 Fast 的 30 题逐题核验为 18 题合格，原版为 11 题。原本合格的 Lumen 容量及林湾维护题出现 SSE 错误，因此继续测试只为确切的计算问题安排双对象检索的配置。各版本的配对结果与总耗时见验证记录。

窄路由 C Fast 为 14/30。两道直接换算各取证两次、零生成，Lumen 恢复，林湾仍出现流错误。相对原版新增 7 道合格，丢失 4 道，双方都合格的 7 道中有 3 道变快。当前主树区分参考电压与显式资料限定，9 组正反例均走预期计划。针对共享检索生命周期，另用 14 个独立断言覆盖首次空批、重试原批为空与筛选后为空的区别、收据顺序、重试预算以及零/一次 I/O 的终态。D 将解码与提示的变化作为一个实验配置，Fast 预先直接计算的用例只用于检查分流，生成提速须在实际进入生成的题上衡量。

评审对象为 2026-11-30 首版 `docs/specs/rag-qualified-latency/design.md`。此次完整评审覆盖 Fast 非流式生成、字符预算和端到端测量。首版有一项 High、两项 Medium。没有 Critical。以下状态记录首版，修订结论见同目录的 `tracking.md`。

## Findings

### F-01 · 客户端的终态时间和流关闭时间不同

| Field | Finding |
|---|---|
| id | F-01 |
| severity | High · issue (blocking, must-fix)。差异会直接改变 REQ-001 的验收值。 |
| location | `design.md:7`，`scripts/load_test.py:52`、`:80`、`:96`，`scripts/run_acceptance.py:299` |
| symptom | 接收正文和唯一有效 done 后，客户端仍会读到 EOF、退出响应上下文、验证正文，才生成 `latency_ms`。如果 done 在 10 ms 到达、流在 60 ms 关闭，报告只能取得约 60 ms。 |
| impact | 现有逐题记录没有 done 到达时间。若将报告解释成收到 done 时的用时，无法从既有 JSON 恢复合法的 A/B 值。 |
| root_cause | 首版把完成定义在收到终态，所选采样器把完成定义在整条 SSE 消费结束。 |
| recommendation | 在 `design.md` 冻结为「从开始发送至客户端消费完整流、关闭并验证终态」，沿用现有 `latency_ms` 与 `sample.ok`。若协议要求精确到 done，则给新采样另存时间戳，再读完流判定是否有效。 |
| verification | 检查 A、B 的原始记录均采用冻结后的同一边界。复用 `tests/unit/test_acceptance_contracts.py:95` 的完整、正文不一致和重复 done 用例。若新增时间戳，再用确定性时钟生成延迟 EOF 的流，验证 10 ms 与 60 ms 各自所属字段。 |
| status | open |

### F-02 · Fast 两个非流式入口各自承担不同的冷启动计时

| Field | Finding |
|---|---|
| id | F-02 |
| severity | Medium · suggestion (blocking)。首版已承诺保留时序，需要给候选写明可核对的具体边界。 |
| location | `design.md:14`，`core/fast_mode.py:386`、`:391`、`:628`、`:632` |
| symptom | 同步入口在启动生成计时及进入 BudgetExceeded 捕获前创建模型和链。异步入口在这两层之内创建模型和链。冷链准备耗时会出现在异步的 `generation_time_ms`，同步只记录调用及之后的正文处理耗时。 |
| impact | 把构链操作挪进同一个生成辅助函数容易改变公开耗时，也会改变构链阶段抛出 BudgetExceeded 时的处理。已有 `test_fast_sync_async_stream_share_kept_sources` 断言提示和来源，未断言此边界。 |
| root_cause | 两个入口的终态、证据与结果构造高度相似，构链位置和计时方式保留着可观察差异。 |
| recommendation | 两处构链、启动计时以及 `invoke`、`ainvoke` 调用各留在原入口。共享证据处理及结果构造，保持 `FastModeResult.__post_init__` 在原发布阶段执行。 |
| verification | 给构链、模型、核验各注入固定计时增量。例如分别为 7、11、3 ms 时，同步计 14 ms，异步计 21 ms。预算、空正文及裁剪用例同时核对模型调用次数、来源、核验和 `request_cost`。 |
| status | open |

### F-03 · 等权池化不能证明每个模式都提速一百倍

| Field | Finding |
|---|---|
| id | F-03 |
| severity | Medium · suggestion (blocking)。若结果明确限定为等权负载，当前设计可直接采用。 |
| location | `design.md:5`，`scripts/run_acceptance.py:277`、`:398`，REQ-001 与 REQ-003 |
| symptom | 各四个合格请求，基线 Fast 每次 400 ms、Thinking 每次 40,000 ms，候选两模式都为 400 ms。等权合并的 P95 提升 100 倍，Fast 提升 1 倍。执行器逐模式启动单独服务，两个模式没有同时争用 GPU。 |
| impact | 池化结果只能用于该混合权重和分开执行的负载。默认每模式四题时，nearest-rank P95 是四次中的最大值。整个合并样本也只有八个。 |
| root_cause | 分位数取决于全部样本的排名。模式上的速度比和并发执行形态无法从池化值推导。 |
| recommendation | 报告 Fast、Thinking 各自的合格数、计划数、P95 和基线/候选比值，并注明等权总值的执行方式。按既定逐题标准检查质量变化。首轮只走 `/api/chat/stream`，两个非流式入口的合并归入源码精简。 |
| verification | 用上述八个值复算，应得到等权 100、Fast 1、Thinking 100。四题中有一题未合格时，该模式的合格 P95 应为空。 |
| status | open |

## Verified observations

独立遍历七个业务源码目录，按扩展名纳入第一方源码，排除模型权重目录并逐行去除纯空白。下列为当前工作树基线，未应用候选。

| Directory | Files | Physical lines | Nonblank lines |
|---|---:|---:|---:|
| agent | 76 | 15,089 | 12,905 |
| api | 14 | 4,700 | 3,999 |
| core | 53 | 13,251 | 11,537 |
| documents | 12 | 5,090 | 4,354 |
| models | 5 | 1,637 | 1,378 |
| utils | 5 | 600 | 502 |
| web/src | 15 | 5,115 | 4,530 |
| **Total** | **180** | **45,482** | **39,205** |

减半需净删至少 19,603 个非空行，候选总数上限为 19,602。评审文档、测试和未应用的补丁对运行中源码的精简收益均为零。

`praise` · 按计划请求数取排名、保留未合格请求、对证据与提示做行为对照，以及将估算器 CPU 耗时单列，均与当前实现的测量能力相符。`core/retrieval/evidence.py:338` 和 `:356` 确实会对逐步构造的证据上下文反复调用估算器。可用原始估算器作逐样本参照，检查 ASCII、中英交错、区段端点、补充平面字符以及证据恰好装满预算的情况。首轮没有运行模型或取得端到端 P95。

## Inference engine and endpoint review

同权重选型须核查真实 runner 与实际槽数。b12864 的加载失败保留为兼容性结果；0.31.2 固定原始 GGUF，记录每槽 4096 和一个实际槽。备用 Ollama 要使用原有的原生 token 上限适配，同时按实际提供方隔离持久 judge 缓存。默认 11434 和其它提供方的用途行为由 396 组绑定、33 个 judge 组合比对；不同端点身份另有 SQLite 验证。按完整正文和来源打分，独立 AI 评审的逐题判定及原始耗时收入验证包。
