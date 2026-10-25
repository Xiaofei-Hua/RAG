# Critic Report — fast-citation-no-think

**Review target**: `docs/specs/fast-citation-no-think/{requirements,design,tasks}.md` v1；随后复核 v2/v3 与 `validation/{protocol,regression,paired-corpus}.json`
**Review mode**: 完整 critic（Fast 生成热路径；不扩展 FMEA/STRIDE）
**Review date**: 2026-10-25
**Baseline**: `0df4d53`
**Independence**: 独立阅读规范、设计、现有 Fast/模型/证据/护栏/测量代码与旧失败证据；未读取本轮 defender 报告。初审后收到主 Agent 转达的具体复现线索，再独立调用真实护栏作离线核验。未运行真实模型、GPU 或重测试，未修改业务代码、测试、分支或根 AGENTS.md。

## Summary

- Critical: 0
- High: 2（F-01 为已处置的设计格式边界；F-02 为实现首轮复核发现的同步请求预算回归，状态见文末）
- Medium: 0
- Low: 0
- **Design gate: v3 可进入编码，无剩余设计阻断。** 允许实现默认关闭的提示与独立测量因子；不允许在真实质量与重复计时验收之前实施默认启用。
- 这项批准不是“提示能保证引用正确”的结论。设计提出可失败的经验性修复，并把实际正文质量作为默认启用的必要条件；失败保持关闭也属于本轮的有效实验结果。

## Findings

v1 首次独立阅读未识别出阻断，之后对主 Agent 转达的具体引用格式独立复现，确认 F-01，并重新核对 v2。不能仅因 LLM 提示不提供数学保证，就把仍待实测的假设判成目标缺陷已复现；同样不能因为单元 mock 返回带编号正文，就宣告目标已修复。

### F-01 — Recognize evidence indices before matching source filenames

`issue (blocking, must-fix)`

- **id**: F-01
- **severity**: High。按 critic §2 High(a)，新提示采用的合法引用格式与既有输出检查的格式边界未闭合，直接触及生成/输出护栏热路径。实际结果是错误升级并追加警告，不是丢弃正文、泄露信息或出现不可降级安全失效，因此不定为 Critical。
- **location**: `agent/guardrails/output_guardrails.py:232-264`；v1 `docs/specs/fast-citation-no-think/design.md:23,27`；v2 `design.md:39-41`；`core/fast_mode.py:66-77`。涉及 REQ-001/003、`core/AGENTS.md:69-70` 的输出检查和 Fast 未核验契约。
- **symptom**: 本地真实静态检查输入 `额定压力为1.8 MPa。引用：[证据1]`、sources=`['晨星泵.txt']` 返回 ESCALATE/“回答引用了不存在的来源”；同一内容改为普通正文 `额定压力为1.8 MPa[证据1]。` 返回 ALLOW，`引用：《晨星泵.txt》` 也返回 ALLOW。真实 `GuardrailManager.finalize_output` 携带 Fast 的 None/degraded assessment 时，保留正文并追加“存在缺少依据支持的声明或引用，需要人工复核”提示。
- **impact**: 新规则生成合法证据序号后，是否误报取决于正文是否出现“引用”等来源段标记。用户可能收到错误的引用失效提示，单元只检验规则进入模型或最终仍出现编号会漏检这项质量问题。
- **root_cause**: 原检查将来源段中的括号内容统一作为文件名进行子串匹配，未区分系统生成的证据序号语法与命名来源。
- **recommendation**: 按 v2 `design.md:41` 在既有来源段解析内识别精确 `[证据N]`，对 Fast 实际逐 kept document 传入的 sources 检查 1-based 范围；合法编号不按文件名匹配，0/越界/非法格式保持不匹配；命名来源仍按原规则。不要改成全文补引用、自动挂全部来源或提高 grounding 分数。所有实验臂共享该修复，使提示/无思考对照仍只有两个因素。
- **verification**: 新永久单元覆盖合法 `[证据1]`、两份 kept documents 的 `[证据2]`、0/越界编号、合法与不存在的命名引用；Fast JSON/SSE 完整输出检查验证合法序号不触发额外升级提示，越界仍升级，None/degraded、PII 和单次生成保留。固定 synthetic 输出经真实 GuardrailManager 的回归可复现，无需调用模型。
- **status**: open（v2 设计缓解已接受；尚无修复 commit/永久回归，不提前 closed）。

**v2 review**: `design.md:25` 的 `(template, applied)` 明确成功应用条件，防止提示回退后仍自动无思考；`:39-41` 已准确说明错误升级但正文保留，并约定四臂共同修复。上述缓解足以进入编码。实施应只识别方括号证据语法，不把 `《证据1》` 这样的命名引用额外豁免。Fast 的 `core/fast_mode.py:68` 是逐 kept document 的列表；Thinking 的 `core/retrieval/evidence.py:361-365` 会去重来源名，再由 `agent/skills/generate/skill.py:224-228` 传入护栏，因此本轮不应声称一般来源名列表等于所有模式的证据序列，也无需扩大为 Thinking 映射改造。


`praise (non-blocking)`

### Citation Quality Targets the Observed Defect

- 旧失败证据在 `data/performance-runs/control-call-cost-fast-F-pilot/acceptance.json:540` 与 `:1594`：正确的采购价格拒答缺正文引用；对应 A 的相同行号有证据1/说明书定位。新 `design.md:23` 明确要求明确缺失说明也引用其所属证据，直接覆盖该已复现差异。
- `requirements.md:11` 与 `design.md:23` 区分“资料明确未给出”与“资料未涉及”。后者只限定本次核对资料范围，不能据此推导设备没有某项能力，也不能编造原文。这正是引用式拒答需要保持的语义边界。
- `design.md:48` 要求逐事实支持、编号在 kept-set 内且与邻近内容对应，不以单一编号出现或来源卡存在代替引用质量；`paired-corpus.json:90-170` 覆盖隐式缺失、部分可答、多来源、负温度/否定、干扰实体、英文缺失。留出集及期望不进入模型输入的约定明确。
- `agent/guardrails/output_guardrails.py:226-267` 仍是既有宽松来源名称检查；没有来源段落时直接允许。设计没有把它误称为新增引用完整性验证器，也没有用修改护栏来让无据编号伪装成通过。

### Single Generation and Evidence Identity

- 现有 `core/fast_mode.py:164-173` 通过 `prepare_evidence(token_budget=2048)` 返回 context 与 kept_documents；`core/retrieval/evidence.py:278-293` 按该 kept-set 依序构造真实 `[证据N]`；`:360-375` 返回同一集合。`design.md:27` 保持这些编号与来源顺序，避免以检索前集合替代实际提供给模型的证据。
- `design.md:25` 使用一个共用提示构造方法，覆盖 `_get_chain`（现代码 `core/fast_mode.py:221-234`，sync/async 共用）及 SSE（`:426-438`）。保持旧 `_stream_prompt` 为关闭路径是合理的最小实现选择；不需要为了这个改动重写现有 monkeypatch 入口。
- `requirements.md:12` 禁止增加修复生成或自动附上全部来源。一次业务生成不等于所有失败路径都恰好一次物理 HTTP：既有参数 400 回退仍在 `models/llm_models.py:172-178`，实验继续分别记录逻辑和物理次数。
- `design.md:25` 不修改 Thinking 的 generate_system；新规则留在 DomainProfile 单一来源。`core/prompts/domain_profile.py:244-245` 已支持 prompts 的部分覆盖，新增可选 key 不需要新增持久化或共享状态。

### Failure and Publication Boundaries

- `design.md:33` 保留无规则的旧提示回退及 Fast 的 None/degraded；现有 `_finalize_answer` 在 `core/fast_mode.py:57-87` 保留未执行 judge 的事实。新引用不能被报告成语义核验通过。
- `core/fast_mode.py:397-424` 的检索终态不进入生成；`:437-460` 仍收集完整正文后执行输出检查才发送。`design.md:27,33,55` 明确不改变这些行为，也不为缩短计时拆分发布。
- 缺规则或构造失败时，默认无思考资格必须随实际引用策略失效。这个要求已由 `design.md:29,33,55` 的“有效启用规则”与回退测试共同约束；实施复核应检查实际应用结果，不能仅查看环境开关字符串。此处是已有设计要求的具体落实点，不是新增防御性功能。

## Experiment Gate Review

| Area | Evidence | Decision |
|------|----------|----------|
| 因子隔离 | `design.md:46`、`protocol.json:5-34` 的 A/N/P/F 四臂，只切新提示和 Fast 无思考 | 可辨认提示修复与无思考的边际作用；旧 N 的已知失败不否决新组合，但须保留。 |
| 开发与留出边界 | `design.md:45,51`、`paired-corpus.json:173-177` | 先开发初测，最多一次有依据的通用修订；留出开始后不再据结果调提示。不宣称外部真人盲测。 |
| 配对重复 | `design.md:47`、`protocol.json:36-59` | 12题×2并发×3对×2臂=144个配对样本，其中 F 72个；每臂新运行时、单 pass，AF/FA/AF 顺序已冻结。 |
| 真实生成与缓存 | 同上；`scripts/run_acceptance.py:211-301` | 现 runner 可分别建新进程/存储并记录 SSE。不能把同一进程 passes=3 当成三次首轮生成；provider cache/共享负载限制已披露。 |
| 完整质量 | `requirements.md:15`、`design.md:48`、`protocol.json:68,76` | 新 F 每个样本都须通过事实、必要限定、拒答和引用映射；unknown 不能冒充正确拒答。A 的缺陷不能豁免 F 的实质问题。 |
| 时延与失败分母 | `design.md:49`、`protocol.json:69-74` | 单/四并发各自合并 P50 降幅≥20%，三对方向均改善，合并 P95 增幅≤5%；全尝试、不可用、缺正文和反向个例保留。不是只看成功子集。 |
| 其他因素 | `design.md:50`、`protocol.json:60-66` | P/C/T、旧直派、comparison facets、funnel 明确 false；旧 token 预算、温度和设备固定。 |
| 自动判分与语义审查 | `scripts/run_acceptance.py:70-105`、`design.md:48` | 原关键词不足以核对引用且对新拒答措辞可能误判；保留它作为辅助字段，推广以冻结的逐项语义审查为准。不得把脚本退出0当完整质量证明。 |

初测若 F 失败，可以按预设修订规则处理；留出若失败，就停止推广并保留结果，不以继续重复或放宽词匹配掩盖失败。没有理由在编码前额外增加通用引用修复器、第二次模型调用或新 judge。

## Conditional Default Review

`requirements.md:15`、`design.md:29,57,61` 与 `protocol.json:77` 已约束为验证通过后的独立默认提交：本地 loopback Ollama:11434/v1、精确 qwen3:14b、general、有效启用的引用规则。未验证模型/提供方/profile 保持显式选择；关闭引用规则时，无思考未显式设置也退回旧策略。P/C/T 不随推广开启。

实现与最终审阅应核对以下已授权边界：

1. 资格来自实际使用的 LLM 和 active profile，与 `models/llm_models.py:150-157` 的实际 source 端点检查相容；不能由与实际对象不一致的环境标签单独决定。
2. “规则有效且已应用”应覆盖实际提示构造成功；空白/缺失/构造失败回旧提示时，不自动进入原先已失败的旧提示+无思考组合。显式实验 true 的语义仍按设计保留。
3. 关闭开关时走原提示、原预算、原接口；开关/profile 的进程缓存与重启约束保持明确。不得只把 SSE 改成新提示而漏掉 `_get_chain`，或反之。
4. 默认资格和显式 false 测试只在真实验收通过、实施默认提交时启用；新默认不能污染 A/N/P/F 的显式因子配置。

这些是对明确设计契约的验收解释，不额外要求模型权重签名、prompt 哈希白名单或新配置门禁。

## Implementation Verification Checklist

- 三入口的实际模型消息使用同一 system 规则、原问题与 kept context；关闭路径等价；golden 验证提示文字和编号，没有把期待答案塞入输入。
- 成功调用只有一次业务生成；引用输出经真实 ChatOpenAI JSON/SSE 序列化与原输出检查保留。无证据/weak/conflict 终态没有新增生成。
- 缺规则/构造失败回原提示，自动策略资格同步失效；Fast grounding 仍是 None/0 judged/degraded，PII 与检查失败安全正文保持。
- 新 CLI 因子显式写 true/false，测量臂每次新运行时、passes=1；参考答案与 manual_required 只用于审阅。
- 默认提交以全量真实质量、3对重复门槛和独立结果复核为前提；红绿、必要 E2E、Ruff、完整矩阵归档后交付。

## Limits

本次是设计审阅，没有运行候选模型，也没有宣布旧缺引用已修复。当前证据支持进入最小实现和预设实验，不支持立即默认启用或保证所有未知问题无退步。根 AGENTS.md 的外部改动保持原样；第3/4步不在本次范围内。


## v2 Review Evidence

离线执行仓库冻结环境中的真实 `OutputGuardrail._check_source_references` 与 `GuardrailManager.finalize_output`，使用合成的一条压力事实及一个来源名。结果如 F-01，未发送模型请求，未创建临时测试文件。此核验修正了初审未报告该格式交互的遗漏；v1 的其余依据与实验边界评审保留。v2 最终设计结论是可编码，但引用恢复、质量不退步和默认启用仍必须由后续真实验收证明。


### Fast-only Index Contract Addendum

接受后续最小设计收窄：仅 Fast 调用 `finalize_output` 时显式传 `numbered_evidence=True`，内部逐层传递且默认 False；只有该标记成立时才对成对方括号 `[证据N]` 验证序号范围。Thinking 的来源去重路径与原检查保持；`《证据N》` 仍走命名来源核对。这个内部布尔值声明现有 Fast 证据序列契约，不新增 REST 或 shared_state 字段。

这比从 grounding.reason 隐式推断序列契约，或往文件名列表混入“证据N”别名更清楚，改动规模也仍是局部传递与判断。F-01 的实现回归应同时断言标记缺省时沿原检查、标记为 True 时合法编号不误报、0/越界仍升级、书名号引用仍按名称检查。无需扩大到 Thinking 证据映射。**设计门禁保持通过，F-01 等待修复和永久测试闭环。**

**v3 final gate**: 已读取 `design.md:25,39-41` 的最终文字，包含成功应用标记、Fast-only 的内部参数、成对方括号边界和四臂共同修复基线。认可此最小方案，可提交规格并开始红测试→实现；F-01 保持 open，等待实现 commit 与永久回归证据。默认启用仍以预设真实验收通过为前提。


## Implementation Review — First Pass

**Review date**: 2026-10-25
**Review target**: 规格提交 `ddd75b2` 后的未提交业务/测试 diff；`test_fast_citation_prompt.py`、golden、扩展 JSON/SSE E2E 与既有红绿日志。
**Conclusion**: 确认 **F-02 High 实现阻断**，须修复后再开始真实验收或交付。其余已检查边界未发现新的确定性缺陷。默认两个 Fast 开关均 false；此阶段的 `applied` 尚不接自动默认策略，符合分阶段设计，不据此报实现遗漏。

### F-02 — Keep the request budget scope on the synchronous Fast entry

`issue (blocking, must-fix)`

- **id**: F-02
- **severity**: High。按 critic §2 High(a) 与同步/异步对称不变量，公共同步入口的预算边界因 helper 插入而丢失；这是直接可复现的生成热路径回归，不是设想的外部故障。
- **location**: 首轮实现 `core/fast_mode.py:243-268`（`@request_scope` 位于 `_get_prompt`，`fast_generate` 未装饰）；`core/request_scope.py:111-120`；`core/request_budget.py:185-192,205-210`。涉及 REQ-002/003、`agent/AGENTS.md:33,36` 与现有请求预算/成本契约。
- **symptom**: 无外层 scope 时，将同步与异步 retrieve 替换为返回空文档的纯 stub，分别直接调用 Fast。真实执行得到 sync retrieve 的 `current_budget() is not None` 为 False、sync result.request_cost 为 None；async 对应两项均 True。对象也显示 `fast_generate.__wrapped__` 缺失，而 `_get_prompt.__wrapped__` 存在。这在新引用开关关闭时仍发生。
- **impact**: 直接同步调用的检索、生成与输出检查不在同一请求预算内，`check_active` 在无预算时不检查，模型操作无法记账。即使走到 `_get_prompt`，它的临时 scope 也在返回模板时关闭，不能覆盖后续生成。异步/API 路径正确和正文相同不足以证明同步契约未变。
- **root_cause**: 新 helper 被插入到原有 `@request_scope` 与 `fast_generate` 定义之间，装饰器绑定到了错误函数。
- **recommendation**: 从 `_get_prompt` 上移除装饰器，把 `@request_scope` 放回 `fast_generate` 定义之前；提示 helper 保持纯构造。无需改预算模型或其他入口。
- **verification**: 永久回归在无外层 scope 下调用真实 sync Fast，断言 retrieve 与一次 stub 模型生成看见同一非空预算，result.request_cost 有一次 generate 记录，请求结束后外部 current_budget 仍为 None。至少覆盖空证据终态成本，确保不会只验证带外层 API scope 的路径。新测试先红后绿，修复后重跑相应定向与最终矩阵，旧快照矩阵不能替代。
- **status**: open（已通知主 Agent 并被接受；等待修复与永久回归证据）。

### Implementation Boundaries Verified

| Area | Evidence | Review result |
|------|----------|---------------|
| Prompt 单源与三个入口 | `core/prompts/domain_profile.py:55-62`、`core/fast_mode.py:223-230,244-265,449-454`；`tests/unit/test_fast_citation_prompt.py:23-37,66-111` | 引用规则集中在 profile；sync/async 复用链，SSE 也调用 `_get_prompt`；实际模型消息保留原问题、kept 编号，成功路径一次生成。F-02 是其预算作用域缺陷，不能被正文一致测试覆盖。 |
| 无规则与坏模板 | `core/fast_mode.py:252-265`；`tests/unit/test_fast_citation_prompt.py:40-63` | 缺失/空白/非字符串规则和构造异常退回原 `_stream_prompt, False`。复核期间先前 input_variables 判断已改为 `format_messages(question='', context='')`，捕获格式说明符失败；`validation/template-red.log` 有对应红证据。 |
| Fast-only 编号识别 | `core/fast_mode.py:67-77`、`agent/guardrails/manager.py:45-66`、`agent/guardrails/output_guardrails.py:227-278` | 只有 Fast 显式传 True，其他调用默认 False；保留分隔符并要求方括号成对，合法序号按 kept 来源列表范围核对，书名号仍走名称逻辑。 |
| 越界不能被文件名巧合放行 | `agent/guardrails/output_guardrails.py:260-264`；`tests/unit/test_fast_citation_prompt.py:138-144` | 数字序号无论合法与否均结束该引用分支；如只有 `证据9.txt` 时 `[证据9]` 仍升级。已读 `index-boundary-red.log` 的 1 failed 与随后绿色日志。 |
| 输出检查与未执行 judge | `tests/e2e/test_control_policy_e2e.py:13-124` | JSON/SSE、提示开关和有/无信息的交叉样本使用真实 ChatOpenAI+MockTransport；检查引用保留、不误升级、PII 脱敏、None/0 judged/fast_mode 不变，并断言实际 HTTP 只有一次及 T 未混入。 |
| 测量因子 | `scripts/control_call_options.py:4-11`、`tests/unit/test_control_experiment.py:9-15` | 新提示 flag 独立且缺省 false，A/N/P/F 可显式设置，不受未来默认污染。 |

### Evidence Limits

读取 `citation-red.log`（29 failed、4 passed）、`citation-green-v2.log`（34 passed）、`index-boundary-red.log`（1 failed）及 `template-red.log`；没有重跑全量、真实模型或 GPU。F-02 仅用真实 Fast 同步/异步入口配空检索 stub 轻量复现，不创建测试文件，不发送模型请求。

F-01 已有实现与永久边界测试，但当前尚无业务修复提交，因此不提前标 closed。新提示的真实引用行为仍未经模型验收；不得把这些 mock 正文和序列化测试写成引用质量已通过。


## Implementation Re-review — Scope Fix Verified

**Review target**: 主 Agent 修复 F-02 后的当前文件；在真实模型调用开始前完成。
**Conclusion**: **F-02 的代码修复和永久回归成立；当前无剩余已知实现阻断。** 可在修复后完整矩阵通过并冻结快照后进入既定真实实验。默认开关仍 false；自动默认资格尚未实施，本结论不批准默认启用。

- 当前 `core/fast_mode.py:243` 的 `_get_prompt` 已无请求 scope；`:267-268` 的 `@request_scope` 已恢复到同步 `fast_generate`。这直接恢复被误移的原预算边界，未扩展预算机制。
- `tests/unit/test_fast_citation_prompt.py:66-122` 三入口回归现在从无外层 budget 开始，捕获真实生成期间的 budget，验证离开后关闭、外部绑定清理、`generate.started=1` 及首个受检正文时间存在。该测试能检出此前“正文正常但成本/预算丢失”。
- `validation/sync-scope-red-v2.log` 为同步 1 failed、异步/SSE 2 passed；较早 red-v1 使用错误 `.closed` 属性的测试失败已保留且不作为业务缺陷证据。`validation/citation-green-v3.log` 为 **53 passed**，包含 request_budget 整文件及新增三入口断言。
- 旧 `validation/full-matrix.log` 的 1 failed、2076 passed、6 skipped 同样失败于 `test_fast_legacy_retrieval_denial_is_safe_on_all_entries`，与 F-02 一致。它发生在修复前快照，不能算作修复后完整矩阵结果；主 Agent 将另跑最终矩阵。
- F-01、F-02 的历史发现保留；实现均已出现相应永久测试，等待业务 commit 与最终矩阵记录后由 tracking 完成 closed 四列，不在未提交时提前关闭。

本次只读当前代码和已有日志，不重复执行重测试、模型或 GPU 工作。此补评后停止写入报告，供后续实测冻结代码快照。


## First Development Pilot — Independent Quality Decision

**Implementation**: `db47353`，随后归档 `14e66d8`；修复后完整矩阵 `validation/full-matrix-fixed.log` 为 2077 passed、6 skipped、3 warnings。
**Evidence reviewed**: `data/performance-runs/fast-citation-pilot-{A,N,P,F}/acceptance.json` 的 24 条实际正文、来源及实际 `fast-c1/model-inputs.jsonl`。评审期间仅只读，不写文件或运行模型/测试；本节在模型停止后归档。
**Pilot gate**: **首版 F 未通过完整质量门槛，不进入留出或3对配对测量；保持默认 false。**

- F 的缺价拒答“本次检索到的资料未给出该信息。[证据1]”语义正确；`fast-citation-pilot-F/acceptance.json:540` 的证据1就是明确说明未提供采购价格的晨星泵说明。正文已恢复定位，没有把资料缺失当作设备不存在某项能力。旧关键词规则返回 False 是措辞未命中，不能判为缺价拒答错误。
- 真正阻断发生在 `data/performance-runs/fast-citation-pilot-F/acceptance.json:701`：多参数正文把原文的“每运行120小时检查一次”写成“滤网每120小时检查一次”。A/N/P 的对应 `acceptance.json:701` 均保留“每运行”。F 实际模型输入中也有完整运行条件，因此不是检索漏掉证据。删除计时基准使运行时间周期与日历时间间隔混淆，未满足冻结门槛中的必要条件保持要求；有正确数值与引用不能补回正文遗漏的条件。
- 其余已检查事实、日期、负温度、湿度建议、否定及引用对应关系未发现新增错误。F 没有新增价格或原文外因果解释。来源卡的内容、排序与原文可用性逐题在四臂相同。
- N 再现旧拒答缺正文引用；P 保留参数条件并提供正确引用。所有臂各6次物理生成、每请求逻辑生成1次，均无 HTTP 失败/缺正文且 comparison_eligible=true。实际 A/P 无 reasoning_effort，N/F 为 none；P/F 有新增规则，A/N 没有；均为 max_completion_tokens=4096、没有 T 的 max_tokens。
- 语义裁决与规则评分分别保留：F 的规则5/6失败在语义正确的缺价题，人工完整质量失败在规则判True的 multi_claim。不能把两个5/6当成同一组通过/失败样本。
- 首个受检正文 P50：A 4.824s、N 0.810s、P 5.236s、F 0.797s。它们是开发单次点估计，不能抵消质量失败，也不构成稳定性能收益。

## Design v4 — One Permitted General Revision

**Review target**: `design.md:43-51`、`validation/protocol.json:85-93` 与未改变的冻结语料/门槛。
**Decision**: **v4 符合原先允许的唯一一次开发阶段通用修订，可更新 golden 先红后绿并重新运行四臂开发初测。无新增 Critical/High 设计阻断。** 此许可不表示新提示已经通过质量验收，也不批准默认启用。

理由与边界：

1. `design.md:49` 只把“保持条件完整”具体化为保留原文单位、范围、适用条件、否定、周期计时基准，并防止把建议改为强制、要求比较给出结论。它要求模型保留来源已有信息；没有塞入泵/模块实体、120等答案数值、来源名或某题答案。
2. 修改针对已知开发题上实际复现的运行条件遗漏，不依赖留出输出。原 v3 的实验约定已经允许最多一次有依据的通用开发修订；当前 protocol 明记 used=1、heldout_calls_before_revision=0、further_prompt_tuning=false，没有重新开启无限调优。
3. 冻结数据、两因素消融、来源/答案预算、12题单/四并发各3对、逐样本完整质量以及时延门槛均保持。原失败报告留存，新四臂报告使用单独的 `fast-citation-v2-pilot-*` 路径，不覆盖首版证据。
4. 重跑仍需逐题审查全部必要事实与引用，不只检查“运行”这个词是否出现。新F如果再次遗漏条件、错引或新增无据内容，应停止推广；即使缺价引用已修复，也不允许按开发或留出答案继续修改第三版提示。

本次归档后停止写入，保持下一阶段测量快照稳定。后续以新四臂结果决定是否进入留出与配对，不能提前把首版失败改记为已修复。

## V2 Pilot and Diagnostic Scope Review

2026-10-25，独立只读复核四臂原始回答、实际来源及v4冻结要求。F的比较题缺少明确高低结论，不能以读者可推断代替要求；其余五题事实与条件完整。F正文引用定位及支持6/6，完整性5/6；自动5/6失败项是语义正确的缺价措辞，与语义失败题不同。P比较也缺结论，且更换周期擅加“运行”限定，单列P失败。

独立裁决：不进入12题/144次推广验证，不默认启用。接受已写入设计和协议的72次开发集诊断：6题、单/四并发、3对AF/FA/AF、无提示/代码修改、留出题不调用；即使后续通过也不能推翻pilot失败。该裁决先于诊断运行，主Agent依原始独立消息归档。
