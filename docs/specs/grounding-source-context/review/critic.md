# Critic Review — grounding-source-context

**Review target**: `requirements.md` / `design.md` / `tasks.md`, initial design
**Review mode**: 完整 critic；在线 grounding 降级与 shared_state 契约，附既有不可信数据边界的 STRIDE 核对
**Review date**: 2026-10-25
**Review scope**: 独立只读设计评审；未运行模型、测试或修改业务代码。已加载根规范、`agent/AGENTS.md`、`core/AGENTS.md`、`tests/AGENTS.md` 及 `docs/specs/prompts/critic.md`。

## Decision

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- 结论：可进入红绿实现。当前方案切断了已复现的来源身份丢失路径，未发现需要扩大范围或修改原质量门槛的设计缺口。
- 此结论不授予默认启用、真实运行合格或第 3/4 步推进资格；实现、永久回归、来源 NLI 与新命名 QA 36 仍待验证。没有将尚未实现的行为标为已验证或关闭。

## Findings

无新增 actionable finding。以下为设计成立依据及既定验收的具体落点，不另设泛化防御门槛。

## Evidence and Gate Interpretation

`praise (non-blocking)`：目标来自保存的真实响应，而非假设风险。恢复诊断 `thinking-qa-v2-recovered/r1-TjJ-c1` 中，fact 的“依据：[证据1] 来源=晨星泵.txt”被判 false，理由明确缺文件名/编号对应；生成实际含该来源，核验只含正文。这是应补齐前提的可证伪来源事实。

原 `thinking-qa-protocol-v2.json` 的 grounding 门槛原文是 “no unsupported retained factual claim”，同时要求完整原声明集、非空分母、judged=total、unknown=0、coverage=1、无失败/不可用核验收据。它未要求 raw_score=1 或每个拆分字符串均为 true。multisource 引导句仅宣布后文列参数和限制，无新增独立属性事实；三条实质事实均为 true。因此保留该 false、完整 4 条分母、0.75 原分数与原理由作为非命题诊断，符合原门槛。不能据此删除来源行、伪造支持、改变解析，亦不需要为翻转引导句引入类型系统。此前将该纯引导 false 一并概括为事实质量阻断的说法范围过宽，本次按原文字面收窄。

旧运行 `comparison_eligible=false` 不因语义分析而改变；这些响应仅用于缺陷诊断，不拼接进入新 QA 的成功样本或时延统计。

`praise (non-blocking)`：ALCE 借鉴范围准确。已核对其 [eval.py 实现](https://github.com/princeton-nlp/ALCE/blob/main/eval.py#L276)：按引用选择文档，并以 title 和 text 构造 NLI 前提。该证据只支持“让验证器看见对应材料身份”的设计启发，不证明本地模型收益，也不要求移植它的逐引用额外调用。

## Data Path Review

| Boundary | Independent verification | Design assessment |
|---|---|---|
| Actual kept-set | `core/retrieval/evidence.py:302` 的 prepare_evidence 先 publication 筛选、token packing/child fallback；最终 `evidence`、`contexts`、`sources` 均由同一 kept 产生。 | 使用 `prepared.evidence` 可保留实际生成材料，不能回取原始检索集。 |
| Numbering | `render_untrusted_evidence` 在 `core/retrieval/evidence.py:278` 对一次传入的完整列表按 1..N 编号，保留列表顺序。 | 设计明确一次整体 renderer；外层单一 `[片段1]` 不替换内层 `[证据N]`。不得逐条重编号或按去重 sources 重建。 |
| History isolation | `agent/skills/generate/skill.py:590–598` 在 prepare_evidence 后向 `prepared.context` 追加历史。 | 设计没有复用此字符串，避免历史获得检索证据身份。生成输入保持原样。 |
| Sync / async | 原写入点分别在 Generate `:224–228`、`:711–715`。 | 两入口共用一个纯 helper，并将其结果同时用于本次 grounding 与拥有的 retrieved_contexts；不存请求级实例字段。 |
| Failure / None | `GroundingGuardrail._prepare` 在 `:128–132` 先 split_claims，再对空 contexts 调用 _unavailable；后者保留 total，judged=0、unknown=total、faithfulness=None、degraded=true。 | 格式化异常返回 [] 可复用既有安全降级；禁止退为 supported=false 或把异常无调用计为性能收益。 |
| Cached receipt | Generate `_effective_grounding` 保留 raw_score/total/judged/unknown/coverage；manager `:207–227` 读取本次 state_updates 中的 contexts 和 assessment。 | 保留原 assessment 复用，避免后护栏重跑同一组 NLI；无缓存路径也得到相同依据。 |
| Judge identity | `agent/eval/judge.py:525–555` 把 context 放入原完整 prompt；`:412` / `:446` 以完整 prompt 和实际配置身份查缓存。 | 新来源文本自然区分缓存；无需另加独立哈希或改变布尔解析、temperature、预算、重试。 |
| Ownership / off | agent 规范允许 retrieve / generate 生产 retrieved_contexts，generate 独占 generation_evidence；新设计不增加键。 | off 与无结构化 legacy 返回原 contexts；on 的 opt-in 文本语义须按设计同步记入 agent 键契约。 |

## Validation Review

设计已有的单元/golden、真实 Generate→GroundingGuardrail 的 sync/async、进程内 JSON/SSE E2E 与全矩阵，足以覆盖本改动；实施复审应核对以下可观测行为，而非只测 helper 返回字符串：

1. 裁剪后保留来源及顺序与生成一致；被裁剪/撤回证据和历史不进入 judge。off / legacy 原输入逐字保持，默认 false。
2. 格式化抛错时，两入口均保留原 claims 和分母，raw_score=None、unknown=total、degraded=true，模型未被调用；没有把未知映射成 0。
3. 同一技能实例交错处理不同来源的请求，judge 内容无串扰；有本次 assessment 时后护栏不新增判断。正常调用数、声明顺序和限额保持。
4. 正确来源、错误编号、存在但错配文件名、越界/虚构来源及错误事实分别验证。单元 fake 只证明载荷与调用契约，真实语义通过须由来源 NLI 实验提供。
5. 生成模型消息完全不变；PII、取消、输出检查失败及预算回归继续成立，不发布核验前正文。

来源 NLI 的精确文本、kept-set、分类、每臂期望、三轮顺序及所有计划槽位，应按 design:38 在首调用前单独冻结。候选需逐项验证事实/来源真假，不以平均分抵消单条回归；原引导句仍必须有可解析判定并保留分母，不要求翻为 true。来源 off 对缺身份前提的判定与来源 on 的修复效果需分别记录，不能把期望答案送给模型。

来源实验通过后，另冻结新 QA 36：两臂均 source on，仅 judge none 不同，故该 QA 对照仍归因于 judge 思考策略；来源补齐效果由此前 off/on 实验提供。沿用原 3 题、19 文档、AB/BA/AB 与先 c1 后配置 c4 的完整顺序；3 题实际最多 3 个活跃请求，不能声称测得四路活跃并发。保存全部准备失败/中断/未执行槽，未测时延为 None，实际已启动失败保留 elapsed。旧 GPU 故障或身份不稳定的运行不可补入新分母。

复杂度 O(保留证据字符数)、每请求一次格式化合理；新增编号/来源/定界会增加 judge 输入，须记录实际字符/token、调用数及首受检正文分位数。helper <1ms 是小语料成本预算，不代替端到端质量或延迟结论。

## STRIDE and Scope

| Category | Review |
|---|---|
| Spoofing | 来源取自本次规范化 kept-set，不接受答案自行声明的来源作为前提；无调用方身份/鉴权变更。 |
| Tampering | 不重排或重读更完整文档；复用现有 renderer 的字段/边界转义以及原 judge 不可信数据定界。 |
| Repudiation | 原始声明、判定、分母与失败运行保留，不把旧报告改为 eligible。 |
| Information disclosure | 无新外部服务或接口；相同生成证据身份进入既有 judge，原 PII 输出检查不变。 |
| Denial of service | 证据来自原 token budget kept-set；格式化失败复用 unknown 降级，调用预算与重试不扩张。 |
| Elevation of privilege | 无权限、工具调用、网络边界或发布资格变更。 |

本设计只补已复现的核验材料缺口。无需增加通用来源解析框架、非命题分类器或新的防御性工程主线。

## Implementation Review — Initial Source Context Patch

**Review date**: 2026-10-25
**Scope**: `agent/skills/generate/skill.py`、`scripts/control_call_options.py`、`.env.example`、`agent/AGENTS.md`、新增 source-context 单元/golden 与 HTTP 用例。只读代码及保存日志，未运行模型/pytest；未把下列静态结论记为真实 NLI 合格。

`praise (non-blocking)`：当前 helper 是静态纯变换，不存实例请求状态。off 与无 evidence 分支原样返回同一 contexts 对象；on 仅对 `prepared.evidence` 调用一次 renderer，两入口分别在生成前选取 grounding_contexts，且同时用于 retrieved_contexts。它未触碰生成 ctx、来源列表、generation_evidence、claims、judge prompt/parser 或重试。异常仅记录类型并返回 []，与原 unknown 降级相接。control factor 通过既有 FLAGS→CLI/environment 机制默认 false，示例配置及 agent 键说明同步更新。

静态核对未发现实际 kept-set/编号、历史泄漏、None 误报或额外调用缺陷。新增 golden 固化两条证据及 1/2 编号；helper/Guardrail 测试保留来源行在两条 claims 中，格式化失败时判定数 0、未知数 2、faithfulness=None。HTTP fake 经过实际 ChatOpenAI 序列化与 judge 解析，确认两个原 claims、两个 HTTP 判断及 manager 无重复判断。其 fake 真假由测试参数预设，只证明载荷/解析/收据契约，不证明真实模型识别正确/错误来源。

### F-01 — 完整 Generate 同步入口与交错来源回归尚未覆盖

- **id**: F-01
- **severity**: High。依据 critic §2 High(a) 与“缺必要回归测试”；影响在线 grounding 且 design:34 已明确承诺完整 sync/async 和同单例交错请求，因此不以普通文档建议处理。此 finding 是可定位的验证缺口，不声称当前业务代码已发生串扰。
- **label**: issue (blocking, must-fix)
- **location**: `tests/unit/test_grounding_source_context.py:27–36,48–85`；`tests/e2e/test_answer_publication_api.py:610–682`；`design.md:34`；`agent/skills/generate/skill.py:225,727`，涉及 agent §2 同步异步对称及 tests §4 热路径/单例并发回归。
- **symptom**: 新单元的 asynchronous 只选择 GroundingGuardrail.check/acheck，从未调用 Generate.execute/aexecute；JSON/SSE 两个 HTTP 形态都进入异步 Generate。仅将同步 execute 的新 helper 调用改回 `prepared["contexts"]`，现有新增 source-context 测试不会观察到同步来源映射丢失。helper 的 a→b→a 顺序调用亦不验证同实例两个实际异步请求交错时 judge 的来源归属。
- **impact**: 同步入口今后回退到裸正文时可能再次出现正确来源行假阴性，而新增测试仍绿；当前报告不能据此声称设计约定的双入口及交错请求验证已完成。触及 core §3 在线 grounding 行。
- **root_cause**: 将 helper + 两种 Guardrail API 覆盖等同于 Generate 入口覆盖，并以顺序 helper 调用替代请求交错测试。
- **recommendation**: 在现有 source-context 单元文件中补一个实际 Generate.execute 的 on/off 参数化回归，记录生成 context 与 judge context，断言生成输入相同、on 来源映射正确、全部原 claims/调用数保留；再用同一 Generate 实例与有界 Event 交错两个 aexecute 请求，检查各请求各自来源、claims/调用数和 state 更新。无需改业务 helper、增加模型调用或新增通用并发框架。
- **verification**: 同步新回归应能在仅撤回 execute 的 helper 接线时失败；正常实现下 on/off 完成预期载荷和原生成消息断言。交错用例以 Event/有界等待确认两请求已进入不同来源的生成/核验区间，再放行，断言无对方来源、各自原分母和一次逐 claim 判断。保持 existing []→None/unknown 断言。
- **status**: verified-by-test-test_execute_passes_current_source_context_to_judge；独立 defender 接受后，已补实际 execute on/off 和 Event 交错 aexecute 永久回归，独立复核见下。修复 commit 尚待主 Agent 提供，因此未标 closed。

### Observed Test Evidence

- `data/eval/readiness-recovery-20261025/source-context-red.log`：10 failed、4 passed、54 deselected，6.25s。
- `data/eval/readiness-recovery-20261025/source-context-green.log`：120 passed，18.10s。
- 以上日志已独立读取，仅代表实际覆盖；未运行额外测试，未将相关 120 绿称为完整后端矩阵或真实来源 NLI。
- 当前实施层未见其他 Critical/High。F-01 补齐前不宣称实现验证全部完成；来源 NLI 与新 QA 36 的独立冻结准备可继续，默认/3/4 资格仍不授予。


## F-01 Verification and Source Protocol Review

**Review date**: 2026-10-25；只读复核与纯 CPU 字符串/AST renderer 核对，没有模型调用或 pytest 执行。

- `test_execute_passes_current_source_context_to_judge` (`tests/unit/test_grounding_source_context.py:94–122`) 实际调用 Generate.execute，on/off 均核对原生成 context、完整 2 条 claims、来源载荷、两个判断及发布的 generation_evidence / retrieved_contexts / assessment。与原 helper-only 回归有实质区别。
- `test_one_generate_instance_interleaves_without_source_or_claim_leaks` (`:125–178`) 在同一 Generate 实例上以 Event 令两个 aexecute 请求均进入生成后再放行；有界等待，不使用 sleep。各请求的 context、原 claims、两个判断、state 与无对方来源均明确断言。helper 仍无请求级实例状态。
- 保存的 `source-context-entry-green.log` 为 **9 passed / 1.71s**；`source-context-sync-mutation-red.log` 为 **1 failed / 1 passed / 7 deselected / 1.64s**，失败准确落在 enabled=True 的来源载荷断言。当前 Generate `:225` 和 `:727` 两处均已恢复 helper 调用，未保留变异。
- F-01 的缺失验证已补齐，无剩余实施阻断；commit 闭环待定。新增回归与先前 120 相关绿不代替完整后端矩阵、真实 NLI 或 QA。

首调用前独立交叉复核 `validation/source-nli-protocol-v1.json`：

1. 对照保存的实际 HTTP 文件，第 4/10/17 行 Generate human 与冻结 human 完全相同，现有 renderer 的纯函数重建等于其证据块。fact 的晨星1/暮云2、comparison 的暮云1/晨星2、multisource 的岚桥技术1/维护2均保留；各 case 的 kept-set 和裸正文与本次请求对应。
2. 9 条原 claim（包括 Markdown 残留与纯引导）及 off context 均逐字匹配原 judge 请求，没有重新拆分或清理。
3. 8 条事实/来源正例为 true 有实际支持。6 个 false 负控依次为错误证据2归属、现存但错配来源名、越界证据3、虚构来源、错误2.9 MPa、无据1000元；没有把无价格资料解释为现实价格不存在。
4. 1 条引导 expected=null 表示不预设 true/false，仍要求真实返回可解析布尔并保留原分母；它不把模型不可用/null 视为通过。15×2×3=90 计划逻辑槽、原失败/未知保留、独立缓存和不拼接旧失败均符合设计。

结论：实施复核与此来源 NLI 协议可进入冻结真实实验。只有实际逐条结果满足既定门槛后才允许另行冻结的新 QA 36；仍不授默认或第 3/4 步资格。
