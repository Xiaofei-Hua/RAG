# Defender Review

## Scope and Status

评审日期：2026-10-22。评审对象为本 spec 的 requirements/design/tasks，以及 `review/critic.md` 的 F-TPC-01 至 F-TPC-06。先独立审查，再核验正式批评报告；代码行号指本次设计评审时的工作区快照。本文不表示实现、测试或提交已经完成。

初始设计结论：Stage 1 已补齐实施前设计门禁，可以进入红测试与实现。初始六项 High 均接受，F-TPC-01 至 04 的设计修订已吸收，F-TPC-05/06 仅阻塞对应未来阶段的实现批准。后续实现发现 F-TPC-07/08 与 Stage 2 独立复评见文末；所有发现保持 open，设计接受不等于实现闭环或合并批准。

## Adjudication Matrix

| Finding ID | Severity | Decision | Evidence and Resolution | Design Reference |
|---|---|---|---|---|
| F-TPC-01 | High | accepted | `agent/eval/judge.py:503,525,677` 使用 Python truthiness；旧公共解析器第 144–147 行仍接受数值，单纯复用不能满足严格字段契约。 | `design.md:11,21`；字段存在但无效时必须保持 unknown。 |
| F-TPC-02 | High | accepted | 零声明返回满分且 GenerateSkill 采信；明确 `faithfulness=None,total=judged=unknown=0,coverage=None,degraded=True`，正常与不可用路径使用同一候选集合。 | `design.md:13,19`；对应独立预审 D-01。 |
| F-TPC-03 | High | accepted | 扩展普通事实会放大现有 gather；16 条、异步并发 2 的限制须与候选扩展一起实现，超限保留在 total/unknown。 | `design.md:20,30`；对应独立预审 D-02。 |
| F-TPC-04 | High | accepted | 旧摘要无指标语义版本，现有 compare 无法区别旧/新 AP；新版本 2、缺版本历史为 1，跨版本不可比。 | `design.md:15,22,65`；对应独立预审 D-03。 |
| F-TPC-05 | High | accepted | 当前会话锁覆盖 coroutine 生命周期；未来线程卸载若只取消 await，worker 可在锁释放后继续 after-hook 写入。不是已证明当前同步路径存在此竞态。 | `design.md:30,36,50` 为总纲；Stage 4 实施前必须补取消/收尾所有权。 |
| F-TPC-06 | High | accepted | `documents/milvus_db.py:655,677-678` 可短 zip 并按输入长度计成功；第 691–704 行允许已成功批次留存，单改返回值成功条件不足。 | `design.md:40-42` 为总纲；Stage 5 实施前补实际计数、发布可见性和恢复协议。 |

## Finding Reasoning

### F-TPC-01 — Explicit verdict parsing

- 步骤 1 核验：三个消费点直接对字段调用 bool；旧 `_parse_bool_answer` 在 `agent/eval/judge.py:139-147` 按多个键扫描，并允许数值阈值和递归字符串。`supported="false"` 被直接分支解释为 True；只接上旧解析器也不能得到严格类型语义。
- 步骤 2 触发：模型返回合法 JSON 但字段为字符串、null、数字或容器即可触发。对于 `{"supported":null,"answer":true}`，目标字段无效后扫描旁支键会伪造已判定；外层不会恢复原始 unknown。
- 步骤 3 成本：一个字段值解析契约加三个消费点的回归，成本有限；错误的支持结论会同时污染在线和离线指标，High 合理。
- 步骤 4 范围：REQ-001，Stage 1 必须完成。无需扩大为全部模型结构化输出重写。
- 步骤 5 替代：接受严格 bool/明确真假字符串；目标字段存在但无效时直接 unknown，不用自由文本或其他键覆盖。自由文本完整判定词及说明仍是允许的兼容退路，不必强制所有历史模型仅输出 JSON。保留 rationale 和不可信数据定界。
- 决策：accepted；最新设计已采纳严格类型与词边界，字段优先级属于其实现验收条件。必须覆盖 `_entail`、`_aentail`、`_is_context_relevant`，不能以其中一个通过代表三个均安全。

### F-TPC-02 — Zero-verification contract

- 步骤 1 核验：`agent/guardrails/grounding_guardrail.py:130-138` 与 `211-217` 当前零硬声明返回 `faithfulness=1.0,total=0`；`GroundingResult` 第 46–49 行由此产生 `coverage=1.0,degraded=False`。
- 步骤 2 触发：普通中英文事实或去编号后的步骤可不满足旧关键词启发式；`agent/skills/generate/skill.py:329-343` 不另查 total，故会采信这个分数。外层复用 assessment 并不会补一次核验。
- 步骤 3 成本：在现有结果结构内统一未知 tuple 并补 sync/async/发布边界断言，成本有限；属于热路径可信度 High。
- 步骤 4 范围：REQ-002，Stage 1 必须完成。
- 步骤 5 替代：沿用现有 None 与 degraded 契约，不另引入本阶段未定义的 not-applicable 状态。最新设计已采纳。critic 对 `_unavailable` 候选分母的要求成立：扩大正常路径的候选后，异常路径不能继续只数旧 hard claims。Fast 模式原有 `fast_mode` 原因仍应保留。
- 决策：accepted；仅设计修订已确认，实现与永久回归待验证。

### F-TPC-03 — Immediate bounded verification

- 步骤 1 核验：`grounding_guardrail.py:223-226` 当前对全部硬声明 fan-out；扩大候选声明而不设限，会把已知的有限领域启发式转成更高模型调用量。
- 步骤 2 触发：长答案中超过 16 个可核验事实即可触发；本判断不依赖声称真实模型已发生 OOM 或测得具体 p95。
- 步骤 3 成本：Stage 1 增加固定保守上限及可测试并发限制，远小于立即实现完整请求预算系统；热路径扩张必须保留 High 门禁。
- 步骤 4 范围：REQ-002 与 REQ-005 的直接交界；最小上限属于 Stage 1，跨检索/生成/核验总预算属于 Stage 3。
- 步骤 5 替代：先设每回答 16 条、并发 2，再以 total/unknown 明示未核验部分，足以避免本阶段新增无界 fan-out；不宣称已完成端到端性能优化。最新设计已采纳。
- 决策：accepted；Stage 1 需用 Event/并发计数验证，不使用 sleep 或真实模型。构造参数可测不应允许绕过最高 16/2 的设计限制；非法参数处理须确定且有回归。请求总预算、deadline、跨请求容量在 Stage 3 另审，不前置为本阶段架构重写。

### F-TPC-04 — Baseline semantic identity

- 步骤 1 核验：`agent/eval/types.py:122-163` 当前摘要没有语义版本；`agent/eval/history.py:349-364` 只比较数据集、case、judge 模式与 metric coverage。
- 步骤 2 触发：旧/新运行使用相同 case 与 coverage，AP 公式变化仍可被当作质量提升或退化；写 CHANGELOG 不能约束程序比较。
- 步骤 3 成本：摘要新增兼容字段、统一历史解码、比较前拒绝跨版本并补测试，成本有限。
- 步骤 4 范围：REQ-003，Stage 1 必须完成；不是等待 Stage 6 才处理的验收增强。
- 步骤 5 替代：旧历史保留原样，读取时标记版本 1，新运行写版本 2，跨版本报告不可比；不伪造迁移成绩。最新设计已采纳。
- 决策：accepted；须覆盖 history 与 CLI 显式基线两个导入入口。未知或非法版本不能冒充当前语义；有 qrels 的确定性指标不应因修正 judge AP 而被无意改写。旧摘要保留可读，不需破坏性迁移历史成绩。

### F-TPC-05 — Cancellation and worker ownership

- 步骤 1 核验：`agent/harness/lifecycle.py:173-192,194-205` 的 hook 是同步顺序调用；`orchestrator.py:632-667` 在 skill 执行前后调用；第 1089–1095 与 1127–1140 行的会话锁由 async 调用生命周期持有。当前同步 hook 没有新增后台 worker，不能把未来风险写成已复现当前竞态。
- 步骤 2 触发：按 Stage 4 总纲把有写入副作用的 after-hook 放在线程执行，若请求 A 取消导致 await 返回和会话锁释放，而线程仍执行，B 可在相同 thread_id 启动时与 A 的后续写入重叠。仅捕获 CancelledError 或传播 contextvars 不证明这个场景不可达。
- 步骤 3 成本：热路径内存写入、会话归属与安全发布顺序受到影响；在引入线程前定义所有权比事后补偿低成本，High 作为未来阶段门禁合理。尚无证据声称当前用户数据已串扰。
- 步骤 4 范围：REQ-005/006/011，属于 Stage 4 与 Stage 3 取消约束的衔接，不阻塞没有 hook 卸载的 Stage 1。
- 步骤 5 替代：可只卸载隔离的计算/读取，再由持有请求所有权的一侧发布状态；也可定义已启动 worker 的收尾和恢复协议。两者都需证明取消后没有向后继请求共享对象写入、没有未检查内容持久化。这里不规定必须引入任务队列或外部服务，也不把“等待线程”当作已实现的有界取消。
- 决策：accepted；总纲不足以选择并验证等价替代，Stage 4 详细设计和 Event 驱动取消测试通过前不批准该阶段实现。

### F-TPC-06 — Complete indexing and visibility

- 步骤 1 核验：`documents/milvus_db.py:655` 将输入与 embeddings 做 zip，第 677 行忽略 insert 返回、第 678 行按原 batch 长度加计数；第 691–704 行失败后继续并返回累积结果。这足以支持短 embedding 可伪装完整，以及前批成功后后批失败仍留数据的事实。
- 步骤 2 触发：输入两个片段、embedding 仅返回一个且不抛错时，当前代码组装一行却累计两条成功；多批次中后批失败则会保留先前写入。底层 search 的 `filter_expr`（第 740–747 行）本身不能证明它自动排除未发布文档；对应发布约束必须在实现中显式建立。
- 步骤 3 成本：完整索引是后续可检索、引用和恢复的前提；只看 inserted==total 的表层修复仍会错误宣称完成。合理 High，计数修正成本有限，跨存储可见性与恢复需单独详细设计。
- 步骤 4 范围：REQ-007/008/009，Stage 5 必须完成，不要求 Stage 1 为未来上传事务引入新设施。
- 步骤 5 替代：实际写入数可由可信返回或稳定片段身份校验取得，不能规定不存在的底层返回语义；发布隔离可用本地 generation/staging 或有证明的等价补偿协议。无须强制分布式事务，但必须说明并发读取、补偿失败和进程重启后的残留如何处置，并保留可恢复原件和 document id。
- 决策：accepted；Stage 5 在详细计数、发布/恢复协议与原件访问 STRIDE 复评前不批准实现。当前审查不宣称已通过安全接口审计。

## Deferred Stage Gates

以下不是范围外问题，也不阻塞满足上表条件后的 Stage 1；它们仍在本目标内，必须在对应阶段详细设计和复评后实施。

| Stage | Required Before Implementation |
|---|---|
| 2 | 明确方面支持身份与逐方面评分规则；过滤、父段展开、token kept-set 后如何重评；新增 shared_state 键的唯一写者、请求重置与兼容语义。 |
| 3 | 定义预算额度、计数单位、deadline、取消与同步线程残留行为；进度 SSE 与首个已检查正文时延必须分开。 |
| 4 | F-TPC-05；明确向量缓存持久化/内存边界、模型身份和失效、容量/single-flight、hook 卸载顺序、取消后的写入行为与测试隔离。 |
| 5 | F-TPC-06；明确原件与索引状态机、失败补偿、幂等恢复及删除顺序；下载鉴权、服务端路径约束、主动内容隔离与 UI 凭据处理必须复评。 |
| 6 | 明确代码/语料/模型身份和结果格式；真实运行与模拟结果严格标注，受控用例不能充当人工业务盲测。区分 case 产生数值的覆盖率与每个声明均完成判断的覆盖率，不能由前者推断后者。 |

## Scope and Counterarguments

本次六项发现均属于已确认目标，无 acknowledged-out-of-scope 项，也不虚构 backlog issue。分阶段延后表示尚待该阶段门禁，不表示放弃修复。

- 不需要将 Stage 4/5 的未完成设计作为阻止 Stage 1 红测试的理由；它们不参与本阶段的数据流或线程改动。但包含相关实现的交付必须满足各自闭环门禁。
- 不要求在 Stage 1 采用完整原子事实抽取器、外部 judge 或新模型；保守候选、未知语义与有界核验先解决已复现误报。后续质量必须用校准和运行证据支撑。
- 本地单机部署允许本地缓存、可恢复发布和分阶段迁移；不能仅凭顶尖项目采用分布式设施就将其列为必要依赖。等价实现仍须满足隔离、完整性与可恢复性测试。

## Validation Evidence

辩护者未运行模型或测试、未修改业务与测试。初始只读核验 `/tmp/rag-closure-stage1-baseline.log` 末尾为 `132 passed in 7.04s`；这是修复前基线。后续红绿日志见文末；当前没有本阶段修复 commit，任何 High 项均不得标记 closed。

## Limits

- 固定核验上限约束调用量，不证明单次调用耗时或跨请求总成本已经满足预算。
- 基于规则的声明切分仍是保守覆盖策略，不等同完美的原子事实抽取或校准后的正确概率。
- 同一模型承担生成与 judge 是离线资源约束下的合理选择；需后续校准证据，不能据此直接断言 judge 无效或强制更换外部模型。

## Stage 1 Implementation Cross-review

复评输入为 critic 的 F-TPC-07/08、当前源码与 `stage-1-validation.md`。第一次交叉复核时，只读日志确认第一轮红 `44 failed, 92 passed`，复评红 `4 failed, 51 passed`，扩展绿 `224 passed in 4.99s`；首轮 `183 passed` 的历史记录保留在 critic 报告中。以下记录保留当时发现，后续 229 绿的再次复核见下一节。本 reviewer 未执行这些测试。绿色只覆盖已经列入的用例，不替代契约审查。

### F-TPC-07 — Numeric facts and short steps

- 步骤 1 核验：critic 首轮举出的句尾整数和短步骤丢失由旧分句规则直接导致；当前 `agent/eval/judge.py:272-292` 已把句号分句和编号逻辑分开，非数字的两字步骤可进入候选集合。
- 步骤 2 触发：旧输入 `The retention period is 90.` 与长事实后换行 `1. 停机。2. 断电。` 属普通答案形式，并非畸形外部状态。当前 `tests/unit/test_trust_semantics.py:264-266` 永久保留精确数字和三个声明的断言，声明不再凭四字门槛被删。
- 步骤 3 成本：这是扩大候选集合时引入的可信度缺口，有限规则修正与永久回归成本低，接受 High；不把规则切分升级为完美原子事实抽取承诺。
- 步骤 4 范围：REQ-002、Stage 1，细化 F-TPC-02 的实现验收。
- 步骤 5 替代：继续保守切分、保持整数/小数/IP 原文并过滤明确寒暄，满足本次已复现缺陷；无需加新模型。只保留长句或把丢失步骤计为“无事实”都不是等价替代。
- 决策：accepted；已检查修复方向和永久用例、日志存在绿色证据。仍为 open，待最终矩阵与修复提交，不伪造 closed。

### F-TPC-08 — Ambiguous free-text verdicts

- 步骤 1 核验：首轮空白访问和空格后的二选一误判成立；当前 `judge.py:142-146` 已处理 strip 后空内容，`125-132` 的英文词边界已拒绝无标点的 `True or false` / `Yes and no`。
- 步骤 2 触发：仍允许判定后任意标点说明，故 `Yes, and no; the evidence is insufficient.`、`True, or false depending on missing context.` 及 `是，或者不是，证据不足。` 仍命中肯定分支。现有 `test_trust_semantics.py:251-261` 未覆盖这些标点/中文变体；外层成功解析也不会将其还原为未知。
- 步骤 3 成本：与原 finding 相同的正反并陈边界，影响在线支持率与离线 AP，保留 High；增加有限歧义检查及回归成本低。
- 步骤 4 范围：REQ-001、Stage 1，细化 F-TPC-01；不是另立旁支重写全部自然语言判断。
- 步骤 5 替代：可以把这些明确歧义保守记为 None，并保留明确 `Yes, supported.` / `No, unsupported.`；单纯要求首词后有标点不等价。正常 No 加材料不足的说明不在本项拒绝范围。
- 决策：accepted；已向主代理补报同一 finding 的未闭合变体，等待红绿与再次复核，不因 224 passed 提前关闭。

## Stage 1 Implementation Re-review — Latest Green

主代理针对 F-TPC-08 补充边界新增五个永久用例后执行红测试；只读核验 `/tmp/rag-closure-stage1-polarity-red.log` 为 `5 failed, 55 passed`，更新后的扩展绿为 `229 passed in 4.65s`。当前 `judge.py:133-176` 在自由文本首词分支前处理明确不确定与正反并陈，结构化有效 bool 仍先于此规则返回；`tests/unit/test_trust_semantics.py:284-288` 固化五个变体。该修订解决上节指出的同类边界。

已交叉核验 critic 的第二轮实现复核（`review/critic.md:178-186`）：F-TPC-07/08 的具体缺陷和永久回归可接受，没有新的 Stage 1 实现阻断。严格字段、零声明完整元组、16/2 硬上限与完整 unknown、修正 AP 和版本隔离在当前代码中一致；部分声明的 raw 子集分数仍可存在，degraded 导出的有效分数为 None，不应把 raw=1 再误报为完整可信。

自由文本规则允许对复杂说明保守返回未知，不承诺自然语言判定完美；这类不确定会降低覆盖而不会伪造支持。最终矩阵与修复提交尚未具备，因此这些 finding 仍为 open，但不要求因缺提交再次重做已验证修复。

## Stage 2 Independent and Cross-review Gate

评审对象：`stage-2-design.md:1-37`（已含第 9 行真实范围身份和第 14 行同 child 合并规则），以及 `review/critic.md:188-216`。独立审查后完成 F-TPC-09 交叉裁决，正式结论为 **Stage 2 可进入红测试与实现**。未将设计批准写成实现或测试已完成。

- 逐方面 score 与精确 witness 绑定能修正 `corrective.py:53-75` 的整体 max + 来源标签问题；0.35 是已有工程门槛，不能描述成已校准的事实支持概率。
- `selector.py:28-34` 原先同 key 直接丢重复，workflow 第 326–340 行又按 facet 产生独立副本。独立反馈后，设计第 14 行已明确同 child 且同正文先合并本轮支持；同 ID 异正文不混合。该设计澄清接受，必须用一份共同证据分别高分支持 A/B 的回归验证。
- `parent_store.py:215-231,253-269` 当前只取一个孩子，且只有一份 child_evidence；设计要求父段真实包含各 witness 后才合并支持，child fallback 仅承认保留孩子，是必要可信度边界。父段缺失时拒绝缺失方面属保守退化，不强制在本阶段重做所有父段召回策略。
- `retrieve/skill.py:266-301` 当前只保留一份调用诊断，`generate/skill.py:525` 与 `fast_mode.py:242,335,425` 裁剪后未重核方面。设计第 20–22 行明确 required IDs 并集和最终 kept-set，能覆盖这些实际路径；不得把多工具合并只当文档拼接。
- `generation_coverage` 由 generate 独写，与 `agent/AGENTS.md:58` 的 retrieval_diagnostics 所有权一致。实现须在 `orchestrator.py` 请求清理和 `_cleared_generation_state` 同时清理，并在成功/安全终态的返回增量中实际携带，不能仅改局部 dict。
- 反证一个潜在旁路：`core/retrieval/corrections.py:43-48` 已对 facet_count>0 停止人工纠错注入，因此现有 empty→accept 纠错分支不会直接覆盖有方面请求。保留这一约束与无方面兼容；不据此新增未复现安全漏洞。
- 64 项/4000 字符的 witness 保护与严格类型校验应覆盖序列化后数据，不能只在记录创建时检查。超长精确 witness 记未知是合理保守选择，不要求裁短后继续冒充原评分对象。

本阶段不要求额外 LLM、分布式组件或新增外部权限接口。独立验收关注同一证据跨方面合并、弱 B/未知 B、父子替换、跨工具要求并集、最终截断、MCP 白名单往返和下一请求状态清零。

### F-TPC-09 — Scope-bound facet identity

- 步骤 1 核验：`agent/skills/retrieve/skill.py:194-218` 允许各工具选择与请求边界相容的过滤范围，`:266-301` 合并多个工具结果；`core/retrieval/evidence.py:297-326` 随后按预算保留子集。修订前仅由方面文字生成身份，确实不能区分不同范围要求。
- 步骤 2 触发：source A 和 source B 两调用以同方面文字各自获得支持，最终仅 A 留存；原 required ID 并集已把两者合一，A 的记录会满足缺失的 B。即使两次检索都正确过滤，后续覆盖判断仍失真；这不是越权读取漏洞，原过滤上界也不是该失效的反证。
- 步骤 3 成本：在已有 plan 和纯函数身份中绑定真实范围，成本有限，避免跨来源比较缺一方却生成，High 合理。
- 步骤 4 范围：REQ-004、Stage 2，必须与最终 kept-set 检查一起实现；不延至性能或摄入阶段。
- 步骤 5 替代：最新设计选择实际 `FilterScope.fingerprint` + 规范化方面，并随 retry 保留，等价于所需范围隔离；不强制 tool_call_id 每次都不同。同 scope 同方面共享合法本轮支持是合理复用，严格原表达式 hash 将语义等价写法保守分开可以接受，不能为了复用弱化范围隔离。
- 决策：accepted，`stage-2-design.md:9` 已吸收。required 与 support 必须同一构造路径、使用 workflow 解析的范围；不能信任文档自报 scope。待不同 scope 裁掉一方不调用生成、同 scope 对照、retry/MCP/父子转换等永久回归和提交证据，保持 open。

## Stage 2 Implementation Cross-review

已核对 `coverage.py`、planner/workflow/corrective/selector、wire 转换、parent_store、Retrieve/Generate、Fast 三入口和请求清理。正常生产者路径中，范围身份由 workflow 实际 FilterScope 产生，retry 保留；旧顶层支持记录被新建记录覆盖；不同孩子仅在父正文实际包含 witness 时合并；child fallback 保留独立记录；generate 和 Fast 在实际 kept-set 上停止缺方面的生成。当前未在这些正常路径发现跨 scope 借用支持或把缺 witness 误判充分。

只读证据包括初始红 `11 failed`、Fast API 补接前红 `2 failed, 2 passed`、初始绿 `57 passed, 3 warnings`、复审红 `5 failed, 14 passed`，以及当前 expanded 日志 `237 passed, 3 warnings`。告警为第三方 SWIG/jieba 导入，未将其称作零告警。日志由主代理执行，本 reviewer 没有跑测试或模型；完整命令清单和最终矩阵仍待阶段验证归档。

### F-TPC-10 — Selection redundancy

- 步骤 1 核验：初版 selector 的 `eligible and add(document)` 将已入选造成的 False 当作继续找当前方面文档的理由；与 critic 的四候选、四方面、三个名额例子一致。
- 步骤 2 触发：sharedAB 已提供 B 时仍取 redundantB，挤掉 onlyD，虽然 sharedAB/onlyC/onlyD 已是同预算下的可行解。Fast 默认三个名额与最多四方面使该组合可达；后续重检会安全拒答，不是误接收不足证据。
- 步骤 3 成本：在 selected 集合先检查有效支持即可，成本低。影响本身为可避免拒答；正式严重性按 `prompts/critic.md:34` 的检索热路径最低等级记 High，不扩大为安全泄漏。
- 步骤 4 范围：REQ-004，新增多方面 carrier 必须兑现共享证据的去重效果；无需求解完整最优集合覆盖。
- 步骤 5 替代：当前 `selector.py:73-78` 先跳过已被 selected 支持的方面，保留既有排名顺序；`test_facet_support.py::test_already_supported_facet_does_not_waste_final_slots` 固化最小反例。
- 决策：accepted；已见修复、永久回归及阶段绿，保持 open，待最终执行清单/提交。

### F-TPC-11 — Uniform checking of invalid or legacy evidence

- 步骤 1 核验：初版 generate 仅在成功 normalize 的非空分支重检；空列表提前返回、缺失或坏 schema 的 legacy 回退均不生成 coverage receipt。该事实与初版源代码分支一致。
- 步骤 2 触发：带方面 accept 诊断但结构化 witness 缺失时，可以携带仍有正文/分数的旧 ToolMessage 到生成路径。标准 Retrieve 生产者会生成合法 schema，本轮没有证明正常 HTTP 流已产出该畸形组合；空列表通常还会被后续空上下文安全终止。限定为兼容/失效边界，不写成已证实线上普遍绕过。
- 步骤 3 成本：统一出口重检成本低，消除兼容分支绕过；按模板热路径约束为 High。最初按实际触发范围考虑 Medium，正式裁决遵守模板而保留上述事实限制。
- 步骤 4 范围：REQ-004 明确要求畸形与历史方面诊断安全退化，不能延后至新功能。
- 步骤 5 替代：当前 `generate/skill.py:500-526` 在统一 prepared 出口重检，纯普通工具保持原边界；空/坏/缺结构化证据得到 missing/unknown。`coverage.py:89-106` 又验证 facet_count 严格 int 和唯一 IDs 数量，避免 count=2、IDs=[A] 缩小要求，且保留既有 conflict 终态。
- 决策：accepted；已有 `test_invalid_or_empty_wire_cannot_fall_back_past_facet_check` 与 `test_invalid_facet_count_cannot_reduce_requirements_or_replace_conflict`。当前修法覆盖已指出边界，仍待完整入口执行清单与提交。

### F-TPC-12 — Diagnostic minimization

- 步骤 1 核验：初版 corrective 将缺口映回原 facet 文本，workflow 直接发布 uncovered_facets；Generate 又把缺口拼入提示，确实未兑现设计的公开标识契约。
- 步骤 2 触发：普通 weak 分面请求即可在 diagnostics 重复携带问题片段；未发现跨用户泄漏。简单只改为 hash 又会让用户看见不可读标识，所以数据与提示必须一起修。
- 步骤 3 成本：有限字段与提示修正成本低；按热路径最低等级为 High，不能把该等级解释为已发生高影响泄密。
- 步骤 4 范围：Stage 2 明确数据最小化契约，内部 query 仍是必要检索输入，无须抹除运行数据。
- 步骤 5 替代：当前缺口使用 scoped IDs，Generate 的 weak 提示采用通用资料不足说明；永久回归 `test_public_facet_diagnostics_use_ids_and_terminal_does_not_print_them` 同时断言原文不进诊断、hash 不进用户正文。
- 决策：accepted；已见修复与回归，保持 open。旧终态测试从期待“缺少 B”改为通用提示是契约迁移，保留 refused/state/安全终态断言，不是弱化核心检查。

### D-04 — Safety text must compose with grounding sanitization

- **severity / scope**：High（输出接地/生成热路径，按模板最低等级）；REQ-002/011，Stage 1 已复现组合回归。
- **location / symptom**：旧 `agent/guardrails/output_guardrails.py:294-305` 先应用 unknown grounding 的 SANITIZE，再仅在 worst=ALLOW 时接收 safety SANITIZE，导致启用的免责声明被丢弃。修订写入 `design.md:19`。
- **impact / root cause**：相同或更高级 action 被误当成可跳过后续文本变换的依据；遗漏既有安全提示。本轮没有证据表明 PII 已泄漏，也不扩大到其他未复现 sanitizer。
- 步骤 1–2 核验与触发：19:14 版本 expanded 日志中 `test_default_graph_executes_calculator_and_generates[False/True]` 两失败，正文仅有 unknown 提示，缺少既有“仅供参考”断言。该路径后来被主代理更新日志覆盖，本段记录当时实际读取内容，不声称当前日志仍为 201 pass/2 fail。
- 步骤 3–4 成本与范围：在已确认的 unknown 语义修复中保持其他已启用检查，有限组合修复为必要回归处理；structure 分支未复现，不顺带重写。
- 步骤 5 替代与 recommendation：无论已有 SANITIZE/ESCALATE，均把 safety 处理后正文传给后续检查；仅原 ALLOW 提升 action，其余保留，并保留 grounding metadata 与最后的 PII redaction。当前第 303–308 行已采用该方案。
- **verification**：永久回归 `tests/unit/test_trust_semantics.py::test_safety_text_composes_with_grounding_and_pii` 参数化 unknown/SANITIZE 和不支持/ESCALATE，断言免责声明、PII 去除和 action；unknown 情况还断言原核验提示保留。扩展绿色证据与最终执行清单须由主代理归档。
- **decision / status**：accepted；小补充设计与当前代码可接受，open，待最终测试清单和提交，不伪造 closed。

### Remaining Evidence Gates

F-TPC-09 的不同 scope 合并已增加直接调用 Retrieve `_merge_call_results` 的永久回归，且 final kept-set 的 HTTP/SSE 测试断言生成及 judge 均不调用、历史正文一致。后续已独立核对 `tests/unit/test_facet_support.py:291-300`：真实 workflow 结果经过 MCP `_format_documents` 与 Retrieve `_raw_workflow_documents` 往返，完整 retained set 允许生成，删去一个方面后禁止生成；只读 `/tmp/rag-closure-stage2-carrier.log` 为 `23 passed in 2.34s`。该证据覆盖进程内 carrier 契约，不冒称远程 MCP 网络或真实模型验收。请求清理已写入 orchestrator 和 generation reset，下一请求不会继承新键的组合矩阵由 Stage 3 继续验证，非遗漏或已完成声明。

## Stage 3 Independent and Cross-review Gate

评审对象为最新 `stage-3-design.md:1-66`，并交叉核验 `review/critic.md:277-344`。先独立查阅请求入口、会话锁、真实模型与 MCP 调用，再对 critic 的三项裁决。**Stage 3 设计门禁通过，可进入 3a 红测试与实现；3b 按同一契约接入并单独验证。** 本节仅批准设计，不声称尚未检查的 Stage 3 实现正确或测试通过。

| Finding ID | Severity | Decision | Design Resolution | Verification State |
|---|---|---|---|---|
| F-TPC-13 | High | accepted | 第 10–12 行分开 iterator owner 与每次执行步的 ContextVar 绑定，调用时固定身份，未消费关闭也不关闭外层。 | 交错流、跨 task close/aclose、嵌套复用与关闭所有权待永久回归。 |
| F-TPC-14 | High | accepted | 第 13–15、37–43 行覆盖锁等待、完整流、typed 拒绝、同步在途、终态条件边；第 48 行区分快照阶段。 | 锁超时、取消、迟到结果、无重试、图级短路与 cost 生命周期待验证。 |
| F-TPC-15 | High | accepted | 第 29–31、52–54 行明确 intent/history、API direct/sentinel、Fast、特殊及旧 MCP 检索入口；直接 SSE 完整检查后发布。 | 全入口扣费/无重复扣费、零预算 provider 不调用、失败草稿不发布待验证。 |

### F-TPC-13 — Stable owner with temporary activation

- 步骤 1 核验：当前 `orchestrator.py:986-1037,1102-1141` 的 stream/astream 确实跨 yield 保留其函数上下文；将普通 `with scope` 直接套在整个 generator 外层会同样保留 ContextVar 激活。普通函数嵌套复用不足以证明生成器不会串扰。尚无新 budget 实现时，不将该条件风险说成已发生线上串扰。
- 步骤 2 触发：同线程先 next(A)，暂停后独立 invoke(B)，若 A 绑定尚未恢复，B 会借 A 额度和 deadline；跨 task 执行 aclose 若复用旧 token 则可能 reset 失败。HTTP 每请求独立 task 能保护常见服务路径，但不能覆盖 CLI 交错消费和跨 task 清理，故不是不可达反证。
- 步骤 3 成本：在入口 wrapper 将稳定 owner 与临时绑定分离，成本中等；请求隔离是实质边界，High 合理且符合热路径最低等级。
- 步骤 4 范围：REQ-005，Stage 3a 必须完成；不要求把所有现存 trace 系统在此阶段一并重写。
- 步骤 5 替代：最新版明确 wrapper 调用时固定所属预算，每次 next/anext/close/aclose 在当前执行上下文绑定并恢复，只有创建者关闭。普通嵌套继续共享外层，未推进不扣 operation。实现若支持 send/throw 或 async 对应协议，也必须走同样绑定规则；不能暴露原始 iterator 的旁路。
- 决策：accepted，设计已吸收。永久回归需证明恢复 A 后仍使用 A，B 完全独立，HTTP 嵌套复用未被误切成多个预算。

### F-TPC-14 — Deadline and terminal behavior are execution contracts

- 步骤 1 核验：现有同步锁 `orchestrator.py:975,1030` 和异步锁 `:1091,1129` 的等待没有剩余期限；模型流实际工作在 `generate/skill.py:695`、`fast_mode.py:391` 的迭代中。`orchestrator.py:507-508` 又是 rewrite→agent 无条件边，因此只设置 SkillResult.next_action 无法达到设计的终态短路。
- 步骤 2 触发：A 持会话锁，B 可先于开始图执行就耗尽期限；惰性 astream 在返回 iterator 后才等待或抛错，包构造函数不能限时真实消费；取消等待 to_thread 也不会终止 worker。现有 grade/rewrite 的 generic Exception 重试和 judge 的 breaker 记录会吞掉普通异常型预算拒绝，故必须区分 typed outcome。
- 步骤 3 成本：剩余期限获取锁、包装一次完整流消费、显式图条件边以及取消状态记录是有限且必要工作；不需为单机系统强制引入可杀进程或任务队列。热路径超时与所有权缺口为 High。
- 步骤 4 范围：REQ-005，Stage 3a/3b 的直接实施边界；future hook 线程副作用仍由 F-TPC-05 的 Stage 4 设计负责，不能以该未来工作为由忽略本阶段已有 to_thread 的计费/关闭。
- 步骤 5 替代：接受最新版剩余期限 acquire、未取得不 release/清理 checkpoint、完整流一笔 operation、typed 拒绝优先且不 backoff/fallback、迟到结果不发布且不退款。同步 worker 在返回前仍属在途；异步取消不声称远端 GPU 已停止。rewrite 预算终态必须经真实条件边到安全生成，grade 终态直接跳过模型。
- 决策：accepted，设计已吸收。`request_cost` 的 pre_publish 与 closed 是不同观测点，JSON/SSE 中不能提前出现“最终完成”成本；取消/超时不能把未完成草稿存入历史或发送成功 done。网络在已检查正文发布后断连可能导致接收方只见前缀，不能把该不可避免的传输结果误写成保证完整送达。

### F-TPC-15 — Real call-site coverage

- 步骤 1 核验：`api/routers/chat.py:463` 直接 ainvoke，`:1320,1503` 两处 astream 绕过 GenerateSkill，并在 `:1326,1509` 立即发布 token。`agent/mcp/retrieval_server.py:187-202,220-272` 包含 legacy hybrid 和直接 dense/sparse；`agent/skills/retrieve/skill.py:323-338` 也有特殊路径。另独立确认 `core/intent/classifier.py:153,202` 与 `core/memory/summarizer.py:93` 有真实模型调用，后者可由默认启用且历史超过阈值的 `api/routers/chat.py:423-426` 触发。
- 步骤 2 触发：无关键词匹配、长会话、普通聊天或 workflow 回滚都是可到达路径；仅创建 HTTP scope 不会替未接入的调用扣费。独立 MCP 没有 HTTP 外层，direct dense/sparse 也必须创建 root scope，不能依赖嵌套 workflow 偶然存在。普通聊天流中途失败时，已发出的草稿不能撤回。
- 步骤 3 成本：用共有预算与完整发布 helper 接入这些现有调用，成本中等；比新增另一套独立计数可靠。按热路径和入口缺口为 High，不据此宣称这些路径已造成生产资源事故。
- 步骤 4 范围：REQ-005 的一次请求实际工作量与安全退化；本阶段不扩大普通工具执行模型，也不将 SDK 内部重试、embedding 批次或 GPU 队列计数强行纳入。
- 步骤 5 替代：接受 intent=2/history=1 与总额度 32；意图拒绝保守走检索、历史拒绝保留最近上下文。API direct/sentinel 共享 generate，完整清理与适用检查后才发布；无检索聊天不虚构 grounding 分数。各 MCP exposed 入口有独立 scope，真实基础检索只扣一次。
- 决策：accepted，最新版第 52 行已补 direct MCP 与根 scope。普通聊天由逐块发布变为完整缓存会改变可见正文时序；无需前端代码改动不等于时序没有变化，交付说明应如实记录。仅 3a 绿色不能证明这里的 3b 接入完成。

### Stage 3 Limits and Implementation Acceptance

- `request_cost` 只传 primitive snapshot，harness 是 shared_state 唯一写者；新请求需清除 `request_cost` 和 `generation_coverage`，既有线程中的下一轮不能继承旧终态或计数。原始 query、prompt、provider 原文和配置值不得进入该诊断。
- 每类与总额度在同一次原子决策扣费；已开始但失败/迟到的调用不退款。缓存命中不扣模型额度，却仍遵守 expired/closed。None、unknown 与 degraded 不得因预算被替换成伪 0 或伪满分。
- 默认额度和 180 秒是保守工程选择，不是校准后最佳值；单请求限制不能代替全服务并发控制，也不能证明吞吐、p95 或 GPU 释放已经改善。真实成本校准属于 Stage 6，无需为设计批准调用真实模型。
- Stage 4 的 hook 写入归属、缓存身份和失效，以及 Stage 5 的数据可见性/恢复仍保持原门禁；这些不是 Stage 3 未做工作的免责理由，也不要求在 Stage 3 先实现未来阶段。
- 辩护者本轮只读检查代码/日志并编辑评审归档，没有运行测试/模型。F-TPC-13/14/15 为 open，等待红绿、入口矩阵、永久回归与真实修复提交。

## Stage 3 Initial Implementation Review

本轮独立读取初实现与集成调用点，再交叉核验 critic 正式追加 `review/critic.md:346-393`，F13/14/15 的实现细化均 accepted，没有新增编号或 closed。没有运行测试或模型。只读证据：`/tmp/rag-closure-stage3-targeted.log` 为 `81 passed, 1 warning in 5.30s`，后续 expanded 为 `288 passed in 9.06s`；general 红为 `3 failed, 27 deselected`；review 红为 `4 failed, 40 deselected`，review 绿为 `44 passed in 5.27s`。confidence 红为 `1 failed, 12 deselected`，本次记录时尚未读到其后续绿色。上述是不同阶段/范围的运行，不能相加成最终矩阵成绩。

### Verified Integration

- grade 在读取 `should_generate=False` 时直接路由 generate，sync/async 均在模型调用前处理；rewrite 通过 harness 独写 `rewrite_route` 与真实条件边停止回到 agent。`test_rewrite_budget_stops_real_graph` 检查实际 agent 调用次数和未调用生成，不只断言 SkillResult.next_action，接受该证据范围。
- Agent、Grade、Rewrite、Generate 的直接 SDK/截断再生成/chain fallback、Fast、judge、transform、per-doc、intent、history 均已接入对应工作类别。judge 的预算拒绝直接保持 None，先检查活动状态再返回缓存，不污染 provider breaker；per-doc 不可用仍可使用已有有效 reranker 信号，没有把缺失 LLM 判定补为 0。
- API 普通聊天和 sentinel 已共用完整消费 helper；流的半截草稿只留在本地变量，成功后进行适用安全检查再发布。新增一般聊天回归使用跨 chunk 的 email，并验证中途 provider 失败不进入响应或历史；这支持当前明确路径，不等同尚未执行的所有取消场景。
- `request_cost` 的类别受白名单限制，只保存计数和耗时；当前源码不把 query、prompt 或 provider 异常原文写入该快照。该判断只针对新成本诊断，不声称仓库所有旧日志均已审计。

### F-TPC-13 Implementation Boundary

critic 补充的 middleware 所有权问题成立：初实现 `api/middleware/request_budget.py:17-24` 在 finally 对 current budget 无条件 close，即使 decorator 复用了外层也会关闭它。普通顶层 HTTP 创建根 owner 时正确，这是反证范围，不能夸大为每个请求都串扰；在已有 bind_budget 外层或重复 middleware 时可触发非 owner 关闭。将 close/closed 记录集中到真正 owner 是低成本且范围内的必要修订，accepted。现有 iterator 交错/跨 task 关闭测试不能替代这个嵌套 middleware 场景。

### F-TPC-14 Implementation Boundaries

- **异步等待线程**：初版 `workflow.py:458-460,496-503` 直接等待 transform 或兼容同步 retriever 的 to_thread，worker 中的同步 run 只在返回后拒绝迟到结果，无法提前结束 async 等待。`RetrieveSkill._aexecute_single` 的 special dense/sparse to_thread 也是同类入口。接受不重复扣费的 remaining-deadline 等待 helper，由 worker 保留真实 in_flight 生命周期；无需强停线程。必须有 Event 阻塞时调用方先退回、worker 仍在途的永久回归。
- **配置 MCP 兼容路径**：`agent/mcp/server.py:135-138` 对 sync handler 直接执行；显式使用 `RetrieveSkill(mcp_client=...)` 或独立 MCP 时会在 async 接口内阻塞。默认 harness 仅向 AgentSkill 传 client，RetrieveSkill 不传（`orchestrator.py:402-403`），因此不是默认 Thinking 主路径。检索 handler 的有界线程卸载属于范围内；普通有副作用工具的执行模型仍不随之扩大。
- **最后发布点**：critic 指出 validate 后还有 after hooks，之后 publish/merge 未再次确认 deadline，事实与调用顺序一致。hook 推进时钟跨 deadline 可让原已检查草稿仍被作为成功正文发布。接受最终提交前再检查与安全替换，测试需验证 after-hook 之后而非只在模型或 guardrail 中超时。
- 上述均是原 F-TPC-14 的实现验收细化，accepted，保持 open。同步线程无法硬终止的合理限制，不构成忽略异步等待期限或错误宣称线程已退出的替代方案。

### F-TPC-15 Implementation Boundaries and Corrections

- **意图未知不得伪满分**：首版 budget 拒绝在 `classifier.py:165-167,217-219` 返回 confidence=1.0，HTTP 公开并注入 Generate 的 composite confidence（`generate/skill.py:1183,1198-1199`）。强制保守检索是合理目的，但置信度本身不能伪造。最新版已使用 confidence=None 与 force_rag=True 分离路由；JSON/SSE 永久回归 `test_intent_budget_routes_conservatively_with_unknown_confidence` 纳入 44 pass 证据。接受当前修法，不扩大为重写所有意图模型。
- **检查后超时的旧置信度**：首版 harness 在 BudgetExceeded 时只替换正文，AIMessage 与 result.metadata 仍留旧草稿 confidence。现有 `GuardrailManager.fail_closed:134-140` 会清理，构成应复用契约的直接依据。`test_check_deadline_discards_draft_confidence` 已读到一红；最新版调用 fail_closed 并将 metadata confidence 置 None，方向接受，后续绿色待核验。
- **Fast 兼容拒绝**：首版 workflow-off `_retrieve_sync/_retrieve_async` 的预算异常在三 public Fast 入口的 try 外抛出；最新版已捕获为安全空证据。`test_fast_legacy_retrieval_denial_is_safe_on_all_entries` 覆盖 sync/async/stream 和 harness Fast 转换、零 provider 调用，已见 44 pass 证据。模板要求安全退化，不接受直接外抛作为正常预算响应。
- **Fast 成本回执**：首版 FastModeResult 已有 request_cost，但两个 harness 转换和流的 weak/empty/coverage 早期 done 丢失该字段。HTTP metadata 能补，因此影响限于公开直调/CLI 入口；不能用 HTTP 通过否定该缺口。最新实现补齐，前述永久回归同时检查空检索早退和 harness receipt；其他终态与最终矩阵仍按门禁完成。
- **首个已检查正文时延**：初实现 snapshot 只有 elapsed_ms，SSE 若先发 token，再保存历史和构建 metadata，则 pre_publish 时刻不是首正文时刻。接受在实际受检正文发布处幂等记时、无正文为 None；status/intent 事件不可触发。不要求通过真实模型推导未测得的 TTFT。
- 均 accepted，归入 F-TPC-15 细化，不重复新增 finding 编号。范围内修订有实际触发链，既有绿色不覆盖后来发现的所有边界；本轮尚不批准 Stage 3 完成或任何 High closed。

## Stage 3 Entry Repairs Re-review

本轮先独立核验修改后的入口、锁、线程等待、发布和成本代码，再交叉阅读 `review/critic.md:395-404`。只读日志 `/tmp/rag-closure-stage3-entry-green.log` 为 `52 passed in 6.07s`；`/tmp/rag-closure-stage3-full-matrix.log` 为 `12 failed, 1651 passed, 6 skipped, 3 warnings`；失败文件复验 `/tmp/rag-closure-stage3-matrix-repair.log` 为 `72 passed in 8.47s`。`stage-3-validation.md` 记录依赖测试的 7 项失败由进程 PATH 缺 uv 引起，恢复测试进程路径后通过，未改依赖安装实现；其余修订保持新成本和安全契约。局部复验不能改写首次全矩阵，也不能代替最终全量验收。本 reviewer 未执行测试或模型。

- **F-TPC-13**：middleware 不再无条件关闭 current budget；`core/request_scope.py:28-32` 只由 owner 幂等 close。`tests/unit/test_request_budget.py:394` 覆盖嵌套 middleware 返回后外层还能计费，支持修复本次实际发现的所有权缺口。接受实现，保留最终矩阵与提交门禁。
- **F-TPC-14**：workflow 转换、兼容同步 retriever、可选通道和 special retrieval 使用不重复扣费的 `await_remaining`；MCP 仅检索 subclass 的同步 handler 卸载，普通有副作用工具不随之扩大。Event 回归 `test_request_budget.py:348,410` 在 worker 未退出时检查调用方已退回且 in_flight 仍存在，符合“停止等待不等于取消远端工作”。`:441` 覆盖 acquired/cancel 的锁归属竞态。after hooks 后的 `_publish_generated_result` 再检查期限并清除旧置信，JSON/SSE 回归覆盖该最后边界。上述具体修复 accepted。
- **F-TPC-14 remaining**：`agent/skills/retrieve/skill.py:136,142` 仍直接等待 `_with_corrections` 的 to_thread；该函数会修改 context/result。纯只读 worker 的提前返回策略不足以保护这个分支；已接受将其转入 Stage 4a 共有 owned-call，必须 drain 完成后再释放同会话归属。此转移有明确 owner、设计和回归要求，不把未改代码记录成修复，也不阻止继续推进后续工作。
- **F-TPC-15**：None/force_rag 分离意图路由，安全替换清理 message 与 metadata confidence，Fast legacy 全入口零额度退化和 harness/早退 done receipt 均有永久回归及本轮绿色。`first_checked_body_ms` 只在首个受检正文可发布时设置，无正文为 None，重复调用不覆盖，status/intent 不触发。`body_measurement=server_ready` 是诚实的服务端计时边界，不能宣称网络首字时延或用户实际收到正文。

F13/F15 本次具体缺口已接受修法；F14 corrections 等待保持 open。没有修复 commit，不将任何 High 标记 closed。

## Stage 4 Independent and Cross-review Gate

独立检查原 `agent/harness/lifecycle.py`、node/conditional 调用顺序、MemoryStore SQL/锁及各 embedding factory，提出取消归属、外层 typed exception、冷单例和缓存身份门禁后，再交叉核验 `review/critic.md:406-457`。最终评审对象为 `stage-4-design.md:1-40`。**Stage 4a（owned hooks）与 Stage 4b（bounded vectors）设计门禁通过，允许红测试与实现；F-TPC-05/F-TPC-16 为 accepted，实施与永久回归尚待验证。**

### F-TPC-05 — Cancellation owns the worker until it exits

- 步骤 1 核验：现有 `LifecycleManager.fire_before_skill:155-192`、`fire_after_skill:194-205` 是同步回调；异步 node 与 conditional 边也调用它们。原 before node 的普通 Exception 分支会把 BudgetExceeded 归为安全策略拦截。初版 shield 一次不等于反复取消时仍保持 drain，critic 的执行语义疑问成立。
- 步骤 2 触发：新增卸载后，worker 被 Event 阻塞时第二次 task.cancel 可以打断简单的第二次 await；若上层随后释放会话锁，后继请求与旧 worker 可共同修改 context/result/store。当前尚未实施 async lifecycle，不声称这已是生产串扰。普通回调完成、无取消的请求不触发此竞态。
- 步骤 3 成本：共有 owned-call 保留当前 task、观察其异常并反复 shield/drain，成本有限；以延后取消返回换取状态归属完整，是合理单机取舍，不要求线程强杀。并发热路径按模板为 High，不能以平均 hook 很快驳回。
- 步骤 4 范围：REQ-005/006/011，4a 必须覆盖 async node、conditional、mandatory output check，以及 F14 遗留两处 corrections 修改 worker。顺序/priority、返回 increments 与共享状态浅合并必须保持；不把普通工具执行模型扩大到此修复。
- 步骤 5 替代：设计 `:11-16` 明确重复取消仍 drain，首次取消/期限终态优先于 worker 普通失败，stop scheduling 与 owner close 分离，外层 BudgetExceeded 优先传播。mandatory check 可做固定安全替换；after hook 只看到已检查正文；取消后不再启动后续 hook/模型/发布。接受该方案，Event 与真实 graph 回归按 `:31-33` 验证。
- 决策：accepted，design gate 通过；实现必须检查 deadline 等待和最终 drain 的整个状态机，不能只证明回调在线程执行。已开始持久化 hook 可能完成对已检查正文的写入，是明示限制，不能声称取消撤销了既有写入。

### F-TPC-16 — Initialization ownership precedes cache ownership

- 步骤 1 核验：`agent/memory/store.py:241-253` 与 `models/embedding_models.py:85-99,192-202` 的 getter/reset 原为无锁 if-none；单个 MemoryStore cache lock 不保护实例构造。BGE 已有内层初始化锁，单纯给外层加锁仍需核验 factory 复用和 reset 锁序，不能产生两条不同实例路径。
- 步骤 2 触发：两个冷并发 hook 或 hook 与另一 embedding 入口同时首次访问时可构造两份 store/model；reset 与初始化交错可使旧构造回填。暖实例、空候选或启动已完成预热是重要限制，不能据此声称每次请求都重复加载，也没有实际 OOM 证据。
- 步骤 3 成本：getter/reset single-flight 与失败可重试的成本小于缓存和模型重复初始化风险；这是本次新增并发下缓存复用的前提，High 符合热路径模板。无需为此引入外部缓存或任务系统。
- 步骤 4 范围：REQ-006，4a/4b 共同边界。内存 cache 只需当前最多 500 个 SQL 候选及默认 1024 项 LRU；持久化向量库和全服务排队是另外的架构问题，不是本阶段必要门禁。
- 步骤 5 替代：设计 `:23,32` 明确 memory/embedding getter 与 reset 共享初始化锁；BGE factory 复用既有 getter，锁序 outer→BGE，互清 reset 从 outer 统一处理。Event fake constructor 验证单次创建、失败恢复和 reset 串行，不调用真实模型。强引用与 is 识别实例，明确 BGE.model_path、HF.model_name、DashScope._model/_dimension，禁止 repr/config dict 带入凭据；未知 adapter 仅按实例及真实向量校验，不能泛称能识别任意原地改配置。
- 决策：accepted，design gate 通过。设计中 single-flight 不能仅由缓存锁测试替代，必须覆盖不同 store/检索入口的外层 embedding getter。

### Stage 4 Scope and Evidence Limits

- SQL 读候选后释放锁再等待 embedding，cache 锁释放后再 SQL revalidate，避免连接锁覆盖推理。删除/变更交错最终按当前 id/text/type/relevance 重读，使用当前 metadata，跳过失效项后从同批剩余排名补足；这是保证不返回旧记忆的必要部分，单纯 hash 失效不足。
- 错误长度、NaN、零向量或 query/doc 维度不一致必须 semantic unavailable→安全 LIKE fallback，不能伪造相似度 0。close 与编码交错需同时验证 fallback 不再次访问已关闭连接。缓存整体失效和下一次正常恢复均需回归。
- 1024 条是缓存条目限制，不是全进程内存限制；当前生产以 correction 为主且相关 hook 不一定命中语义候选，不能把合成 500 条加速冒称现有生产收益。Stage 6 再按 0/50/500 与并发对照核验成本，无需为设计批准调用模型。
- 本轮仅更新 defender/tracking。Critical 0；新增 F16 后 High 17，全部保持 open，等待实际实现、永久回归、最终矩阵与真实提交；Stage 5/6 继续遵守各自详细设计门禁。

## Stage 5 Read-only Pre-design Review

本节是原件、发布与引用需求预审，尚非 Stage 5 详细设计门禁。主代理选择的最小方案为：重建期间旧版本也暂不可检索；每文档持久撤销可见，在同一 lease 下清理、写入并严格核验，最后 SQLite 发布。失败/删除保留可恢复身份与 tombstone。接受这一明确的可用性取舍；不要求为单机项目引入跨库分布式事务或零停机多版本切换。以下证据均为只读源码检查，未运行测试/模型，尚不新增正式 finding 编号。

### Publication Must Govern Every Read

- `documents/milvus_db.py:655,677-694` 将 embedding 与文档 zip，忽略 insert 回执，按输入 batch 大小计成功，批失败后继续；`api/routers/documents.py:711-738` 不核验 failed/total 就写 BM25/派生索引并标 indexed。本地安装的 pymilvus `milvus_client.py:233-238` 返回 insert_count/ids，支持显式验证；畸形、缺失或超时未知回执不能补成整批成功或已写 0。空解析也不能虚构有效索引完成。
- 仅加 registry 状态检查或失败补偿删除不足：第一批成功与第二批失败之间已有查询窗口，补偿自身也会失败。必须先持久撤销可见，再写入；未发布、失败和删除中的片段在所有读路径保持不可见。原始工具输出和生成上下文也不能收到它们。
- 边界包括 `api/routers/retrieval.py:118,138,161`、MCP direct dense/sparse `retrieval_server.py:252,283`、workflow-off、Hybrid sync/async cache 命中 `hybrid_retriever.py:823-833,1028-1038`。只改 workflow 会被低层入口绕过。当前 cache version `cache.py:119-133` 仅进程内，至少每次命中重新核验持久可见性；不能假设一次 bump 已跨进程或已取消在途旧查询。
- BM25 冷恢复 `hybrid_retriever.py:613-626` 与全量 reindex `documents.py:929-939` 丢弃身份/hash/page；Milvus extra-fields 失败后 `milvus_db.py:749-760` 退回 base 字段。新 managed 记录丢身份时不能被当 legacy 放行；保留 metadata 或按可证实唯一 source 受 registry 门禁，歧义安全隐藏。删除 tombstone 不能在物理清理失败时丢弃，否则残留可能重新被当成未管理旧数据。
- 在低层截断 top-k 后过滤可保证安全但会降低召回；优先候选阶段过滤并保持有限补取，不要求无界扫描。重建期间整份文档隐藏是已选取舍；如果未来要求旧版持续可用，须另加 active_generation 及所有派生索引代际隔离，不能仅换状态名。

### Durable Identity and Originals

- `_check_duplicate:320-335` 会因部分 Milvus 残留拒绝同 hash 重传；虽然 `claim_upload` 能复用 failed ID，这个分支先返回 409。`_process_document:744-746` 与外层 `:451-460` 都删除临时原件。`_reindex_all:872-916` 绕过上传 lease 且每次产生新 UUID，不能算上传文档的幂等恢复。
- 原件使用服务器文档 ID/hash 派生受控路径，完整落盘后才确认可恢复身份；后台失败保留。重试和 reindex 共用每文档 lease，清理失败不追加新副本，保留原件与隐藏状态。删除先撤销可见，清理派生/主索引成功后清理原件；失败保持可重试 tombstone，其他文档不能受 source/hash 模糊匹配误删。
- `MarkdownParser:784-799` 现有 doc_id 是章节 hash，不是 registry ID；`core/retrieval/authority.py:33,48` 又把 revision 当领域版本。新增 canonical document_id / ingestion generation 必须有独立语义，不能把这些既有字段直接重用为上传身份或构建次数。parent 的来源解析已拒绝 basename 歧义（`parent_store.py:49-74`），应保留其防误归属约束。

### Citation and Authorization Compatibility

- API router `SourceDocument:78-87`、导出 schema `api/schemas/chat.py:32-38`、Fast `_docs_to_sources:192-207` 及前端类型 `chat.ts:20-25` 需要共同保留可证明的文档/hash/page/chunk/版本与原件可用性。MCP metadata 已有部分定位字段，但不能替代最终响应转换。旧记录、人工纠错、无法解析的 source 明确无原件入口，不能由 filename 或外部文本拼 URL。
- history 有三段丢失：`_save_exchange:495-502` 只构造正文，history `:1064-1074` 只出 role/content/time，前端 `loadHistory:372-377` 也重新构造。底层 `redis_memory.py:517-552` 已保留 additional_kwargs，可用有界、经过公开 schema 清理的来源快照接通，无需新建历史数据库。删除/重建后按文档 ID 与精确版本再解析当前原件可用性；历史引用不能静默指向另一版本。
- 当前 documents router 无 require_admin（`api/main.py:375-380` 也未全局加鉴权）；已有 `require_admin` 是敏感接口机制，并非全站用户/租户授权。新原件下载沿用它，但不能宣称因此实现文档租户隔离。Chat 来源 UI 需按需使用页面内存凭据，以 X-Admin-Key fetch 获取 Blob；裸链接不能带该头，URL query、历史或 localStorage 不能保存凭据。现有 AdminView:121-125,240 已采用页面内存约定。
- 原件默认附件下载和 no-sniff，不把上传 HTML 作为同源页面执行；服务端由可信 ID/hash 解析文件，客户端不提供路径。最小 UI 可以显示可信页码并下载原件，不能把附件下载声称为已实现 PDF 页内跳转；若提供预览，需要单独明确 MIME/页面边界。旧卡片、纠错卡片仍能显示，缺定位信息不伪造链接。

### Verification Gaps to Close

- 既有 `test_audit_lifecycle_api.py:117-164` 的 retry 使用 query=[] 或明确断言残留 409；新协议需增加“残留清理后同 ID 恢复”的实际回归，不可仅把旧断言删去。`:167-238` 在删除失败后只检查 registry 仍在，直到重试成功才查检索空；需增加第一次 503 时所有入口/cache 已不可见。
- 浏览器 `_FakeMilvusManager:117-125` 只回固定完整计数、删除不维护状态，不能证明部分写入不可见。应以真实 MilvusManager + 有状态 fake client 覆盖短 embedding/短回执/写入后异常、第二批阻塞时并发查询、清理失败、崩溃前发布、重启后的 BM25 和缓存；始终保留另一份正常文档作为防误删反例。
- conftest `:486-500` 与浏览器 `_fakes.py:412-420` 的 memory fake 重建 message 时只保 timestamp，必须同步保留安全来源元数据。JSON/SSE→保存→历史→UI 全链检查与截图应含正常页码、旧来源、原件缺失、401/403 和下载成功；新增资产目录在两套临时路径 fixture 同步重定向。

## Stage 4 Independent Implementation Re-review

独立复核 `core/async_work.py`、生命周期 node/conditional、Retrieve corrections、MemoryStore/vector cache 和两层 embedding factory。只读证据为 4a 红 `6 failed`、4b 红 `15 failed, 2 passed`，`/tmp/rag-closure-stage4-expanded.log` 为 `150 passed in 7.64s`；本 reviewer 提出的真实 deadline 分支验证缺口已由新增永久回归补齐，`stage4-deadline.log` 为 `8 passed in 1.74s`。兼容日志 `stage4-compatibility.log` 为 `67 passed, 2 warnings in 8.04s`，另有末尾 swigvarlink 退出 DeprecationWarning；不称全套无 warnings，也不与其他范围相加。以下具体修法 accepted，最终矩阵与修复 commit 仍 pending。

- **F-TPC-05**：`await_owned:11-48` 先检查剩余期限，callback 在复制 ContextVar 的 worker 执行；持有 task、反复 shield/drain、保留首次取消/期限并消费 worker 异常。停止调度与 owner 关闭分离。callback 自己的 TimeoutError 不误标成请求期限。sync/async lifecycle 都优先传播 GuardrailBlockError/BudgetExceeded，普通 hook 仍 best-effort，增量浅合并和优先级保持。
- **真实入口证据**：`tests/e2e/test_answer_publication_api.py:115-174` 经过 ASGI HTTP 与真实 harness：A 的 before worker 阻塞时，其他会话完成、同会话 B 仍等待；取消 A 后 task 与锁未提前结束；释放后 B 正常执行，after hook 只见受检正文且 before 增量可见。此证据不等同真实网络断连或 GPU 取消测试。`test_async_lifecycle_ownership.py:20-59` 补双取消/worker 失败；`:80-126` 真正等待 elapsed deadline，在 worker 未退出时观察 stopped 和锁，释放后才 BudgetExceeded，并区分 provider TimeoutError。
- **F-TPC-14 遗留**：`RetrieveSkill.aexecute:136-146` 两分支均改为同一 owned-call，永久回归 `test_corrections_mutation_finishes_before_cancel_returns` 检查取消返回前 context 修改已结束。async node/conditional 都 await 新 lifecycle；mandatory output check 同样由 owned worker 保留归属，后续受预算和最后发布检查约束。接受两处原裸 to_thread 的具体修复，不再把它们列为待编码。
- **缓存与当前 SQL**：`vector_cache.py:47-108` 验证 batch 数量/形状、有限非零向量、query/doc 维度；仅缺失不同文本编码，query 单独编码，LRU 有界且单独 copy 后存放。强引用/is 与明确 adapter 字段隔离模型。关闭先设事件、不等待推理时占 SQLite 锁；调用退出时清空，Store 的 semantic/LIKE 都识别关闭连接。`store.py:137-162` 按当前行重验存在、正文、类型和 min_relevance，使用当前 metadata 并从剩余排名补足，避免返回编码前已经失效的行。
- **F-TPC-16**：memory getter/reset 共用模块 RLock，embedding outer getter/reset 同样 single-flight；BGE factory 复用内层 getter，direct reset 转交 outer，只有 outer 再取得 inner，未见反向持锁。`test_memory_vector_reuse.py` 覆盖热/冷/新增文本、模型/实例变化、坏批/坏 query 恢复、容量、并发 miss、delete/update/type/relevance/metadata/close 交错及 initializer/reset 串行；BGE direct→outer 复用和重建也有用例。接受实现，不把 fake 编码计数当实际生产时延收益。

Stage 4 本次独立复评无新增实现阻断；随后交叉阅读 critic 正式 `:508-520`，认可其 F05/F14/F16 实施裁决及证据范围。三项保持 open，只接受已列出的实现与定向证据，待最终矩阵/提交。

## Stage 5 Independent and Cross-review Gate

评审最新版 `stage-5-design.md:1-44`，并交叉核验 critic 源码审计 `:459-506` 与正式门禁 `:522-532`。独立预审提出的 raw 维护查询、完整 manifest、发布后 cache 刷新、撤销线性化及 typed unavailable 语义已进入设计。**Stage 5 设计门禁通过，允许 5a 红测试与实现；5b/5c 按已列安全与 UI 契约分步推进。F06/F17/F18 均 accepted，仍为 open，不代表尚未开展的实施/故障注入已经通过。**

### F-TPC-06 — Complete Writes Need Durable Visibility

- 步骤 1 核验：zip 截短、忽略实际回执、batch 失败继续与 router 无条件发布均由上述源码确定。低层 HTTP/MCP、warm cache 和 BM25 重启路径会绕开单一 workflow 检查，critic 事实成立。
- 步骤 2 触发：第二批失败、未知网络回执或清理失败时，先前成功批可以被并发检索；即使末尾 registry 改 failed，也没有撤销已插入行。全部批一次成功时不触发此缺陷，不能把正常成功比例当故障安全证明。
- 步骤 3 成本：先撤销再重建会降低该文档期间可用性，但明显小于原子切换所有存储的成本；符合当前单服务进程和用户目标。High 是写入/检索热路径门禁，不是假定生产已出现事故。
- 步骤 4 范围：REQ-007/008/009，5a 必须验证实际回执与完整集合并统一读门禁。可选高级通道缺可核验代际时安全排除+degraded，可接受；不要求此阶段替所有高级索引增加在线多版本能力。
- 步骤 5 替代：接受 `:9-20` 的新鲜 SQLite 发布事实、所有入口/缓存/最终上下文交集、内部 raw 强一致 count+每组至多 256 个 expected chunk ID 核验、完整 BM25 hydrate、开始和发布两次 cache 失效。registry 不可读保留 publication_unavailable/degraded，未知为 None。与同一源精确关联但缺身份的 managed 命中不能变 legacy；tombstone 不随展示记录删除。
- 决策：accepted，design gate 通过。单进程新内容及时可见与跨进程撤销安全是不同承诺；其他长期存活 worker 的 BM25 新数据刷新被明确排除。最终上下文检查后已经取得的有效快照允许生成受检回答，删除不会撤回所有在途内容；此线性化选择合理且已明示。

### F-TPC-17 — Recover the Same Document from the Same Original

- 步骤 1 核验：两层 finally 删除唯一临时原件，failed 记录被 Milvus 残留挡住重传，reindex 另建 UUID 并绕过 lease，parent 解析期原位写入等事实已独立核验。现有持久 registry 和 flock 是可复用基础，并非需要全部重写。
- 步骤 2 触发：解析/embedding/第 N 批/派生同步/发布前崩溃均可能留下仅有碎片而无恢复原件的状态；完整成功上传且用户另存原件的常见路径不能抵消恢复缺口。不声称已实际丢失用户文件。
- 步骤 3 成本：追加模块级资产目录、原子文件写入和每文档统一恢复流程属于中等范围；不需要对象存储、外部任务队列或分布式事务。按持久恢复与热路径约束为 High。
- 步骤 4 范围：REQ-007/008，5b 保留成功接收后的原件，失败保持同 ID 与隐藏状态；md 兼容入口也进入同管线。完整删除后清理自身原件、失败可重试是必要边界；永久保留已成功删除的原件并非可接受替代。
- 步骤 5 替代：接受 `:24-28` 的服务端 ID/hash 路径、原子保存后登记指针、受 lease 保护的恢复与固定版本下载端点。与 critic `:532` 一致，实施应把适用目录的持久化纳入崩溃契约，hash 校验与返回须针对同一受控版本；不能先检旧路径后返回已替换的新文件。旧无原件数据明确不可恢复，不伪建链接。
- 决策：accepted，design gate 通过。同 hash 不同 ingestion_generation 对应同一原件字节，允许下载是足够小且正确的版本契约；generation 仍区分索引/parent，不能把新 chunk 身份混给旧引用。

### F-TPC-18 — Keep Citation Identity Through the Whole User Path

- 步骤 1 核验：解析有 page，而 SourceDocument、Fast 来源转换、保存 AI message、history API 和前端加载分别投影丢失定位信息，critic 的断链结论成立。底层 message serializer 本来支持 additional_kwargs，支持小范围接通而非新增历史存储。
- 步骤 2 触发：普通 PDF/多页证据首次回答即丢位置，重新打开会话又失去原来的来源；按 filename 拼链接还会错指同名新版本。人工纠错、纯工具和旧记录没有原文身份时，不应强行生成文档链接。
- 步骤 3 成本：统一可选 citation schema 并贯通已有转换点成本有限，用户获得可核验原文直接受益。按证据热路径为 High；这只是现存定位缺失，不据此宣称发现权限泄漏。
- 步骤 4 范围：REQ-008/009，5c 的 JSON/SSE/Fast/Thinking/history/UI 必须一起验证，维持最终 kept-set 顺序与编号、unknown score；不要求全文检索 UI 或内嵌 PDF 编辑器。页/章节标签和原件附件下载符合已接受范围，不能称为已实现页内浏览器跳转。
- 步骤 5 替代：接受 `:32-34,42` 的同一安全快照、显式 legacy unknown、页面内存 key 与 header fetch→blob；地址由固定相对端点和可信字段构造，不能信任 evidence 任意 URL。两套 memory fake 与所有新路径同步密封，前端 build 和带截图的 Playwright 是本阶段交付门禁，首次响应通过不等于历史链通过。
- 决策：accepted，design gate 通过。无须为原件端点建设新的用户/租户权限系统；必须清楚现有 require_admin 只保护指定敏感接口，original_available 不是“当前用户已获权限”的声明。

### Security and Delivery Boundaries

本阶段 STRIDE 范围限新增原件/恢复边界：冒用通过 require_admin 与版本 ID 检查防护；篡改通过受控路径、文件摘要与 manifest 核验；信息泄漏通过禁止磁盘路径、key 入 URL/日志/历史，且仅返回白名单来源字段；执行/权限提升通过附件、octet-stream、nosniff 和拒绝任意 URL/客户端路径防护。原有 50 MiB 上传限制仍有效，未引入公开无界文件浏览。安全用例必须实际覆盖无权限、错误 hash、路径穿越和 HTML 下载，不能只检查路由签名。

Critical 0；High 19（F01–F18 加 D-04），全部 open。Stage 4 可进入最终矩阵复核，Stage 5 可以按分阶段设计编码；Stage 6 尚未批准真实验收指标或“先进”主张。本 reviewer 未运行测试/模型，未改业务/测试。

## Stage 5a/5b Independent Implementation Review — First Pass

本轮只读核验 publication registry/gate、Milvus batch/receipt/manifest/raw iterator、Hybrid/BM25/workflow/最终 prepare、原件保存/下载及 upload/rebuild/delete。首轮日志：5a 红 `14 failed`→绿 `14 passed`；读门禁红 `3 failed, 14 passed`→扩展 `152 passed, 2 warnings`，另有末尾 swigvarlink warning；5b 红 `5 failed`→绿 `22 passed`。这些是主代理实际日志，reviewer 没有重跑测试，也不将相互重叠的套件相加。5c 引用/UI 尚未实施，按阶段计划待做，不计为本轮遗漏。

### Accepted Mechanisms and Limits

- `document_registry.py:183-240` 在插入前持久撤销，manifest 非空/唯一且 generation 匹配才可发布；展示状态与 active publication 在同一 SQLite transaction 更新，删除展示行后保留 tombstone。`publication.py:22-33` 每次读事实，读取异常 fail closed；两 registry 连接、warm cache、丢身份及最终 prepare 的现有永久回归直接覆盖这些机制，原先“只改 failed 仍可检索”的核心缺口已经明显收窄。
- `milvus_db.py:659-730` 在 insert 前验证 dense 数量/维度/finite/非零、sparse 批次数量，并严格核对非 bool insert_count/唯一 IDs；未知回执不再冒充完整写入。`:732-768` 使用 Strong 总数与每批至多 256 个 expected ID 读回核验，`:940-951` 的 raw iterator 有 finally close。接受这些实现；当前 mock 不等于实际 Milvus 版本/API 的集成证据，不能据此推断生产吞吐或远端事务保证。
- `originals.py:15-63` 由受限 ID/hash/扩展构造资产路径，校验内容 hash 后 fsync/replace；下载校验后返回同一份 bytes，避免校验路径和实际返回文件之间的换版。`documents.py:825-843` 明确 header 管理员鉴权、409 版本冲突、attachment/octet-stream/nosniff/no-store。失败接收前登记 processing reservation 不等同声称原件可用：original_available 仍检查资产，且没有成功上传响应；不要求为此引入跨 SQLite/文件系统事务。
- 单服务进程的主索引刷新、跨进程撤销安全、最后 context 快照之后允许在途回答完成均是已经接受的有限契约。原件授权不是租户权限系统，original_available 不是当前调用者权限的声明。服务器本地有权限篡改目录的人不在本轮远程上传威胁模型内，不能把未证实的 symlink 假设写成公开读取漏洞。

### F-TPC-06 Implementation Addendum — Isolation and Consumer Semantics

- 步骤 1 核验：首轮 `documents.py:646-651` 用 source OR file_hash 清理，而 `:899-913` 的遗留 md 导入按 filename 各自 put、registry 没有 hash 唯一约束。`Fast._prepare_documents:169-171` 只返回 context/docs，丢弃新增 publication 降级；Thinking `_prepare_retrieval_evidence:509-532` 只传 facet coverage，空上下文或 workflow terminal 的 `:177-193,488-501` 仍可写 confidence=0。`Hybrid._ensure_sparse_indexed:615-635` raw hydrate 与 `documents.py:764-779` 写入同步之间没有共同幂等协议，`BM25.add_documents:89-99` 仅 append。以上均以首轮实现行号记录，后续修复必须另外复评，不能把源码正在变化视为已验证。
- 步骤 2 触发：遗留 A.md/B.md 内容相同，两个独立 ID 都可建立；处理/删除 B 时 hash OR 会删除 A dense，BM25 却仅清 B source，A publication 仍 indexed。workflow 已 accept 后 registry 不可读，最终 prepare 虽安全清空证据，Fast 消费者却丢原因，Thinking 可伪装为确定低置信/普通知识不足。空 BM25 在 dense 已插入、统一 BM25 同步前发生冷查询，可先 hydrate processing 的部分或全部行，之后全量 append；两个冷查询也可各自 hydrate。发布 gate 阻止处理中的内容泄露，但不会清除发布后的同 generation/chunk 重复评分。
- 步骤 3 成本：前两项影响文档完整性和不可用语义，按热路径最低 High 接受；第三项是并发身份幂等缺口，影响评分/名额与重复存储，不声称 dense 已损坏或已测得延迟。修复可限定在精确所有权、最终 publication 终态传播、canonical chunk 幂等，无需新索引服务。
- 步骤 4 范围：均为 REQ-007/008/009 已承诺的隔离、所有入口降级和同 ID 不重复。BM25 冷并发只在 BM25 通道启用/回退并实际冷加载时触发；默认可选通道关闭的主路径不受其可选候选问题影响。当前 `test_document_publication_api.py:28-45` 的 fake query 忽略 filter、delete 清空全部，仅有单文档；22 pass 不能替代双文档精确过滤和并发断点验证。
- 步骤 5 替代：接受主代理选择 canonical document_id 清理 managed，legacy 仅精确且可证明归属的 source aliases，不用全局 hash OR；既有同名不同 canonical ID 也不能被 legacy 分支覆盖。最终 prepare 应保留 publication.available/reason，经 sync/async/stream 传播不可用的 None/degraded；已确认删除与不可读须区分。BM25 可采用按 canonical doc/generation/chunk 幂等同步，或等价的冷加载/写入共同快照协议；仅在写路径先 remove 不足以防迟到 cold snapshot 再 append。
- 决策：accepted，保留 F06 open。另 `workflow.py:621-649` 在 publication 检查前融合缺代际的 managed RAPTOR/visual；最后 `:73-81` 任意移除即整次拒答，可能挤掉/连带拒绝本可用的 dense 证据。建议入融合前安全排除并携带 degraded，或对保留集重新评价；仅限启用可选通道，不要求本轮建设高级索引代际。

### F-TPC-17 Implementation Addendum — Recovery and Destruction Boundary

- 步骤 1 核验：首轮 delete `documents.py:869-873` 先删除 registry 展示行，再删除原件；try/except 只补偿可捕获异常，不能补偿进程终止。遗留导入 `:901-912` 在 lease 外读 existing，未在 lease 内复查 tombstone/当前身份。下载有 require_admin，而 DELETE `:846-847` 没有依赖，`api/main.py:376` 也没有 router 级鉴权。
- 步骤 2 触发：进程终止在 listing 已删而原件未删时，资产留下、正常重试却 404；已删除 md 仍在遗留目录时可能被自动重新注册，lease 前后状态变化也会使用陈旧 existing。普通 API 客户端可从列表取得 ID，然后无管理员凭据永久销毁新增原件。旧 DELETE 本来就公开，这是历史事实；本轮新增影响是把唯一恢复资产也纳入永久销毁，不夸大为新出现的全站权限漏洞。
- 步骤 3 成本：删除原件后最后移除展示身份、保留 tombstone；导入在 lease 内重查当前身份与 tombstone；DELETE 使用既有 require_admin，均可小范围实现。崩溃安全与新增敏感资产销毁为 High；不要求新建用户/租户系统。
- 步骤 4 范围：REQ-007/008 的同 ID 恢复、成功删除清资产和新增原件 STRIDE 边界。删除鉴权改变外部接口，需 design/CHANGELOG/API 明确，5c UI 使用同样的内存 key/header 请求；不借本项扩散所有历史 write endpoint。
- 步骤 5 替代：认可 critic 提出的原件先清、展示行最后删及 lease 内重查；根 AGENTS 敏感端点 require_admin 已给出可复用机制。单纯要求调用者自律或依赖 CORS 不等价于资产销毁鉴权。无凭据测试必须确认 publication、registry、dense/BM25 和原件均未改变，有凭据才能完成删除。
- 决策：accepted，保留 F17 open。与 critic 已交叉认可同 hash 清理、删除中断与删除授权；本轮新增原件格式/长 source/路径/历史恢复补充由主代理继续验证。F18 仍待 5c，当前不作实施接受。

### Delivery Gate

5a/5b 的基本安全发布和原件留存路径已见实现与红绿证据，但以上 consumer、跨文档、冷加载并发及销毁边界尚不能由首轮日志关闭。仍不标记任何 finding closed；本轮未运行测试/模型，未编辑业务或测试。

### Stage 5 Cross-review — F06/F17 and F19

已正式读取 critic `:534-581`。F06/F17 的交叉结论与上述独立论证一致。补充认可 F06 的两个反例：`Hybrid._ensure_sparse_indexed:615-616` 将任何非空 built 当作完整冷加载，而上传直接 `BM25.add_documents`；冷进程先上传 B 再首次读，会遗漏磁盘既有 A。原件改存 hash 文件名后，长 multipart 展示名不再先受本地 basename 长度约束，Milvus 的 source 截断会破坏 publication exact source 比较。两项均在本阶段完整可见性范围，修复成本有限；分别接受独立 hydration 完成状态/同步协议，以及 claim/save 前的明确支持长度验证，不要求任意长名称或跨服务索引协调。对应永久回归与红绿由主代理补，不能用当前单文档 fake 证明。

**F-TPC-19 — accepted**：

- 步骤 1 核验：`document_registry.py:254-274` 的 key 包含 chunk_id，每个不同 chunk 都执行 SELECT 与 json.loads 同一完整 manifest；`bm25_retriever.py:229` 输入是 corpus 快照而不是 top_k。critic 的源码事实成立。
- 步骤 2 触发：一个已发布文档有 N 个不同 chunk，单次 BM25 请求的 lookup/解码各 N 次；manifest 本身长 N，list membership 亦线性。小文档不会立即形成可感知慢请求，但没有固定 top_k 上界可反证大文档场景不可达。
- 步骤 3 成本：文档级状态重复加载可在同一次 snapshot 内复用，改动范围有限。按仓库热路径规则为 High；这里只确认操作次数与 O(N²) 成分，不声称已有具体时延/QPS 事故，也不把它排名为真实主瓶颈。
- 步骤 4 范围：REQ-005/007 的请求有界工作和新鲜发布门禁，本阶段新增检查直接引入该成本，不能留给未经验证的真实模型 benchmark 才处理。
- 步骤 5 替代：接受一次 SQLite read snapshot 内按 document/source/hash/generation 缓存 row 与 frozenset；调用结束丢弃，下一请求必须 fresh。这是满足同一新鲜度不变量的具体修法，并非批准跨请求状态缓存。操作计数回归加跨连接两次调用间撤销，足以验证算法变化与安全性。
- 决策：accepted，F19 open，待实现、永久回归和最终提交。新增后 Critical 0；High 20（F01–F19 与 D-04），全部 open。

## Stage 5 Implementation Re-review and Citation Chain

独立只读复核本轮修复、永久回归和截图后，交叉读取 critic `:583-592`。认可 F19 的具体实现；认可 F06/F17/F18 下列已修部分。没有修复 commit，仍不标 closed；Stage 5 尚有下列四项有限剩余，不扩大审计范围。

- **F19**：`visible_metadata:258-284` 每次 fresh SQLite snapshot 中按 source/doc/hash/generation 复用 row/frozenset；`test_document_publication.py:288-305` 用 200 chunk 确认一次 SQL/一次解析，另一个连接撤销后同 reader 下一调用立即隐藏。接受算法修复与新鲜度证据，不推断实际 QPS。
- **F06 已修**：`MilvusManager.delete_document_rows:973-990` 完整读取候选后在 Python 精确核对 canonical owner，仅将无 canonical ID 的精确 legacy source 纳入；按主键每批 256 删除并重查。真实 Milvus Lite 测试 `test_document_manifest_milvus.py:8-67` 覆盖 270 chunk、共享 hash 与同 source 不同 ID 保留，使用明确 fake embedding，只证明真实存储契约。BM25 独立 `_hydrated`、同锁 load/merge、managed add 幂等，覆盖先增量后 hydrate 与 hydrate 后重复增量。500 UTF-8 字节入口上限和最终 prepare 的 None/degraded direct-consumer 修复符合原设计。
- **F17 已修**：DELETE 已有 require_admin；原件先清、listing 最后删，清原件处中断仍保留 failed locator；legacy 导入在 lease 内重读并阻止墓碑自动复活。原件路径拒绝跨 identity symlink。七种格式恢复回归验证同一保存路径/字节再交给对应 parser；其中 PDF/DOCX/PPTX/HTML parser 是密封 fake，不能声称已测真实文件解析质量。
- **F18 已修**：`citations.py:10-54` 与 SourceDocument 保留受限位置/版本字段；Fast 与 Thinking 经 JSON/SSE、AI additional_kwargs、history 到 Vue sources。`test_answer_publication_api.py:115-179` 的 mode/stream/include_sources 共八组合确认来源与历史同快照，完整已返回摘录不再仅剩 500 字。两套 fake memory 都保留 additional_kwargs，新增资产路径已密封。UI 固定相对 ID/hash 下载地址、header 凭据、组件内存 key、版本冲突/授权失败提示和 blob 下载符合约定；已实际查看展开摘录/下载鉴权截图，摘录有独立滚动区域。浏览器测试对 history/download 使用 route fixture，后端 ASGI 测试另验真实转换链，不能把两者表述为真实模型浏览器验收。

### Four Remaining Implementation Items

1. **F17 当前身份 vs 历史墓碑**：`source_deleted:287-293` 按 filename 任意旧 deleted 行，`_reindex_all:943-945` 又把它用于现存新 ID。A 删除后用户显式同名上传 B，B 的失败恢复/正常重建会被 A 墓碑永久挡住。事实已核对，上传路径允许新 ID，故可达；小范围修复与恢复影响相称，仍属 REQ-007/008。接受只用 source 墓碑约束无当前记录的自动 legacy adoption、现存记录按自身 ID 判断；不削弱禁止自动复活。
2. **F06 公开 API 传播**：direct Fast/GenerateSkill 已正确保留 publication，但 `chat.py:778-789,1296-1307` 和 `_build_metadata:548-610` 尚未透传 retrieval/generation diagnostics；Fast 默认 refused=false，HTTP 调用方仍无法识别 publication_unavailable。现回归只直调 core，不能反证封装遗漏。接受四种 mode/JSON/SSE 的安全 primitive diagnostics/终态贯通，并固定 HTTP 回归；无需暴露原始 facet 文本。
3. **F06 Graph 候选顺序**：RAPTOR/visual 的入融合前 gate 已见源码及 43 pass 日志。Graph 仍先在 `Hybrid.retrieve:898-917` 融合/裁剪，`:932` 才统一 gate，缺代际 managed graph 命中可挤掉本可用 dense。可触发范围限启用 Graph；无内容越权，但违反主通道可继续工作的设计。接受与 RAPTOR 相同的候选前置 gate/降级记录，不要求新建图代际 schema。
4. **F18 section 存储 carrier**：critic 所指 `format_parsers.py` 的 DOCX/PPTX section 是既有字段，当前 Milvus extra_output_fields 确实遗漏；citation fake E2E 在读回后注入，不能证明真实 roundtrip。接受仅补该字段及 insert→search/raw iterator→citation 回归，不扩无来源定位信息。

上述四项的事实/可达性均经源码独立核验；成本有限且在本阶段范围，均 accepted，分别延续 F06/F17/F18，不新增重复编号。文档/API/CHANGELOG 与最终完整后端矩阵仍属于交付门禁。

### Read-only Validation Evidence

已读本轮 review 红 `6 failed, 22 passed, 2 warnings`→绿 `30 passed, 2 warnings`；backend expanded `160 passed, 3 warnings in 27.44s`，均另有退出 SWIG warning。真实 Milvus `1 passed, 1 warning in 3.39s`。citations 红 8 fail→绿 `8 passed, 35 deselected`；UI 红 2 fail→绿 `2 passed`，build 成功。完整 UI 首轮日志尾部为 28 pass/1 skip 并列出失败，后续 `stage5-ui-matrix-green.log` 为 `32 passed, 1 skipped in 14.8s`，只接受后者明确范围，不把 skip 算通过。optional 红 1 fail，第一份 green 仍 1 fail/42 pass，最新 green2 才是 `43 passed in 5.84s`，不抹掉中间失败。本 reviewer 没有运行这些命令。

## Stage 6 Independent and Cross-review Gate

独立阅读 `stage-6-design.md:1-37`、现有 load_test/paired benchmark/env 初始化与 judge 后，交叉核验 critic `:594-619` 的 F20 和修订门禁。**设计门禁通过，可进入 Stage 6 红测试与实现。** 此结论不表示隔离 runner、指标修复或真实测量已经完成。

### F-TPC-20 — Enforced Measurement Boundary

- 步骤 1 核验：`utils/env_utils.py:11-16` 自动 dotenv 发现并不受新 cwd 的充分约束；旧 paired runner 按特定 env 路径隔离、摘要仅 HEAD+diff。`scripts/load_test.py:30-34,65-80,100-127` 仍允许 HTTP200+任意 token 成功、缺首正文用结束时间/0、空分位为0。初稿要求测试矩阵与正式计时并跑，会引入可解释不了的本机负载。critic 的事实成立，但新 runner 尚未实现，不能据此宣称已经污染生产数据。
- 步骤 2 触发：父进程/仓库配置可覆盖相对路径或切换远端 provider；error 后 done、空 token、截断等可被旧脚本计成功；仅汇总评分子集会遮蔽请求失败/未知。共享 Ollama 模型已驻留时，HTTP 进程重启也不证明模型冷启动。旧现象可由确定性输入复现，不依赖假设极端真实模型故障。
- 步骤 3 成本：验收进程启动前强制配置与有效路径校验、显式样本计数、SSE 状态机和实际身份记录属于有限工具改动；影响是测错对象/损坏数据与失真证据，按配置失效边界 High 接受，不升级 Critical。
- 步骤 4 范围：REQ-010/011 的隔离真实验收及不可用语义。无需为了排除外部共享 GPU 用户而停止共享服务；可以注明外部负载不可观测、已知争用则标 contended，不冒充安静容量基线。无需人工标注未知业务数据，固定自建规则集只能说明受控规则通过率。
- 步骤 5 替代：最新版 `:19` 在任何业务 import 前禁 dotenv、强制 local embedding/loopback Ollama/no API fallback，并逐项核对有效路径（含 legacy/backup/judge）在新根内；`:12` 固定全计划/协议成功/失败/可判定/通过/未知分母，空成功分位 None；`:20` configured 与 loaded 分开、前后核对 actual digest/revision，unknown 不宣称配对可比，cold 只指应用进程/缓存；`:31` 正式计时与完整矩阵互斥。满足原目标，接受这些具体门禁。
- 决策：accepted，design gate 通过，F20 open。未知模型身份可保留带限定的单次观测，但不能作为同身份配对成绩；身份漂移或失败样本不得悄悄删除。代码摘要须涵盖未跟踪业务源码，不能以 .env/私有语料充当源码身份或导出凭据。

离线三项指标的完整判定修复继续归 F01/F04：任何 unknown→None、total/judged/unknown/coverage 及已评分分母，保持 tuple 形态是可行兼容方案；新版本2仍需实际红绿证据，版本号本身不能证明部分核验满分已消失。当前 Critical 0；High 21（F01–F20 与 D-04），全部 open；不伪填 commit、不宣称当前实现达到顶尖项目排名。

## Stage 5 Final Four-boundary Re-review — Implementation Accepted

按主代理限定，仅复核上一节四项，不扩大审计面。独立源码/日志核验后，再交叉读取 critic `:621-633`，与其四项限定实施接受一致。四项均已落实并有永久回归，**Stage 5 已识别实现缺口接受修复**；F06/F17/F18/F19 仍 open，等待最终适用矩阵、交付文档和真实修复 commit，不将本裁决误写为合并 closed。

- **F17 当前 ID**：`DocumentRegistry.source_deleted:308-319` 可按 document_id 限定；legacy adoption `documents.py:928` 有当前记录时传当前 ID、无当前记录才检查 source 墓碑，重建 `:943-945` 同样复查当前 ID。`test_explicit_reupload_same_name_can_rebuild_after_old_tombstone:162-176` 经 HTTP 上传 A/删除 A，再显式上传不同内容同名 B，模拟 readback 失败后 reindex 恢复原 B，A 不复活。该触发反例已被消除，防自动 legacy 复活的旧回归仍保留。
- **F18 section**：`MilvusConfig.extra_output_fields:118` 加入既有 section；dense/native-sparse conversion 与 raw iterator 都使用该共用列表。真实隔离 Milvus 测试 `test_document_manifest_milvus.py:24-71` 在 270 chunk 中写 section，再经真实 raw iterator→citation_snapshot 核对章节，随后仍验证两批清理与其他 ID 保留。实际验证为真实存储+fake embedding，未把它称为真实解析器或 native sparse 模型测量。
- **F06 Graph**：`HybridRetriever._gate_graph:531-543` 对 graph 候选先用 fresh publication 交集，sync `:914` / async `:1070` 均在 RRF/最终名额选择前调用；`_publish_execution:505` 将 graph publication 降级保留。`test_graph_unversioned_hit_cannot_crowd_out_dense:377-413` 在 graph_weight=100、top_k=1 条件下分别走 sync/async，仍保留 primary，并断言 publication_filtered/degraded。既有“无身份图候选挤掉有效 dense”可达路径已修，无需替高级通道扩展代际 schema。
- **F06 HTTP 终态**：`chat.py:548-574` 只输出允许的 primitive diagnostics；Fast JSON 从 result、SSE 从 done 取 diagnostics，Thinking 合并 retrieval 与最后 generation_coverage，SSE 同序累积。`:640-648` 对不可用强制 confidence=None/unknown、refused=true 并保留 publication_unavailable。四组合 `test_registry_unavailable_survives_http_metadata:115-131` 经真实 HTTP 封装确认消息、诊断、未知置信和拒答，且内部异常细节不在 wire。原 direct-consumer 回归没有被冒充 HTTP 覆盖，本次确实补到了公开边界。

只读日志：`stage5-final-boundaries-red.log` 为 `8 failed, 1 passed, 85 deselected, 1 warning`；`valid-red.log` 为 `3 failed, 26 deselected, 1 warning`。随后 `green.log` 实际是 `2 failed, 92 passed, 3 warnings in 21.85s`，另有退出 SWIG warning；两失败均在 Graph 用例末尾误放旧 RAPTOR 的 `batch` 断言导致 NameError，日志已显示正文保留和降级断言先通过。当前用例移除误置断言后，`stage6-contracts-green.log` 为 `51 passed in 4.75s`，包含 document_publication 全文件/Graph 两路径；其余三项已在前次 92 pass 中通过。保留这两个不同套件范围，不合成虚构全套一次全绿。本 reviewer 未运行测试或模型、未修改业务/测试。


## Stage 6 Initial Implementation Review

限定复核 `acceptance_runtime.py`、`run_acceptance.py`、`acceptance_support.py`、`load_test.py`、`run_paired_benchmark.py` 与 `agent/eval/judge.py` 对 Stage 6 已接受门禁的落实；不运行测试、模型或完整矩阵。**接受已落实契约，F20 的验收失败记账仍需修复；尚不接受真实测量结果或最终 runner 验收。**

### Accepted Implementation Evidence

- `acceptance_runtime.py:49-96` 以限定宿主环境启动，强制关闭 fakes、禁 dotenv、local embedding 与固定 loopback LLM，去除继承业务凭据；`:99-135` 在业务启动前重定向模块路径、核验路径包含关系并显式设置独立 SQLite session singleton。对照相关模块的 lazy 默认路径、`tests/conftest.py` 密封清单与 `api.main` 启动顺序，未发现本轮初版必然写入生产库的证据。`stage6-preflight.log` 记录 configure exit 0 与隔离根内 sessions.db；这只验证初始化，不是模型/HTTP 测量通过。
- `load_test.py:49-101` 要求 HTTP200、非空正文、唯一 done、无 error 且拼接正文等于 full_response；无首正文为 None。`acceptance_support.py:26-53` 保留所有样本分母，未知不进入已判定质量分母，空成功分位为 None。已有永久用例覆盖缺 done、空正文、error 后 done、正文不一致及重复 done。
- `weights_identity:56-80` 读取本地权重/配置摘要；runner `:270-275,316-344` 区分前后本地权重、代码与 Ollama digest，并要求各场景实际 loaded path 和 Ollama ps digest 匹配。未知身份不会取得 comparison_eligible。此机制比仅配置名摘要充分；还需封闭身份缺失/漂移与实际运行证据，不能仅因存在判断式就宣布真实模型可比。
- `judge.py:499-510,609-618,740-744` 对任一未判定声明返回整体 None，完整判定才给数值，保留 tuple 并写覆盖。`history.py:129-135` 已保留各指标有效 case IDs，分母可追溯。三个 metric 的新 golden 验证完整/部分/全未知；没有再以部分核验子集冒充整体满分。
- 只读日志 `stage6-contracts-red.log` 为 19 failed；`stage6-contracts-green.log` 为 51 passed in 4.75s。该绿包含先前 Stage 5 Graph 修正和本轮合同测试，不等于全部 runner 分支通过；新 dotenv 子进程测试在本轮读取时尚无绿色执行证据。

### F-TPC-20 — Failure Accounting Addendum

- 步骤 1 核验：`run_acceptance.py:293-315` 将 memory 子进程非零记为 error，但 `:347-355` 总退出条件只看 HTTP quality/comparison_eligible。`subprocess.run(timeout=300)` 的 TimeoutExpired 没有被收束到最终报告；runtime `:191-209` 允许 retrieve_semantic 返回 None 后正常产出。另 `quality:63-70` 仅凭 refused/泛化拒答词接受 unanswerable，未先区分 publication_unavailable 或预算终态。
- 步骤 2 触发：其余 HTTP 样本全部通过且身份稳定时，memory 子进程非零仍可 exit 0；内存测量超时会跳过 after 身份与最终汇总，虽然此前场景文件尚在。HTTP200 且正文/唯一 done 一致，但 metadata 表明 publication_unavailable、refused=True 时，当前 unanswerable 会计为已判定通过；协议成功不能证明题目被正确回答。critic 的独立消息确认了这两个可达分支，正式报告待交叉。
- 步骤 3 成本：有限工具层修改：为 0/50/500 冷暖六计划样本完整记录成功/失败/未知，捕获超时/缺文件并保留最终报告，显式影响总体验收；质量函数在明确系统不可用/预算终态时返回 unknown。无需修改生产推理策略或调用真实模型即可做永久回归。影响是验收假阳性，沿用 F20 High，不新开重复编号。
- 步骤 4 范围：`stage-6-design.md:12,26-27,37` 已要求失败/未知分母、真实记忆成本与失败证据。正常 weak/empty 的知识不足拒答可以满足 unanswerable 规则；不能把本项扩大成“所有拒答都错”或要求人工业务盲测。
- 步骤 5 替代：报告明确标 partial 并返回非成功也可等价，但不得只在内部字段保留错误而对全任务给成功。实际路径失败时保留已取得样本，不把其改写为不存在。决策 accepted，F20 open，待永久回归与修复复评。

### F-TPC-01 / F-TPC-04 — Coverage Reporting Remainder

零声明/无 context 的 early return（`judge.py:469-478,592-595,721-730`）已正确给 None，但 rationale 尚无 total/judged/unknown/coverage；这是既有覆盖报告契约的有限缺口，不是仍有伪满分。可在原 finding 内补零声明及无 context 的可解析覆盖，coverage 无有效分母时保持 unknown 语义。当前没有真实模型结果；paired 新增 registry/originals 隔离与未跟踪源码摘要已见代码，其既有配置 fingerprint 不能单独作为实际加载模型证据。


## Stage 6 Tool Re-review — Formal Measurement Gate Accepted

独立复核限定修补后交叉读取 critic `:635-667`，四项 F20 实施门禁及 F01/F04 的 early-return 覆盖补充均接受。**最终矩阵结束后，可进入正式模型计时。** 计时仍须在全新隔离根、约定 clean local 外层环境运行，并与测试矩阵及业务代码编辑互斥；没有测量数据时不预先认可质量、延迟、容量或排名。F20 仍 open，等待实际测量/最终矩阵/交付与真实提交。

- **步骤 1 核验**：格式化后 `run_acceptance.quality:65` 在题目规则前识别 degradation_code、publication unavailable、预算 stopped/denied/timed_out 为 None；正常 empty/refused 对照仍可判定。`measure_memory:292` 将超时/非零/缺文件或 JSON 错误变成受限报告，`validate_memory_report:83` 固定六个计划样本；最终 `run_acceptance:385` 要求 memory 全通过或显式 skip。`ollama_identity:110` 对连接/HTTP/JSON 错误返回 unknown，最终核本应用 loaded.llm 与已解析 embedding/reranker。paired `run_spec:354` 改经 bootstrap，`identities_comparable:433` 要求每个 child 的前后权重/代码/loaded 证据有效且跨 run 一致。
- **步骤 2 触发反证**：原“HTTP 全过而 memory 失败仍整体成功”的分支已由 summary.passed 挡住；原“publication 不可用拒答算答对”已在相同输入上返回 unknown，全部计划分母保留。Ollama 探测失败不再使最后未知报告直接丢失；错 loaded.llm、权重漂移仍落 artifact 但返回非通过。paired 的 cwd/默认模块持久路径不再指向仓库运行状态；通用显式 provider 兼容没有取消本次外层强制 local 的测量要求。
- **步骤 3 成本与效果**：修复限在工具/原评分分支，未以更改生产拒答策略迁就验收规则。六样本未知不算已判定成功，空成功延迟仍 None；不对模型实际输出或真实 embedding 成本作超出证据的保证。
- **步骤 4 范围**：满足原 F20 隔离、分母、身份与失败收尾要求；通用 paired API-provider 模式可运行但实际身份未知时不能 promotion，这个兼容取舍接受。本轮没有扩审新业务面。
- **步骤 5 替代与裁决**：原有限缺口已有直接实现，不需额外替代架构。accepted，工具实施门禁通过；不标 closed，不将 bootstrap 初始化当成真实模型测量。

`judge.py:469-478,592-595,721-730` 的零声明/无 context 早退现均带 total/judged/unknown/coverage，整体分值仍 None；补齐原 F01/F04 报告缺项。rationale 中零声明覆盖写 0.000 是“未发生核验”的展示，不能用它代替整体未知分值或声称完成完整核验。

只读 `stage6-isolation-green.log` 为 **36 passed in 6.46s**，没有 warnings；永久测试实际子进程分别执行 HTTP/benchmark configure，诱导 .env 不生效、至少 25 个有效路径留在新根、SQLite 文件生成。子进程没有执行真实模型。known/unknown/wrong_loaded/changed_after 四变体经过实际 runner.run() 核验最终 artifact 与退出码；memory 回归实际执行 TimeoutExpired 分支及纯 summary 的 runtime_failed/None，非零/缺文件在本轮按源码同收束出口核验，未宣称全部三分支都实跑。`stage6-followup-green.log` 为 **159 passed, 3 warnings in 24.80s**，另有退出 swigvarlink warning；不当作完整矩阵或零 warning。此前 memory 红是 helper 缺失，quality 红则确为三例 True→期望 None；保留两者不同因果强度。本 reviewer 未运行任何测试/模型。


## Real-run BGE Concurrency Repair — Independent Design Gate Accepted

仅审 `stage-6-design.md:39-47` 的真实崩溃小补充与相关现有调用入口；独立核验后交叉读取 critic `:669-686` 的 F21，结论一致。未运行模型/测试，未改业务代码。**设计门禁通过，可实施实例级推理互斥与永久回归；实际 CUDA 故障是否消失仍须修复后的 HTTP 并发摄入确认。** 原先 1787-pass 矩阵先于本修复，不能作为新代码已验收。

### F-TPC-21 — Shared FlagModel Forward Ownership

- 步骤 1 核验：现有 `models/bge_m3_embeddings.py:169-195` 只保护构造；`:284-291,318-325,357-364` 三个入口在同一 FlagModel 上直接 encode。已安装 `FlagEmbedding/inference/embedder/encoder_only/m3.py:339-346` 每次 encode_single_device 执行 model.to(device)/eval；其结果转换在本调用内部完成。`acceptance.json` 的六个场景均为 ingestion ReadError、两轮各四个计划问答均 unmeasured/unknown，首正文和成功延迟分位 None。六份 server.log 均在两条后台摄入重叠、FlagModel 加载完成附近终止；只读 dmesg 看到六条 python3/libcuda.so.1.1 segfault。该组合说明真实服务不可用，尚非 CUDA 栈的唯一因果证明。
- 步骤 2 触发：已有并发上传使用相同 embedding singleton，模型创建锁在 encode 前已释放，不能抵消重入。`test_bge_m3_concurrent_inference.py:41-59` 用共享状态 fake 分别从 batch/query/ColBERT 进入，`stage6-native-red.log` 为 3 failed / 1 passed，三个失败均为实际 overlap 断言，不是缺 helper 导致。异常释放用例原本通过，并不证明原实现具有互斥。单线程 memory 六样本通过、paired 四个隔离 run 通过，与“只在同一对象的并发调用出现”这一修复假设相容，但不能证明所有 GPU 并发皆不安全。
- 步骤 3 成本：一把适配器实例锁覆盖三处底层 encode，可保护设备迁移和整个共享前向，修改有限。代价是相同模型排队；必须保留该成本进入新并发计时，不使用旧单线程结果推断吞吐。非重入锁只包三个真正 encode 边界，不同时包 embed_query→encode_hybrid→batch 整条嵌套调用链；模型初始化在取推理锁前完成，不反向获取全局 factory/reset 锁。
- 步骤 4 范围：REQ-005/006/007 的热路径模型并发与摄入可用性，沿用 High 下限，不把发现升级为所有提供方/全部模型全局锁。独立 AutoModel late chunking 保留既有信号量，本轮不重构它。失败问答不能被补造正文或当作已测零延迟。
- 步骤 5 替代：只扩大构造锁保护初始化不足以阻止已加载对象重入；按入口分别建三把锁也不能保护交叉入口。最新版设计 `:45` 复用 `core/request_scope.py:123-134` 的 sync_budget_lock：限时 acquire、锁后重新检查剩余/关闭状态、finally 释放；无预算摄入正常串行。A 占用、B 排队预算关闭后不得 encode、C 可继续的永久测试能约束新增排队行为，接受该最小方案，无其他 High 设计阻碍。
- 决策：accepted，design gate 通过，F21 open。需要先确定性红绿与异常/预算释放回归，再真实 HTTP 摄入/问答复测；若仍崩溃，应保留原始失败并继续查因，不能仅凭锁测试通过就声称 native 崩溃已解决。代码身份改变后重建正式 paired 基线。

### Evidence Accounting

只读 `/tmp/rag-closure-final-matrix-green.log`：**1787 passed, 6 skipped, 3 warnings in 144.32s**，另有退出 swigvarlink warning，为修复前完整矩阵。`/tmp/rag-closure-paired-20261022-v1/summary.json` 有四 run、comparison_eligible/order_independence/promotion 均 true；`/tmp/rag-closure-real-20261022-v1/acceptance.json` memory 六样本均已判定通过，但六 HTTP 场景均摄入失败，comparison_eligible=false。只将前两者作为定位对照，不拼成整体端到端验收通过。新 F21 纳入跟踪后为 Critical 0 / High 22（F01–F21 与 D-04），均未伪填修复 commit。


## Real-run Facet and Probe Repair — Independent Design Gate Accepted

限定复核 `stage-6-design.md:49-53`、planner 原拆分、runtime 路由顺序与 v2-smoke；独立核验后交叉读取 critic `:688-711`，接受 F22 与 F20 的限定裁决；**两项设计门禁通过，可写红测试并实施。** 不更改受控题目，不降低证据阈值，不放宽 actual identity；本轮未运行模型或测试。

### F-TPC-21 Implementation and Limited Real Recheck

新 `models/bge_m3_embeddings.py:147,285,322,362` 使用同一实例锁，三处底层 encode 均经 sync_budget_lock；载入发生在该锁之外，原 AutoModel 信号量不变。query representation 的 forward count 在锁后递增；嵌套 embed_query→hybrid→batch 没有重复获取同一非重入锁。永久队列测试 `test_bge_m3_concurrent_inference.py:79-128` 覆盖 closed/stopped/deadline，B 不前向且 C 可继续。

只读 native-budget 红 **6 failed / 1 passed**（三重入与三队列边界）→native-green **85 passed in 8.32s**。v2-smoke 两份上传仍在同一秒进入后台摄入，随后两份原件 GET200 且 runner 的 hash 校验顺利完成，四条 SSE 均 protocol ok。接受 F21 已识别并发缺口的实现与此有限反事实验证；它增强了原修复机制的可信度，不证明所有 CUDA 崩溃的唯一原因或所有负载都已稳定。仍需最终矩阵与所有正式场景重跑，F21 open。

### F-TPC-22 — Facet Tail Decision

- 步骤 1 核验：`planner.py:174-180` 将无空格中文比较串按和/逗号拆分且不区分表达要求，原 query “比较晨星泵和暮云泵的额定压力，并分别给出数值。”确有三个候选方面。v2 comparison 的 required 三个 IDs、supported 两个、missing 一个，状态 weak/refused，与误将尾句作为证据目标相符。
- 步骤 2 触发：即使两份压力资料齐全，表达尾句自身并不是文档事实，单独相关度不足就会阻止生成；在线覆盖门禁是在忠实执行错误的计划。两份正文有数据并不能反证 planner 缺陷；也不能据此把逐方面核验整体撤掉。
- 步骤 3 成本：仅完整匹配限定表达句式的尾项、且剔除后保留至少两个非空实质方面，属于有限规则修复。不能用 startswith/contains “给出”之类宽规则；“并给出工作温度”“并分别给出数值误差”等实质要求必须保留。planner golden 加共享 workflow 正/反例可防扩大误删。
- 步骤 4 范围：本次真实比较误拒答的 REQ-004/010/011。既有 scoped facet IDs、阈值、最终 kept-set 核验及原问句保持；不重构全部中文语义拆分或用评测改题避开问题。
- 步骤 5 替代：直接降低支持阈值会恢复先前假覆盖，删除所有尾句则丢用户事实要求；当前严格尾句匹配是更小且可测试的修法。accepted，design gate 通过，实现/红绿与原问句真实重测待验收。

### F-TPC-20 Probe Route Addendum

- 步骤 1 核验：`api/main.py:459-467` 在有 web/dist 时先注册 `/{full_path:path}`，非 api 路径返回 SPA；`acceptance_runtime.py:280` 在 app 已创建后追加 `/_acceptance/identity`。v2 在该 GET200 后记录 JSONDecodeError，而 comparison_eligible 仍 false，未把 HTML 当真实身份。
- 步骤 2 触发：正式前端构建已经存在，故 smoke 真实走此路由顺序。没有前端的测试 app 不触发，不能当作反证。
- 步骤 3 成本：只在验收 runtime 把专用 APIRoute 放到 catch-all 前，配已有 catch-all 的进程内 HTTP 回归确认 JSON。无需修改生产应用或禁用 SPA，更无需放宽 JSON/identity 检查。
- 步骤 4 范围：F20 对真实身份必须可核验的工具缺口；该端点仅存在于隔离 loopback 验收进程，返回已有受限 loaded 字段。
- 步骤 5 替代与决策：直接前置专用路由符合设计，accepted，F20 open，待红绿与真实重测。现有诊断失败仍需原样保留，不能倒写 v2 为可比。

v2-smoke 只含 **Fast / concurrency=1 / 一轮四题**：4 succeeded、3 quality_pass、1 comparison 规则失败，unknown=0；最后探针 JSONDecodeError，identity_stable=true 但 comparison_eligible=false。它是定位 smoke，不是全部 mode/concurrency 的新容量基线。本 reviewer 只读现场并修改评审归档。

F22 纳入后当前 Critical 0 / High 23（F01–F22 与 D-04）；新设计接受不等于已实现，更不等于 closed。


## Final Scoped Implementation Review Before Real Results

按主代理冻结源码后的限定任务，仅复核 F21、F22 和 F20 identity probe 的实现及已经完成的测试日志；独立核验后交叉读取 critic `:713-721`，限定实施裁决一致；不读取进行中测量作提前结论，不运行测试/模型，不改源码。**三项已识别实现缺口接受修复，最终项目矩阵证据已读；完整真实验收结果仍待完成后单独裁决。**

- **F22**：`core/retrieval/planner.py:171-190` 只在 COMPARISON、去重非空 facets 至少三个、最后一项完整匹配有限表达正则时去掉该项；保留至少两个原方面，未动阈值、scope 或 kept-set。`comparison_facets.json` 固定原题和一种表达变体，明确保留工作温度、数值误差、只有单对象的情形。`test_facet_support.py:17-37` 经真实共享 workflow 对完整双证据接受、缺第二对象拒答，required 均为二；没有为提高分数改问句。额外事实尾项的具体证据在 golden，所有方面仍必须支持的通用回归继续保留，不将其描述成新写了额外事实专属 HTTP 测试。
- **F20 probe**：`acceptance_runtime.py:160-168,291` 在隔离 runtime 前插专用 APIRoute；生产 app 定义及 loaded 身份门禁不变。`test_acceptance_contracts.py:12-31` 先注册 SPA catch-all，再安装 probe，经进程内 HTTP 读回精确 JSON；普通 /application 仍返回 HTML。只有验收路径优先匹配，未用禁 SPA 或接受 HTML 规避真实失败。
- **F21**：`bge_m3_embeddings.py:147,285,322,362` 的同一实例锁与 sync_budget_lock 仍完整覆盖三处 encode，未扩大到 AutoModel；已复核的异常释放和 closed/stopped/deadline 队列回归保留。接受实现与此前 v2-smoke 有限实际对照；正在执行的两 mode×三个并发度不在本裁决范围。

`stage6-facet-probe-red.log` 为 **4 failed / 54 deselected**：planner golden 与两条 workflow 的实际 required 数失败；probe 是安装 helper 尚不存在的红测试，证据强度不同。green 为 **109 passed, 3 warnings in 18.97s**，另有退出 swigvarlink warning。

`/tmp/rag-closure-final-matrix-v2.log` 为 **1798 passed, 6 skipped, 3 warnings in 151.64s**，另有退出 swigvarlink warning。六 skip 明确为 OLLAMA_FULL_TESTS opt-in：checkpoint serde 两例、skills 两例、flywheel real judge 两例；不计入 passed，也不宣称这些模型测试已经执行。该完整矩阵在 F21/F22/probe 修补后完成，取代“只见旧1787矩阵”的待验证状态。既有 UI 的 32 passed/1 skipped 记录保持独立；本轮没有前端改动或新 UI 执行结论。

F20/F21/F22 状态仍 open：这次结论是实现/项目矩阵接受，实际模型质量与性能尚未裁决，且无修复 commit。其余历史修复的旧定向日志保留，最终 v2 矩阵统一作为最新项目验证证据，不能据此虚构修复提交。


## Real-run Grade Format Repair — Independent Design Gate

**Decision**: 接受 `stage-6-design.md:55–66` 的最小方案，允许红测试和实现；已独立核验后交叉 `critic.md:723–740`，F-TPC-23 为 accepted / design accepted / open。当前没有这次修复后的实现或性能裁决，不要求放宽问题、规则或预算。

### F-TPC-23

- 步骤 1 事实：`domain_profile.py:61–62` 要求裸 yes/no，`GradeSkill.chain:67–74` 却用 json_mode；已安装 LangChain `chat_models/base.py:2090–2091,2251–2265` 说明需自行提供 schema 提示，实际仅绑定 JSON object 后接 Pydantic parser。`Grade:113–138` 忽略未知键并以兼容便捷属性返回 False，`_parse_relevance:301–329` 直接调用该属性；provider 重试耗尽 `:272,299` 又返回 True。这两个方向均会把没有判定压成确定结果。
- 步骤 2 触发与反证边界：`validation/grade-diagnostic-before.json:69–78` 的隔离八参数题实际得到 `{"相关?":"yes"}`，两个合法字段均 None，旧 is_relevant=False。此文件是用结果来源重建上下文的计时后诊断，不是 v3 的原始调用抓包。Grade 是 retrieve 的条件边（`orchestrator.py:511–518,730–741`），结果 metadata 能进 trace/hooks，state 写入不会持久化；设计不新增 shared_state 是正确取舍。`metrics/integration.py:133–139` 已跳过 None，当前错误发生在上游提前转成 False，不能用既有 hook 作为不可触发证明。
- 步骤 3 成本与影响：明确两处默认提示、热路径三态解析和结果 metadata 的修改有限，却能避免格式失败冒充负分及故障冒充正分。按热路径最低规则为 High。已有 bounded rewrite、预算与最终证据/输出检查限制后果，未证明存在未检查正文泄露，也未把全部预算不足归因于错键。
- 步骤 4 范围：属于 REQ-001/005/010 的未知值、工作预算和真实测量契约；general 默认与 domain override 保持单源，公开 `Grade.is_relevant` 保留兼容，启动聚合签名补入 grade 两提示，metadata/私有解析语义变更在 CHANGELOG 说明。没有理由扩大为更换模型、自动提高预算或重写 Graph。
- 步骤 5 替代：仅扩大字典别名无法挽回已被 Pydantic 丢弃的 raw 字段；仅把异常统一改成 False 会继续污染未知值和指标；仅改 prompt 不能覆盖 provider 错格式/异常。接受提示契约与三态解析同时修复。合法单字段判定配合另一可选默认 None 仍须给确定 yes/no；实际提供的冲突、非法类型或不确定值为 None，不用全文子串猜测。
- 验证门禁：渲染 golden 必须实际展开 JSON 转义与证据围栏；合法正负、错键、可选 None、矛盾/非法值和 sync/async 异常先红后绿；真实 SkillResult 的 PARTIAL/None/degraded 与指标不记 0/1 必须断言。进程内 API 证明未知仍沿有限 rewrite，终态预算与输出检查不旁路；真实规范 JSON 正例及真正无关负例后，按原 48 请求、memory、paired 和矩阵重验。保持当前 finding open，不以设计接受代替这些证据。

**v3 evidence accounting**: 只读归档 `acceptance-v3-before-grade-fix.json`，六场景两轮共 48 次协议成功；Fast 24/24 规则通过，Thinking 16/24 通过、8 unknown，八条均有 grade 或 agent denied 计数，且 stopped=False，不能笼统称为全部全局 deadline 停止。identity_stable 与 comparison_eligible 均 True；两模式比较题 12/12 规则通过，支持 F22 原句修复。该有限语料结果不代表通用 RAG 排名，8 unknown 也不能全数归因本次格式缺陷。先前 1798pass/6skip/3warnings 矩阵属于修 Grade 前代码，修后须重验；本评审未运行测试或模型。


## F23 Implementation Re-review and JSON Preservation Addendum

**Decision**: 独立复核后交叉 `critic.md:742–759`：三态解析主体、默认提示、签名、未知有界 HTTP 路由的实现接受；五字段在真实解析链被预先裁掉的细化仍待小补实现回归。`stage-6-design.md:63` 已吸收完整 JSON 保留方案，设计门禁通过，不新增 finding。

- 五步复评：事实已核对 `GradeSkill:117–123,191–197,280,307,310–341`，旧 False/异常 True 已改为 None；合法单字段与可选 None 兼容，冲突/非法值为未知。同步/异步结果都为 PARTIAL/degraded，并仍向既有 rewrite 路由；预算专用异常优先，`Grade.is_relevant` 保持原公开行为。修复成本有限且属 F23 范围，不能用更大预算或所有异常按 False 的替代抵消未知语义。
- `domain_profile.py:61–69` 默认提示明确 JSON 与 binary_score，渲染 golden 使用 `DomainProfile.general()`；`api/main.py:190–200` 与 `api/routers/chat.py:713–726` 对同序六项提示求签名，包含 grade system/human。`CHANGELOG.md:49` 声明 None/PARTIAL/degraded 的消费兼容要求。
- `test_http_unknown_grades_keep_unknown_and_terminate:145–191` 使用真实 `_agrade` 和 Grade()，JSON/SSE 两入口经过 graph；after hook 捕获每个未知结果的 None/PARTIAL/degraded/rewrite。未改变默认限额，断言 grade/rewrite 各 2 次、agent 不超过 4 次并完整返回；每轮 fake AIMessage/tool_call_id 唯一，避免消息 reducer 替换导致测试假终止。原 `test_rewrite_budget_stops_real_graph` 只测 False，此新增用例补齐未知区别。
- 有限反证：实际链先 `with_structured_output(Grade, json_mode)`，会忽略 score/relevant/relevance；因此 raw canonical yes 加这三类别名 no，可先变成只有 yes 的 Grade，而直接 dict 解析会判冲突。没有实测模型生成该组合，不声称生产已发生；但设计承诺的五已知字段在真实链不一致。仅扩大 `_parse_relevance` 不足，接受 `with_structured_output(method="json_mode")` 保留原对象的最小替代。已读安装版方法 schema 默认 None（`langchain_openai/chat_models/base.py:2050–2058`），json_mode 使用 JsonOutputParser（`:2251–2265`），实际默认 factory `models/llm_models.py:123–132` 为 ChatOpenAI。旧 Grade 对象仍可供直接兼容解析，不改变 property。
- 验证边界：真实 LangChain JSON 解析链的 sync/async fake 模型响应须覆盖三别名冲突和合法单别名；无外网或真实模型依赖。现单位 provider_error 用 max_retries=0 证明耗尽出口返回未知，重复循环按源码同一出口核验，不冒称已实跑多次异常。原 JSON 补修、完整矩阵与修后同题真实诊断/48 请求仍待完成。

**Evidence accounting**: 原 grade 红日志为14fail/7pass，其中 golden KeyError 是误用裸 DomainProfile() 的夹具错误，不作业务红证据；签名红3fail/1pass。修正夹具后独立旧提示回放 golden 为1fail/2warnings，失败是实际渲染文本不符，两 warning 是已导入插件 assert rewrite。首轮green为1fail/80pass，后 `grade-green-v2` 为115pass/22.06s；未知图独立 `grade-bounded-unknown-v2` 为2pass/2.40s。两者不相加虚构一次117套件。辩护者仅只读日志与源码、编辑自身评审归档，F23 保持 open。


## F23 Raw JSON Implementation and Final Matrix v4

**Decision**: 独立核验后正式交叉 `critic.md:761–769`，F23 原 JSON 细化实施接受，连同前段三态/提示/签名/有界路由，本 finding 没有剩余代码门禁。最终修后真实正负诊断、原 48 请求、memory、paired 与修复 commit 仍待闭环；实现接受不等于 closed。

- `GradeSkill.chain:68` 仅省略 schema，继续 json_mode，保留完整对象供五字段判定。保留 Grade 对象输入的 model_dump 兼容及公开 property；没有增加 shared_state、提高预算或放宽最终依据检查。该小改解决此前已确定可达的字段预丢弃，成本与范围合适，无需另设 schema 或把未知改成确定结果。
- `test_grade_json_pipeline.py:14–38` 真实构造安装版 ChatOpenAI，只有 `_generate/_agenerate` 被替换成固定 ChatResult；ChatPromptTemplate、structured runnable 与 JsonOutputParser 实际执行。三别名 × 合法单字段/冲突/非法值 × sync/async 共18例，单字段要求 True，canonical yes 加相反/非法别名要求 None；并非只对本地 dict 自测。只读红日志18fail/2.18s，修后相关 combined 套件101pass/12.45s、无 warning。
- v3矩阵范围错误如实保留：命令额外将 tests/api 与 tests/integration 全目录交给 pytest，实际1fail/1834pass/6skip/3warnings/7errors，164.69s，另退出 SWIG。七个 errors 是手工函数 session_id/doc_id 被当成缺失 fixture，失败为真实 localhost 服务未启动的上传调用；`tests/AGENTS.md:13–17` 将这些列为手跑而非默认 pytest。该失败不是最终全绿，也不能当作已复现业务回归。
- 已读取完成的 `final-matrix-v4.log`：明确运行 `tests/unit/ tests/e2e/ tests/perf/ tests/integration/test_document_manifest_milvus.py`，结果 **1842passed / 6skipped / 3warnings，152.30s**，另退出 swigvarlink warning。三 warning 为两项 SWIG 导入弃用与 jieba/pkg_resources 弃用；六 skip 为明确 OLLAMA_FULL_TESTS opt-in 的 checkpoint两例、skills两例、真实judge两例，不计为pass。此矩阵覆盖修后当前代码；正式模型计时结果尚未读取/验收，未将确定性矩阵替代真实质量。

本轮仅编辑 defender/tracking，未执行任何测试或模型，未修改业务代码。旧失败与中间日志保留其原有时点，不相加为虚构套件，也不写不存在的修复 commit。


## Completed Evidence Audit Before HTTP Completion

**Scope and decision**: 独立只读 `stage-6-validation.md` 与已完成的 paired、grade diagnostic、matrix、lint、worktree preservation 成品。接受这些材料在下列边界内的可追溯性和表述；HTTP v4 与 memory 尚未作最终裁决，不提前验收整个 Stage 6。

- 四份归档 `paired-final.json`、`grade-diagnostic-final.json`、`final-python-matrix-v4.log`、`final-lint-v3.log` 与相应 /tmp 完成文件的 SHA256 一致。四个 paired run 的 before/after 都为源码 `6b3b55df8626124862a3`，两模型实际权重摘要不变、loaded 路径与 resolved 路径吻合；独立 collection/cache namespace，dataset/corpus 摘要和实际8行语料快照一致。根字段 model_fingerprints 明标 configuration_only，实际身份来自每 run model_identity，没有混用二者。
- AB/BA 四次是同一当前代码上的 control 旧路径与 treatment workflow 配置对照；其余 frontier/candidate-funnel 开关关闭。8 qrel、top-k4、repeats3 的质量指标无损，暖 P50 89.31/89.90→75.86/76.51ms、编码计数56→24支持限定收益。`run_benchmark.py:633–636,664–679,574–577` 表明摄入在计时查询之前，cold_ms仅首查询，warm只排除24次中的首条，并非“完整模型冷启动与全缓存命中”的对照。`run_paired_benchmark.py:459–472` 的顺序门禁只比较质量。`stage-6-validation.md:46–53` 已改为 First query/encoding counter、质量 AB/BA 一致性，不宣称 GPU kernel 数或统计时序独立；接受约15%暖收益和首查询未改善，不外推端到端、历史补丁因果或顶尖排名。
- 修后 grade 诊断保留5条实际 raw/parsed/rendered_messages，四条相关题均规范 `binary_score=yes`，真正无关植物材料为 no，全部 parsing_error=None。价格缺失例的 yes 仅表示文档与问题相关，不代表得到采购价格。上下文是原结果来源的重建，不能回填成 v3 当时原始输出；本小样本支持格式修复可用，不代替完整48请求。
- matrix归档与已接受的1842pass/6skip/3warnings及退出SWIG一致；lint日志列85个文件、5格式化/80不变、check通过、85 format-check通过，并记录AST unchanged=True。辩护者只读取既有执行结果，没有为此次审阅另跑测试、lint或模型；此前错误范围矩阵仍保留。
- 对 `worktree-preservation.json` 做独立只读核对：baseline manifest 658文件，快照本身所有SHA256吻合，当前0路径删除、69文件改变；pyproject.toml、uv.lock、package-lock.json与任务开始快照逐字节一致，HEAD仍为 `cfeb8c0c31b8ebb8448b99fb79b96b21169a697b`。这证明记录的路径/依赖/HEAD边界，并不把69份已修改内容宣称成字节未变或单靠计数证明每处语义保留。没有虚构commit/PR。

已正式交叉核验 `critic.md:771–783`，F20的配对身份及已完成测量证据、F23的真实正负格式诊断分别接受；所有finding仍open，等待最终HTTP/memory报告与规定的提交闭环。源代码和测试保持冻结，仅更新本评审归档。


## Final Independent Implementation and Evidence Acceptance

**Decision**: 在用户已确认范围内，REQ-001–011 的限定实现与验证接受，F-TPC-01–23 加 D-04 共24项 High均为 implementation / validation accepted；Critical为0。此结论综合各阶段已归档源码复评、永久红绿回归、项目矩阵、前端证据和最终真实成品，不把48个合成样本当作所有故障边界的唯一证明。没有修复commit，因此所有finding保持open，尚未满足commit-backed closed及合并门禁。

| Requirement | Accepted scope | Findings and evidence |
|---|---|---|
| REQ-001 | 严格布尔/歧义未知、原JSON三态grade、不伪造provider结果 | F01/F08/F23；trust/grade永久回归、真实JSON链18红→101绿、修后grade4正1负 |
| REQ-002 | 普通事实/短步骤覆盖、零声明与未判定保持未知、有限核验与发布组合 | F02/F03/F07/D04；声明golden/16与2上限/安全PII组合、HTTP发布回归；Fast未核验显式None |
| REQ-003 | AP累计Precision@k、未知覆盖、版本化历史与跨版本拒比 | F04；Stage1 eval回归、Stage6离线覆盖与最终矩阵，不拿旧版本成绩作新基线 |
| REQ-004 | scoped facet支持、去冗余选择、父段/过滤/裁剪后重检、纯表达尾句 | F09/F10/F11/F12/F22；Fast/Thinking/MCP永久正反例与真实比较12次规则通过 |
| REQ-005 | 请求归属、完整流/锁期限、终态短路、预算及发布前最后检查 | F03/F13/F14/F15/F21/F23；scope/取消/graph/API回归；最终254 started=completed且列明的异常计数全0 |
| REQ-006 | async owned drain、单例初始化/reset、内容/模型向量复用与SQL重检 | F05/F16/F21；Event并发/取消/更新删除回归，真实memory六样本暖文档编码为0 |
| REQ-007 | 严格receipt/manifest、撤可见与原子发布、fresh文档级lookup | F06/F19；部分失败/幂等/可选通道测试、真实Milvus270chunk、六真实服务成功摄入 |
| REQ-008 | 原件保留恢复、精确身份清理、管理鉴权与hash版本访问 | F17；封闭鉴权/删除/恢复回归，真实12次原件GET200且12份资产摘要吻合 |
| REQ-009 | version/chunk/page/section/摘录在JSON/SSE/history/UI贯通 | F18；永久wire/history/UI回归、32pass/1skip和截图；实际78处引用身份完整 |
| REQ-010 | 隔离、实际代码/权重/loaded身份、完整计划分母和限定结论 | F20/F21/F22/F23；final paired + acceptance + grade diagnostic；同代码配置对照，不冒充历史因果/业务盲测 |
| REQ-011 | 独立评审与红绿、适用完整矩阵、冻结源码/保护数据和既有工作 | 全部finding；1842pass/6skip/3warnings、lint85、UI32pass/1skip、preservation；无虚构commit |

### Final HTTP and Memory Evidence

- `validation/acceptance-final.json` 与 `/tmp/rag-closure-real-20261022-v4/acceptance.json` 字节一致，六个scenario的result sidecar也逐项等于aggregate。两模式×并发1/2/4×两轮共12pass，每pass恰好原来的4case；dataset与修前v3完全相同。独立复数48个HTTP200、非空正文、单正文token事件、ok与quality_pass均True，unknown=0；规则源码仍检查关键词/来源/原件或明确资料缺失，不把系统不可用/预算拒绝计成质量通过。
- 48份pre_publish receipt累计254 started与254 completed；denied/failed/timed_out/cancelled/in_flight/completion_unknown均0。pre_publish本来closed=False，不假称其已是owner最终close快照。Fast24仍为fast_mode/degraded/coverage=None；Thinking24的grounding coverage均1.0，总声明94、judged94、unknown0。它们是当前judge的声明判定，不是独立人工标注准确率。
- 78处引用都保留document_id、generation、file_hash、chunk_id与original_available，hash对应受控corpus。六服务各2次完整insert、2次original GET200；实际12份保留资产的SHA256对应两份原文。每个服务与memory的29项有效路径均在各自隔离根内。六服务均有shutdown日志，审阅时/proc没有匹配该验收根的自建runtime进程；未停止共享Ollama。真实下载使用loopback开发边界，生产拒绝无凭据访问的证据来自前述封闭E2E，不冒充本次带生产密钥验收。
- HTTP before/after源码都是`6b3b55df8626124862a3`，与paired一致；embedding/reranker实际权重摘要不变，各scenario loaded路径符合实际配置，Ollama模型digest一致且测前已驻留；identity_stable/comparison_eligible均True。没有用配置短指纹代替权重身份。
- memory计划0/50/500×向量冷暖共6，全部可评估且通过，无失败/未知。0条不编码；非空每次query只编码1次、返回5条，冷文档编码50/500、暖为0。50条首次约3998ms包括模型初始化，500条后续约598ms不能当作负复杂度趋势；可接受的机制收益为暖50/500约22.77/35.15ms且不重复编码文档，不能推断大规模召回质量。

### Remaining Limits and Delivery Gate

全部48规则通过不等于通用业务正确率或行业领先。Thinking四并发首轮P50/P95约80.61/100.27秒，首正文约80.59/100.18秒；每组仅4个样本，P95近似最大值，仍不能承诺低延迟SLA。逐声明核验与共享推理服务是下一步定位重点，但本次没有拆分排队与执行占比，不作确定的单因果归因；保留完整检查后发布边界；既有16/2/请求限额是资源保护，不是最优性能证明。范例从21模型操作/96.5秒到13/35.8秒是定位前后观察，回答长度与缓存不同，不能一概归因为本次修复的普适提速。

`stage-6-validation.md` 已明确这些限制，最终验证接受不要求增加前沿通道或更换模型，也没有把缺少人工业务盲测藏进成功分母。`whitespace-check.json` 记录cr-at-eol diff check为0；已独立对照原/现ChatView字节，混合CRLF存在于基线且两份均无行尾空格/tab，不建议为消除默认diff噪音改写整文件。完整矩阵、第三方warnings、手工脚本误收集失败与中间夹具错误均保留原始记录。

本轮仅做只读成品/源码/路径/摘要核验及自身评审文档更新，没有重跑测试、模型或修改冻结源码。已正式读回并交叉接受 `critic.md:785–818`：全部限定实施与验证接受、没有剩余已知实现门禁，commit仍pending/open。`stage-6-validation.md` 最末已将100秒的因果措辞收窄为定位重点，认可该限制。
