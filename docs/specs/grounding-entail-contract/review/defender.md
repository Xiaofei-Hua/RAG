# Defender Review — grounding-entail-contract

**Review target**: requirements / design / tasks 与独立 critic 报告
**Review date**: 2026-10-25
**Scope**: 只读现有 judge、来源诊断原始请求/响应及原协议；未运行模型或 pytest，未修改业务代码。

## Decision

允许进入红绿。没有新增 Critical/High 或未缓解设计阻断。两项 Medium 接受，design:31/39/41 已落实；这只确认设计定义，业务实现、固定 schema 的实际生效、162 槽语义与格式、后续 QA 均待验证，不标 closed。

## Independent Assessment

已独立核对 `data/eval/readiness-recovery-20261025/source-nli-v1/r1-on/verdicts.jsonl` 的原始响应：`actual_fact_source_mapping` 的声明只是晨星证据1对应关系，输入已有完整编号/来源，理由却讨论采购价格；`negative_fabricated_source` 的 HTTP200/stop 响应混用引号，原文不能作为合法 JSON 解析。这分别是语义错读和格式失败，组合修复有实际依据。

`agent/eval/judge.py:541–550` 将旧 entail 模板原样放在前面，保留 `{claim}/{context}` 与 entailed，再在定界内放实际资料/声明，最后要求 supported。去掉冲突模板、仅保留一套 supported/rationale 指令是最小提示修复。不能认定模板冲突已被证明是错误的唯一原因；新提示与 schema 的本轮效果只作组合归因。

新增 schema 针对独立复现的格式失败，仍在同一条请求，不增生成、修复或评审调用，优于用宽泛正则把破损 JSON 猜成可判结果。官方 [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) 支持本地 response_format 的实施方向，但不能代替当前服务与模型的实际响应验证。结构正确不等于事实正确，完整 rationale 仍需独立审阅。

## Adjudication Table

| Finding | Severity | Decision | Independent evidence | Design revision |
|---|---|---|---|---|
| F-01 | Medium | accepted | P0 是已复现失败的旧契约，要求基线同样全正确会把修复有效与基线失败错误绑定；保留全部基线槽与要求候选全过是不同约束。 | design:31/39 明确仅 P1 的78事实槽、81覆盖作为资格。 |
| F-02 | Medium | accepted | judge.py:115–121 会去围栏/尾逗号；:169–170 接受字符串 bool；:179–182 接受自由文本。因此 parser 可判不能证明原始 schema 有效。 | design:41 要求原始完整 content 直接 json.loads、两键及实际 bool/str。 |

## Five-step Adjudication

### F-01

1. 事实：critic 引用的旧“每臂全正确”确与旧基线定位不一致；现 design:29/31 明确 P0 是旧契约并保留所有失败。
2. 可触发：P0 再次把正确来源判 false、P1 全部修复时，旧字面门槛仍会拒绝 P1；并非不可达场景。
3. 成本/影响：只需明确实验聚合和准入文本，成本低，避免完成162次后事后修改资格。
4. 范围：属于本轮试验定义，不涉及增加热路径代码或放宽事实标准。
5. 替代/裁决：接受原建议。P1 逐事实全正确且无未知；P0 完整81槽全部报告，不删失败、不拿旧90次补位。修订已落盘，真实结果待验。

### F-02

1. 事实：独立代码核对确认容错 parser 接受非 schema 原文，见 judge.py:101–128/148–183。
2. 可触发：自由文本 true、字符串布尔或带尾逗号的对象可产生 parsed bool；若据此声称 schema 生效，格式缺陷会被掩盖。
3. 成本/影响：临时评测对原文直接解码并查两字段类型，成本很小；无需改生产 parser 或增加模型调用。
4. 范围：本轮明确声称修复格式错误，因此原始格式效果是必要观察，不是新增泛化防御门禁。
5. 替代/裁决：接受原建议。保留原 parsed verdict，同时记录严格格式；P1 每槽原始格式必须合格。合法 JSON 但错误事实仍失败，解析失败不得当 false 正确。

## Implementation Boundaries

- 新开关与本地识别必须使用构造时同一份 LLMConfig；off/非本地原消息和请求字段逐字不变。原 env 的动态变化不能改变已构造 judge 的策略。
- 保留实际 `<<<检索内容>>>` / `<<<声明>>>` 标签及忽略其中指令的原隔离。design:17 的“资料”是概述，不能据此另改包裹；claim/context 不复制到指令区，不 format 旧模板。
- 新 profile 常量无效时，直接 public entail/aentail 也必须返回 None。当前 prompt 构建在 `_ask` 的 try 之前（judge.py:555/571），不能只依赖外围 Guardrail 捕获。
- `_get_llm` 已绑定 judge none（judge.py:365–370），局部 schema 再绑定必须保留实际 max_tokens 与 none；不得写回共享 `_llm`。真实 HTTP mock 应覆盖先 single 再其他请求和同步/异步，不能只断言 Python 参数。
- 固定格式 cache 后缀仅作用于该 single format 调用；原 full prompt 与实际模型/预算身份继续参与键。多条 batch、普通 reverse-question/context-relevance 不加 schema；长度1的 batch 沿原 single 委托。
- faithfulness/hallucination/context_recall 内部已有 single 调用，开关会影响这些调用的技术行为；27条有限诊断不授离线综合指标或全局配置资格。
- 原 split_claims、全部分母、来源行与引导 false/.75 诊断不删除。绑定失败、HTTP拒绝、解析失败为 None；SDK原 retry1、取消、计费与熔断语义保持，不新增自由文本 fallback。

## Experiment and Cost

原15来源对象完整保留；原12通用 context_blob 逐字输入，不补来源 wrapper。两臂共同 source on、judge scoped budget+none，只有 single 提示/schema 组合不同。P0/P1、P1/P0、P0/P1，六个独立进程/cache，0预热，27×2×3=162计划逻辑调用；所有物理重试另计。

P1 每臂三轮81槽须可判且原始格式合格；26事实/来源×3=78槽逐条语义通过，另3个引导不强迫翻 true。P0 不要求成功但必须完整记录。原有支持关系判据不改：缺证据可判 unsupported，不得据此断言现实属性不存在；理由按全文语义审，不用关键词代替事实判断。

时延、token、逻辑/物理调用与未知分别报告，不预称 schema 更快；未发HTTP时模型时延为 None，实际失败保留真实等待。该试验是已暴露内容的有界回归，不是新留出，也不授 Fast、混合队列或段落发布资格。NLI 全过后才能另行执行新 QA36；默认仍关闭。

## Scope and Status

没有另立范围外问题或通用声明分型需求。原 source-v1 错误及 QA 中断原记录保持不变。F-01/F-02 为设计缓解已落实；实施、永久回归、提交闭环与真实资格仍 pending。

## Implementation Re-review — 2026-10-29

**Review target**: 当前 `agent/eval/judge.py`、DomainProfile、control options、单元/进程内 E2E diff 与 `validation/nli-protocol-v1.json`。
**Scope**: 先独立读码与核对协议，再裁决本轮 critic 新发现；只复核已有红绿日志，未运行真实模型、未并行重跑主 Agent 正在执行的测试矩阵，未修改业务代码或实验输入。

### Independent Implementation Assessment

- `judge.py:363–369` 由同一构造时 LLMConfig 冻结本地范围与新开关；off/非本地仍进入原提示与原 `_ask(prompt)` 路径。`core/prompts/domain_profile.py:146–150` 只有 instruction 常量，原 entail 模板未改，实际 claim/context 仍只在原数据定界中出现。
- `judge.py:574–576` 在空参数 format 后拒绝残留 `{claim}` / `{context}`，覆盖已复现 `{{claim}}` / `{{context}}`；无效值在请求前返回 None。永久同步/异步用例位于 `test_judge_budget_policy.py:415–448`，已有 `entail-contract-profile-red.log` 的4失败及 `entail-contract-profile-green.log` 的20通过。该结论只针对已复现变量泄漏与当前默认常量，不扩展为通用模板治理工作。
- `judge.py:430–448,467–485` 对本次 runnable 局部绑定固定 schema，不回写 `self._llm`；格式调用才增加 `single-contract-v1` 缓存身份。模型/预算原身份与完整 prompt 继续参与旧缓存。`models/llm_models.py:196–211` 的 judge none 绑定没有自由文本 fallback；同步/异步 wire 用例同时检查 strict schema、none、4096实际上限，以及 single 后普通 `_ask` / batch 无 schema。
- `judge.py:591–629` 保留原 supported 解析语义；绑定失败、HTTP400、损坏响应仍为 None，不补 true/false、不追加修复调用。`test_answer_publication_api.py:685–695` 同时保留两条完整声明、两次 judge 预算、JSON/SSE 收据及来源上下文，不把来源行从分母删掉。原长度1 batch 委托与长度2–4路径未改。
- 已复核 `entail-contract-red.log` 的16失败/16通过、`entail-contract-green-final.log` 的128通过与 `entail-contract-trust-green.log` 的67通过；这些为已有日志证据，不冒称本 reviewer 新执行的测试或真实模型效果。

### Protocol Assessment

只读逐对象比较确认：新协议前15项与 `grounding-source-context/validation/source-nli-protocol-v1.json` 的 cases 完全相等，后12项与 `rag-judge-budget-policy/validation/nli-protocol.json` 的 cases 完全相等。原 kept 顺序、来源编号、声明、标签与通用 `context_blob` 均保留。计划27例（14正/12负/1引导）×两臂×三轮为162槽，AB/BA/AB、六进程/cache、零预热和全部物理重试计数明确。

探针 `run_judge_policy_probe.py:86–97` 对来源项使用生产 `_grounding_contexts`，对通用项直接传原 `context_blob`；`policy_for_arm` 使两臂共同 source on / judge scoped budget / none，仅新契约开关不同。原始完整响应与所有已观测 HTTP attempts 保留，None 不等于 false，未发 HTTP 的模型时延为 None。协议 `metrics_and_gate` 将 P1 的81覆盖/严格格式及78事实语义资格与 P0 全部81槽报告分开；三条引导仍保留布尔及完整理由，不强迫翻 true。

### Additional Adjudication

| Finding | Severity | Decision | Independent evidence | Revision |
|---|---|---|---|---|
| F-03 | Medium | accepted | 探针 `raw_verdict_schema` 对损坏 JSON 与合法 JSON 字符串布尔都返回 False，只写 raw_schema_valid；协议 `raw_format_adjudication.status` 却分别要求 decode_error/strict=null 与 parsed/strict=false。完整原文已保存，属于离线分类缺口，不是生产 unknown 变 false。 | 最小补齐离线 raw_json_parse_status / strict_schema_valid / failure_reason，原 parser、原始 content、案例及资格不变；待修复复核。 |

F-03 的五步裁决：事实由当前 helper 与冻结协议直接证实；输入 `{` 和 `{"supported":"false","rationale":"未提供"}` 即可触发相同 False；补齐三个离线观察字段成本低且直接服务本次格式修复验证；属于本轮协议范围；可从完整原文后处理恢复，但首调用前统一记录更直接，不需改变任何在线契约或增加模型调用，因此接受最小修订。原始数据保留使其不升级为 Critical/High；不能把此修订解释为提高语义门槛。

### Freeze Decision

业务实现未发现新增 Critical/High，可冻结当前业务代码。首调用前仍需完成 F-03 离线观察的最小修复及已有稳定版本测试矩阵，再按原162槽协议执行；本段不授予真实语义、格式或质量通过结论。全部实验开关维持默认关闭，NLI通过也只允许另行冻结的新QA36，不授 Fast、混合队列或第3/4步资格。没有新增范围外问题或额外防御门禁。

## F-03 Correction Verification and Final Admission — 2026-10-29

本次仍为只读复核，没有运行 tests 或 models。`run_judge_policy_probe.py:31–56` 已补齐 `raw_json_parse_status`、`strict_schema_valid`、`raw_format_failure_reason`：原文缺失为 missing/None，直接 json.loads 失败为 decode_error/None，合法 JSON 再按完整两键与实际 bool/str 类型判断 true/false。没有预先去围栏、修尾逗号或转换字符串布尔；失败原因单列。`:59–60,123–124` 保留的 `raw_schema_valid` 与新 strict 字段同义，不再把解码失败与 schema 不符合并。

`test_qa_transport_probe.py:304–335` 保留两臂单一因子差异，并覆盖缺失、损坏 JSON、尾逗号、字符串布尔、合法 JSON 标量及合格对象。已读取 `entail-contract-observation-red.log` 的2失败与 `entail-contract-observation-green.log` 的16通过；失败分别直接证明旧 helper 的 False/None 混淆及新观察函数尚缺失。原生产 parser、模型请求、案例、标签和通过门槛均未改，F-03 的最小修复已验证。

已读取 `entail-contract-matrix-20261029.log`：unit/e2e/perf **2376 passed、6 skipped、3 warnings，314.21s**。警告来自 SWIG 与 jieba/pkg_resources；此记录不表述为零警告或全无外部调用。主 Agent 已报告并核对 pytest 进程发出的3次既有 Ollama 请求：它们属于本次正式实验之前的测试活动，必须在实验运行记录中单列，不充作正式162槽或协议预热，不从正式结果补扣槽。沿协议复用当前服务并记录模型加载状态，无需人为卸载或另发预热调用。

**Final decision**: F-03 已落实且独立复读通过；新增 Critical/High 为0，现无剩余实施或协议阻断。允许冻结当前业务/探针版本并执行原定162槽；实验期间按已定协议串行运行，不并行 pytest、不改代码或输入标签。该准入仅允许取得组合效果证据，不能宣称 P1 的81格式/覆盖与78语义已通过。全部相关开关仍默认关闭；真实结果全部保留并按全文语义审阅，合格后才另行开展新QA36，后续范围资格仍独立。
