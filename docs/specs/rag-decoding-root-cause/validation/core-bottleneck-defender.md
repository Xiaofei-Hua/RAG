# Core Bottleneck Review — Independent Defender

**Date**: 2026-10-29
**Scope**: 生成采样、实际预算映射、原生串行执行位与下一最小因果实验。只读实际失败响应、冻结请求、相关规范/历史结果和当前隔离运行时源码；未运行模型、测试、业务 helper，未修改生产、协议或 HEAD。

## Judgment

应暂停 E9 及更广的提示修补，先解释并减少“长时间只输出推理、没有答案”的生成服务成本。当前证据支持两个相互放大的问题：生成存在反复推理和空正文；同模型原生引擎只有一个执行位，长生成会延迟其他生成及核验。更短的 Fast 文本、额外换算括号或 P4 的 judge 语义都不能解决这两项基本约束。

**尚未证明温度 0 是唯一根因，也尚未测得逐请求纯模型排队时间。** 但已经能排除一个无效实验方向：接口接受 `presence_penalty` 不代表当前 `--ollama-engine` 实施它；温度 0 还直接绕过 top-p/top-k/min-p 随机采样分支。优先试验一个真正作用于当前引擎的因素：原失败完整生成 payload，只把 temperature 从 0 改为 1，其他请求参数、提示、证据、预算及运行时不变。

本文件是下一设计前的根因审查，不增加上线门禁、不批准立即模型回放。P4 QA 的 `stop-decision.json` 已保留停止原因及 11 个完成场景；完整 36 计划、已失败和未执行 None 都不能由后续诊断补成成功。

## Direct Evidence

原始根目录：`data/eval/readiness-recovery-20261025/judge-intro-qa-v1-20261029`。下列 line 指 `thinking-cN/model-http-responses.jsonl` 的一基行号。

| Observation | Direct evidence | Meaning |
|---|---|---|
| c1 比较不是网络等正文显示 | `r1-I1-c1` line 9：HTTP 200，约 203 ms 已到首 chunk；随后约 160.077 s 持续响应，reasoning 共 54,358 字符、content 0、无 finish，最后 CancelledError。业务 generate span 约 160.110 s，整个请求约 180 s。 | 网络早已开始交付模型推理，正式答案没有生成。不能把 160 s 称为首网络包等待。 |
| 空答案也可能正常 stop | 同场 line 13 多源 generate：60.734 s、reasoning 17,559 字符、content 0、finish=stop；line 14 原路径再生成 24.150 s 后得到 content 169 字符。 | stop/HTTP 200/operation completed 不等于完整答案。第二次生成及成本必须保留。 |
| 简单事实也有显著生成推理成本 | 同场 line 4：20.549 s，reasoning 6,954 字符，正文仅 38 字符；后续单条 judge line 5 约 0.612 s。 | 此槽主要服务成本已在生成，不是全部来自核验提示。不能由该单槽推全局比例。 |
| c4 有长流与无响应请求重叠 | `r1-I4-c4` comparison line 17：117.613 s，约 22.804 s 才收到首 chunk，此后持续 reasoning 26,566 字符、content 0，未正常 finish；其余 fact 生成及多源 judge 存在 60 s ReadTimeout 和随后截止取消，无 headers/body。 | 与单执行位被长生成占用的机制一致；尚不是逐请求 semaphore 等待时长的直接观测。 |

原推理字段包含多次重复段落/行：c1 比较有同一 64 字符行出现 49 次；c4 比较有同一 87 字符行出现 77 次。这是“反复推理”而非只有长但持续解决问题的直接迹象。字符数不是 token 数；没有完整 usage 时不由字符长度换算生成 token。

进一步逐对象核对：

- `r1-I1-c1` line 9 与 `r1-I4-c4` line 17 的完整生成 payload 相同；P4 更改的是后续 judge 提示，不能将此生成停滞直接归因于 P4。
- 多源 line 13 的空 stop 和 line 14 的成功重试 payload 完全相同。温度 0 不是本系统可重复性保证；不能用一次旧失败或一次新成功证明参数因果。
- 原生成 wire 均为 model `qwen3.5:9b`、temperature 0、stream=true、`max_completion_tokens=4096`，没有 `reasoning_effort=none`。Judge 则有单独的 none/schema/有效 max_tokens 契约。不要为生成实验更改已通过的 judge 参数。

## Effective Sampler, Not Merely Accepted Parameters

当前源码根为 `tests/integration/_ollama_runtime_build/ollama-0.24.0/`。`runtime-ollama024-backport/server.log` 记录 `--ollama-engine`（例如 line 61）及 architecture=qwen35（例如 lines 70、2010），所以必须审这个原生执行路径，不能借用另一个 llama runner 的参数能力。

| Layer | Evidence | Consequence |
|---|---|---|
| OpenAI request mapping | `openai/openai.go:98`–`117`、`:584`–`609` 接受 temperature、top_p、seed、presence_penalty；省略 top_p 时显式写入 1.0。请求结构没有 top_k/max_completion_tokens。 | 不能把 API 的“接受”当作最终执行，不能声称 extra_body.top_k 在此兼容接口生效。 |
| Native sampler construction | `runner/ollamarunner/runner.go:897`–`904` 只传 temperature、topK、topP、minP、seed、grammar。`:764`–`767` 将当前 logits 直接交给 sampler。 | 没有传入 presence/frequency/repeat penalty。不能把当前 API 上单改 presence_penalty 设计成预期有效的抑制重复实验。 |
| Actual sampling branch | `sample/samplers.go:19`–`25` 无罚项/历史状态；`:86`–`106` 在 temperature=0 时直接 greedy 返回，只有非零温度才处理 topK、softmax、topP、minP 和 RNG。 | 在 T0 下单改 top_p/top_k/min_p/seed不触发预期采样作用。T0→T1 是从 greedy 进入已实现采样路径的可观测因素，不仅是给一个无效字段换值。 |
| Locally recorded model settings | `qwen35-sampling-model-metadata.json` 为 qwen35/Q4_K_M，已存 temperature=1、top_p=.95、top_k=20、presence_penalty=1.5。 | 实际 wire 的 T0 覆盖模型温度；adapter 又将缺席 top_p 改成 1.0；top_k=20可沿模型配置保留，但 T0 时被跳过；presence虽存储却未进入此原生 sampler。 |

独立 critic 已静态交叉相同调用链，未发现另一路 native logits penalty 消费；这项能力限制有源码依据。它不证明某一参数变化必然修复真实重复。

[Qwen3.5-9B 官方卡](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices) 对 general thinking 推荐 T1/top-p .95/top-k 20/min-p 0/presence 1.5/repetition 1.0，并提示过高 presence 可能带来语言混杂或效果下降。这是特定模式的推荐，不是本项目的效果证明；本地仅改 T 后仍是 native 实际支持的有限配置，不能称“复现官方全套”。当前不应为此切换运行时或补造新 penalty 实现，把另一项引擎改动混入采样实验。

## Budget Is a Separate Amplifier

原 `control-call-cost/design.md:9`、`:30`、`:69` 和 `results.md:12`、`:21`、`:41` 已明确区分输出字段兼容因子：短控制验证过映射，长答案完整性未证明，所以当时不推广。当前生成仍只有 `max_completion_tokens=4096`；本地 adapter 只有 `MaxTokens` → `num_predict`（`openai/openai.go:103`、`:584`–`585`）。不能声称 native 正在严格执行 4096 输出限额。

默认 `api/types.go:1073` 为 NumPredict=-1，运行时 `llm/server.go:1620`–`1623` 将负值或过大值限为 10×本次 context 上限；具体生效预算还需结合本次模型/运行配置解释，不能简单称“无限”。原生成 stream 持续有 chunk，也不能把 SDK 的 60 s read timeout 当作整个生成 60 s 墙钟上限。应用 180 s 总截止最终才中断长比较流。

预算缺失是长服务时间可能放大的独立因素。**温度回放中须保留原 budget 字段形态，不能同时加 max_tokens=4096 后把提前停止归功于采样。** 若后续研究预算，单列因素并审完整答案/推理截断；finish=length、空正文或安全超时短句都不能作为性能成功。

## Single Execution Slot and Timing Boundaries

`server/sched.go:419`–`423` 对 qwen35 明确强制 numParallel=1；`llm/server.go:293` 据 numParallel 建 weighted semaphore，`:1610` acquire，`:1618` 延迟到整个 Completion 返回才 release。长 reasoning stream 与短 judge 共用这个执行位。应用 c4 只是最多四个请求可在途；本场只有三个问题，并没有四个模型同时执行。提高应用并发或把 judge 请求提早送出不会自行产生 native continuous batching。

以 `r1-I4-c4` 该场首个物理请求为 t=0：

- 多源生成约 t=61.792–85.059 s，有正文并 stop。
- 比较生成 t=62.392 s 已发出，到约 t=85.196 s 收到首 chunk，随后 reasoning 流持续到约 t=180 s。
- fact 生成 t=62.748 s 发出；t=122.749 s 无 headers 超时，重试约 t=123.150–179.987 s 仍无 headers。
- 多源的两个 judge 约 t=85.105 s 发出，无 headers 至 60 s read timeout，随后重试仍在总截止被取消。

先前生成结束与比较流开始紧邻，之后长比较与其他无响应请求重叠；结合源码，可合理解释“一个长生成拖累多个请求”。但首 headers/chunk 前时间同时可能包含 scheduler、semaphore、输入处理、prefill 和 HTTP 传输，故 22.804 s **不是已测纯排队**；不能用 c4−c1、总耗时减解码估算或 TotalDuration 残差命名模型队列。

通用 [Ollama FAQ](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests) 说明并行会增加上下文/显存需求，但不能覆盖本版本 qwen35 的强制串行限制。当前不建议绕过该限制、直接加大 OLLAMA_NUM_PARALLEL 或整体迁移引擎。

若下一阶段确需量化队列，只需在隔离运行时记录同请求的 acquire 前、成功 acquire、release 三个时刻，并关联原 attempt；这直接区分等执行位与占用执行位。记录 release/acquire 之间仍包括前置和 runner 通信，不能把它又称纯 decode。可继续细分 prefill/decode，但只在实际决策需要时进行；这属于回答本次具体瓶颈所需的观察方案，不设成新的通用交付门禁。先做串行采样回放不依赖新增排队遥测。

## Proposed Smallest Useful Replay

建议下一三段式先冻结以下 **3 份既有完整物理生成 payload**，共两臂×三轮=18 次直接生成，不再启动新的 36/168 全链路批次：

| Frozen input | Source | Purpose |
|---|---|---|
| 比较长循环 | `r1-I1-c1` line 9 | 核心失败；与 c4 同 payload，不把它重复包装成独立题。 |
| 多源空 stop | 同场 line 13 | 第二类失败；不得改用成功重试结果替换原失败。 |
| 正常单事实 | 同场 line 4 | 短任务正确性/来源与必要推理成本对照。 |

两臂只差 `temperature: 0 → 1`；消息、system/user、完整上下文顺序、模型权重/原生 runtime、stream、预算字段、其余参数保持。原 payload 未给 seed，第一轮设计保持缺席，不悄悄加固定种子；若以后另作同种子配对，须明确是另一个共同实验控制，不能择种子选答案。保持原 top_p 缺席并如实报告 adapter 的有效 1.0；不同时加 .95 或 presence 1.5，不加 top_k 或预算修正。

执行串行、同一隔离运行时、不与测试/其他计时争用；按 A/B、B/A、A/B 固定三轮，各臂同样的输入顺序和准备状态。既有预热若沿用，次数/响应另列，不能暗中增加“先试一次是否复现”的额外探测。每个槽只评价该原始物理生成，不自动用第二次业务生成补成功；全部失败、空 stop、超时和取消保留。冻结各输入原调用开始时的剩余请求预算或明确共同墙钟限额，**不能将多源第一次实际运行60.734s误当原预算**；两臂必须使用同一预先指定截止规则。

本诊断应先回答三个问题：是否产生完整正文且正常结束、正文是否仍满足原事实/主体/数值/比较方向/条件/来源要求、占用时间和反复 reasoning 是否降低。保留完整 reasoning/content、停止原因、首推理与首正文到达、实际 HTTP 墙钟及已提供 usage；缺 usage 为 None，不能从字符数冒充 token。原始模型首正文不等于应用首个受检正文，此回放不授用户首段收益。

三轮既用于保留实际波动，也防止将 T0 一次不复现或 T1 一次成功当成结论；它们不是广泛质量或统计显著性证明。若 T1 改善完成率且三份输入没有实质质量回退，才考虑用途隔离的更广质量/完整端到端验证。若仍失败，下一因素可单列“在非零 T 下 top_p .95”或预算；当前 native 不执行 presence 的事实应阻止一个无效 presence-only 测试。不要一次更改所有推荐参数，也不要由某个失败就宣称所有采样方向无效。

## What This Changes in the Engineering Direction

优先级从“让同一段提示再多保留一句话”改为“让生成可靠结束，并减少唯一执行位的无用占用”。先以真实失败输入评估有效采样因子；随后才对剩余共享等待决定是否需要最小执行层观察或调度方案。P4 的声明核验能力、Fast 的完整转换来源、原质量门槛依然保留，但不作为解释长 reasoning 循环的替代原因。

尚无新参数、E9、调度或分段发布实现获准启用。尤其同模型 judge 仍须等生成释放执行位，单纯拆 UI 段落不会自动获得边生成边核验的并行收益；后续第 3/4 步仍需各自实际条件与效果证据。本次没有修改任何原始失败、分母、None 或已冻结历史结论。

## Subsequent Scoped Protocol

主线随后将上述建议冻结为 `docs/specs/rag-decoding-root-cause/validation/protocol-v1.json`：Thinking 保留原比较和多源空 stop 两份输入，另加入 Fast Cobalt 与八参数控制，四份实际请求 × 两臂 × 三轮，共 24 次生成及 6 次原生 16-token 预热。Thinking 只变 T0→1，Fast 只变 T0→0.7，按模式分别判断；共同 60 秒墙钟诊断限额明确写入，其他参数、预算字段及完整消息保持。

上面的 18 次 Thinking 方案是设计形成前的历史建议，**不再作为额外待执行批次**。本人已独立逐对象核对正式四份 payload 与原物理请求、整题与旧冻结标准，均相等，并在新 spec 的 `review/defender.md` 归档因果公平性和 F-01 方法澄清裁决。该澄清仅分开完成率改善与全组可用时的延迟分位，未增加调用或宽化质量要求。

根因证据归档到此完成：温度是待检验因素，不是已证明的唯一成因；预算字段未映射和单执行位是独立放大机制；现有耗时不能冒称纯排队。本次没有实施或执行回放，也没有恢复 E9 或改写旧失败。
