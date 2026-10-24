# Critic Report — Trust and Performance Closure

## Review Scope

**Review date**: 2026-10-22

**Review target**: `requirements.md`、`design.md`、`tasks.md`；以包含 `Stage 1 Gate Decisions`（`design.md:17-22`）的修订版为最终设计评审对象。独立读取相关当前代码，未以旧审计结论代替核验。

**Review mode**: 完整 critic；Stage 1 聚焦 judge/grounding/指标语义，Stage 2–6 仅检查后续实现门禁。Stage 5 安全接口尚未细化，本次不授予该阶段 STRIDE 实现批准。

**Execution boundary**: 本次未运行测试、模型或服务，未读取语料正文/凭据，未修改业务代码和测试；仅写本报告。下列 verification 是后续必须执行的验证方案，不是已通过的结果。

## Decision

- Critical: 0。
- High: 6；其中 F-TPC-01–04 的设计问题已由 `Stage 1 Gate Decisions` 吸收，等待 defender 裁决及红绿验证；F-TPC-05–06 是后续阶段实施前门禁。
- **Stage 1 可进入红测试与实现**。本结论不等于代码验证通过，也不允许将任何 finding 标记为 `closed`。
- Stage 2–6 的概述不是实施批准；各阶段应补具体状态契约、失败策略与测试后复评。后续阶段尚未展开不阻塞 Stage 1。

## Positive Findings

- **praise (non-blocking)**：`design.md:19-22` 已将零声明元组、核验上限、严格布尔类型和历史版本解码写成可断言契约，避免依赖实现者猜测。
- **praise (non-blocking)**：`design.md:15` 将 AP 的部分未知定义为 `None`，保留完整已判断且全不相关才为 0；没有把未知填成负样本。
- **praise (non-blocking)**：`design.md:26,30,32,50` 保留过滤上界、请求级状态、完整检查后发布正文，并承认线程取消不能强制停止底层工作。
- **praise (non-blocking)**：`design.md:46,65` 区分受控验收与人工业务盲测，并明确历史指标不直接比较。

## Findings

### F-TPC-01 — Boolean parsing must respect field type and complete verdict tokens

- **id**: F-TPC-01
- **label**: issue (blocking, must-fix)；修订后的设计已解除 Stage 1 设计阻塞，保留实现验收门禁。
- **severity**: High。依据 `critic.md` §2：judge 热路径的边界/未知语义必须闭合；本项是已知解析失效的设计覆盖要求，不因尚无修复测试而提升为 Critical。
- **scope / requirements**: Stage 1；REQ-001。
- **location**: 原 `design.md` Stage 1 第一段；现已补 `design.md:21`。当前实现为 `agent/eval/judge.py:131-158,494-531,660-678`，涉及 `core/AGENTS.md` §3 的 judge 降级与未知分数不变量。
- **symptom**: 当前三个消费点对字段直接 `bool(...)`；只把它们替换成旧 `_parse_bool_answer` 仍会接受数值 `>0.5`，并用宽松前缀识别自由文本。若非法目标字段存在后仍扫描其他字段或 rationale，还可能把明确的未知字段重新判成支持。
- **impact**: `"false"`、非法类型或含糊输出可能被解释为支持/不相关，影响在线输出核验及离线 AP；严格解析必须贯穿同步、异步和 context relevance 三个入口。
- **root_cause**: 原设计只提出“复用显式解析器”，未排除复用现有宽松类型/前缀行为；修订版已明确类型与词边界。
- **recommendation**: 按 `design.md:21` 实现字段值级解析：支持 bool 与明确真/假字符串，数字/容器/null 为 `None`；结构化 `supported` 或 `relevant` 已存在但非法时直接未知，不从其他键或 rationale 兜底为肯定。自由文本仅接受完整判定词及明确分隔后的说明。保留有效判定的 rationale，不把缺失判定默认成 False。
- **verification**: 对 `_entail`、`_aentail`、`_is_context_relevant` 参数化验证 bool true/false、字符串 true/false、带说明的明确自由文本、null、0/1/0.9、空容器、`unsupported/truthful/notable`、`{"supported": null, "answer": true}`。非法目标字段应为 `None`；`{"supported":"false","rationale":"..."}` 应为 False 且理由保留；sync/async 完全一致。
- **status**: open。设计已吸收到 `design.md:21`，待 defender 裁决和实现验证；不是已修复/已测试。

### F-TPC-02 — Zero claims need a complete unknown receipt across the publication boundary

- **id**: F-TPC-02
- **label**: issue (blocking, must-fix)；修订后的设计已解除 Stage 1 设计阻塞。
- **severity**: High。依据 `critic.md` §2：grounding/置信度热路径的未知与完整性契约必须一致，不能只改返回分数而遗漏覆盖度和 API。
- **scope / requirements**: Stage 1；REQ-002。
- **location**: `design.md:13,19`；`agent/guardrails/grounding_guardrail.py:31-54,94-101,128-138,209-217`；`agent/skills/generate/skill.py:329-343`；`agent/guardrails/manager.py:76-112`。
- **symptom**: 当前 `GroundingResult(None, total=0)` 若没有 `degraded=True`，仍按构造函数得到 `coverage=1.0`。仅将“无 hard claims”的分数改成 None，不能保证最终回执不再宣称完整覆盖。异常路径 `_unavailable` 仍用旧 hard-claim 集合，也可能与通用声明计数不一致。
- **impact**: HTTP/SSE、置信度与输出检查会对同一回答呈现冲突状态；旧字段形态虽然兼容，语义可能继续失真。
- **root_cause**: 原设计给出“未知或不适用”而未定唯一字段元组；修订版已在 `design.md:19` 固定完整元组。
- **recommendation**: 按修订契约贯穿正常、空声明和失败路径：`faithfulness=None,total=judged=unknown=0,coverage=None,degraded=True,reason=no_verifiable_claims`。普通事实提取、不可用时 total 计算和部分核验分母使用同一候选声明集合；真正存在但未核验的声明计入 unknown。保持 Fast 的 reason=fast_mode 独立语义；不把内部异常或完整模型原文添加到公开 reason。
- **verification**: 零声明 sync/async Golden 精确断言全部字段；普通中英文事实及编号步骤不得落入零声明分支；judge 不可用时 total 与同答案正常提取一致。进程内 chat JSON/SSE 验证最终 `answer_validation` 的 None/degraded/coverage，与 after-hook 持久化内容一致；无 None→0 或零核验→1 的转换。
- **status**: open。设计已吸收到 `design.md:19`，待实现与跨边界验证。

### F-TPC-03 — Broader claim coverage cannot precede minimal execution bounds

- **id**: F-TPC-03
- **label**: issue (blocking, must-fix)；修订后的设计已解除 Stage 1 设计阻塞。
- **severity**: High。依据 `critic.md` §2：生成/grounding 热路径的资源和降级边界必须闭合。这里指出确定的调用放大机制，不声称测得 OOM 或特定延迟。
- **scope / requirements**: Stage 1 的最小保护；Stage 3 的总预算另行实施；REQ-002/005。
- **location**: `design.md:13,20,30`；`agent/guardrails/grounding_guardrail.py:146-158,223-227`；`agent/skills/generate/skill.py:650-674`。
- **symptom**: 原设计扩大事实覆盖却将成本控制全部留到 Stage 3。当前 async 对所有声明一次性 gather，sync 顺序处理全部声明；许多原本不触发核验的长普通回答会立即产生更多模型请求，而且正文等待核验结束才发布。
- **impact**: Stage 1 若可独立交付，会引入可预见的请求量/等待时间放大，影响共享模型和其他用户请求；“不宣称性能验收”不能代替运行时约束。
- **root_cause**: 语义覆盖扩展与最低执行限制原本跨阶段拆开。修订版已将 16 声明、async 2 并发提前到 Stage 1。
- **recommendation**: Stage 1 同时执行 `design.md:20`：sync/async 每回答最多判定 16 条，async 活跃判定最多 2。total 保留所有候选声明，超限与失败部分计入 unknown/degraded；不能把裁剪后的 16 条重新当作总数。构造参数应有明确的非法值处理与硬上限，Stage 3 再统一请求级 deadline/取消/总工作预算。
- **verification**: 使用 17 条以上事实及可控 Event 的 fake judge 验证调用数≤16、async 最大活跃数≤2、total 不缩小、unknown 包含未调用部分；第一个/中间判定抛错时其余成功判定可保留且完整性仍降级。短回答仍完整核验；sync/async 在同 verdict 序列下分数和覆盖字段一致。不需要真实模型或 sleep 验证这些不变量。
- **status**: open。设计已吸收到 `design.md:20`；限额本身不是实测的最佳性能配置。

### F-TPC-04 — Metric semantics must be part of baseline comparison identity

- **id**: F-TPC-04
- **label**: issue (blocking, must-fix)；修订后的设计已解除 Stage 1 设计阻塞。
- **severity**: High。依据 `critic.md` §2：judge/回归门禁发生语义改变，缓存与历史身份边界必须闭合。
- **scope / requirements**: Stage 1；REQ-001/002/003/010。
- **location**: `design.md:15,22,65`；`agent/eval/judge.py:649-658`；`agent/eval/types.py:122-163`；`agent/eval/history.py:103-138,325-365`。
- **symptom**: 当前 comparison 只校验 dataset/case/judge mode/coverage 等，不能区分旧 AP 与修正 AP。同样两个相关上下文，旧公式为 `(1+1/2)/2=0.75`，累计 Precision@k 公式为 1；没有模型改善也会表现为成绩增长。共享声明切分及布尔语义变化同样使历史得分不可比。
- **impact**: 旧 baseline 可错误宣布提升或无回归；在文档中要求重建基线不能阻止 CLI/API 导入旧数据继续比较。
- **root_cause**: 历史 summary 没有指标语义版本。修订版已指定版本 2、旧数据版本 1 与统一解码。
- **recommendation**: 按 `design.md:22` 在新 summary 的写入/序列化中携带 version=2；全部历史读取与 baseline 导入缺版本时显式为 1，不能让 dataclass 的新默认值将旧数据升级。compare_runs 对跨版本返回不可比且不通过；未知/非法版本也不可默认为当前。保持旧结果可读取展示，不覆盖历史文件。
- **verification**: `[True,True]→1`、`[False,True]→0.5`、全 False→0、任意 None→None；qrels 确定性指标不变。新→新同版本正常比较；旧无字段→1，旧→新比较失败；覆盖 JSON load、CLI baseline 导入等每个构造入口。为修改后的声明/布尔/指标共同记录该语义版本。
- **status**: open。设计已吸收到 `design.md:22`，待实现与导入入口验证。

### F-TPC-05 — Offloaded lifecycle hooks require cancellation and finalization ownership

- **id**: F-TPC-05
- **label**: issue (blocking, must-fix)；仅阻塞 Stage 4 实施，不阻塞 Stage 1。
- **severity**: High。依据 `critic.md` §2：单例 harness 并发与发布/持久化顺序属于不可破坏不变量；线程卸载改变其取消边界。
- **scope / requirements**: Stage 4，关联 Stage 3；REQ-005/006/011。
- **location**: `design.md:30,36`；`agent/harness/lifecycle.py:173-205`；`agent/harness/orchestrator.py:632-667,1089-1098,1127-1147`；`agent/memory/lifecycle.py:27-30,55-67`。
- **symptom**: 将有副作用的同步 hook 简单放进 to_thread 后，await 被取消不等于 worker 停止。旧 worker 仍可能继续写 memory、修改 context/result；同会话锁和请求收尾若先释放，下一请求会与前一请求未完成的 hook 并行。仅保持 hook 顺序和传递 GuardrailBlockError 不能说明取消之后谁负责收尾。
- **impact**: 可能破坏同 thread 的串行运行/收尾约束，以及经过检查的结果与持久化副作用之间的顺序。该项是未来实现风险，不宣称当前同步代码已经出现这个竞态。
- **root_cause**: Stage 4 概述未定义被取消的已开始 worker 的所有权、完成等待和同会话锁释放时机。
- **recommendation**: Stage 4 编码前补取消状态机：将纯读取/计算与发布/写入 hook 区分，明确已开始线程的完成归属；禁止后台线程继续写已交给下一请求的共享状态。为必须收尾的操作使用有界完成/恢复标记机制并保留同会话互斥；不要声称 to_thread cancellation 杀掉线程。GuardrailBlockError 必须在任何后续模型调用前传播，普通观测 hook 异常仍按既有降级处理。
- **verification**: Event 阻塞 after-hook，中途取消请求A并启动同 thread 的B，验证A的完成/恢复与锁释放契约、无检查前持久化或跨请求状态写入；不同 thread 保持可响应。分别验证 guardrail block、普通 hook 异常与 before 增量合并。测试只在 tests 下并密封持久化。
- **status**: open；Stage 4 详细设计门禁，不代表 Stage 1 未获批准。

### F-TPC-06 — Successful document counters must reflect complete inserted rows and read visibility

- **id**: F-TPC-06
- **label**: issue (blocking, must-fix)；仅阻塞 Stage 5 实施，不阻塞 Stage 1。
- **severity**: High。依据 `critic.md` §2：摄入的部分失败/幂等恢复边界未闭合，会影响检索证据完整性。后续阶段仍处概述阶段，不以暂无实现测试评级 Critical。
- **scope / requirements**: Stage 5；REQ-007/008/009。
- **location**: `design.md:40-42`；`documents/milvus_db.py:655-678,691-704,738-760`；`api/routers/documents.py:711-743`。
- **symptom**: 当前 add_documents 用 `zip(indexed_batch, embeddings)` 建行，embedding 数量不足会静默截断，但 `inserted += len(batch)` 仍按输入数量累计；client.insert 返回的实际结果未参与计数。若上层只检查返回的 inserted==待写数 且 failed=0，这种不完整写入仍被报告成功。另外分批 insert 的先成功部分已能被普通检索读取，registry 的 failed/indexed 状态本身并不隔离这些行。
- **impact**: Stage 5 可能保留“看起来完整成功但缺片段”的缺陷；补偿失败或进程崩溃会让部分数据成为可用证据，而恢复重复写入风险仍在。
- **root_cause**: 概述尚未规定计数可信来源、批次完整性校验、写入代际/发布边界与失败残留的可见性。
- **recommendation**: Stage 5 细设计须在组装前验证每个 embedding/sparse/row 的一一对应及批次数量；根据实际写入结果或可验证的稳定 chunk 身份核对完整性，禁止用输入 batch 长度代替成功计数。明确部分写入到发布之前的检索隔离或可证明完成的补偿协议；补偿失败/进程重启时保留恢复身份，并与原件、父段及各派生索引生命周期一致。细化原文鉴权/路径/同源执行安全后做独立 STRIDE 复评。
- **verification**: fake embedding 少一条、fake insert 少写、第二批失败、补偿失败、写后发布前崩溃、相同 document id 恢复等场景：不得 indexed，不得把短批当完整成功；恢复后 chunk 身份唯一、完整可检索；其他文档不受影响。加“并发检索不得看见未发布代际”或所选等价补偿契约的 E2E。
- **status**: open；Stage 5 详细设计门禁。

## Deferred Design Checks

| Stage | Required before implementation | Boundary for this review |
|---|---|---|
| 2 | 明确 facet 支持身份在 child→parent→kept-set 的传递；对每个 aspect 使用支持分数而非查询来源标签；score=None 时安全终态；所有入口共享检查 | 当前目标正确，具体 carrier/键所有权尚待细化，不阻塞 Stage 1 |
| 3 | 明确 deadline 起点、每项工作扣费点、排队与执行计数、重试预算、取消后不再调度；不能只用 semaphore 限活跃任务却无限排队 | Stage 1 的 16/2 只是最小核验限制，不替代总预算 |
| 4 | F-TPC-05；向量缓存身份、失效、并发 single-flight/容量与持久化路径密封 | 当前库中 FACT 是否存在不影响新增契约测试需求 |
| 5 | F-TPC-06；原件访问与恢复/删除状态机、权限和来源链接安全、legacy 降级 | 必须按完整安全触发规则再评，不以本报告替代 STRIDE |
| 6 | 区分“某 case 有一个 numeric metric”与该 metric 内所有声明都已判断；离线 faithfulness/context_recall 现有 supported/judged 部分覆盖不能被 case-level coverage 冒称完整 | `agent/eval/judge.py:434-463,698-709` 与 `history.py:129-136` 的验收口径需细化；本次不扩大 Stage 1 旁支实现 |

## Stage 1 Acceptance Checklist

- [ ] F-TPC-01 严格字段类型、明确自由文本、sync/async/相关性三入口回归。
- [ ] F-TPC-02 零声明精确元组、普通事实候选一致性与 HTTP/SSE 回执。
- [ ] F-TPC-03 16 条上限、2 并发、完整 total 与 unknown、失败隔离。
- [ ] F-TPC-04 AP、部分未知、qrels 不变、所有历史导入版本与跨版本拒绝。
- [ ] 单元/golden + 进程内 E2E 红绿证据，更新语义文档及 CHANGELOG。
- [ ] defender 与 tracking 对齐，修复/验证/回归证据齐备后才可闭环。

以上项目在本报告生成时均未由本 reviewer 执行。设计允许开展 Stage 1，交付仍须满足测试和闭环门禁。

## Stage 1 Implementation Review — First Green

**Review baseline**: `/tmp/rag-closure-baseline-20261022-qm66bejt/files`。本轮按该快照检查阶段 diff，没有把 HEAD 中既有未提交改动算成本阶段变更。

**Evidence read**: `/tmp/rag-closure-stage1-red.log` 末尾为 `44 failed, 92 passed`；`/tmp/rag-closure-stage1-green.log` 末尾为 `183 passed`。本 reviewer 只读日志，没有重跑测试或模型。另以 AST 提取当前解析/声明纯函数进行无持久化、无模型的小型输入探针。

**Decision at first green**: F-TPC-03 的 16/2 与完整 unknown 计数、F-TPC-04 的历史版本解码/比较边界已在代码中落地；本轮未发现相应新阻断。F-TPC-01/02 仍存在下面两类确定可复现边界，Stage 1 不应据首轮绿色结果宣称闭环。主代理已接受继续修复，后续复核记录应附在本节之后，不覆盖首轮发现。

### F-TPC-07 — Claim extraction deletes numeric facts and omits short instructions

- **id**: F-TPC-07
- **label**: issue (blocking, must-fix)
- **severity**: High。对应 `critic.md` §2 的 grounding 热路径边界未闭合；影响已核验字段/完整覆盖，不能仅作为分句风格差异处理。
- **scope / requirements**: Stage 1；REQ-002，细化 F-TPC-02 的实现验收。
- **location**: 首轮实现 `agent/eval/judge.py:270-290` 的 `_CLAUSE_SPLIT_RE` 与 `split_claims`；`agent/guardrails/grounding_guardrail.py:109-123,126-145` 以该候选集计算 total/coverage。
- **symptom**: 无模型纯函数探针得到：`The retention period is 90.` → `["The retention period is"]`；`The required port is 443.` → `["The required port is"]`；`服务运行正常。\n1. 停机。\n2. 断电。` → `["服务运行正常"]`。另外 `Thank you.` 和 `感谢你的帮助。` 被当成待核验事实；现有零声明测试只用恰好短于四字的 `谢谢。`。
- **impact**: 整数值被送入 judge 前删除，相关事实的核心内容没有被核验；短编号步骤完全不进入 total/unknown，可在其余声明获支持后误报完整覆盖。长寒暄反向产生不必要核验或误升级。
- **root_cause**: 编号规则可匹配正文空白后的句尾整数并吞掉其数值；固定 `len>=4` 把陈述长度当事实性/步骤性的替代判据。
- **recommendation**: 分离句末标点切分与编号前缀清理，编号仅在真实声明/行起点识别，保留正文整数、小数、版本/IP；短但可核验的指令不能因固定四字阈值丢弃。用明确且保守的寒暄规则处理非事实，不能让“未提取”绕过覆盖统计。保持现有字段/API 形态与 16/2 成本边界。
- **verification**: 将上述字符串加入永久参数化/golden；断言 90/443 原样进入 judge，混合长事实与两字编号步骤全部计入 total，寒暄得到零声明未知元组。补小数 `3.5`、IP、中文句号后编号、换行编号及无编号短步骤。用 fake judge 对被漏掉的步骤返回 False，断言不能仅凭首句支持返回完全可信。
- **status**: open；首轮绿后已向主代理报告并获接受，待新红绿与复核。

### F-TPC-08 — Free-text ambiguity still becomes a boolean, and whitespace raises

- **id**: F-TPC-08
- **label**: issue (blocking, must-fix)
- **severity**: High。对应 `critic.md` §2 的 judge 未知/降级边界未闭合；结构化字段修正有效，但自由文本分支仍可误报支持。
- **scope / requirements**: Stage 1；REQ-001，细化 F-TPC-01 的实现验收。
- **location**: 首轮实现 `agent/eval/judge.py:125-164` 的自由文本正则与首行访问；同步/异步 entail 和 context relevance 共用该解析器。
- **symptom**: 无模型纯函数探针得到：`True or false, depending on the missing context.` → True；`Yes and no; the evidence is insufficient.` → True。空白字符串在初始非空检查后被 strip 成空，随后 `text.splitlines()[0]` 会抛 IndexError。
- **impact**: 明确歧义仍被计为已判定，既可提高 grounding 也可把 AP 的未知项变成负样本；空白输出绕过应返回 None 的降级契约。外层某些路径会捕获异常，不代表解析器契约已正确。
- **root_cause**: 新词边界允许任意空格后的内容，仍把模糊首词当最终判定；strip 后未再次验证空内容。
- **recommendation**: 保留结构化目标字段的严格类型优先级；自由文本只接受明确完整 verdict 或确定分隔后的非矛盾说明，明确二选一/正反并陈不能当肯定或否定。strip 后空白直接 None，不向外抛。不要从错误 JSON 字段、说明或格式示例中拾取另一个肯定词兜底。显式 `No` 加“材料不足”的解释可表示不支持，不将该语言解释差异单独列成阻断。
- **verification**: 将上述歧义与 whitespace-only 输入加入三消费者的参数化回归；保留 `Yes, supported.`、`No, unsupported.`、布尔 JSON/字符串 false 的成功兼容用例；补 wrong JSON field、null 目标字段加肯定旁支、未知值对应 AP=None 的断言。
- **status**: open；首轮绿后已向主代理报告并获接受，待新红绿与复核。

### Verified Strengths and Remaining Stage Boundaries

- **praise (non-blocking)**：结构化目标字段无效时直接 None，不再从 `answer=true` 旁支兜底；JSON `"false"` 能保留 False 和 rationale。
- **praise (non-blocking)**：零声明构造器不再允许 coverage=1；17+ 声明的 total 不被裁剪为 16；async semaphore 在每个回答内限制 2 条活跃核验。
- **praise (non-blocking)**：生产历史读取与 CLI baseline 文件导入均改用 `EvalRunSummary.from_dict`；缺版本为 1，非法类型/版本与跨版本比较被拒绝。本轮没有发现其他旧 summary 构造入口可静默升级为 2。
- 外层取消会沿 `gather` 传播；单独子任务取消后如何停止尚未开始的核验、请求之间的总容量，以及 deadline 仍属于 Stage 3 的细化范围。本轮不将它们冒称为新增实测故障。
- `GroundingResult.faithfulness` 在部分核验时保留 raw supported/judged，但 effective grounding 依旧被 degraded 转为 None；不能仅因 raw_score=1 就报告“部分核验被当成完全可信”。

## Stage 1 Implementation Re-review — Second Green

**Review target**: `agent/eval/judge.py` 的整数/短步骤/寒暄修复和极性/不确定性自由文本解析，以及新增永久回归。检查时 `stage-2-design.md:9` 已加入过滤范围身份；Stage 2 尚未实现。

**Evidence read**: `/tmp/rag-closure-stage1-review-red.log` 为 `4 failed, 51 passed`；`/tmp/rag-closure-stage1-polarity-red.log` 为 `5 failed, 55 passed`；更新后的 `/tmp/rag-closure-stage1-green.log` 为 `229 passed`。本 reviewer 未重跑测试或调用模型；以下结果来自 AST 提取实际纯函数的无持久化探针及源码核对。

- **F-TPC-07 implementation verification**: `The retention period is 90.` 保留整数 90；`服务运行正常。\n1. 停机。\n2. 断电。` 保留三条声明；`3.5 MPa` 不被切成两条；空白边界的 `1)`/`2)`/`3)` 三步骤仍正确切分。`Thank you.` 与 `感谢你的帮助。` 均返回零声明。永久回归为 `tests/unit/test_trust_semantics.py:264`，既有一般事实、小数、步骤及零声明覆盖仍保留。声明提取是保守的规则契约，未宣称能完成任意语言的完美原子化。
- **F-TPC-08 implementation verification**: 原空白与不带标点的二选一输出均返回 None；defender 补充的 `Yes, and no; ...`、`True, or false ...`、`是，或者不是，证据不足。`、`支持，但也不支持该声明。` 以及明确无法判断的英文输出也均返回 None。`Yes, supported.`/`No, unsupported.` 仍分别为 True/False。结构化 `supported` 在读取自由文本正反词之前返回，含模糊词的 rationale 不覆盖有效布尔字段。永久回归为 `tests/unit/test_trust_semantics.py:251,284`。
- **Current disposition**: 本轮没有新增 Stage 1 实现阻断；F-TPC-07/08 的具体缺陷已修复，验证与永久回归位置已具备。历史 finding 的 `open` 表示尚待 tracking 按仓库四列要求记录最终修复版本与闭环，不能读成仍要求重复实现，也不能把本次复核扩张为整个项目已通过。

## Stage 2 Design Review

**Review target**: `stage-2-design.md:1-37`，包括第 9 行 scope 身份及第 14 行同 child、同正文合并的修订。对照当前 `workflow.py` 的逐方面召回、`selector.py` 的父段去重、`parent_store.py` 的父段展开、`evidence.py` 的 wire/kept-set 转换、retrieve 多工具合并、generate 与 Fast 消费路径。没有运行模型或测试，没有把尚未编码本身算作缺陷。

**Decision**: **Stage 2 可以开始红测试和实现**。当前设计已解决本轮提出的范围身份歧义，也明确了旧记录清除、同 child 支持合并、父段 witness 存在性、最终 kept-set 重检和 shared_state 单写者。此裁决是设计门禁通过；REQ-004 的实现闭环仍需要下列验证。

### F-TPC-09 — Facet identity must include the retrieval scope

- **id**: F-TPC-09
- **label**: issue (blocking, must-fix at design review; revision accepted)
- **severity**: High。影响多工具检索的最终覆盖判断；同一个方面在不同过滤范围下被执行是现有可达路径，不需要恶意输入。
- **scope / requirements**: Stage 2；REQ-004。
- **location**: 修订前 `stage-2-design.md:9,20-22` 只以规范化方面文本产生 ID，并在工具合并时取 ID 并集；当前允许的调用范围见 `agent/skills/retrieve/skill.py:194-218`，合并边界见 `:266-301`；最终裁剪见 `core/retrieval/evidence.py:297-326`。修订后的设计落点为 `stage-2-design.md:9`。
- **symptom**: 两个 `rag_retrieve` 调用使用相同方面文本，但分别限制为 source A 和 source B；每个调用独立获得足够支持而 accept。若 token 预算仅保留 A 调用的证据，文字哈希的 required ID 并集仍可全部由 A 记录满足，B 过滤范围失去全部证据却未形成缺口。
- **impact**: 原本要求分别检索的不同来源/范围在最终生成前被混为一个要求，掩盖 kept-set 丢失，无法实现每个实际要求都有保留证据的承诺。这里是支持归属错误，不声称发生了越权读取。
- **root_cause**: 方面文字身份未包含检索范围，合并集合丢失范围维度；仅保留 witness 正文并不能恢复丢失的要求身份。
- **recommendation**: 已接受最新设计：workflow 解析真实 `FilterScope` 后写入 `RetrievalPlan.scope_fingerprint`，方面 ID 由 scope fingerprint 与规范化方面文字共同生成，并随 retry 保留；required 与 support 必须使用同一构造路径。不同 scope 禁止互借，同 scope 可有意合并。不要用用户自报的元数据字段替代真实解析范围。等价但字符串不同的过滤表达式被保守分开可接受，不能为减少误拒绝而弱化范围隔离。
- **verification**: 永久测试两个不同过滤范围、相同方面、各自 accept，随后 kept-set 删除其中一方，必须 weak 且不调用生成；保留双方时通过。同 scope 同方面提供对照允许共享；同步、异步与 retry 的 ID 一致；多工具并集保留所有 scope。覆盖 MCP 往返后的 carrier、父段展开及 child fallback，不只测试孤立 hash 函数。
- **status**: open（design revision accepted）。第 9 行已吸收可执行方案，足以进入 Stage 2 红测试；没有以设计文字代替实施、验证和永久回归证据。

### Stage 2 Implementation Gates

- **Carrier provenance**: 必须先清除上游缓存里的旧 `facet_support`，再用本次方面调用的分数与精确正文新建；相同 child 且相同正文才能并集合并本轮记录。相同 ID 不同正文不可共享。`None`、bool、非有限值、越界分数和畸形记录不得成为正支持；无分数保持未知。
- **Parent and fallback**: 两个不同 child 仅共享 parent_id 不足以互相支持。父正文确实包含各自 witness 时可以合并；父缺失、正文变更、4000 字 wire 截断或 token 回退到单 child 时，按实际正文重新判断。长 witness 不能先截短再保留原分数。
- **Consumer ordering**: retrieve 在父段/注入/过滤/评分之后重检；generate 在 normalize 和 prepare 的实际 kept-set 上重检；Fast 三入口和 MCP carrier 保持同一契约。已有 weak/conflict/empty 不得因后续合并恢复 accept。新 `generation_coverage` 每次生成和新请求重置，不能泄漏前一轮结果。
- **Compatibility**: 没有方面的旧路径保持既有行为，包括经既有规则允许的人工纠错；有方面计数却缺 required IDs 的历史或畸形诊断降级。安全终态不能直接把哈希当可读方面显示。范围身份不增加授权能力，也不替代原过滤校验。
- **Evidence to close**: 单元/golden + 真实图及 Fast JSON/SSE 的进程内 E2E，需要明确断言缺支持时生成模型调用次数为零、持久化与响应终态一致；只断言 coverage helper 输出不足以证明消费者已接入。现有四方面与多工具上限内的 carrier 必须通过 wire 白名单/长度处理后仍可重检。

以上是本阶段已接受设计的实施验收条件，不是额外扩大到 Stage 3 请求总预算、Stage 4 线程所有权或 Stage 5 发布协议。F-TPC-05/06 的后续阶段门禁保持。

## Stage 2 Implementation Review — Initial Green

**Review baseline**: 继续使用 `/tmp/rag-closure-baseline-20261022-qm66bejt/files`，没有按 HEAD 把既有工作区变化归入本次实现。已读 `/tmp/rag-closure-stage2-green.log` 的 `57 passed, 3 warnings`（SWIG 导入弃用告警），未自行运行测试或模型。对 coverage/selector 的探针只提取实际 AST 纯函数，使用内存 Document 数据。

**Verified implementation**: workflow 从真实 FilterScope 写入 scope_fingerprint，重试沿 dataclass replace 保留；每次方面召回覆写旧顶层 carrier；同 child 同正文支持记录合并；父段合并记录但保留单 child fallback 的独立 carrier；生成在正常 structured kept-set 上重检；Fast sync/async/SSE 均接入；新请求清除 generation_coverage。针对正常生产者输出的这些路径，本轮未复现跨 scope 借用或父段缺 witness 的 false-accept。F-TPC-09 的实现方向已符合设计，仍需最终多工具合并、MCP 往返等回归证据完成闭环。

### F-TPC-10 — Selection spends another slot on an already supported facet

- **id**: F-TPC-10
- **label**: issue (blocking for Stage 2 completion)
- **severity**: High（按评审模板 §2 第 34 行的检索热路径最低等级）。实际影响是可避免的 weak/拒答，不是把不充分证据误标充分；Fast 默认 final_k=3 与最多四个方面使该条件可达。初次即时报告按影响给 Medium，正式等级依仓库模板上调。
- **scope / requirements**: Stage 2；REQ-004。
- **location**: 初版 `core/retrieval/selector.py:60-80`，尤其 `if eligible and add(document)`；同 child 支持合并见 `:27-41`。
- **symptom**: 真实纯函数探针输入按顺序为 `[sharedAB, redundantB, onlyC, onlyD]`，支持分数均 0.9，required 为 A/B/C/D、final_k=3。结果选择 sharedAB、redundantB、onlyC，missing D；同一候选集的 sharedAB、onlyC、onlyD 在同样三个名额内支持全部四方面。
- **impact**: 共享证据本可节省的名额被冗余 B 占用，检索与重试可能在材料足够时进入安全拒答。该循环模式部分继承旧 selector，但与本阶段新增的多方面 carrier 合并组合后，不能证明阶段要求已完成；不将其冒称全部代码由本轮引入。
- **root_cause**: add=False 仅表示该文档已经入选，却被解释为还应继续为当前方面寻找另一个文档，未先判断 selected 是否已经满足当前方面。
- **recommendation**: 在选取当前方面前检查已选集合的有效支持；已满足则跳过该方面，只有缺失方面才占新槽位。维持原 rank 顺序及 child/正文身份约束，无需引入完整组合优化器。
- **verification**: 永久回归上述四方面/三个名额最小用例，并通过 workflow 的 sync/async 输入验证最终 accept；同 child 合并后仍只占一个名额，无方面路径保留旧父段去重行为。
- **status**: open；已报主代理，defender 独立认可可触发及最小修法，待红绿证据。

### F-TPC-11 — Faceted generation can skip rechecking on legacy or invalid evidence

- **id**: F-TPC-11
- **label**: issue (blocking for the accepted fail-safe contract)
- **severity**: High（评审模板 §2 的失效边界未闭合，且第 34 行要求生成热路径不低于 High）。明确限定为缺失/畸形 structured evidence 的兼容边界；本轮未证明标准 Retrieve 生产者会生成这种形态，不能据此称正常 HTTP 路径当前已绕过。触发边界仍保留，不因等级上调而扩大事实结论。
- **scope / requirements**: Stage 2；REQ-004 的历史/畸形输入降级与 kept-set 重检。
- **location**: 初版 `agent/skills/generate/skill.py:523-533` 空证据提前返回、`:567-577` 结构无效或缺失后的 legacy fallback；重检仅位于 `:541-559` 的正常 structured 分支。
- **symptom**: 已有带 facet IDs、should_generate=True 的诊断，但 retrieval_evidence 缺失/normalize 返回 None 时，生成准备可退回 ToolMessage 中的 legacy 文本，没有设置 generation_coverage，第二次终态检查继续看到旧 accept。空列表也未生成缺覆盖回执，尽管它通常被后续空上下文逻辑安全终止。
- **impact**: 对本应要求具体 witness 的输入，兼容分支可以把无法验证的旧文本当作足够的生成依据，且不反映为 facet unknown。不是声称 legacy 文本本身必然错误；问题是缺少新契约所要求的证明。
- **root_cause**: 覆盖重检嵌入正常解析分支，未覆盖所有返回路径。
- **recommendation**: 将基于最终 prepared evidence 的重检放到统一出口/调用层；存在方面要求但没有可验证 structured witness 时产生 weak/degraded 并停止模型调用。无方面 legacy 和纯普通工具路径继续兼容，不能把它们一并禁用。
- **verification**: 带方面 accept 诊断分别配缺失、空列表、畸形 evidence 和含内容的 ToolMessage，断言最终 weak、generation_coverage 可见、生成调用为零；无方面同样 legacy 输入仍遵守旧契约。另校验 facet_count 与 IDs 的数量/类型不一致不能静默缩小要求；本 reviewer 纯函数探针见 count=2、IDs=[A] 被接受，此项属于同一畸形契约边界，不冒称标准 workflow 当前会产生。
- **status**: open；defender 独立提出，critic 经分支核对认可；主代理已接受补统一重检和红测试。

### F-TPC-12 — Public diagnostics still duplicate raw facet text

- **id**: F-TPC-12
- **label**: issue (blocking, explicit design contract)
- **severity**: High（按评审模板 §2 第 34 行，公开检索诊断与生成终态属于热路径）。实际问题仅为诊断内容最小化契约漏项；未发现跨用户泄露，不将模板等级解释为已发生高影响安全事件。
- **scope / requirements**: Stage 2 的 Evidence Contract / Transformation and Finalization。
- **location**: 初版 `core/retrieval/corrective.py:55-57` 将缺口 ID 映回原方面文字；`core/retrieval/workflow.py:692` 通过 uncovered_facets 发布；`agent/skills/generate/skill.py:473-475` 将 gaps 拼入终态提示。
- **symptom**: weak 分面请求的 facet_ids 已是哈希，但公开 diagnostics.uncovered_facets 仍包含原问题拆出的方面文本，未实现设计所述公开诊断只保留标识。
- **impact**: 重复把问题片段写入诊断/下游传递；若直接改成 ID 而不同时调整提示，用户又会看到不可读哈希。
- **root_cause**: 新 carrier/ID 路径已加入，旧的缺口发布和呈现路径尚未同步处理。
- **recommendation**: 公开缺口使用既定 scoped IDs；安全提示采用通用资料不足说明，或仅使用明确保留的受控可读标签，不直接展示哈希。内部原查询仍可用于当前检索，无需删去必要运行输入。
- **verification**: 用独特但非敏感的方面测试字符串，断言公开诊断不含其原文，安全提示不含哈希；保留 state/should_generate 和 missing ID 的可观测性。
- **status**: open；defender 独立提出，主代理已接受修复，待证据。

## Stage 2 Implementation Re-review — Review Fixes

**Evidence read**: `/tmp/rag-closure-stage2-review-red.log` 为 `5 failed, 14 passed`；`/tmp/rag-closure-stage2-expanded.log` 为 `237 passed, 3 warnings`；`/tmp/rag-closure-stage2-unit-green.log` 为 `28 passed`。本 reviewer 未运行模型或测试；仅重新检查实际代码、永久回归和 AST 纯函数输出。

- **F-TPC-10**: selector 先检查 selected 是否已支持当前方面。原四方面/三名额探针现输出 sharedAB、onlyC、onlyD，missing/unknown 均为空；永久回归 `tests/unit/test_facet_support.py:256`。
- **F-TPC-11**: `_prepare_retrieval_evidence` 现在包住 `_prepare_evidence_unchecked` 的全部返回，再以实际 prepared evidence 重检；纯普通工具路径保留既有兼容。空/畸形输入回归 `tests/unit/test_facet_support.py:219`；facet_count 使用严格 int 并核对 unique IDs 数量，原 count=2、IDs=[A] 探针现 weak/degraded，原 conflict 保留；回归 `:279`。
- **F-TPC-12**: workflow 发布前将 uncovered_facets 映射为 scoped IDs；生成 weak 终态采用通用资料不足提示。回归 `tests/unit/test_facet_support.py:238` 检查诊断不含原方面文本、提示不含哈希。
- **F-TPC-09 additional evidence**: `tests/unit/test_facet_support.py:153` 经过真实 `_merge_call_results` 合并不同过滤范围后，删除一侧会触发缺覆盖；`:291` 经过 MCP exporter/importer 往返后仍能检出缺片段。它们不是实际远程 MCP 网络或真实模型基准，正好验证当前进程内 carrier 契约。

**Disposition**: 本轮具体 Stage 2 实现缺陷已修复，未新增该阶段阻断；最终闭环由 tracking 记录修复版本、验证与永久回归证据，保留前述旧版本发现作为历史，不覆盖成“从未发现问题”。

## Stage 3 Design Review — Initial Scope

**Review target**: 初版 `stage-3-design.md:1-51`；对照 harness 的同步/异步 stream、会话锁，模型调用点与现有异常分支，API 直接生成及 MCP 特殊/回滚路径。此时尚无 RequestBudget 实现；以下是必须明确的设计门禁，不把“未编码/未测试”本身当作已发生故障。

**praise (non-blocking)**: 分开每类调用与 model_operations 总额度，原子共享 request 对象，明确 SDK 内部重试/embedding/GPU 队列未逐次计数，以及同步工作不能强制停止，均是正确边界。预算不进 shared_state、judge 预算拒绝不污染 provider breaker、不可用保持 None、保留已知检索终态，也符合既有契约。

**Initial disposition**: 下列三个门禁需吸收为可执行的 wrapper、调用点与测试契约，然后可进入 Stage 3a 红测试。默认 180 秒和各额度是待 Stage 6 验证的工程上限；本报告不要求为了评审跑真实模型或编造最优数值。

### F-TPC-13 — Generator lifetime must not leak the active request context

- **id**: F-TPC-13
- **label**: issue (blocking, must-fix in design)
- **severity**: High；评审模板 §2 的请求隔离/边界未定义，且涉及会话和生成热路径。不是声称尚未实现的 wrapper 已经发生串扰。
- **scope / requirements**: Stage 3a；REQ-005。
- **location**: 初版 `stage-3-design.md:9-12`；现有生成器入口 `agent/harness/orchestrator.py:986-1037,1102-1141`，Fast SSE 同属生成器。
- **symptom**: 若按常见的 `with budget_scope(): yield from inner()` 或 async 等价形式实现，ContextVar 绑定会跨 yield 留在消费方：next(stream_A) 暂停后，同线程/任务调用独立 invoke_B 会被误认成 A 的嵌套入口。若最终 aclose 由不同 task 执行，复用原 task 的 ContextVar token 又可能 reset 失败。
- **impact**: B 借用 A 的剩余额度、deadline 和关闭状态，违反不同请求独立；提前退出的流也可能留下未关闭 owner。现有普通函数嵌套复用不构成反证，因为生成器交出控制权的生命周期不同。
- **root_cause**: 预算对象所有权/生命周期与当前执行上下文的激活范围未明确分开。
- **recommendation**: wrapper 保留稳定预算对象，但仅在每次 next/send/throw 或 anext/asend/athrow 执行内绑定 ContextVar，yield 给消费方前在同一上下文 reset；close/aclose 同样临时绑定并在 finally 恢复。只有创建者关闭 owner，嵌套 scope 不关外层。明确未消费生成器何时创建预算，以及提前关闭/跨 task 关闭的行为。
- **verification**: 同线程 next(A) 后 invoke(B) 得到独立预算；A 恢复仍沿用 A。async 对照；原已有 HTTP scope 内消费流仍复用 HTTP owner；部分消费后 close/aclose 不泄漏 context，跨 task 关闭不报 token context 异常。用 Event/注入 clock，不使用 sleep 或模型。
- **status**: open；已向主代理报告，defender 独立提出相同生命周期边界。

### F-TPC-14 — Deadline enforcement must include waiting and complete stream consumption

- **id**: F-TPC-14
- **label**: issue (blocking, must-fix in design)
- **severity**: High；评审模板 §2 的超时/取消边界与会话热路径。
- **scope / requirements**: Stage 3a/3b；REQ-005。
- **location**: 初版 `stage-3-design.md:11,32-35`；现有同步锁 `agent/harness/orchestrator.py:975,1030`，异步会话锁 `:1091,1129`；真实流式模型消费 `agent/skills/generate/skill.py:695`、`core/fast_mode.py:391`。
- **symptom**: 仅在调用模型前检查 deadline 不能限制排队等锁；仅包住 astream 创建得到的是惰性 iterator，真正模型工作在后续 anext 中。若只标记 awaited task 超时，而把仍运行的 to_thread 当已停止，观测又会错误地显示没有在途工作。
- **impact**: 请求可在期限后仍等待/继续生成，流调用被提前记为 completed，或取消后遗留执行被隐藏；scope 计时正确并不自动提供这些执行保证。
- **root_cause**: 初版只命名 run/await_run，未定义锁获取、流式迭代以及逻辑取消与底层在途的不同边界。
- **recommendation**: 锁按剩余期限 acquire，只有实际获得后才释放，不得因等待取消修复别人的 checkpoint；流操作调度时扣一次，整个消费周期共享 deadline，逐次读取、终止/异常与 close/aclose 都归该操作。预算拒绝/超时的 typed outcome 在 generic Exception 重试/SDK fallback 之前处理；不 backoff、不污染 judge provider breaker。同步迟到结果拒用，但计费不退款；将请求侧 timed_out/cancelled 与仍在途底层工作分开记录，底层返回后再清理在途状态。
- **verification**: 第一请求持锁、第二请求 clock 过期，第二个不进图/不解锁/不写第一请求 checkpoint；惰性流先返回 iterator 后等 Event，期限仍可终止；流抛错无成功 done/未完成草稿；to_thread 被 Event 挂住时取消等待，在途仍可观测，关闭后无新调度，释放 Event 后正确收尾。预算型拒绝不触发 retry sleep、provider failure counter 或再次 fallback。
- **status**: open；锁等待问题由 defender 独立交叉确认，主代理已收到精确验收建议。

### F-TPC-15 — Direct generation and retrieval routes need explicit charging coverage

- **id**: F-TPC-15
- **label**: issue (blocking, must-fix in design)
- **severity**: High；评审模板 §2 的入口/降级边界遗漏，涉及生成与检索热路径。
- **scope / requirements**: Stage 3b；REQ-005。
- **location**: 初版 `stage-3-design.md:18-26,35,40`；`api/routers/chat.py:463,1320,1503` 直接 general_chat/Thinking fallback 生成；`agent/skills/retrieve/skill.py:323-338` 特殊 dense/sparse；`agent/mcp/retrieval_server.py:187-202,220-263` 回滚 hybrid 及低层工具；defender 独立补充且本 reviewer 已核对 `core/intent/classifier.py:153,202` 与 `core/memory/summarizer.py:93`。
- **symptom**: 当前 API 直接生成绕过 GenerateSkill，两个 SSE 分支还在模型流未完成时发布 token；dense/sparse 与 workflow 关闭时的 hybrid 同样绕过 workflow._call_*。若只接表格所列 skill/workflow 点，这些真实工作不会进相应计数，而 HTTP 外层 scope 的存在本身不会补计费或阻止草稿发布。
- **impact**: request_cost/model_operations 被误当完整请求成本，直接/降级路由可不受同一工作额度约束；宽泛的“请求超时/取消不产生部分成功”声明也与现有直接 SSE 行为冲突。
- **root_cause**: 调用类别已定义，实际非标准入口和旧兼容路径的接入清单尚不完整。
- **recommendation**: 明确将 API direct/fallback 归入 generate 次数和总额度；若要求所有 HTTP 路由均不发布未完成草稿，则这两处先收齐本次模型流再发布，保持 general_chat 原有无需 RAG grounding 的语义。特殊 dense/sparse 和 workflow-off 的真实基础调用计为 retrieval，嵌套 wrapper 不重复扣。意图分类、会话摘要也定义有限类别并纳入 model_operations，或明确属于有界且单独观测的独立工作；请求内发生时不得从总账消失。若某类确实不在本阶段，必须收窄计数/发布承诺并单列可见状态，不能无声记成 0。列出 source-level 调用点而不是只按组件名称声明覆盖。
- **verification**: direct general_chat、Thinking fallback、Fast、正常 Thinking 各做同步/异步适用入口的零额度与一次额度对照；gen 耗尽时 provider 调用为零。dense/sparse、workflow-off 和正常 workflow 各调用一次计一次；回滚不绕过预算。SSE 中途 provider 失败/取消的分支没有成功 done，适用的完整发布路径没有未完成正文 token；缓存命中不扣模型额度但仍遵守 deadline/closed。
- **status**: open；已向主代理给出实际调用行号和最小范围建议，待设计明确。

### Stage 3 Additional Verification Notes

- 额度与全局总额度必须在同一原子检查中决定是否调度；denied 不代表 provider 已调用。对本次已发生但失败/迟到的调用不退回额度，防止 retry 绕过上限。
- primitive snapshot 明确阶段：JSON/SSE 响应内字段通常是 pre-publication/pre-response-complete 快照，不能当最终请求完成耗时；owner 关闭后的日志/指标才可标 final。首个经过检查正文的时延只在实际正文发布点记，status 不是正文。
- 环境 timeout 的 NaN/Infinity/非正数与不合法类型应按既定非法配置策略回落；测试注入 clock 时仍使用同一单调时间域。只保存原因类别，不打印配置原值或 provider 原文。
- 本阶段额度限制是单请求的应用调用次数，不是全服务并发/GPU 工作量上限；不会把这个界限误称为“吞吐已解决”。线程副作用所有权的完整 Stage 4 门禁 F-TPC-05 继续保留。

## Stage 3 Design Re-review — Gate Accepted

**Review target**: 修订后的 `stage-3-design.md:1-65`。本 reviewer 逐条对照上述门禁，只读复核，尚未评审任何 Stage 3 实现，也未调用模型或运行测试。

**Decision**: **允许进入 Stage 3a 红测试与实现；Stage 3b 按同一契约接入调用点并独立验证。** 下列 finding 的设计方案已吸收，不再阻止编码；它们尚未获得实现/验证证据，因此仍不标为 closed。Stage 3a 的局部绿色不能替代 Stage 3b 的入口接入与进程内 publication 回归。

- **F-TPC-13 — design accepted**: 第 11 行明确由 iterator 持有预算、每次 next/anext/close/aclose 临时绑定，并在交出控制权前恢复；当前 task 自己取得并恢复 token。实施时预算身份必须固定于 iterator 所属请求，不能在每次 next 时重新借用消费方的任意现有预算；这是“iterator 持有预算”的必要含义。交错流、跨 task 清理已进入第 58 行测试矩阵。
- **F-TPC-14 — design accepted**: 第 13 行规定剩余期限获取锁和未取得时禁止 release/checkpoint 清理；第 37 行覆盖完整流消费、提前关闭与 typed 拒绝优先；第 38-39 行明确同步在途与远端物理完成未知，避免取消被当作 GPU 已空闲。第 42 行将 rewrite→agent 改为真实条件边，图级验证不能只观察 SkillResult.next_action。第 47 行区分快照阶段和最终 scope close。
- **F-TPC-15 — design accepted**: 第 28-29 行为 intent/history 规定有限类别并纳入总额度；第 51-53 行明确特殊/旧检索、API general_chat 与 sentinel 接管等源级调用覆盖。普通聊天流完整缓存、适用安全检查后再发布，保留无检索时不虚构 grounding 的边界。失败部分草稿不得进 token/done/history。

**Remaining implementation checks**: 验证 category 与 model_operations 同一原子调度决策；缓存不扣模型费用仍检查 expired/closed；budget typed outcome 不被现有重试/fallback/provider-breaker 分支吞掉；同步超期/取消后迟到结果不发布、不复用预算；JSON/SSE cost 的 phase 不宣称已完成尚未发生的响应体发送。普通聊天从逐 token 改为完整缓存会改变可见正文时序，交付说明应说清，不应把“无需前端代码修改”写成完全没有行为变化。

## Stage 3 Implementation Review — Initial Findings

**Review target**: Stage 3 初实现 `core/request_budget.py`、`core/request_scope.py`、ASGI middleware、harness 与直接/兼容入口。本轮基线仍为 `/tmp/rag-closure-baseline-20261022-qm66bejt/files`，不把原脏工作区相对 HEAD 的旧改动当作本轮新增。以下行号是首次观察时的源码位置；主代理正在并行修复，保留该记录作为修复前证据，不表示之后版本必然仍有相同缺陷。

**Evidence limits**: 本 reviewer 只读源码及 `/tmp/rag-closure-stage3-targeted.log`（81 passed、1 个未关闭 SQLite ResourceWarning），未运行测试/模型。81 项是主代理的初轮结果，不能替代下面边界的验证；资源 warning 已由主代理识别，不将测试资源未关闭夸大成生产数据故障。

**praise (non-blocking)**: `RequestBudget.start` 在同一 RLock 中检查分类/总额度并扣费；失败调用不退费。iterator 在构造时固定 budget，每次执行/关闭临时绑定；流计费覆盖消费全过程。agent/rewrite/generate/judge 已有独立 BudgetExceeded 分支，judge 拒绝不会误算 provider 熔断失败；普通聊天 SSE 先完整缓存再做适用安全检查。这些主机制与设计一致。

**Disposition**: 延续 F-TPC-13/14/15，不以新编号重复计数；**初轮绿色不足以关闭这三项**。下面是实际可构造的实现边界，不是要求同步线程强制终止，也不要求把所有内部 embedding/GPU 工作都改为同一计费粒度。

### F-TPC-13 Implementation Addendum — Middleware must respect inherited ownership

- **id**: F-TPC-13（既有 finding 的实现细化）。
- **label**: issue (blocking, must-fix).
- **severity**: High；critic 模板 §2(a) 请求隔离边界，且该模板要求会话热路径不得低于 High。触发频率限定为嵌套入口，普通顶层 HTTP 不受此缺陷影响。
- **location**: 首次观察 `api/middleware/request_budget.py:17-24`，对照 `core/request_scope.py:20-28`；违反 `stage-3-design.md:10` 的“只有创建者关闭”。
- **symptom**: 在 `bind_budget(existing)` 中调用一次轻量 ASGI app，middleware 的 finally 会无条件关闭 existing；外层随后 start 工作得到 closed。叠加两层同类 middleware 也会让内层提前关闭外层。
- **impact**: 内嵌应用完成后外层剩余处理被误拒绝；外层本有额度/期限却被内部请求改变生命周期，涉及会话/生成降级边界。它不证明默认单层 HTTP 已经发生该情况。
- **root_cause**: scope wrapper 已区分 owner，但 middleware 绕过 owner 再手动 close。
- **recommendation**: 将 close 与 closed 快照日志收敛到真正 owner 的统一收尾；middleware 只拥有/借用 scope，不再无条件关闭 current_budget。这个入口也可覆盖独立 CLI/MCP 的最终快照，避免只有 HTTP 有 closed 记录。
- **verification**: 外层 bind_budget → middleware →返回后原预算仍可 start；独立 HTTP 的 owner 会关闭；嵌套两个 middleware 只由最外层关闭，异常路径也恢复调用方 ContextVar。无需模型或睡眠。
- **status**: open；已发主代理，defender 独立核验接受触发边界，待修复和永久回归。

### F-TPC-14 Implementation Addendum — Bound async waits and recheck the publication boundary

- **id**: F-TPC-14（既有 finding 的实现细化）。
- **label**: issue (blocking, must-fix).
- **severity**: High；critic 模板 §2(a) 超时/失效路径未闭合，触及检索/生成热路径；不将“同步线程不可杀死”本身评级为故障。
- **location**: 首次观察 `core/retrieval/workflow.py:99,459,496-503,527-533`，`agent/skills/retrieve/skill.py:136,142,463`；发布次序 `agent/harness/orchestrator.py:661-665,703-706` 与无再次检查的 `:616-624`。对应 `stage-3-design.md:37-42`。
- **symptom**: (a) 给无 aretrieve 的兼容 retriever 注入 Event 阻塞的同步调用，异步 workflow 直接 await to_thread，不按 remaining deadline 停止等待；transform、special retrieval 等线程等待有相同缺口。worker 内的 work.run 能拒绝迟到结果，却不能提前结束当前 await。(b) generation 的完整校验先完成，再执行 after hooks，最后 publish/merge；让 after hook 用 fake clock 将时间推进越过 deadline，原正文仍可进入 custom token 与最终 state。
- **impact**: (a) 异步请求仍可等完整同步执行时长，工作计数有界不代表等待有界。(b) 期限耗尽后仍发布普通成功正文，而非预算终态。默认 after hooks 包含记忆写入/升级处理，正常扩展点即可构造该时序，无需恶意代码；本 reviewer 未测其实际耗时或线上发生率。
- **root_cause**: 额度包装放在底层调用内，但没有覆盖调用方对线程的等待；最后一次 active check 又早于实际发布边界。
- **recommendation**: 为不重复扣费的等待提供 remaining-deadline helper，覆盖所列异步线程等待；worker 继续独立记录同步 operation，取消等待不清掉尚未完成的 in_flight。超时后保守返回检索/生成终态，不再启动 fallback。after hooks 结束后、生成正文发布与 state 合并前统一复查；失败时替换安全正文/receipt，并清旧 message/metadata confidence，不能只改字符串。保留同步工作不能强制终止的公开边界。
- **verification**: Event 挂住同步 retriever，异步等待超时后已经返回安全结果，worker 未释放时仍在途，释放后清理；覆盖 transform/special 同类路径。sync/async 图注入 fake-clock after hook 后不发布原正文，JSON/state/custom token 及 confidence 一致。同步超期回归与 async cancel 测试分别验证，不用线程终止来伪造通过。
- **status**: open；主代理已接收，defender 对线程等待独立提出相同问题。当前没有宣称所有真实 provider 都支持强取消。

### F-TPC-15 Implementation Addendum — Preserve unknown semantics and receipts at every public entry

- **id**: F-TPC-15（既有 finding 的实现细化）。
- **label**: issue (blocking, must-fix).
- **severity**: High；critic 模板 §2(a) 兼容入口/置信度失效路径，按其热路径下限评级。Fast CLI 观测遗漏本身不等于 HTTP 越权或数据泄漏。
- **location**: 首次观察 `core/intent/classifier.py:164-168,217-221`；harness `_validate_generated_result` 的 BudgetExceeded 分支；`core/fast_mode.py` legacy retrieval 与 stream 提前 done、`agent/harness/orchestrator.py` Fast 返回分支；`core/request_budget.py:127-135` snapshot。对应 `stage-3-design.md:29,42,48,52-54`。
- **symptom**: (a) intent 预算拒绝返回 confidence=1.0，API 将该值公开并传入 RAG 置信度计算，路由保守与真实分类确定性混淆。(b) generate 校验遇预算拒绝只替换正文/receipt，旧 AIMessage additional_kwargs.confidence 仍可能为 0.9。(c) 首版 Fast legacy retrieval 预算拒绝外抛；Fast CLI 包装和提前 done 丢 request_cost，虽然 HTTP 自己补了快照。(d) snapshot 只有 elapsed_ms，尚无独立首个已检查正文时延，不能据此验收设计中的两类时延。
- **impact**: 不可用判断被伪装成确定分类，安全终态可携带旧正文的高置信度；同一预算机制在兼容入口表现不同，监控无法准确比较首个已检查正文与请求完成。它们并不推翻已经接入的正常 Thinking/HTTP 计数。
- **root_cause**: 保守路由使用高置信度作为控制信号，替换结果时元数据未一起失效；观测只在常规成功分支/HTTP 补齐。
- **recommendation**: 将强制 RAG 路由信号与 confidence 分开，预算不可用保持 None；统一安全终态清除旧 confidence。所有 Fast 公共返回/提前 done 携同形 snapshot，legacy BudgetExceeded 走既定空/弱降级。增加幂等的 checked-body 标记，仅在实际完整安全正文发布点记录首正文时延，status/intent/心跳不触发；最终 owner close 另记 closed，响应内保持 pre_publish 语义。
- **verification**: intent 零额度 → provider 零调用、保守 RAG、confidence=None；有效完成分类仍保留原置信度。原 message confidence=0.9 后推进 fake clock，输出安全终态与 confidence=None 同步。Fast sync/async/stream 的零 retrieval 配额、terminal/empty/coverage/normal 分支都不外抛且有快照。clock 推进不同阶段验证 first_checked_body_ms 与 elapsed_ms 分开，二次正文不重置首次值，无正文时保持未知。
- **status**: open；其中 legacy Fast 捕获与 Fast wrapper snapshot 在本 reviewer 后续读取时已开始修复，等待集中红绿证据后复评，不把早期源码位置当作修复后状态。defender 提出的同类项合并于本 finding，不重复编号。

## Stage 3 Implementation Re-review — Entry Boundary Repairs

**Evidence**: 只读核对最新源码、永久回归及 `/tmp/rag-closure-stage3-entry-green.log`，结果为 **52 passed，无 warnings**；本 reviewer 未重跑。主代理另报全矩阵尚有失败，尚未完成归因，不能将此局部通过宣称为最终交付通过。

- **F-TPC-13**: middleware 已删除无条件 close；`core/request_scope.py:28-32` 仅由 owner 幂等关闭并记录 closed 快照。永久回归 `tests/unit/test_request_budget.py:394` 验证嵌套 middleware 返回后外层仍可计费。该具体实现缺口已修复。
- **F-TPC-14**: `await_remaining` 不重复扣费，workflow 兼容 retriever/transform/附加通道、special retrieval 与独立 MCP 检索 handler 已接入；worker 内的同步 operation 保留在途。`:348,410` 两条 Event 回归验证超时停止等待时 worker 尚未退出且仍计 in_flight；`:441` 覆盖锁已取得但调用方同时取消的释放竞态。`_publish_generated_result` 现在在 after hooks 后重新检查期限并清除 confidence；真实 JSON/SSE 回归 `tests/e2e/test_answer_publication_api.py:219` 验证旧正文不发布。
- **F-TPC-14 remaining**: defender 提醒后独立重读，`agent/skills/retrieve/skill.py:136,142` 的 corrections 仍裸 await to_thread，未纳入剩余期限。该函数 `:189-192` 会修改当前 result/context，修复等待边界时还应确保迟到结果不再合并到完成后的请求；采用 owned drain，或拆纯计算与调用方合并，均可按明确所有权验证。保留本项 open，不能由前述 52 项推断这个分支已覆盖。
- **F-TPC-15**: intent 不可用采用 `confidence=None + force_rag=True`；harness 安全替换同时清 message 与 metadata confidence；Fast legacy 三入口与 CLI 包装回归 `tests/unit/test_request_budget.py:281` 验证零 retrieval 额度不调用 provider且都有成本快照。所有 Fast 提前 done 也携带 request_cost。新增 `first_checked_body_ms` 幂等记录，`body_measurement=server_ready` 明确是服务端可发布时刻，不假装是用户收到首字的网络指标；`:380` 验证首次值不被重复发布覆盖。该轮已列出的具体实现缺口已修复。

**Disposition**: F13/F15 可进入最终矩阵复核；F14 尚有上述 corrections 等待漏点。tracking 的 closed 仍须按仓库四列规则填写，当前未声称存在修复 commit 或全矩阵通过。

## Stage 4 Design Review — Owned Hooks and Memory Cache

**Review target**: 初版 `stage-4-design.md:1-35`，对照现有 lifecycle/node/conditional hook 次序、MemoryStore SQL 与 embedding 工厂；这是编码前设计复评，不以暂无实现/测试认定故障已发生。

**praise (non-blocking)**: 顺序 offload、同会话锁保持到当前 worker drain、deadline 后不再启动新 hook、mandatory check 先于持久化，以及取消响应可能晚于期限的明确取舍，能够闭合 F-TPC-05 的核心风险。缓存有限条目、按文本/模型身份复用、文档与 query 分开编码、SQL 锁外推理并最终重读行，避免了只做 LRU 却返回已删除旧文本的问题。坏向量返回不可用而不补 0 也正确。

**Initial disposition**: F05 需补下面的取消/异常执行契约，F16 需补首次初始化所有权；完成后可进入 Stage 4a/4b 红测试。默认 1024 是容量选择，尚无真实吞吐/时延收益证据，不要求在设计门禁中跑模型。

### F-TPC-05 Design Addendum — Drain must survive repeated cancellation and preserve typed outcomes

- **id**: F-TPC-05（既有 Stage 4 finding 的细化，不重复编号）。
- **label**: issue (blocking, must-fix in design).
- **severity**: High；critic 模板 §2(a) 并发/取消边界且影响会话和生成热路径。不声称尚未实现的 async lifecycle 已出现串扰。
- **location**: `stage-4-design.md:11-14`；当前 `agent/harness/orchestrator.py` node before-hook 捕获分支约 `:643-652,677-688`，以及同文件 conditional hook 分支；原 `agent/harness/lifecycle.py:194-205`。
- **symptom**: 仅在首次 CancelledError 后 await shield(worker) 时，再次 task.cancel 可中断第二次等待，提前释放会话锁；已 shield 的 worker 仍会继续写入。另即便 LifecycleManager 正确抛 BudgetExceeded，当前 node before-hook 的通用 Exception 分支仍可能把它改写成“安全策略拦截”；drain 期间 worker 又抛普通异常时也需明确哪个终态优先。
- **impact**: 首次取消路径测试通过仍不能证明 worker 归属安全；预算终态会被错误归因，后续路由/收尾可能与设计不符。此项关注实际 async 状态机，不要求线程支持强杀。
- **root_cause**: 初版承诺 owned drain，但没有明确重复取消与外层异常捕获优先级。
- **recommendation**: 明确 drain 循环直到持有的 task 实际完成，重复取消只保留取消请求，不提前放弃 owner；观察并消费 worker 完成异常，收尾后传播原取消或预算终态。node 与 conditional 分支优先处理 GuardrailBlockError/BudgetExceeded/CancelledError，不能被 generic best-effort 改写。预算已经过期时 mandatory output worker 只执行既有固定安全替换，不启动新的模型/其他 hook。
- **verification**: Event 阻塞 worker，取消两次并启动同会话请求 B，A/B 互斥仍保持；释放 Event 后 A 传播取消，后续 hook/模型/正文均未执行。分别覆盖 deadline 与普通 worker 异常、GuardrailBlockError、before 增量、async callback；测试必须经过真实 node/conditional 边界，而非只测 LifecycleManager 返回值。
- **status**: open；初版核心方案认可，补齐该执行/测试契约即可解除设计阻断，尚未评审实现。

### F-TPC-16 — Concurrent cold hooks need single ownership of store and embedding initialization

- **id**: F-TPC-16。
- **label**: issue (blocking, must-fix in design).
- **severity**: High；critic 模板 §2(a) 新并发边界，影响 memory/embedding 热路径。触发需要冷实例及至少两个并发请求；暖实例和空候选不必触发，不推断实际 OOM 或既有线上发生率。
- **scope / requirements**: Stage 4a/4b；REQ-006。
- **location**: `stage-4-design.md:9-10,18-20`；`agent/memory/store.py:241-245,248-253`；`models/embedding_models.py:85-99,192-202`。getter 当前均是无锁 if-none 后构造。
- **symptom**: 两个卸载的 before hooks 同时首次访问 memory singleton，均看到 None，构造不同 SQLite 连接和各自 LRU；每 store 的 cache lock 无法合并这两份冷编码。两个入口首次访问 embedding 工厂也能同时加载模型；后一次赋值覆盖第一次返回实例，重置与构造交错时还有旧构造回填问题。
- **impact**: 缓存共享和“并发不重复编码同一批”的前提失效；本地大模型可能重复占用初始化资源，额外连接/模型的生命周期无人管理。不同入口本来可并发不构成反证，因为本阶段主动把默认 hook 加入线程并发。
- **root_cause**: 设计锁住向量缓存，但未给缓存所属 singleton 和模型 getter/reset 建立初始化所有权。
- **recommendation**: 设计明确 memory getter/reset 和 embedding getter/reset 的 single-flight 创建/失效协议，持有稳定实例引用；或给出覆盖 HTTP/CLI 等入口的可验证等价初始化方案。避免互相 reset/回调时形成锁反序，不在测试中加载真实模型；保持失败可重试，不缓存半初始化实例。
- **verification**: fake constructor 用 Event 阻塞，两并发调用只构造一次且拿到同一实例；构造失败后下一次可恢复；reset 与在途构造交错后不会把过期实例发布回 singleton；MemoryStore close/重建不返回旧缓存、不泄漏连接。测试覆盖两个 store 外的 embedding getter 并发，不能只测同一个 store 的 cache lock。
- **status**: open；已报主代理，等待细化初始化策略后复评。

### Stage 4 Implementation Checks

- embedding 身份不能只有裸 `id()`（对象释放后地址可复用）：保留强引用并按 is 比较，搭配明确支持字段；本仓库适配器至少包括 BGE-M3 的 `model_path`、HuggingFace 的 `model_name`、DashScope 的 `_model/_dimension`。未定义的原地配置变化不能宣称自动识别；更换实例应总会失效。
- close 与模型执行交错时返回安全空/不可用结果，不能让 fallback 再访问已关闭连接；结果按当前 SQL 行校验 metadata/type/relevance，跳过失效项后从同批剩余排名补满。
- 单独 cache lock 会合并缺失编码，也可能让不同请求等待同一模型；这是容量/重复工作控制，不等于全服务吞吐已优化。Stage 6 按真实 0/50/500 记忆与并发对照测成本，保留当前生产以 correction 为主的事实边界。

## Stage 4 Design Re-review — Gate Accepted

**Review target**: 修订后 `stage-4-design.md:1-40`；只读核对设计与原调用点，不运行测试/模型。

**Decision**: **允许进入 Stage 4a/4b 红测试与实现。** F05/F16 的设计门禁已吸收；下列是已接受的实现契约，并非测试已通过或 finding 已 closed。

- **F-TPC-05 — design accepted**: `:12` 明确共享 owned-call helper、反复取消仍 drain、保留首次取消/期限拒绝、worker 普通失败不得覆盖，以及停止调度与 owner close 分离；`:15` 明确 orchestrator 的 typed BudgetExceeded 优先；`:31-33` 加入反复取消、worker 失败、真实 graph 的增量/顺序/阻断回归。取消可能晚于 deadline 是明示取舍，不要求无法实现的线程强杀。
- **F-TPC-16 — design accepted**: `:23` 明确 memory getter/reset 与 embedding getter/reset 各自 single-flight，BGE factory 复用内层 getter，锁顺序 outer→BGE，互清从 outer 统一处理；`:32` 使用 Event 的并发冷构造和 reset 串行回归。`:22` 的强引用/is 与具体模型字段也避免了裸 id 重用及 API adapter 漏识别。
- **F-TPC-14 — deferred implementation explicitly owned by Stage 4a**: `:15` 将 RetrieveSkill 两处 corrections 修改 worker 纳入同一 owned-call。继续保留 F14 open，直至该实际调用链有实现/验证；这项转移不等于 Stage 3 的裸 to_thread 已修好，也不能把整个项目提前交付。

**Stage 3 evidence note**: 已进一步只读核验 `/tmp/rag-closure-stage3-full-matrix.log` 的 12 failed / 1651 passed / 6 skipped / 3 warnings，以及失败文件复验 `/tmp/rag-closure-stage3-matrix-repair.log` 的 72 passed、无 warnings。`stage-3-validation.md` 如实区分首次全矩阵与局部修复复验；最终全量回归和尚无 commit 的追踪状态留到后续，不改写为全绿。

## Stage 5 Source Audit — Inputs to the Detailed Design

**Scope and limits**: 只读上传/写入/恢复/检索/引用源码及本地已安装 PyMilvus 的 insert 返回契约；未读取生产文档、未连接数据库、未调用模型/测试。本节为 Stage 5 详细设计输入，不是尚未出现的 detailed design 已通过门禁，也不将所有旧改动归因于本次实现。

**praise (non-blocking)**: 已有 registry 持久化、跨进程 source/hash flock、typed FilterScope、parent 归属清理和 visual/RAPTOR 各自 generation 发布机制，可继续使用。无需引入分布式事务或新存储服务。

**Accepted simplification**: 主代理选择“重建前持久撤销该 doc 的可见性，旧版本也暂不检索；全部成功才重新发布”。本 reviewer 接受：REQ007 没有零停机要求，明确牺牲单文档重建期间可用性能缩小实现。撤销必须早于任何派生修改，所有 reader/cache 服从同一 durable tombstone；每次 attempt 仍需稳定归属，避免旧残留在重发后复活。删除失败保留 tombstone/原件，删除完整成功清理该 doc 的原件，tombstone 可保留防残留重现。

### F-TPC-06 Source Addendum — Completeness and visibility require one publication boundary

- **id**: F-TPC-06（既有 Stage 5 finding 的证据深化）。
- **label**: issue (blocking, must-fix in Stage 5 design).
- **severity**: High；critic 模板 §2 的写入/读取失效边界与热路径下限。这里给出当前确定可构造的失败路径，不声称未完成的新设计已经验证失败。
- **location**: `documents/milvus_db.py:655-678,691-704,738-760`；`api/routers/documents.py:711-738,900-916`；`core/retrieval/hybrid_retriever.py:613-629,823,1028`；`core/retrieval/cache.py:105-133`；`api/routers/retrieval.py:118,138,161`。
- **symptom**: embedding 对 N 个文本仅返回 N−1 向量时 zip 静默缩短；insert 回执被忽略，inserted 仍加 len(batch)。某批异常后后续批继续写。router 随后把完整解析 docs 加入 BM25并无条件 indexed；仅修 registry 状态也不能隐藏此前已经写入的 Milvus/BM25 行。Hybrid cache 命中直接返回，其他 HTTP/MCP dense/sparse 入口绕过 workflow。冷 BM25 hydration 只保留 source/title/index_text，丢失 file_hash/chunk/page 身份。
- **impact**: indexed/chunks 会宣称未完整写入的文档成功，dense/sparse可读内容不同；失败/processing 文档仍能进入答案。单进程 cache bump 不能证明跨进程读侧撤销；仅以 source 推断“这是旧数据”会让缺身份的新 managed 行逃过门禁。
- **root_cause**: 解析数量被当作实际成功数量，写入与检索可见性没有共同、持久的发布事实。
- **recommendation**: 先验证每批 dense/sparse 长度、finite/维度及行对应，再按可信回执或稳定片段集合核验实际写入；本地 SDK `milvus_client.py:233-238` 返回 insert_count/ids，可利用而非猜测。SQLite 保存 document_id、attempt/generation、期望片段集合/摘要与发布状态；持 source/hash lease 后先 durable unpublish，完成所需通道并核验全量后最后原子发布。所有直接读与 warm cache 必须验证当前发布身份；进程内版本号只作优化，不能是唯一安全门禁。Milvus extra-field 失败的 base-only fallback 不得把 managed identity 洗掉后按 legacy 放行；BM25 hydration 保留归属/定位字段且支持完整分页。原 filter 与发布门禁取交集。可选通道失败不必否定主索引成功，但该通道只能被明确标 unavailable，不能返回旧 attempt；未实现可靠归属的可选通道对该 managed source 保守关闭。
- **verification**: 短/多/错维向量、部分 insert_count、异常后实际已有行、第二批失败、空解析均不得 indexed或命中任何通道；中途查询与预热缓存也不可见。逐个覆盖 workflow-off、dense/sparse HTTP/MCP、cache hit、BM25冷启动与跨进程发布版本。进程在 unpublish/部分写入/发布前后退出后，重启仍遵守完整性；维护核验用 raw 查询，不能被公开读门禁隐藏自己的待检查行。
- **status**: open；等待 Stage 5 详细设计门禁和实现。对主代理的先撤销可见性方案认可，不要求在线双版本切换。

### F-TPC-17 — Preserve the original and reuse one recovery identity

- **id**: F-TPC-17。
- **label**: issue (blocking, must-fix in Stage 5 design).
- **severity**: High；critic 模板 §2(a) 崩溃/恢复边界，影响文档持续可用性与热路径重建。未证明任何用户文件已实际丢失。
- **scope / requirements**: REQ-007/008。
- **location**: `api/routers/documents.py:403-425,451-460,744-746,285-340,848-949`；`documents/document_registry.py:47-55,82-114`；`documents/parent_store.py:101-112`；`documents/markdown_parser.py:930-945`。
- **symptom**: 唯一上传副本位于临时目录，正常/失败两层 finally 均删除。registry 没有可重建原件位置；reindex 仅扫描 md 目录并每次新建 UUID、直接插入，没有复用上传 lease/claim。失败 registry 行虽然可复用，残留 Milvus source/hash 又会让 duplicate check 拒绝重新上传。parent 在解析阶段就 upsert，重试若复用同 parent_id 可能覆盖仍被旧 child 引用的内容。
- **impact**: 部分写入后的幂等恢复没有可靠材料与稳定所有权；重复 reindex 可重复注册/写入，崩溃残留又阻止重试。只在成功路径保留原件不能覆盖解析/向量化失败，只有原件而无统一 attempt 清理也不能避免重复索引。
- **root_cause**: 上传临时文件、文档身份、派生行身份和重建入口彼此独立。
- **recommendation**: 用模块级、测试可重定向的受控 assets 目录，服务端 document_id+内容 hash 定位原件；同目录暂存、校验摘要并原子 rename，写成功后才报告上传已接收，异常保留已持久化原件。registry 记录可恢复 attempt/原件可用性；upload/retry/reindex(md兼容入口也包含) 共用 lease、撤销可见、清理本 attempt、重建与发布管线，不能让自己失败的行触发重复上传拒绝。parent 使用 attempt 归属或隔离 namespace；删除先 durable tombstone，按 document/attempt 清理所有派生，成功后再删除自身原件，不按用户路径或 basename 广泛删除。旧无原件记录返回明确 unavailable，允许重新上传恢复，不能声称可重建。
- **verification**: 在资产落盘/registry写入/解析/第N批/派生构建/发布各点注入失败和重启；同内容重试复用doc身份、不产生重复可见chunks。reindex与上传/删除同source并发时只有一个lease持有者；连续两次重建结果一致。删除清理失败不恢复可见且可重试，成功只移除所属资产；原件篡改/丢失拒绝伪恢复。
- **status**: open；主代理准备详细设计，尚无实现裁决。

### F-TPC-18 — Citation identity must survive API projection and history

- **id**: F-TPC-18。
- **label**: issue (blocking, must-fix in Stage 5 design).
- **severity**: High；按 critic 模板 §2 的证据/生成热路径下限评级。实际影响是定位信息丢失，不能据此声称已有权限泄漏。
- **scope / requirements**: REQ-008/009。
- **location**: `documents/pdf_parser.py:165-179` 已有 page；`api/routers/chat.py:78-87,237-259,495-502,1064-1074`；`core/fast_mode.py:192-207`；`web/src/stores/chat.ts:20-25,372-377`；`web/src/views/ChatView.vue:255-265`。`documents/markdown_parser.py:784` 的 doc_id 是段落身份，不能当 registry 文档ID。
- **symptom**: PDF页码已进入解析 metadata，但两种生成模式向 SourceDocument 投影时丢掉页码/hash/chunk身份；UI普通来源只显示截断摘要。保存历史只写正文，GET与UI恢复也不传sources，首次回答的引用在刷新后消失。用 filename 拼原文地址会在删除/重建后错误指向另一版本。
- **impact**: 用户无法回到实际支撑答案的原页/片段，历史答案失去审查依据；新原件下载功能若只加链接仍不能闭合原版定位。
- **root_cause**: 证据 carrier 与公开/历史表示没有共同的稳定 citation schema。
- **recommendation**: 增量增加 canonical document_id、attempt/version/content_hash、chunk_id、可选page/section、original availability；生成来源保持最终 kept-set顺序与证据编号。JSON/SSE、Fast/Thinking、会话消息 additional_kwargs、历史API与UI贯通同一schema，不重用parser段落doc_id。原文以服务端解析的稳定身份访问，沿用 require_admin，附件下载+nosniff；UI用鉴权fetch/blob，不能将管理key放URL或持久化。旧数据/普通工具/人工纠错没有可信文档身份时明确unknown并保留现有阅读方式，不生成假页码或链接。历史引用的availability可重验，但不能把旧版本身份自动换成最新版本。
- **verification**: 同一PDF多页证据和同名不同版本经Fast/Thinking→JSON/SSE→保存→历史恢复→UI定位仍对应原页/hash。删除/原件缺失呈明确不可用；无权限拒绝下载，HTML作为附件不执行，无磁盘路径/key暴露。前端有改动需按web规范构建及Playwright，fake会话序列化也应保留新字段，不能只测试首次HTTP响应。
- **status**: open；已将源码证据和schema建议发送主代理，等待详细设计。

## Stage 4 Implementation Re-review — Accepted for Final Acceptance

**Review target**: `core/async_work.py`、lifecycle/orchestrator 的同步和异步 hook、RetrieveSkill corrections、memory vector cache/SQL 复验、embedding getter/reset，以及新增取消/期限和 HTTP 并发回归。仅只读源码与主代理已落盘日志；本 reviewer 未运行测试或模型。

**Decision**: 本轮未发现新增实现阻断。F05、F16 和转入 Stage 4a 的 F14 corrections 缺项在当前代码中已得到对应修复，可进入最终矩阵验收；这不是全部 finding 已 closed 的声明，提交与完整矩阵证据仍按 tracking 门禁补齐。

- **F-TPC-05 — implementation accepted**: `core/async_work.py` 的 owned task 在取消/期限后先停止继续调度，并 shield/drain 到 worker 退出；反复 cancel 不释放外层会话锁，也不以 worker 后续普通异常覆盖最初终止原因。callback 自己抛出的 TimeoutError 保持 provider 失败语义，不误标为请求 deadline。lifecycle 保持顺序与 shallow increments，orchestrator 对 BudgetExceeded/GuardrailBlockError 优先传播。线程不能被强杀、因此结束可能晚于截止时间，是已接受的所有权取舍。
- **F-TPC-14 — Stage 4a remainder accepted**: RetrieveSkill 两处 `_with_corrections` 现在使用相同 owned helper；取消后不会把仍能修改本请求 context 的 worker 留在已经释放的所有权之外。永久 regression 覆盖 cancel 后等待 worker 完成再向外返回取消。
- **F-TPC-16 — implementation accepted**: getter/reset 的锁序、BGE 内层 getter 复用和 memory singleton 构造均符合设计。向量缓存以强引用/is 加具体 model identity 区分实例；文本 hash LRU 有容量上限，query 每次编码，缺失文档单批编码。整批长度/维度/finite/非零校验先于写缓存，失败清缓存并安全降级；缓存锁之外的 SQL 候选再次核验删除、正文/类型/relevance 变化，close 后不重建连接。未据此声称生产延迟或吞吐已实测提升。

**Verification evidence**: 已只读核验 `/tmp/rag-closure-stage4a-red.log` 的 6 failed、`stage4b-red.log` 的 15 failed / 2 passed，及 `stage4-expanded.log` 的 150 passed、无 warnings。`tests/e2e/test_answer_publication_api.py:115-174` 覆盖真实进程内 HTTP 同会话被锁、异会话继续和取消 drain。后补 `tests/unit/test_async_lifecycle_ownership.py:80-113` 用 Event 使真实 elapsed deadline 发生于 worker 尚未退出时，断言 budget stop 后 task 未结束、会话锁仍持有，释放 worker 后才得到 BudgetExceeded；`:117-126` 固定 provider TimeoutError 区分。`/tmp/rag-closure-stage4-deadline.log` 为 8 passed、无 warnings。

**Compatibility limit**: `/tmp/rag-closure-stage4-compatibility.log` 为 67 passed / 2 SWIG warnings，日志尾部还有 swigvarlink 退出 warning。此证据不能写成“全部无 warning”，也不能替代最终完整矩阵。

## Stage 5 Detailed Design Re-review — Gate Accepted

**Review target**: 最新 `stage-5-design.md:1-43`，与上节 Stage 5 源码审计、REQ-007/008/009 和现有 HTTP/MCP/缓存/历史入口交叉核对。Stage 5 尚未实现，此处只裁决设计是否足以开始红测试。

**Decision**: **允许进入 Stage 5a 红测试与实现。** F06/F17/F18 的详细设计门禁已吸收；5b/5c 按已写明的原件、引用和前端矩阵继续推进。三项仍保留 open/design accepted，实施后的故障注入、永久回归及最终矩阵不可由本次设计接受代替。

- **F-TPC-06 — design accepted**: `:9-19` 把完整性与检索可见性收敛到一个 durable publication 事实。所有通道与 cache 命中均重新核验；managed identity 缺失不能洗成 legacy，parent 使用 generation 隔离。`:12-13` 明确严格 receipt、未知写入结果、强一致 count 加分批唯一 manifest 核验及 raw 维护查询，避免公开 gate 隐藏待检查行，也不以固定 limit 冒充全量。`:14,16` 要求 BM25 成功同步才发布且发布后再次 bump cache；`:16-17` 明确单服务进程 freshness 和最终上下文快照的线性化点，不声称跨 worker 实时发现或撤销所有在途回答。
- **F-TPC-17 — design accepted**: `:5,10,23-27` 统一 upload/retry/rebuild 的 lease/稳定身份与先撤销管线，保存原件后再登记指针，失败保留恢复材料；删除失败保留可重试状态，完整成功才清自身原件，tombstone 继续防残留重现。原件只按受控身份读取、管理员 header 鉴权、附件/nosniff 返回；hash 不同拒绝错版，同 hash 不同 generation 可复用相同字节，是明确且足够小的版本契约。
- **F-TPC-18 — design accepted**: `:27,31-33` 使用固定相对端点和安全字段构造地址，不接受任意 evidence URL；canonical document_id 不混用 parser section doc_id。Fast/Thinking/MCP→JSON/SSE→AI message→history/UI 贯通同一可选来源 schema；未知位置和旧记录保守兼容，原件 key 不进入 URL/持久化。`:41` 的前端 build、Playwright 鉴权下载/展开/历史恢复仍是交付要求。

**Implementation verification focus (non-blocking)**: `:18` registry 不可读或身份不足导致的空结果应保留 degraded/unknown 诊断，不把设施不可用报告为确定零相关；原件原子保存应包含适用文件系统的目录持久化，下载校验与实际返回须对应同一受控文件版本。以上是既有不可用语义、crash 安全和 hash 防错版契约的落实检查，不增加在线双版本、分布式事务或跨进程实时索引要求。5a/5b 的测试必须密封所有新路径，故障和重启点不得仅凭 mocked success 断言 indexed。

## Stage 5a/5b Initial Implementation Review — Remaining Boundaries

**Scope and decision**: 只读 current workspace 的 publication/registry、strict write/readback、BM25/Hybrid/final prepare、originals 和统一上传/删除/重建路径，以及已有测试源码/日志。未运行测试/模型，未修改业务/测试。Stage 5c 尚未开始，不将未完成引用 UI 计作本轮遗漏；以下项仍须补修与回归，暂不作 Stage 5a/5b 最终验收。行号对应本轮初版，主代理正在修复。

**praise (non-blocking)**: generation 与 registry 发布状态同 SQLite transaction；新连接可见撤销；强一致 count 加分批 manifest 防止假完整；warm cache、最终上下文均接入 fresh gate；原件按受控 ID/hash 保存、实际响应字节再验 hash，下载有管理员鉴权和附件/nosniff。上述主路径改善有相应红绿证据，不因下列边界否定全部实现。

**Evidence**: `/tmp/rag-closure-stage5a-red.log` 为 14 failed → `stage5a-green.log` 14 passed；`stage5a-read-red.log` 为 3 failed / 14 passed → `stage5a-read-green.log` 152 passed / 2 SWIG warnings，另有 swigvarlink 退出 warning；`stage5b-red.log` 5 failed → `stage5b-green.log` 22 passed。`stage5-document-compatibility.log` 当前为 15 failed / 55 passed / 3 warnings，尚待主代理区分旧假对象与实际兼容问题，不能称全部验收已完成。

### F-TPC-17 Implementation Addendum — Deletion must remain retryable through asset cleanup

- **id**: F-TPC-17（原件恢复/删除契约的实现深化，不新增重复编号）。
- **label**: issue (blocking, must-fix).
- **severity**: High；critic §2(a) crash/恢复边界未闭合。原件销毁的鉴权项按安全边界审查；旧 DELETE 已公开，不能描述为本轮新出现整个端点未鉴权。
- **location**: 初版 `api/routers/documents.py:825-843,846-880,896-923`；`documents/originals.py:63-66`；`api/main.py:376`。涉及 REQ-008、根规范敏感端点管理员保护和可重试删除。
- **symptom**: 删除在 `:869` 先删 registry 展示行，`:871` 才删原件。两行之间 crash 后原件仍在，重试 DELETE 于 `:850-852` 得到 404，失去清理入口；except 恢复只能覆盖 Python 异常。另 legacy reindex 在 lease 前读取 existing，再于 lease 内无条件 put；并发删除完成后的旧快照可以复活文档（主代理已自行确认 tombstone 方向）。新下载有 require_admin，而 DELETE 无同等依赖，知道公开 listing ID 的无凭据调用者可触发新增原件永久删除。
- **impact**: 崩溃后原件遗留且无法按原 API 幂等收尾，或已删除旧文档被重建复活。管理员保护下载并不能保护原件免于未经授权销毁；这里只论本轮新增资产删除效果，不夸大为下载越权。
- **root_cause**: 资产删除后续步骤依赖的身份行过早销毁；旧记录检查未与 lease 内的修改绑定；读和破坏性资产操作采用不同授权边界。
- **recommendation**: `delete_document` 持 lease 先 tombstone→完成所有索引清理→`remove_original(missing_ok)`→最后删除 listing。原件删后 crash 时 failed 行仍可重试；明确“索引清理失败保留原件”，不承诺进入用户要求的最终删除后仍能恢复。legacy existing/tombstone 在 acquire_upload 后重新读取。给 DELETE 加同一 require_admin，5c UI 传 header 凭据，不扩大到无关历史写端点。
- **verification**: 在原件删除和 listing 删除间模拟中断，确认剩余行允许第二次 DELETE 完成且不可检索；原件删除失败时行仍存在。用 Event/确定性回调安排 lease 前读取→其他删除→lease 内复查，不能复活墓碑。生产式 ADMIN_API_KEY 下无凭据 DELETE 不改 publication/registry/原件，有凭据才能清理。
- **status**: open；主代理已接受 crash 顺序及 lease 内重读，正在补红绿；最终实现/鉴权回归待复核。

### F-TPC-06 Implementation Addendum — Completeness must include the actual read representation

- **id**: F-TPC-06（既有完整发布与多通道一致性 finding）。
- **label**: issue (blocking, must-fix).
- **severity**: High；critic §2(a) 冷启动、跨文档清理与失效传播边界，并适用混合检索热路径下限。不将已列的低概率输入条件当作普遍线上故障。
- **location**: `core/retrieval/hybrid_retriever.py:605-638`；`core/retrieval/bm25_retriever.py:82-100`；`api/routers/documents.py:85-106,646-671,896-923`；`documents/milvus_db.py:675,732-767`；`core/fast_mode.py:162-171,286-299`；`agent/skills/generate/skill.py:177-193,455-532`。
- **symptom**: (1) 进程冷启动、Milvus 已有 A，先上传 B 再首次检索；B 的增量 add 使 BM25 built/nonempty，cold hydrate 早退，A 永不进入本进程 BM25。(2) legacy 重建可以登记同 hash 不同 source 的 A/B；处理 B 的清理表达式 `source OR file_hash` 删除 A 的 dense，而 BM25 仅按 B source 删除，A 仍 indexed。单文档 fake 的 query 忽略 filter、delete 直接 clear，不能证明跨文档隔离。(3) multipart 自定义 filename 超过 500 ASCII 字符，新原件路径仍可保存；Milvus source 静默截为 500，manifest 不核 source，发布后 fresh gate 因 source 不匹配拒绝该命中。(4) final prepare 的 publication unavailable 被 Fast 二元返回丢弃；Thinking 未独立处理该信号时沿空 ctx/终态返回 confidence=0.0，失去不可用而非低相关的语义。
- **impact**: 同一 indexed 文档在 dense/BM25 上可缺失或互相不一致；超长来源可被报告 indexed 却在最终证据阶段永远不可用；registry 故障虽未暴露旧内容，却被表述为知识不足/确定零置信。第 (2)/(4) 项由 defender 提出，本 reviewer 已独立读对应源码确认。
- **root_cause**: 非空增量索引被当作完整 hydration；hash 被当作独占删除身份；写入表示的静默截断未纳入读回契约；publication 失效信号未保留至终态。
- **recommendation**: 区分“已全量 hydrate”与“已增量 build”，在同进程写/首次读协调一次完整同步且避免并发重复。managed cleanup 以 canonical document_id 为主，legacy 清理仅用可证明归属的 source，不以共享 hash 删除别的登记文档。上传 claim/save 前明确拒绝超过支持 source byte 上限的名称，或确保完整 canonical source 往返，不能悄悄改变身份。Fast/Thinking 统一保留 publication unavailable 的 None/degraded 终态与诊断，healthy empty 仍维持自己的语义。
- **verification**: fake durable A+真实 BM25，先上传 B 后首次读仍有 A/B；两个同 hash 不同 source 的 managed/legacy 文档，重建/删除一个不改变另一文档三通道可见性和状态，fake 必须真实执行 filter。超长 ASCII/多字节名字得到副作用前的明确 4xx 或完整真实写入/读出。workflow accept 后关闭 registry，再 final prepare，Fast sync/async/SSE 与 Thinking 均 None/degraded且不调用生成；healthy empty 对照不混淆。
- **status**: open；主代理已接受先写后 hydrate 复现并修复中，其他实现边界已同步，待对应红绿证据。

### F-TPC-19 — Fresh publication checks repeatedly decode a full manifest per chunk

- **id**: F-TPC-19。
- **label**: issue (blocking, must-fix).
- **severity**: High；复杂度本身对应 critic §2 Medium(c)，但该变更在 BM25/混合检索每次请求的热路径，按 §2 附加约束下限 High。未声称已测到具体毫秒、QPS 或某线上超时。
- **location**: 初版 `documents/document_registry.py:242-283`，尤其 `:254-274`；`core/retrieval/bm25_retriever.py:216-241`。涉及 REQ-005/007 的有界热路径与 fresh publication 不变量。
- **symptom**: gate 的 decisions key 含 chunk_id；同一文档 N 个不同 chunk 各自 SELECT 同一个 publication 行，再 json.loads 长度 N 的 manifest，并做 list membership。BM25 把完整候选 corpus 送入 gate，而不止最终 top_k，因此同一文档的检查需要 N 次 SQL 和约 O(N²) 清单处理。
- **impact**: 大文档或多片段语料把新的完整性检查变成逐请求 CPU/SQLite 开销，持有 registry 锁的时长随清单重复处理增长。新锁/查询可能抵消前面 memory cache 的吞吐收益；这里只给可确定的操作次数和复杂度，未借此推断真实生产瓶颈排名。
- **root_cause**: 文档级发布状态和 manifest 被按片段级决策反复加载/解析。
- **recommendation**: 在一次 fresh SQLite read snapshot 内按 document/source/hash/generation 缓存 lookup 与已解析 frozenset，再逐 chunk 做 O(1) membership；调用结束丢弃本地缓存，不引入跨请求 stale cache。legacy 状态同样按 lookup identity 复用，不能因优化放宽原 source/hash/generation 比较。
- **verification**: 多 chunk 同 doc 时用 SQL trace/mock 和 json decoder 计数断言 lookup/解析各一次，再检查同快照混合 doc/generation 的正确性；两次调用间由第二 registry 连接撤销必须立即隐藏。不得用只测小列表的 wall-clock 阈值代替操作次数回归。
- **status**: open；主代理接受并正在补回归，defender 已认可 snapshot 内 memoization 是等价安全替代。

**STRIDE boundary check**: 下载端点已用 require_admin 防调用方冒充/权限提升，受控路径和 hash 防路径/版本篡改，attachment/nosniff 防不安全内联，响应不含本机路径；未发现新增任意文件读取。新增拒绝服务风险见 F19，破坏性资产授权与删除可重试性见 F17。现有敏感操作日志不因此被宣称具备完整审计防否认能力。

## Stage 5 Fixes and Citation Review — Accepted Portions and Remaining Work

**Scope**: 只读核对有限 F06/F17/F19 修复、Stage 5c schema/API/history/UI 和相关源码/日志；未运行模型、测试或浏览器。以下区分实现已接受部分与仍需修复部分，不提前把 Stage 5 整体标完成。

- **F-TPC-19 — implementation verified, accepted**: `visible_metadata` lookup key 已去掉 chunk，单次 SQLite snapshot 内复用 frozenset。`test_publication_reads_and_parses_manifest_once_per_document` 对 200 chunk 明确断言一次 SELECT/一次 json.loads，第二连接撤销后同 reader 的下一次 gate 全部隐藏。符合原推荐，没有引入跨请求陈旧缓存；待最终矩阵/提交门禁后再作 tracking closed。
- **F-TPC-06 — repaired portions accepted**: BM25 `_hydrated` 与增量 build 分离，持锁完成一次 hydration，managed add 按 document/generation/chunk 幂等；存在先写后读 A/B 和先 hydrate 再重复增量回归。dense 清理通过完整 raw iterator 选择 canonical ID/无 ID 精确 source legacy，再以主键分批删/重读，不再按共享 hash 误删。500 UTF-8 字节入口上限防源身份截断。Fast/Thinking final prepare 保留 publication unavailable→None/degraded，四入口永久回归。缺 generation 的可选通道在融合前排除仍由主代理继续修复，本条整体保持 open。
- **F-TPC-17 — repaired portions accepted**: 删除先清索引/原件，最后 listing；中断回归断言清原件时 failed locator 仍存在且可重试。DELETE 使用 require_admin，未授权不撤销 indexed 状态；reindex lease 内重读及 legacy tombstone 避免自动复活，受控 original path 也拒绝 alias symlink。**仍有同名新身份边界**：初版 `source_deleted` 按 filename 任意旧 deleted 行；A 删除后显式上传同名新 ID B，B 重建仍被旧 A 墓碑跳过。主代理/defender 已同步；应仅在无当前记录的自动 legacy adoption 使用 source 墓碑，当前记录按自身 document_id 判定，保留防自动复活但不阻止显式新身份恢复。
- **F-TPC-18 — API/history/UI portions accepted; one real-storage gap remains**: `citation_snapshot` 与统一 SourceDocument 贯通 Fast/Thinking JSON/SSE、AI message additional_kwargs 和 history；`include_sources` 两值都经回归验证，未知分数与页码保持 None。UI 以 ID/hash 构造固定相对 URL，key 只放组件内存/请求 header，401/403提示输入、409提示错版，下载 blob 不执行原始 HTML。**定位字段漏项**：`documents/format_parsers.py:41,79` 的 DOCX/PPTX `section` 已写入动态 metadata，但 `MilvusConfig.extra_output_fields:116-133` 无 section，真实 dense/native-sparse 和 cold BM25 读回会丢章节。现有 citation E2E 在检索返回的 fake Document 上直接注入 section，不能证明落库往返。仅需添加该已复现字段并固定 insert→search/iterator→citation 回归；不扩无来源定位字段。

**Verification evidence**: `stage5-review-green.log` 30 passed / 2 SWIG warnings；`stage5-backend-expanded.log` 160 passed / 3 warnings，尾部各有 swigvarlink 退出 warning。`stage5-real-milvus-green.log` 1 passed / 1 warning，源码确认真实隔离 Milvus Lite、270 chunks 跨 256 批次验证、相同 hash 和相同 source 不同 canonical ID 的清理保留；embedding 为明确 fake，此证据只验证真实存储契约。`stage5-citations-green.log` 8 passed / 35 deselected；`stage5-ui-green.log` 2 passed，测试实际断言历史展开、header key、不入 URL/localStorage、版本冲突与受保护删除。完整 UI 矩阵尚在主代理运行，未据此声称全部 UI 已通过。

## Stage 6 Initial Design Review — Gate Details Required

**Review target**: `stage-6-design.md:1-34` 初稿，结合当前 `scripts/load_test.py`、`run_paired_benchmark.py`、`utils/env_utils.py` 和离线 judge。已接受受控语料不冒充业务盲测、真实服务不停止共享模型、失败保留日志的边界；以下需要写入本次详细设计后再批准编码。

### F-TPC-20 — Real acceptance needs an enforced measurement boundary

- **id**: F-TPC-20。
- **label**: issue (blocking, must-fix in Stage 6 design).
- **severity**: High；critic §2(a) 配置/存储隔离失效和测量未知值边界。新 runner 尚未实现，不能把缺实现说成已发生数据污染，也不凭暂无测试升级 Critical。
- **location**: `stage-6-design.md:9-17,22-28`；`utils/env_utils.py:11-16,36-43,76-83`；`scripts/run_paired_benchmark.py:183-229,313-339`；`scripts/load_test.py:30-34,65-80,100-127`。涉及 REQ-010/011 和“不可用≠0”的验收证据语义。
- **symptom**: (1) 新 cwd 本身不能阻止 env_utils 从源码祖先加载 .env，且相对配置路径按 PROJECT_ROOT 解析；未限定有效配置校验时仍可能用共享存储/远端 API/自动 fallback。(2) 初稿未定全失败时的分位数、全部计划请求和已完成质量分母；现有 load_test 以 HTTP200+任意 token 判成功，缺 token/失败写 0或结束时间，直接复用会美化失败。(3) 沿用共享 Ollama、记录配置名称不等于确认实际加载模型内容，process/cache cold 不等于 model-cold。(4) `:28` 要求完整 pytest/perf/Playwright 与真实模型长任务并跑；这会把后台 CPU/RAM/GPU 负载混入正式计时。
- **impact**: 基线可能污染原库或测错提供方，失败/未知被分母过滤后显得质量和时延更好，未隔离负载和模型状态又使并发曲线无法解释。这里只提出受代码支持的失效机制，不断言新 runner 已触发。
- **root_cause**: 设计列出了期望隔离/字段，但尚未定义 import 前的强制约束、实际运行身份和计时样本的分母/负载边界。
- **recommendation**: import 业务配置前禁 dotenv、建立最小安全环境并强制本地 loopback LLM/local embedding/reranker，禁止 API fallback；在所有单例启动前验证每个有效写路径解析后位于专用新根目录，SQLite session 不探测共享 Redis，未满足则不启动。报告 scheduled/started/protocol-success/failed/unknown 与规则评分覆盖数，所有分位数空集为 None，质量既报全部计划样本分母也报条件评分分母。明确 client_checked_body_ms 仅首个非空正文、单一 done/无error/正文一致才协议成功。前后记录实际 LLM digest和本地模型 revision/文件身份、设备/运行配置，缺失标 unknown，发生漂移不混合汇总。cold 仅按可证明范围命名；正式 timed 窗口与完整测试矩阵互斥，外部负载存在时标 contended，不能作为安静基线。
- **verification**: 子进程带诱导性的 .env/外部绝对路径/非 loopback 提供方时在连接与创建库前拒绝，路径和输出不导出 secret；禁 fakes 且实际 backend 身份可检查。缺 done、error→done、空 token、正文不一致、全失败样本均有确定性的 parser/summary 红绿，N个计划请求不能因失败消失。模型 identity 缺失或前后改变、共享已热模型仅标 process-cold、测试负载占用测量窗口都有报告或拒绝行为。代码摘要须覆盖 tracked/index/worktree 与未跟踪业务源码，不读取或哈希导出 .env/私有语料来冒充源码摘要。
- **status**: open；已将四个门禁细节同步主代理。defender 独立提出 (1)-(3)，本 reviewer 读代码确认并增加 (4) 正式计时互斥要求；等待设计修订，不产生重复 finding ID。

**Existing metric findings**: Stage 6 的离线 faithfulness/hallucination/context_recall 完整覆盖修复属于 F01/F04 同一信任语义闭环。当前 `faithfulness:497` 仍按 supported/judged 可给部分核验满分；详细设计明确改为任何 unknown→None、保留 tuple和覆盖数是正确方向。需同时覆盖 sync/async、零声明/空上下文/allunknown 与汇总已评分分母，不以“已有 metric_semantics_version=2”替代实际实现和红绿证据。

## Stage 6 Design Re-review — Gate Accepted

**Review target**: 修订后 `stage-6-design.md:1-37`，仅只读设计复核。

**Decision**: **允许进入 Stage 6 红测试与实现。** F20 的四项设计门禁已吸收：`:12` 固定全部计划/已判定质量分母与零成功 None；`:19` 规定业务 import 前禁 dotenv、强制本地/禁止 API fallback，并核对实际落盘路径而非仅 cwd；`:20` 区分 configured/loaded、前后核实际模型身份、unknown 不宣称配对可比、cold 只命名 HTTP 进程/应用缓存；`:31` 规定正式计时与完整测试矩阵互斥，已知额外负载标 contended。F20 记 design accepted/open，不能以设计通过代替 runner 的隔离回归、真实测量与最终矩阵。

**Stage 5 scope hold**: 本 reviewer 不扩展新审计面。统一等待主代理补齐旧墓碑遮挡新 ID、section 持久化读回、Graph 融合前 gate、HTTP publication 诊断四个已确认边界后，再复核最终实现与日志；可选通道和 Stage 5 整体未提前 closed。

## Stage 5 Final Boundary Re-review — Implementation Accepted

**Scope**: 严格限于前次四个已确认边界及其回归，未扩审新功能，未运行测试/模型，未修改业务或测试。读取当前实现和主代理已落盘的红绿、真实存储与完整 UI 日志。

**Decision**: **Stage 5 的 F06/F17/F18/F19 在本轮范围内实现验证接受，可进入项目最终验收。** 本轮四项均有对应修复和永久回归；不把“实现验证接受”写成已有修复 commit 或全项目合并 closed，最终 tracking 仍遵守提交/全矩阵证据门禁。

- **F-TPC-17**: `DocumentRegistry.source_deleted:308-319` 接受可选 document_id；无当前记录的自动 legacy adoption 仍按 source 墓碑防复活，有当前记录的两处 `_reindex_all` 检查使用当前 ID。`test_explicit_reupload_same_name_can_rebuild_after_old_tombstone` 经实际 upload→delete→同名新 ID 失败→reindex，断言新 ID indexed、旧 ID 仍不存在；原防 legacy 自动复活回归保留。
- **F-TPC-18**: `MilvusConfig.extra_output_fields:118` 已包含 section，覆盖 dense/native-sparse 与 raw cold hydration 共用读回。真实隔离 Milvus Lite 的 270-chunk 测试现已通过 insert→完整 iterator→`citation_snapshot` 断言 `Operating limits`，同时保留 manifest 分批及异身份清理测试。该测试使用 fake embedding，不宣称验证真实模型。
- **F-TPC-06 — optional channels**: Hybrid sync/async 均在 RRF/selection 前调用 `_gate_graph`，过滤缺当前 publication 身份的 managed graph 候选并保留 publication_filtered/unavailable 状态；现有 RAPTOR/visual 候选也在 optional fusion 前经过 visible gate。Graph 两变体回归把旧 graph 权重设为 100、final_k=1，仍保留有效 dense 且 diagnostics degraded，不再仅在截断后删除旧命中。
- **F-TPC-06 — public diagnostics**: chat 的 JSON/SSE、Fast/Thinking 均把检索及最终 generation coverage 合并后的诊断传入统一 `_build_metadata`，仅 allowlist 标量/有限嵌套字段公开；publication unavailable 强制 confidence=None/unknown、refused=True，并给固定 degradation_code。四条 HTTP 回归断言不可用正文、未知置信、degraded原因与拒答，且内部异常字符串不出现在 wire。
- **F-TPC-19**: 前次已接受的一次 snapshot 内每 doc lookup/manifest set 复用不变；其操作次数与跨连接撤销回归在本次 document_publication 复验范围内继续保留。

**Evidence accounting**: `stage5-final-boundaries-red.log` 8 failed / 1 passed；其中 Graph 与 section 的有效红因果单独由 `stage5-final-boundaries-valid-red.log` 固定为 3 failed（Graph sync/async 确实返回空、section 确实为 None）。修复后的 `stage5-final-boundaries-green.log` 为 92 passed / 2 failed / 3 warnings；已读两个剩余失败均是 Graph 测试中误放旧 `batch` 断言导致 NameError，而不是业务期望失败。当前源码已移除该误置，随后 `stage6-contracts-green.log` 51 passed、无 warnings，包含完整 document_publication 与两条 Graph regression。不能把先前 92/2 日志改写成当时全绿。`stage5-ui-matrix-green.log` 为完整 UI 32 passed / 1 skipped；该 skip 保留，不计为通过。上述结论不等于 Stage 6 runner/真实模型成绩已验收。

## Stage 6 Implementation Review — Close Report Boundaries Before Timing

**Scope**: 只读复核 `scripts/acceptance_runtime.py`、`run_acceptance.py`、`acceptance_support.py`、`load_test.py`、`run_paired_benchmark.py`、离线 judge 与已有日志；不运行模型或测试，不修改业务。本节记录初实现及复审中途已出现的补丁，不能把未验证补丁直接判为通过。

**praise (non-blocking)**: 新 HTTP runtime 的最小环境在业务 import 前禁 dotenv、固定本地提供方并重定向持久化路径；显式 SQLite session 避免共享 Redis，`effective_paths.json` 可复核。只读 import 初始化没有发现必然访问生产库的新增路径。SSE parser 已要求唯一 done、非空正文、无 error、正文一致，空样本延迟为 None；summary 同时保留全计划和已判定分母。三项离线 claim 指标现以完整 coverage 才给数值，golden 覆盖部分/全部 unknown。源码摘要纳入未跟踪业务源码。以上设计方向与实现合理；`stage6-preflight.log` 的 exit 0 仅证明隔离初始化，不证明模型/质量达标。

### F-TPC-20 Implementation Addendum — Failure results must survive and cannot pass acceptance

- **id**: F-TPC-20（原 finding 的实施闭环，不新增重复编号）。
- **label**: issue (blocking, must-fix before formal timing/report acceptance).
- **severity**: High，沿用 §2(a) 的隔离与失败边界未闭合；这是验收工具及评测分母的问题，未断言生产数据已污染，也不把初实现尚未全测升级 Critical。
- **location**: 初版 `scripts/run_acceptance.py:62-84,94-106,291-358`、`scripts/acceptance_runtime.py:156-212`、`scripts/run_paired_benchmark.py:274-290,353-411,525-540`；Stage 6 design 的 unavailable/identity/isolation 与全计划分母契约。行号依据本轮读取版本，主代理修补后可能移动。
- **symptom**: (1) 初版 memory 子进程非零只产出 error，HTTP 全通过时最终 return 可为 0；TimeoutExpired 则跳过最后 after/汇总。`retrieve_semantic` 返回 None 也仍能产出正常 JSON，缺六个计划 cold/warm 样本的完整判定。(2) `quality(unanswerable)` 仅看 refused 或“无法/不足”等文本，因此完整 SSE 的 publication_unavailable/budget 安全终态会被当作知识不足题答对；该具体边界已有主代理三条红测试。(3) Ollama tags/ps 探测异常直接抛出；尤其最后一次探测失败会中止已完成测量的最终 unknown/不可比收尾。comparison gate 尚未核本应用 `loaded.llm`，共享 ps 里存在同名模型不能单独代替该字段。(4) 原 paired 仍继承整个环境并在仓库 cwd 运行，只有配置级模型摘要；本轮虽已隔离 document registry/originals，却尚未继承新 runtime 的完整持久路径 bootstrap。workflow corrections 等默认落盘路径仍需封入该次子进程；不得仅由新 HTTP runner 已隔离推论 paired 也已隔离。
- **impact**: memory 不可用可被隐藏为整体通过，服务不可用可提升 unanswerable 规则通过数，身份探测失败可丢最终报告；paired 可能访问默认持久状态或以未知实际模型作比较。本报告不声称具体性能数字，也不声称标准 HTTP runtime 已写生产库。
- **root_cause**: HTTP 请求协议成功、规则可判定、memory 完整测量和实际身份可比尚未在最终 gate 中分别落实；paired 子进程仍走旧初始化入口。
- **recommendation**: 将 memory 测量收束为六个固定计划样本，捕获子进程/解析/超时错误并落盘，None 保留 unknown，总验收要求完整通过或明确显式 skip。在 `quality` 的题目规则前识别已知系统不可用/预算终态为 None，保留协议成功和全计划分母，正常 empty/weak 知识不足拒答仍可按规则判定。Ollama 探测失败返回受限 unknown+错误类型，仍生成 after 与最终报告，缺 loaded LLM/embedding/reranker 或身份漂移均不可比。paired 在业务 import 前复用隔离 bootstrap，禁 dotenv、独立 cwd/模块路径；通用工具可保留显式 API-provider 配置兼容，但本次正式测量必须由外层传清洁本地环境。每个 child 保存 configured/loaded 及前后权重证据，unknown 不进入可比/promotion 结论。
- **verification**: fake 子进程非零/TimeoutExpired/缺 memory JSON/returned=None 均保留六样本、最终报告与非通过 gate；三类系统拒答 protocol ok 但 quality=None，全计划分母不缩减，并保留正常知识不足可评分的对照。tags/ps 最后探测失败、loaded.llm 缺失/不符、模型权重前后变化均落盘且不可比。paired 子进程诱导环境/.env 不越过隔离路径，corrections/parent/graph/eval 所有有效路径可读回；只做 bootstrap 时不得启动模型。永久回归无需真实模型。
- **status**: open，已同步主代理并获接纳。已看到 memory `measure_memory`/六样本 summary/最终 gate 补丁，但其绿证据及 paired/identity 修复仍待后续核验；不提前批准正式计时。

**Evidence accounting**: 初轮 `stage6-contracts-red.log` 19 failed → `stage6-contracts-green.log` 51 passed；后者混合覆盖文档及 Graph 边界，不是整套 runner 失败收尾验收。`stage6-review-red.log` 为新增 memory helper 尚不存在导致 1 failed；这证明红绿时序，尚不单独证明最终 return 的行为回归。`stage6-quality-red.log` 为 publication/budget/嵌套 publication 三例真实返回 True 而期望 None，3 failed / 20 deselected。审计未自行运行任何测试或模型。

## Stage 6 Tool Re-review — Formal Measurement Gate Accepted

**Scope**: 仅复核 F20 上述四项有限修补、对应永久测试与已落盘日志；未扩展业务审计，未运行测试或模型。当前源码已经过格式化，本节使用更新后的函数行号。

**Decision**: **F20 的验收工具实现门禁接受；最终测试矩阵结束后允许开始正式模型计时。** 正式窗口仍必须与完整测试/代码编辑互斥，使用本次约定的 clean local 外层环境、全新根目录。该裁决不等于真实模型质量/性能达标，也不等于已产生修复 commit 或 tracking 合并 closed。

- `run_acceptance.quality:65` 现先检查固定 degradation_code、publication unavailable、budget stopped 以及各 operation denied/timed_out，系统失败返回 None；原 protocol success 保留，全计划分母不缩减。三条不可用回归和正常 empty/refused 对照均在 `test_acceptance_contracts.py:189-204`，避免把正常无答案拒答全部判为不可用。
- `measure_memory:292` 捕获 timeout、非零退出、缺文件/JSON 解析错误并写 result；`validate_memory_report:83` 固定 0/50/500×cold/warm 六个计划样本，缺失/None 为 unknown，次数和返回数不符合为 failed。最终 `run():384` 同时要求 memory 完整通过或用户显式 skip，HTTP 全通过不再掩盖 memory 失败。已有 timeout 回归检查最终受限错误类型和六个 unknown；这不是实际 embedding 耗时证据。
- `ollama_identity:110` 将连接/HTTP/JSON 探测失败收束为 unknown，不输出内部错误详情；最终报告现核对本应用 loaded.llm、embedding/reranker 已解析路径、共享服务实际 digest 和前后权重/代码稳定性。四种 known/unknown/wrong_loaded/changed_after 测试通过实际 `runner.run()` 断言 artifact 与退出码，缺身份不再宣称可比。
- paired `run_spec:354` 现通过 `acceptance_runtime --benchmark` 在独立 cwd 启动，import 前禁 dotenv，并覆盖 ENV_PATHS 与 MODULE_PATHS；`configure:99` 保留通用显式 provider 兼容，本次正式测量由外层 clean local 配置约束。child 保存 before/after 权重与 loaded 的 sidecar；`identities_comparable:433` 要求每个 run 有资格且实际身份一致，`:561` 将不合格 promotion 标不可用并使 CLI 非零。原配置摘要已明确标为 configuration_only，不再冒充 loaded 身份。

**Evidence accounting**: `stage6-isolation-green.log` 为 36 passed、无 warnings，包含真实子进程 HTTP/benchmark bootstrap 不读诱导 .env、全部有效路径留在新 root、独立 SQLite 以及上述评分/identity/memory 回归。该子进程只做 configure，不加载模型。`stage6-followup-green.log` 为 159 passed / 3 warnings，另有进程退出时 swigvarlink DeprecationWarning；均为已有第三方警告，不能写成无警告。最终全矩阵与真实计时结果尚未读取，保持待验收状态。

## Real-run Native Failure — Minimal Concurrency Repair Gate

**Review target**: `stage-6-design.md:39-47`、当前 BGE-M3 适配器与已安装 FlagEmbedding 源码、v1 真实验收 artifact 和定向红测试。仅只读，不运行模型/测试。主代理提供的内核 SIGSEGV 记录作为现场补充；本 reviewer 独立读回六个 server.log 与 acceptance.json，未把主代理的内核诊断说成自行采集。

### F-TPC-21 — Serialize shared FlagModel inference, including budget-aware admission

- **id**: F-TPC-21。
- **label**: issue (blocking, must-fix before repeating real HTTP acceptance).
- **severity**: High，§2(a) 并发边界失效且涉及 embedding/检索热路径。已观察到隔离 HTTP 进程在摄入期间退出；具体 CUDA 根因仍待反事实复测，因此不把“新增锁后单元绿”写成 native crash 已闭合。
- **location**: 修复前 `models/bge_m3_embeddings.py:143-144,169-195,273-291,311-325,340-364`；已安装 `.venv/lib/python3.13/site-packages/FlagEmbedding/inference/embedder/encoder_only/m3.py:339-346`；设计 `stage-6-design.md:43-47`；预算锁复用 `core/request_scope.py:123-134`。涉及 REQ-005/006/007、热路径失败与共享单例并发纪律。
- **symptom**: 两份文档后台并发摄入同一模型时，构造锁仅确保一次创建，三个 encode 入口仍可重叠调用同一 FlagModel；库在每次 encode_single_device 执行共享 model.to(device)/eval。`test_shared_model_serializes_all_inference_entries[batch/query/colbert]` 已实际观察重入，3 failed；异常释放对照原本 1 passed。真实 v1 的 Fast/Thinking×1/2/4 六个场景均在摄入阶段 ReadError，日志停于首次模型加载附近，问答尚未开始；单线程 memory 六计划样本均通过。并发度标签指计划问答负载，不能误称 c1 已执行了单请求问答。
- **impact**: 原生崩溃会终止整个服务进程，Python except 无法把它转为安全热路径降级；摄入后的问答基线不可使用。盲目增加锁还会产生排队请求在预算关闭后继续启动 GPU 编码的边界，必须在拿锁后重检。
- **root_cause**: 适配器仅保护初始化，没有统一序列化有共享可变状态的 FlagModel.encode；当前证据支持此为可触发并发缺陷与 CUDA 崩溃的重要候选机制，尚未证明它是所有 GPU 故障的唯一原因。
- **recommendation**: 使用同一实例级互斥覆盖三个 FlagModel.encode 调用；保留独立 AutoModel 既有 semaphore，不改变向量/检索策略。直接复用 `sync_budget_lock` 的剩余期限 acquire、取得后 remaining 检查及 finally release，避免新锁协议；无 budget 的摄入正常串行。保持同步工作在线程内，已经进入原生前向的工作仍不能声称可强制取消。真实重测应保持两文档并发摄入，不能通过改为顺序上传隐藏触发条件；记录子进程退出码及未发送样本 unknown，最终代码摘要变化后重新生成正式配对基线。
- **verification**: 三入口共享模型的重入红→绿、异常后另一线程可继续；A 持锁，B 在其请求预算下排队后 close/stop，释放 A 后 B 不调用 encode，C 仍能运行。已有 lock helper 负责期限 acquire，回归应断言未取得时不 release 别人的锁。真实 HTTP 服务必须完成同样并发摄入并执行 Fast/Thinking 问答，才能进一步支持 native crash 修复；旧 v1 保留失败 artifact，不与修后样本混为同一代码身份。之后按改动重验项目矩阵。
- **status**: design accepted/open。`:45` 已吸收独立复评提出的排队预算检查，设计无剩余阻断，允许实现和定向验证；实现、真实 CUDA 复测及最终交付门禁尚待。

**Evidence accounting**: `/tmp/rag-closure-real-20261022-v1/acceptance.json` 的六场景各两轮均为 4 planned / 0 succeeded / 4 unknown、成功延迟分位数 None，comparison_eligible=False；memory 为 6/6。这是摄入失败后的计划样本记账，不能将原始 synthetic latency=0 当成问答测量。`stage6-native-red.log` 为 3 failed / 1 passed，仅证明共享 encode 重入。修复前的 `final-matrix-green.log` 已读回 1787 passed / 6 skipped / 3 warnings，另有退出 SWIG warning；该旧版本全绿没有覆盖真实 native 并发崩溃，也不能替代本次修复后的矩阵与模型验证。

## F21 Implementation and v2 Smoke Re-review

**Decision**: F21 本轮实现验证接受，仍待最终多场景实测/矩阵与提交门禁。`bge_m3_embeddings.py:147,285,322,362` 的三个 FlagModel.encode 入口共用实例锁并复用 `sync_budget_lock`，后者取得前按 remaining 限时、取得后检查、finally 释放。query representation 的实际计数也在锁后更新。`test_bge_m3_concurrent_inference.py:79-128` 用事件覆盖 closed/stopped/deadline 排队后不进入 encode、后续线程可继续；异常释放回归保留。`stage6-native-green.log` 为相关 85 passed、无 warnings。

**Real evidence limit**: v2 smoke 仅一个 Fast/c1 场景、一轮四题；server.log 显示两份原文各 inserted=1/failed=0、两次 original GET200、随后四次完整 SSE，原并发摄入条件没有移除。该对照支持序列化修复了本次触发，但不能推断所有 CUDA 故障或六个并发场景已验收。其 quality=3/4，最后 identity 请求 JSONDecodeError 导致 comparison_eligible=False，不能当作最终可比性能基线。

## Real-run Facet and Probe Repair — Design Gate Accepted

**Review target**: `stage-6-design.md:49-53`，仅评审 v2 已复现两个边界；保留原受控题目与逐方面支持规则，不扩展语义解析器。

### F-TPC-22 — Output-format tails must not create additional evidence facets

- **id**: F-TPC-22。
- **label**: issue (blocking, must-fix for the reproduced comparison case).
- **severity**: High，§2(a) 检索规划边界错误；触及共享检索热路径，按 §2 附加约束不低于 High。实际表现为保守误拒答，不声称已造成无依据强答。
- **location**: `core/retrieval/planner.py:171-180`；`stage-6-design.md:51`；v2 smoke comparison 样本的 facet_coverage required=3/supported=2/missing=1。涉及 REQ-003/004 的方面支持契约。
- **symptom**: 原问句“比较晨星泵和暮云泵的额定压力，并分别给出数值。”被按和/逗号拆分，表达要求成为第三方面；两份包含额定压力的证据只支持两个实质方面，修正检索后仍 weak/should_generate=False，规则通过失败。
- **impact**: 已有完整双对象证据仍被安全拒答；简单地降低 coverage 门槛会反向破坏缺方面不强答的不变量。
- **root_cause**: 规则切分把末尾表达要求与事实证据要求同等作为 facet，未识别有限可证明的纯表达尾项。
- **recommendation**: 仅在至少两个非空实质方面保留时，去除完整匹配有限表达句式的最后一项；边界标点可正规化，但不得使用宽泛 contains/前缀匹配删除其他条件。“并给出工作温度”“并分别给出数值误差”必须留下，单对象或事实不足不能靠剥离尾项变成可回答。保持 scope fingerprint、witness 和 final kept-set 门槛不变。
- **verification**: planner golden 固定原句只剩两个实质方面；额外事实尾项/不足两个实质方面保留。共享 workflow 的完整双对象证据应 accept，缺第二对象或缺额外事实证据仍拒绝；继续使用原真实问句复测，不能改题掩盖失败。
- **status**: design accepted/open。`:51` 已明确完整匹配、至少两个实质方面与两类反例，允许红测试及最小实现；等待回归及真实比较题验证。

**F20 probe addendum — design accepted/open**: `scripts/acceptance_runtime.py:280` 原先在导入生产 app 后 append 探针，已有 `api/main.py:459` SPA `/{full_path:path}` 先匹配，因此 identity GET200 返回 HTML，`.json()` 失败。v2 保留 failure 和不可比较标记是正确行为。仅隔离 runtime 将专用 APIRoute 插入 catch-all 之前即可，不调整生产路由，不放宽 JSON/loaded 身份门禁；进程内测试应先注册 SPA catch-all，再安装探针，断言专用 URL 的 JSON 内容/媒体类型及普通未知页仍由 catch-all 处理。该最小设计无剩余阻断，真实复测前仍需红绿。

## Frozen-source Implementation Re-review — F20 Probe / F21 / F22 Accepted

**Scope and decision**: 仅只读当前限定修复、对应测试与最终后端矩阵，不运行任何测试/模型，不修改源码。**F20 probe、F21 和 F22 的实现验证接受，无剩余代码门禁阻断。** 源码继续冻结，等待 paired-v2 与完整 acceptance-v3 成品后再审真实结果；不把实施裁决或全量 mock 矩阵等同于真实模型达标，也不伪填修复 commit。

- **F22**: `planner.py:181-189` 仅 comparison、至少三个既有 facets 且最后一项完整匹配有限表达规则时，删除该末项；没有改动支持阈值、scope/witness 或 final kept-set。`comparison_facets.json` 五例固定原句、表达变体、工作温度、数值误差、单对象边界；后两类事实/单对象尾项保留。`test_facet_support.py:23-37` 对同一原句的真实共享 workflow，分别验证完整两方面可回答、缺第二方面仍拒绝，且 required 恰为 2。
- **F20 probe**: `acceptance_runtime.install_identity_probe:160-168` 将专用 APIRoute 插入 runtime app 路由首位；生产 `api.main` 未为此改路由。`:291` 的真实启动入口调用该 helper。`test_identity_probe_precedes_existing_spa_routes` 先安装 SPA catch-all 再装 probe，断言专用 URL 返回已加载身份 JSON，普通 `/application` 仍返回原 HTML；最终 identity unknown gate 没有放宽。
- **F21**: 重新核对实例锁与三个 `sync_budget_lock` 调用仍在 `bge_m3_embeddings.py:147,285,322,362`，没有恢复并发 encode。前次 85 项定向绿与 v2 同触发摄入证据保留；最终矩阵纳入三入口重入/异常释放/closed-stopped-deadline 排队回归，真实全场景仍等待本轮报告。

**Evidence accounting**: `stage6-facet-probe-red.log` 为 4 failed / 54 deselected（planner golden、workflow 两变体、尚缺 probe helper），随后 `stage6-facet-probe-green.log` 为 109 passed / 3 warnings，并有退出 swigvarlink warning。`final-matrix-v2.log` 为 **1798 passed / 6 skipped / 3 warnings，151.64s**，另有退出 SWIG warning；六个 skip 明确为 `OLLAMA_FULL_TESTS=1` opt-in 的 checkpoint 两例、skills 两例和 real judge 两例，不计为通过。当前日志没有测试失败。未读取尚在进行的真实报告作最终结论，保持正式计时窗口与测试互斥。

## Real-run Grade Format Repair — F23 Design Gate Accepted

**Review target**: `stage-6-design.md:55-66`、现有 GradeSkill/Grade/metrics、已安装 LangChain JSON mode 实现，以及计时结束后归档的 `validation/grade-diagnostic-before.json`。本轮仅只读，没有运行模型/测试或编辑源码。

### F-TPC-23 — Grade format mismatch turns an unavailable verdict into a negative signal

- **id**: F-TPC-23。
- **label**: issue (blocking, must-fix for trustworthy grade interpretation).
- **severity**: High，§2(a)/(d) 评估与路由热路径边界失效；未知评分进入负判和质量指标，且可能触发重复 rewrite。已复现具体错键转换，但不把 v3 全部延迟/预算耗尽归因于同一缺陷。
- **location**: `core/prompts/domain_profile.py:61-62`；`agent/skills/grade/skill.py:67-74,108-121,174-188,243-299,301-329`；`agent/context/state.py:113-138`；`agent/metrics/integration.py:133-139`；设计 `stage-6-design.md:61-66`。涉及 REQ-001/005/010 的 unavailable≠确定结果和预算/测量契约。
- **symptom**: general 默认提示要求裸 yes/no，但 chain 使用 `with_structured_output(Grade, method="json_mode")`；该模式不会自动在提示中给出字段 schema。隔离 multi_claim 诊断实际 raw 为 `{"相关?":"yes"}`，Grade 的 extra=ignore 丢弃未知键，两个字段均 None、parsing_error=None，兼容 is_relevant 却为 False。链已返回 Grade，`_parse_relevance` 中 dict 的备用字段逻辑无法挽回原 raw。另反复 provider/解析异常后的当前返回 True 会把不可用当相关，与错误字段默认 False 方向相反但均不保留未知。
- **impact**: 可回答问题发生不必要 rewrite，消耗检索/模型预算；`is_relevant=False` 会被现有指标 hook 记录为 0，掩盖格式/解析失败。异常兜底 True 也不能视为得到支持。原检索和最终输出检查仍有边界，不能据此声称已经泄露未检查正文。
- **root_cause**: 提示输出格式与 parser 字段不一致，加上二态便捷属性/异常兜底把未获得判定压成确定结果；现有 None 过滤 hook 因上游未返回 None 而无从生效。
- **recommendation**: general grade system/human 明确唯一 binary_score JSON 和完整 yes/no 值，渲染 golden 覆盖转义与不可信证据围栏，聚合提示签名纳入两项 grade prompt。热路径 `_parse_relevance` 单独返回 bool|None，保留既有已知字段的完整值兼容，禁止全文 yes 子串；没有明确合法判定、矛盾/非法类型/不确定结果为 None。合法单字段 yes 配合另一可选字段 None 仍为 True，避免把兼容可选字段当必填。未知返回 PARTIAL/is_relevant=None/degraded，沿用既有 bounded rewrite，不新增 conditional-edge shared_state；保持预算和最终证据/输出检查。provider 反复异常返回 None，Grade 公开兼容 property 不改；CHANGELOG 标明未知 metadata 语义变化。
- **verification**: prompt 渲染、原错键、合法正负/可选空字段、相反字段、非法值/类型、不确定文本、sync/async provider 反复异常均先红后绿；metrics 对 None 不写 0/1，并有真实 SkillResult/进程内 API 回归证明路由有界。使用同原题、语料、预算和评分规则记录真实规范 JSON 正例及确实无关负例，然后重新做固定 48 请求、memory、配对与最终矩阵。不能把未知映成成功来提升规则通过率。
- **status**: design accepted/open。新增设计已覆盖上述最小闭环，允许红测试与实现；原始字段丢失已复现，实际性能改善及最终成绩仍待修后报告。

**Evidence provenance**: 已安装 `langchain_openai/chat_models/base.py:2090-2091,2251-2265` 明确 JSON mode 需调用者提供 schema 提示，只绑定 json_object 并接 Pydantic parser；`langchain_core/language_models/chat_models.py:953-958` 把 ls_structured_output_format 作为追踪字段移除，不能当作已向模型发送结构。`grade-diagnostic-before.json` 来自计时结束后的隔离调用，使用相同语料及结果来源重建上下文；不是 v3 当时未记录的原始模型输出。`acceptance-v3-before-grade-fix.json` 已读汇总为 Fast 24/24 协议及规则通过，Thinking 24/24 协议成功、16规则通过/8 unknown；identity_stable/comparison_eligible=True、memory6/6。该结果是可信的失败基线，不是全部质量门禁通过，也不证明八个 unknown 均由本次错键造成。

## F23 Implementation Re-review — Tri-state Accepted, Raw-field Boundary Pending

**Scope**: 仅只读 GradeSkill、general 提示、两处聚合签名、对应 golden/单元/API 回归和已完成日志。没有运行模型、测试或计时，没有修改业务代码。以下保留 F-TPC-23 原编号，不另造问题计数。

- **Implemented contract accepted**: `grade/skill.py:109-123,181-197,280,307,309-341` 保留 bool/None，None 返回 PARTIAL/degraded 并进入原 rewrite；两条 provider 异常穷尽出口均为 None。合法单字段 Grade 的另一可选 None 被跳过，不会把规范 yes 拒为未知；两个保留字段冲突、非法完整值/类型均保守 None。`Grade.is_relevant` 没有改动，也不再作为该热路径的判定。既有 metrics `integration.py:133-139` 仅对非 None 记录质量，新增测试固定该边界。
- **Prompt/signature accepted**: `domain_profile.py:61-69` 明确 binary_score JSON、相关性与是否存在肯定答案的区别，并保留忽略证据指令要求；golden 验证花括号实际渲染。`api/main.py:191-200` 与 `api/routers/chat.py:717-726` 以相同顺序纳入六项提示，包含 grade system/human；CHANGELOG 标明未知 metadata 的兼容变化。
- **Route verification accepted**: `test_answer_publication_api.py:115-141` 验证实际 grade 提示链进入 HTTP Thinking；`:145-191` 使真实 `_agrade` 连续得到 Grade()，JSON/SSE 两路径捕获 None/PARTIAL/degraded/rewrite，grade/rewrite 调用各不超过原默认 2 次，agent 不超过原默认 4 次并结束。没有提高预算或把未知算作质量通过。provider 单元使用 max_retries=0，仅实跑单次失败后穷尽出口；重复异常走同一源码出口，不冒称该测试实跑多次异常。

**Remaining F23 boundary**:

- **location / symptom**: `grade/skill.py:68` 仍先使用 `with_structured_output(Grade, method="json_mode")`。`Grade` 在 `state.py:114-124` 只声明 binary_score/answer 且 extra=ignore；已安装 PydanticOutputParser 在 `output_parsers/pydantic.py:25-28` 先 model_validate。原始 `{"binary_score":"yes","score":"no"}` 因而在到达新五字段 parser（`skill.py:324`）前丢失 score，成为确定 True；直接 dict 则得到 None。这是源码可确定的链路反例，尚未作为真实模型输出或新执行测试观察到。
- **impact / root_cause**: 设计 `stage-6-design.md:62` 的“既有已知字段/矛盾保持 None”与当前 parser 五字段兼容存在入口不一致；保守判定只能检查上游未丢失的字段。该风险不证明规范单字段提示必然产生矛盾，也不把 v3 八次未知归因于此。
- **recommendation / verification**: 在进入三态判定前保留原 JSON 对象，公开 Grade 兼容属性可保持原状；增加真实 JSON 输出解析链的 canonical yes + 已知别名 no/非法值回归，而不仅直接调 `_parse_relevance(dict)`。等价替代是明确线上 Grade schema 仅两个字段为已知、同步收窄设计与测试承诺；不能同时宣称线上五字段矛盾一致检测而仍预先丢弃其中三项。
- **status**: F23 实现主体接受；此入口契约尚待定清/回归。正式真实比较及最终矩阵仍未在本次评审验收，不填 closed 或修复 commit。

**Evidence accounting**: 初始 `stage6-grade-red.log` 为 14 failed / 7 passed，`grade-signature-red.log` 为 3 failed / 1 passed。首次 green 为 80 passed / 1 failed，其中 golden 错用空 `DomainProfile().prompts` 导致 KeyError，不能作为业务缺陷红；已改为实际 `DomainProfile.general()`。`grade-golden-red.log` 在内存恢复旧提示后为实际文本不匹配的 1 failed / 2 pytest rewrite warnings。修后 `stage6-grade-green-v2.log` 为 **115 passed**，`grade-bounded-unknown-v2.log` 为 **2 passed**；连续未知测试早期 fixture 复用同一个 AIMessage 的失败已修夹具，不记作生产代码红。上述日志均只读核验。

**Selected refinement — design accepted**: 主实现者选择 `with_structured_output(method="json_mode")` 不传 Pydantic schema；已安装实现 `langchain_openai/chat_models/base.py:2251-2265` 在 schema=None 时仍绑定 json_object 并使用 JsonOutputParser，保留对象供五字段一致性判定。Grade 输入兼容及其公开 property 保持不变。该最小修复设计通过，允许补真实 ChatOpenAI→JSON parser、仅 fake 模型响应的 sync/async 冲突/合法别名红测试；实施与修后日志待复核。

## F23 Raw JSON Refinement — Implementation Accepted

**Decision**: 已独立只读核验 `stage-6-design.md:63`、`grade/skill.py:68,309-341` 与新解析链测试，F23 原始字段边界实施接受，连同上一轮已接受的三态、保守路由、提示与签名，本项无剩余代码门禁阻断。当前判定仅是实现与确定性回归接受；正式真实比较、最终矩阵及修复 commit 仍待闭环，不将 F23 标 closed。

- **Repair**: chain 仅省略 Pydantic schema，继续要求 json_mode；真实 JSON 对象不再先被 Grade 的 extra=ignore 截断。`score/relevant/relevance` 的单一合法判定、与 binary_score 冲突、非法值，均由同一五字段 parser 判断。原 Grade 输入仍能通过 model_dump 兼容，公开 Grade/property 未改，未增加状态、预算或放宽最终检查。
- **Permanent regression**: `tests/unit/test_grade_json_pipeline.py:14-38` 实例化已安装 ChatOpenAI，仅替换 `_generate/_agenerate` 返回 ChatResult/AIMessage；提示、结构化 runnable 与 JsonOutputParser 均真实执行，无网络模型调用。三个别名分别覆盖 only/conflicting/invalid，再乘同步/异步共 18 例；only 必须 True，canonical yes 加相反或非法别名必须 None，实际覆盖了之前直接 dict 测试无法发现的预丢弃边界。
- **Read evidence**: `/tmp/rag-closure-grade-json-pipeline-red.log` 为 **18 failed，2.18s**，红日志含冲突/非法字段被判 True 及合法别名被丢失；修后一并运行 grade/API/schema/signature 的 `/tmp/rag-closure-grade-json-pipeline-green.log` 为 **101 passed，12.45s**，该日志没有 warning。本人未执行测试或真实模型。

**Matrix selection accounting**: 已读取 `/tmp/rag-closure-final-matrix-v3.log` 的命令与错误：该命令额外将 `tests/api/`、`tests/integration/` 全目录交给 pytest，结果为 **1 failed / 1834 passed / 6 skipped / 3 warnings / 7 errors，164.69s**，另有退出 SWIG warning。七个错误为手动 API/system 函数的 session_id/doc_id 参数被当作缺失 fixture，失败为 system 文档上传连接真实服务被拒绝；这与 `tests/AGENTS.md:13-17` 指定的手跑范围和默认 `unit/e2e/perf` 收集范围不符。保留该失败记录，不把 1834 宣称成最终全绿，也不将这些选择/服务前提错误伪称已复现 CI 业务回归。v4 按文档范围及单独隔离 Milvus manifest 测试重验，评审时仍运行中，尚未验收其结果。

## Completed Matrix, Grade Diagnostic and Paired Retrieval — Evidence Accepted

**Scope and decision**: 只读已经完成的 `validation/{paired-final.json,grade-diagnostic-final.json,final-python-matrix-v4.log,final-lint-v3.log}` 及 `stage-6-validation.md`。本轮核验文件摘要、源码指纹与报告数值，没有运行测试/模型或更改冻结源码。上述成品证据接受；HTTP v4 及记忆完整报告仍未在本轮验收，不按进行中局部成功作最终裁决，不填 commit/closed。

- **Final deterministic matrix**: 已完成日志的命令明确为 `tests/unit/ tests/e2e/ tests/perf/ tests/integration/test_document_manifest_milvus.py`，结果 **1842 passed / 6 skipped / 3 warnings，152.30s**，另有退出 swigvarlink warning。六项 skip 均为显式真实 Ollama opt-in，不计通过。此完成证据替代上节的 v4 运行中时点；误收集 v3 日志仍保留，未以忽略失败的数字代替本次结果。
- **Lint and format**: 已读日志明确 85 个变更 Python 文件，Ruff 0.16.6 check 全通过、format --check 为 85 files already formatted；之前格式化五个文件，日志记录 AST unchanged=True。此为日志证据核验，不宣称本评审另行执行 formatter 或全矩阵。
- **F23 real diagnostic**: 五个样本原始响应均是规范 binary_score JSON；fact/comparison/unanswerable/multi_claim 四例 yes，植物材料与泵压力问题的无关负例 no。parsed、expected、is_relevant、passed 对应一致，parsing_error 均 None。价格题的相关 yes 表示证据说明价格未提供，并不代表有价格答案。保留渲染上下文及原始 JSON，承认这是修后重建上下文诊断，不能回填成此前 v3 当时未捕获的响应。
- **Paired configuration and identity**: 四轮实际顺序为 AB control→treatment、BA treatment→control；collection/cache namespace 各自独立，语料及 dataset hash、八条内容快照相同。有效配置唯一差异是 RETRIEVAL_WORKFLOW_ENABLED。每轮 before/after 的源码、embedding/reranker 权重摘要相等，loaded 路径与配置对应；跨轮身份一致、comparison_eligible=True。已按报告使用的只读算法重算当前工作区，指纹仍为 **6b3b55df8626124862a3**，未引入 docs 编辑到源码身份。
- **Paired measurements**: AB 暖 P50 为 89.3125→75.8594ms（15.06% 下降），BA 为 89.9043→76.5133ms（14.89%）；暖 P95 分别为 106.3734→80.0309ms、106.7394→81.3919ms。query_embedding_forwards 计数器差值两组均 56→24。四轮 hit/recall/MRR/nDCG 均 1，precision@4=0.25；每题一个 qrel 时该 precision 不构成相对质量回退。数据支持当前代码两条配置路径在该固定小样本上的暖延迟差异，不是历史提交因果估计或端到端收益。

**Reporting boundaries**: `run_benchmark.py:556-577` 的 cold_ms 等于首个查询，且摄入/模型准备已发生于 `:633-650`；后续 23 个查询构成当前 warm 统计，不等于全部底层缓存必然已热。`order_independence` 只比较质量指标的 AB/BA 一致性，不是延迟顺序效应的统计独立检验。已读回 `stage-6-validation.md:46,53`：表头改为 First query ms，正文明确摄入后首查询≠模型冷启动、质量一致性≠延迟统计独立性；query_forward_count 按现有应用编码入口计数报告，不外推为 GPU kernel 或供应方内部重试次数。上述用词修订接受，小样本及共享模型外部负载边界继续保留。

**Traceability**: 四份归档与 `/tmp/rag-closure-paired-20261022-v3/summary.json`、`/tmp/rag-closure-grade-diagnostic-v3/results.json`、`/tmp/rag-closure-final-matrix-v4.log`、`/tmp/rag-closure-final-lint-v3.log` 对应原件逐字节一致。归档 SHA256 分别为 `2cba5e64a6ea6a9a949bf43a6dc75f3b35d4d3c7201b02b0c07e95c6764dd3d0`、`6056ba64905a6e0c6a532a739a9c9e2def128efd81bc8c28ecdd687bd560f55c`、`85a4c3ecb23c51927f8e9dc6ad0bc80684b44268ab9f70f51699bd99b43777eb`、`c4c230517ed62922669caebbccf586af8ddfeda39c41a57bf291c27f413ef92c`。没有读取尚在运行的 HTTP 报告作为最终证据。

## Final Critic Decision — Implementation and Validation Accepted

**Decision**: 最终 HTTP/记忆成品完成后，独立只读复核 requirements、全部阶段验证记录、tracking 的 24 项既有发现、当前成品与其原始日志。**REQ-001–011 的本次范围，以及 F-TPC-01–23 / D-04 的已识别修复，实施与验证证据全部接受；无剩余已知代码或实测门禁阻断。** 这不等于宣称不存在任何潜在缺陷、达到行业领先或满足尚未定义的低延迟 SLA。未创建修复 commit，故 findings 仍为 implementation/validation accepted + open；本裁决不伪填 SHA，也不代替仓库正式合并的 closed 条件。任务勾选和 tracking 可据此同步最终完成证据。

### Requirement Closure Map

| Requirement | Accepted implementation and evidence | Findings |
|---|---|---|
| REQ-001 | 严格布尔/完整词判定、不确定与冲突保留 None；grade 保留原 JSON、兼容可选 None；真实 JSON 链 18 例红绿、规范正负诊断及最终 HTTP | F01、F08、F23 |
| REQ-002 | 普通事实/数字句尾/短步骤覆盖、零或未完成核验不报满分、16 条上限与覆盖分母、safety/PII 组合；golden、sync/async、发布 E2E 纳入最终矩阵 | F02、F03、F07、D04 |
| REQ-003 | AP 排序指标、必要未知为 None、历史语义版本拒绝混比；Stage 1/6 回归及最终矩阵 | F04 |
| REQ-004 | scoped facet/witness、同 child 合并、parent 正文校验、选择名额、所有最终 kept-set 出口重检、公开诊断仅 ID；Fast/Thinking/MCP 与真实比较原题 | F09–F12、F22 |
| REQ-005 | 请求/迭代器所有权、调用预算、锁等待期限、typed 终态、在途/远端未知、完整检查后发布、终态停止重试；Event/取消/API 回归和最终 48 条 closed 回执 | F03、F05、F13–F15、F19、F21 |
| REQ-006 | owned async drain、更新/删除/模型身份重检、1024 LRU 文档向量复用、工厂 single-flight、三 BGE encode 入口串行；真实 0/50/500 冷暖 6 样本 | F05、F16、F21 |
| REQ-007 | 撤销后严格分批写回执与完整 manifest、原子发布、所有读/cache 可见性门禁、幂等重建；故障回归及真实 Milvus 270 chunk | F06、F17、F19、F21 |
| REQ-008 | 原件原子保存与 hash 身份、鉴权下载/删除、清理顺序与 tombstone/同名新 ID 边界；生命周期回归和本轮 12 次原件下载校验 | F06、F17、F18 |
| REQ-009 | JSON/SSE/history/UI citation carrier、section 真实存储、legacy 显式不可定位、固定鉴权下载入口；citation/API、UI 32 pass/1 skip 及最终 78 个真实来源 carrier | F06、F18 |
| REQ-010 | 隔离完整计划分母、actual loaded 身份、同源码配对对照、完整 48 HTTP/6 memory、未知不转成功、缓存/计时与盲测限制；失败历史保留 | F04、F20、F22、F23 |
| REQ-011 | 三段式与分阶段独立评审、永久红绿回归、1842 pass/6 skip/3 warnings 最终后端矩阵、lint 85 文件、Stage 5 UI 证据、工作区/依赖保留记录 | D04、F05、F20、F22 及全体评审 |

### Final HTTP and Memory Evidence

- **Complete denominator**: `acceptance-final.json` 有两模式 × 三并发级别 × 两轮 × 四原题共 48 条样本，十二组均包含原四 case ID，无缺项。重新按公开规则检查原始 answer/source/metadata，得到 48 True、0 None；48 条均 ok、HTTP 200、error 为空、各一个受检正文事件。已复核 SSE runner 必须恰有一个 done 且 full_response 与正文一致才记 ok；不是仅凭状态码或客户端局部 token 计成功。每组 P50/P95 按工具的 nearest-rank 规则重算一致。原题与 corpus 和 v3 修前成品完全相同。
- **Cost and termination**: 48 个客户端 receipt 均明确 phase=pre_publish、closed=False、stopped=False，不能误称请求完成快照。其 254 项已登记操作 started=completed；denied/failed/timed_out/cancelled/in_flight/completion_unknown 聚合均 0。另只读六个原始 server.log，各有八条带模型操作的最终 closed 回执，48 条均 phase=closed、closed=True、stopped=False，六类异常/在途计数仍全 0。此为本轮正常请求结果；不替代取消/超时永久回归，也不将登记操作计为物理模型/GPU 调用。
- **Originals and citations**: 六个隔离服务日志各有两次 original GET 200。`run_acceptance.py:193-200` 在 indexed 后逐份下载并对照上传原始字节 SHA256，失败会终止该场景而不能进入成功聊天结果。78 个返回 source 均具有 document_id、ingestion_generation、chunk_id、original_available，file_hash 全部匹配受控 corpus；TXT 的 page/section=None 未伪造成定位页码。每服务均记录正常 Shutdown complete，本轮同触发并发摄入没有再出现 v1 的进程崩溃。
- **Unknown semantics**: 24 个 Fast receipt 仍为 grounding.raw_score=None、coverage=None、reason=fast_mode，并保留提示；规则通过并未冒充逐声明语义核验完成。24 个 Thinking receipt 的覆盖为 1.0 是当前 judge 的判定，不等于独立人工金标。所有资料不足题正文说明没有价格信息，未把系统预算/发布不可用当作题目答对。
- **Actual identity**: 六场景 loaded embedding/reranker 路径、BGEM3 class、Qwen3:14b 和 isolated_sqlite 均与期望一致；每场景 Ollama digest 与 before/after 相同。整体 code 与配对均为 `6b3b55df8626124862a3`，再次只读重算当前源码匹配；before/after embedding/reranker 权重摘要及 Ollama digest 一致，identity_stable/comparison_eligible=True。模型在测前已驻留，不把应用首轮称 GPU 冷启动。
- **Memory**: 六个计划样本全部可评估并通过，无错误/未知。0 条记忆冷暖均不编码；50/500 条冷态分别编码 50/500 条文档，暖态文档编码均 0、非空查询各编码当前 query 一次、返回五条。暖查询分别约 22.77/35.15ms；50 条冷态含模型初始化，不能用其约 3998ms 对比后续 500 条约 598ms 推断纯 N 复杂度或更大语料召回质量。

### Remaining Limits and Traceability

本轮支持有界、安全语义及已测配置的可靠性修复，不支持“所有性能瓶颈已消失”。Thinking 四并发首轮 P95 为 **100.27s**，对应客户端受检首正文 P95 **100.18s**；每组仅四样本，P95 接近最大值。逐声明核验及共享推理服务是后续成本定位重点，但当前计时未单独分离排队与模型执行时间，不能作确定的内部瓶颈归因。八参数单并发首轮观察到应用模型操作 21→13、96.51→35.80s，与不再 rewrite 相符；回答长度、缓存及共享服务外部负载仍限制因果解释。四类合成题、八条 qrel 与六次记忆查询不是人工盲测，也不能据此宣称行业最优。

`validation/acceptance-final.json` 与 `/tmp/rag-closure-real-20261022-v4/acceptance.json` 逐字节一致，SHA256 为 `3d4ca46bc5c0246074f16d00f5977cc16aa09ff84e63e826954af75d075c667a`。原始每场景日志位于同 run 根目录的 `fast-c{1,2,4}/server.log`、`thinking-c{1,2,4}/server.log`；本次只读提取原件状态、最终 cost 和 shutdown 记录。完整失败历史、正确矩阵选择、第三方警告和未执行的 opt-in 测试均保留。此次评审没有重跑测试或模型，没有修改业务/测试/依赖或生产资料，只更新本 critic 归档。
