# Defender Review — Grounding Source Context

**Review date**: 2026-10-25
**Review scope**: `requirements.md`, `design.md`, `tasks.md`; Generate、evidence renderer、GroundingGuardrail 与 output guardrail 的实际数据路径。已按 defender 模板及 agent/core/tests 规范独立检查。

## Verdict

设计准入，可以进入既定红绿与实施复核；本次独立检查未发现新增 Critical/High。该判断仅针对最小输入修复的设计，未验证候选代码或真实模型收益，默认仍关闭。真实来源 NLI 与新 QA36 均 pending，不能据此授予第 3/4 步生产资格。

只补实际 generation kept-set 的编号、来源及正文是本次足够的最小方案。无需改变 claim 拆分、判定类型或分母，也不要求把所有非命题引导字符串变为 true。

## Independent Evidence

| Boundary | Evidence | Decision |
|----------|----------|----------|
| 已复现输入丢失 | `agent/skills/generate/skill.py:224`、`:711` 两入口传 `prepared["contexts"]`；`agent/guardrails/grounding_guardrail.py:136` 只补 `[片段N]`。恢复 run 原始第 6 条 judge 请求没有文件名，而实际 claim 指向 `[证据1] 来源=晨星泵.txt`。 | 根因成立；来源映射是可独立核验的事实，应补输入，不能删除来源声明。 |
| 实际 kept-set 与历史隔离 | `agent/skills/generate/skill.py:593` 先做预算处理，`:595–598` 随后把历史追加到 `prepared.context`；`:601–610` 的 legacy 路径没有结构化 evidence。 | design:15–17 只重新渲染 `prepared.evidence`，不复用混入历史的 context，不从去重 sources 倒推映射，范围正确。 |
| 编号与正文不扩充 | `core/retrieval/evidence.py:278–293` 一次枚举整份 evidence 并复用字段/边界转义。 | design:16 一次渲染、单个 list 元素可保留内层 `[证据N]`；外层 `[片段1]` 是容器，需真实 NLI 证明模型正确使用内层映射，不能仅靠 mock 宣称成功。 |
| 状态所有权 | `agent/AGENTS.md:44`、`:48`、`:53–54`；`agent/guardrails/manager.py:207–226` 合并生成结果并读 contexts/assessment。 | Generate 同时写自身 grounding 输入及拥有的 `retrieved_contexts`，维持 list[str] 和整键替换，能避免无缓存的后续护栏回到另一份依据；无需新状态键或实例级请求缓存。实施时同步说明该 opt-in 语义。 |
| 异常未知 | `agent/guardrails/grounding_guardrail.py:116–139` 空 contexts 保留原 split_claims 数量并返回 unavailable；`agent/skills/generate/skill.py:338–352` 原样记录 None/unknown/degraded。 | formatter 异常返回 [] 接入已有降级，不能改成 false/0，也不能为取得结果退回不完整来源材料。 |
| 检查复用与发布 | `agent/guardrails/output_guardrails.py:125–146` 优先使用已有 assessment；manager 仍执行最终输出检查。 | 保持正常每 claim 调用数、原重试预算及检查后发布。异常少调用只计降级，不计性能改善。 |

研究借鉴的边界准确：已独立查看 [ALCE 原实现](https://github.com/princeton-nlp/ALCE/blob/main/eval.py)，`compute_autoais` 定位引用文档，`_format_document` 将标题与正文交给 NLI。这里只采用核验输入具备实际材料身份的原则；不移植其额外调用、模型或基准收益。

## Retained Introductory Verdict

针对引导句 false 是否要求新增类型系统，按五步裁决如下：

1. **事实**：恢复 run 原始第 18 条请求确实返回 false，理由为声明未包含具体信息；同答案后续 3 条事实为 true。原记录为 4 条声明、judged=4、unknown=0、coverage=1、raw_score=0.75。
2. **触发**：原拆分器把“根据提供的上下文信息，岚桥采集器 LQ-6 的相关参数及限制如下”交给 judge，因此该 false 可正常出现。它未另加型号属性或参数结论，不能把所有正常 false 都当作调用失败。
3. **成本与影响**：修复来源身份直接解决可验证映射缺输入；增加命题分类、删除引导或强制改 true 会改变核验机制和实验因子，非本次必要成本。
4. **范围**：冻结 `thinking-qa-protocol-v2.json:quality_gate.grounding` 要求的是无不受支持的保留事实声明、完整覆盖及可用收据，并未要求所有字符串 true 或 raw_score=1。保留该原始 false 与 0.75 作诊断符合原文字，没有降低事实/来源/覆盖门槛。
5. **替代**：接受 design:7、:22、:38–40 的最小替代：保留完整 claim 列表、顺序、分母、原始布尔与分数，仅补实际来源输入。不会把其他含实质事实的标题一概豁免，也不回写旧结果为成功。

## Validation Boundaries

- 先冻结真实 9 条原 claims 与 kept-set、错误编号/存在但错配来源/越界编号/虚构来源/错误数值的精确预期，再三轮 source off/on。J 的有效预算及 none 固定，只有 source 输入因素变化；每个事实与来源的正确性逐项判定，非命题引导仍必须得到可解析收据。
- 单元和 JSON/SSE E2E 需要走共享 helper、两个 Generate 入口以及真正 guardrail→judge 请求，确认生成输入不变，原 2/4 等分母不变，同实例交错请求不串来源。off/legacy、裁剪/历史排除、formatter 异常和已有 PII/检查复用均在已写测试范围内。
- 通过后才运行新命名 QA36；两臂均 source on，TjS 与 TjJS 只隔离 judge none。来源修复的因果证据来自前一 source 对照，不能用两臂 source on 的 QA 重复声称其消融收益。
- 沿原 3 题、19 文档、三轮、c1/c4 配置；该 c4 场景实际最多 3 请求，并不证明实测 4 并发。全部准备失败槽仍留分母，未执行时间 None，已开始失败保留真实 elapsed；旧 GPU/指纹失败 run 不拼接、不追认 eligible。
- 输入变长可能增加 prompt tokens/推理耗时；记录 helper、实际 HTTP/claim 数与可得 usage、受检正文时延。O(kept 字符数)及小语料 <1ms 是待实测预算，不等于端到端更快。

## Critic Adjudication

已随后独立核对 `review/critic.md:10–19`、`:33–58`：其报告没有 actionable finding（Critical/High/Medium/Low 均 0），因此没有可逐条裁决的 finding ID，也不虚构 accepted/closed 项。其 kept-set、历史隔离、未知降级、缓存复用和先来源 NLI 后 QA 的证据与上表代码核查一致；来源缺输入与非命题引导的范围判断亦已按前节五步独立论证。双独立设计评审均准入红绿，实施及真实质量仍 pending。

## Remaining Limits

真实模型仍可能误读内外编号、对负控误判或在更长上下文内失败，必须由冻结实验裁决。该修复不扩大为离线评测统一适配、不改变 prompt 旧占位/解析语义、不修改 Fast 或全局预算/模型默认。未运行任何测试或模型，未改业务代码、测试、协议或 HEAD；本轮只写本报告。

## Implementation Review — Source Context and F-01

**Review date**: 2026-10-25

静态实施准入：`GenerateSkill._grounding_contexts`（`agent/skills/generate/skill.py:355–369`）只读取本次 prepared。默认 false；off/无 evidence 直接返回原 contexts 对象，on 一次渲染整个 kept-set，异常只记类型并返回 []。两实际入口 `:225`、`:727` 已调用同一 helper；原生成 ctx 未改，结果同时写入拥有的 retrieved_contexts，generation_evidence/sources 不变。没有新模型调用、claim 拆分、解析、预算、重试或发布逻辑。`scripts/control_call_options.py:14,25` 使用既有默认 false 的参数传递，`.env.example` 默认 false，agent 键契约已同步 opt-in 说明。

原单元/golden确认一次 1/2 编号、历史排除、off/legacy 原对象及异常保持原 2 条声明、judged=0、unknown=2、faithfulness=None。原 HTTP 测试实际经过 ChatOpenAI 序列化及 judge 解析，正常两条 claims/两次 HTTP 与原生成 context 保留；fake 返回的真假只证明接线，不能代替真实来源负控。

### Adjudication Table

| Finding | Severity | Decision | Evidence | Status |
|---------|----------|----------|----------|--------|
| F-01 | High | accepted | 原新单元的 async 参数仅选择 Guardrail API；JSON/SSE 均进入 Generate.aexecute，未保护 execute 的新 helper 接线。现已补真实同步 on/off 和同实例有界 Event 交错。 | implemented / targeted-verified；commit 与 tracking 闭环 pending，未标 closed。 |

### F-01 Five-step Review

1. **事实**：独立读 `tests/unit/test_grounding_source_context.py:48–85` 及 `tests/e2e/test_answer_publication_api.py:610–682`，确认初版验证只覆盖 helper/Guardrail 与实际异步生成入口。critic `review/critic.md:82–93` 的事实成立。
2. **触发**：只将同步 execute 的 helper 接线撤回裸 contexts，会使同步来源核验再次缺元数据；已有初版新测试观察不到该入口。新增 mutation 回归实际只令 on 分支失败、off 通过，提供明确触发证据。该 finding 不声称当前业务已串扰。
3. **成本与影响**：在线核验的双入口对称是本设计和 agent 契约；在同一测试文件补两类小回归即可，成本低，接受。
4. **范围**：design:34 明确实际 sync/async 与同实例交错，属于原承诺验证，不是新增通用防御工程。
5. **替代/落实**：新 `test_execute_passes_current_source_context_to_judge:95–122` 通过实际 execute，核对生成原输入、两条 claim、source on/off 与 shared_state。新 `test_one_generate_instance_interleaves_without_source_or_claim_leaks:125–178` 在同一实例令两个 aexecute 都进入生成后由 Event 放行，各自两条 claim/不同来源/本请求状态、无对方来源；有界 wait_for，未引入 sleep 或业务框架。满足最小修复，无需扩大实现。

### Observed Local Evidence

- 初版红：`source-context-red.log` 10 failed、4 passed、54 deselected，6.25s；相关绿 `source-context-green.log` 120 passed，18.10s。
- 补齐双入口/交错后：`source-context-entry-green.log` 9 passed，1.71s；仅撤回同步接线的 `source-context-sync-mutation-red.log` 为 1 failed、1 passed、7 deselected，1.64s。已重新读当前两入口，helper 接线均已恢复。
- 以上日志在 `data/eval/readiness-recovery-20261025/`，由主 Agent 执行，本 reviewer 未运行测试或模型。它们不是完整后端矩阵，也不是来源 NLI/QA 合格证明。当前未见其他未缓解 C/H，可进入协议规定的冻结真实来源诊断。

## Frozen Source NLI Protocol

已独立写入 `validation/source-nli-protocol-v1.json`：9 条实际 judge claim逐字提取（含空格、Markdown残留），对应实际 Generate 第 4/10/17 行的证据块按编号解析，并与原 API 实际 kept 项逐项核对；不是从去重来源名猜测。fact 的晨星1/暮云2 与 comparison 的暮云1/晨星2 均保持原顺序。协议保存原 QA 问题、生成输入、证据块、原 2/3/4 分母及 0.5/1/0.75 收据关联。

增加 6 条负控：错编号、存在但错配的来源名、越界编号、虚构来源、错误数值及未提供采购价却编造金额。8 个原事实/来源 true、6 个负控 false；引导 factual_claim=false/expected_supported=null 仅表示不预设 bool，不允许模型 unknown。15×2×3 共 90 计划逻辑调用，off/on、on/off、off/on，各 arm-round fresh process/cache；同 scoped budget+none/T0/4096/60s/retry1，零额外预热。90 是无重试时的预期物理 HTTP，重试与所有失败 attempts 另计。

首调用前全部标签冻结；模型只接收原 claim 与 production helper 构造的 context，不发送预期/理由/旧判定。此协议只补输入身份的有界已暴露诊断，时延仅描述成本；通过后才进入另行冻结、两臂 source on 的新 QA36，默认及第 3/4 步门槛不变。

协议首调用前，critic 已独立交叉核对 15 条标签/理由、3 个实际 Generate 输入、9 条原 claim/off context 及反序编号，未发现阻断；未更改协议。双评审一致允许按冻结协议执行来源诊断，尚无任何本协议真实模型结果。
