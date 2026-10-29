# Critic Review — grounding-entail-contract

**Review target**: `requirements.md` / `design.md` / `tasks.md`, initial design
**Review mode**: 完整 critic，在线 grounding / judge 降级及提示不可信边界；附 STRIDE
**Review date**: 2026-10-25
**Scope**: 独立只读现有代码与保存的 source-NLI 原始输入/响应，不运行模型或 pytest，不改业务代码。

## Decision

- Critical: 0
- High: 0
- Medium: 2（均为首调用前应补齐的冷路径实验口径）
- Low: 0
- 结论：单条提示与固定 schema 的组合方向可进入红绿；两项验收定义补齐后执行另行冻结的 162 槽。真实格式/语义、QA、默认及第 3/4 步资格均待验证。

`praise (non-blocking)`：已核对 `source-nli-v1/r1-on` 的实际请求和响应。正确来源 claim 确有完整晨星1/暮云2映射，却被模型以未给采购价格拒绝；虚构来源负例 HTTP 200/stop 的 rationale 中混用中文开引号与 ASCII 闭引号，原响应不是合法 JSON。旧提示前缀仍含未替换的 `{claim}/{context}` 及 entailed，而尾部要求 supported。因此明确当前声明与唯一返回契约有直接依据，格式约束也针对真实已复现失败；设计正确地没有把相关性说成唯一因果。

`praise (non-blocking)`：组合结果只归因“新语义提示 + schema”，不拆成单因素收益；不新增生成/评审调用、不执行模型程序、不删除难判断的来源声明，符合范围。

## Findings

### F-01 — 两臂统计与候选资格需明确区分

- **id**: F-01
- **severity**: Medium，依据 critic §2 Medium(a) 验收契约欠定义。此 finding 只针对尚未执行的实验聚合和资格文本，非业务热路径缺陷，适用冷路径例外。
- **label**: suggestion (blocking)
- **location**: `design.md:29–31`，尤其“每臂三次78槽必须全正确”“每臂81槽必须全覆盖无unknown”。
- **symptom**: P0 明确是已复现正确来源误判和破损 JSON 的旧契约，当前字面却要求两臂都全正确/无未知。若照此判定，即便 P1 修复全部问题，也会因 P0 重现已知失败而自动拒绝候选；若事后忽略该文字，又产生门槛改写歧义。
- **impact**: 候选是否可继续 QA 的判定与对照目的不一致，容易混淆完整保留基线失败与要求基线也成功。
- **root_cause**: “每臂完整统计的分母”与“P1 必须满足的资格门槛”写成同一强制句。
- **recommendation**: 首调用前明确 P1 的 78 事实/来源必须全正确、81 槽均可判；P0 按同样完整分母报告全部错误/未知，作为逐项对照，不要求其既有缺陷消失。P1 任一语义/覆盖退步或失败仍阻断，不能删除 P0 失败或合并旧 source-v1 成绩。
- **verification**: 冻结协议明确区分 candidate_gate 与 baseline_reporting；合成 P0 含原已知失败、P1 全通过时应允许继续判断，而 P1 任一新错误/未知仍拒绝。全部 162 逻辑槽保留。
- **status**: accepted-by-defender；design:39 已明确仅 P1 资格、P0 完整基线报告，独立复读通过。

### F-02 — 原始 schema 有效性不能以旧容错解析成功代替

- **id**: F-02
- **severity**: Medium，依据 critic §2 Medium(a) 格式修复验收定义欠明确。是冷路径观测/资格定义，不要求改在线 parser 或新增调用。
- **label**: suggestion (blocking)
- **location**: `design.md:19,27,31`；现有 `agent/eval/judge.py:101–128,148–183`。
- **symptom**: 原 `_parse_bool_answer` 可接受自由文本 `true`，也可接受 `{"supported":"true"}` 的字符串布尔；`_extract_json` 会移除尾逗号。保留该 parser 是本设计要求，但若用 parsed supported 非空表示“合法 schema”，供应端忽略 schema 或输出格式仍不合格时也可能宣称格式修复成功。
- **impact**: 语义判定可用与严格结构约束生效混为一谈，不能准确判断已复现破损 JSON 风险是否消除。
- **root_cause**: 已提出分别统计格式与语义，却尚未规定原始完整响应的格式指标和 P1 资格关系。
- **recommendation**: 在临时评测中独立记录原始完整 content 是否为符合冻结 schema 的 JSON（实际 boolean、string rationale、两 required 字段、无额外字段），不使用旧 parser 的修复结果充当此指标。明确 P1 格式修复资格需该指标通过；生产解析保持逐字原行为，parsed bool/unknown/语义正确性仍独立保存。
- **verification**: 用原始自由文本 true、字符串布尔、带尾逗号、缺 rationale 和合法 schema 样本验证离线分类：前者即使旧 parser 成功，也不能计为 schema-valid；合法 schema 且错误事实仍必须语义失败。没有额外模型调用或自由文本 fallback。
- **status**: accepted-by-defender；design:41 已定义 raw JSON/schema 的独立资格，生产 parser 不变，独立复读通过。

## Architecture and Invariants

| Boundary | Review |
|---|---|
| Prompt source | 新 entail_single 为 DomainProfile 指令常量，不 format 旧 entail 模板；只替换 base，原 claim/context 仍各出现于原数据定界中。必须保留实际 `<<<检索内容>>>` 标签，而不是引入新包裹差异。 |
| Local / frozen | 构造时冻结 flag，并依据同一个 LLMConfig.base_url 的现有 `_local_ollama` 范围生效；off/非本地保持旧路径，无额外 endpoint/鉴权边界。 |
| Invocation | `_get_llm()` 已返回含 none 选项的局部绑定；single 的 response_format 再作本次 `.bind`，不写回 self._llm。HTTP 测试必须证明既有 none 和实际 max_tokens 没有丢失。 |
| Scope | entail_many 长度1沿既有 single 委托；长度2–4与 reverse-question/context-relevance `_ask` 均不加 schema。faithfulness/hallucination/context_recall 内部本来调用 single entail，启用时会走此新路径；本次有限诊断不授这些离线综合指标资格。 |
| Cache | 固定 schema 的调用使用原实际模型/预算身份加 single-contract-v1 后缀，完整 prompt 继续参与原缓存键；普通 _ask/多条 entail 不附后缀。所有 bind 状态局部，避免单例串扰。 |
| None / failure | 无效新 profile、绑定失败、供应端拒绝、解析不可用均为 None；直接 public entail/aentail 的单元也应断言不外抛，不能仅依赖外围 Guardrail 捕获。原取消传播、预算记账、熔断和 SDK retry 保持。 |
| Claims / publication | split_claims、完整分母、引导句及来源行保留，后护栏仍复用本次 assessment，正文在原检查后发布。没有新 shared_state 或 REST 字段。 |

已查阅 [Ollama 结构化输出文档](https://docs.ollama.com/capabilities/structured-outputs)，其说明 OpenAI 兼容入口可用 response_format；该资料支持实施方向，不证明当前本机版本及模型已通过。仍须实际 wire 与原始响应验证。schema 约束格式而不证明事实，26 个事实/来源的逐条语义与全部 rationale 审阅不可省略。

原 15 来源案例与原 12 通用 NLI 原输入分别保留，通用 context 不额外包装，才可检验新组合是否在修来源时损伤已有语义。0 warmup、六个独立进程/cache、三轮 AB/BA/AB、实际 retry 全计合理；不得从旧 90 次中抽取成功片段补新的 162 槽。输入字符/token与逻辑/物理时延分列，格式失败、熔断无 HTTP、未执行等不能为 0 或成功。

## STRIDE and Scope

| Category | Review |
|---|---|
| Spoofing | 不以答案自称来源替代原 kept-set；新指令仍核对主体、数值和编号对应。 |
| Tampering | 原 untrusted renderer/外层资料与声明隔离不弱化；不把资料移到指令区或重写 claim。 |
| Repudiation | 原始响应、旧失败、全部槽和解析结果保留，组合收益不伪称单项因果。 |
| Information disclosure | 无新远端服务、外发数据或权限变化；reasoning 不进入发布正文。 |
| Denial of service | 只替换同一次请求的提示/format；400/格式失败不追加自由文本修复，原预算与取消边界保持。 |
| Elevation of privilege | schema 不增加工具执行或提升来源可信级别，未变更 Admin/网络/文件权限。 |

本次没有要求通用语义解析器、声明类型系统或宽泛防御框架。取得合格 NLI 结果后仍须独立的新 QA 36；Fast、混合队列与逐段核验的其他未过门槛继续独立处理。


## Design Clarification Verification

已只读确认 design:39/41 落盘：候选 P1 的78事实/来源全正确及81覆盖门槛与 P0 完整报告明确分开；P1 81个完整原始 content 直接 json.loads，固定 supported bool / rationale str 两键，无围栏/尾逗号修复或字符串布尔转换，严格格式与原解析语义分别记录。两项 Medium 已得到独立 defender 接受并落实，无剩余设计阻断。

设计准入允许在当前冻结模型实验结束后进入红绿。组合收益、HTTP schema 生效、同步异步/缓存/非 entail 隔离、完整162对照及后续 QA 均仍未验证；本次没有运行模型或测试，也不将此设计修订记为已完成业务修复。

## Implementation Review — 2026-10-29

**Review target**: 当前工作区 `agent/eval/judge.py`、`core/prompts/domain_profile.py`、control 开关、定向单元/E2E，以及 `validation/nli-protocol-v1.json` 和临时 `tests/integration/run_judge_policy_probe.py`。
**Review mode**: 完整独立 critic；沿既有 grounding/judge 降级及不可信资料边界复核，不新增泛化防御范围。
**Review boundary**: 只修改本报告；未调用真实模型、未修改业务实现、未提交。设计历史保留在上文，以下是新增实施结论。

### Decision

- 本轮新增 Critical: 0；High: 0；Medium: 1（F-03）；Low: 0。
- 业务实现具备进入有限真实对照的条件；F-03 的探针观察字段补齐并复核后，可冻结既定 162 槽，不需要扩大算法或生产 parser 范围。
- 当前仍不能宣称真实格式/语义改善、新 QA36 不退步、默认启用或 Step3/4 资格。本轮只核对已暴露 27 例的协议与实现；真实多轮和新留出须继续完成。

### F-03 — Probe format observation does not implement the frozen decode distinction

- **id**: F-03
- **severity**: Medium，依据 critic §2 Medium(a) 观察字段语义未按已冻结验收契约落实。本项仅影响冷路径实验统计；现有 false/null 均不满足候选格式门槛，不会使不合格响应通过，因此不升级为热路径 High/Critical。
- **label**: suggestion (blocking)
- **location**: `tests/integration/run_judge_policy_probe.py:31–46,111–113`；`validation/nli-protocol-v1.json` 的 `raw_format_adjudication.status` 与 `required_observations.per_call`。
- **symptom**: 离线加载当前 helper，`raw_verdict_schema('{')` 与合法 JSON `{"supported":"true","rationale":"given"}` 均返回 `False`。冻结协议要求前者记录 `decode_error`、`strict_schema_valid=null`，后者记录解码成功及 `strict_schema_valid=false`；当前结果行只有 `raw_schema_valid`，未分列 JSON 解码状态及失败原因。
- **impact**: 无法直接区分原有破损 JSON 是否修复、供应端是否仅未服从 schema，导致格式效果分类不完整。完整原始响应仍保存在 physical attempts，故可恢复统计，不涉及生产 `None` 变 0 或支持判定改变。
- **root_cause**: helper 将原文解码与 schema 类型判断压缩为单个布尔字段，未实现协议已明确的三个观测状态。
- **recommendation**: 仅在临时探针为完整原始 content 生成并保存 `raw_json_parse_status`、`strict_schema_valid` 和失败原因：missing/decode_error 时 strict 为 null，合法 JSON 不合 schema 为 false，完全合格为 true。原 content 与生产 parsed supported/rationale 不变；如保留旧字段，应使其语义明确且不互相矛盾。禁止因此增加模型调用或修改生产 parser。
- **verification**: 离线覆盖 missing、损坏 JSON/围栏/尾逗号、字符串布尔、缺 rationale、额外字段、合法 schema；检查解码状态与 strict 三态分别正确，合法格式但错误事实不能因此变成语义通过。原 162 逻辑槽、P0 完整失败报告与 P1 81/81 格式门槛均不变。
- **status**: verified-by-test-test_single_contract_raw_format_tracks_missing_decode_and_schema_separately；独立 defender 接受后已最小修复，critic 独立复读代码、红绿日志与纯函数三态复验通过；未提交 commit，不声称已提交。

### Verified Implementation Boundaries

`praise (non-blocking)`：新 `entail_single` 默认文字与 golden 全文一致，只替换 base；当前 claim/context 仍在原 `<<<检索内容>>>` / `<<<声明>>>` 定界内，旧尾部 supported/rationale 保留，legacy entail 与生产容错 parser 未改。最新 `.format()` 后的 `{claim}/{context}` 残留拒绝已由同步/异步四个 escaped-placeholder 红例再转绿，避免把已复现坏 profile 当完整核验。

| Boundary | Implementation and evidence |
|---|---|
| Flag / endpoint | `_single_contract` 在构造时依据同一 `LLMConfig.base_url` 与原 `_local_ollama` 冻结；默认 false。实际 wire 单元覆盖本地/非本地和构造后环境翻转，非本地无 response_format、保留 legacy 前缀。 |
| Single invocation | 仅 `_entail/_aentail` 传固定 schema；`.bind` 位于原 try 内，返回本次局部 runnable，不回写共享 `_llm`。真实序列化 mock 证明 schema 与既有 reasoning_effort=none、max_tokens=4096 同时存在。 |
| Batch / other metrics | single 后串联其他 `_ask` 与 len=2 batch，sync/async 均无 schema 污染；len=1 原本委托 single 的分支保持。faithfulness 等本来消费 single 的指标会受 opt-in 影响，但本协议明确不授这些综合指标效果资格。 |
| Cache | 固定格式调用在原模型/预算身份后追加 single-contract-v1；完整 prompt 继续参与原缓存。相同 prompt 普通/带格式各调用一次，再各自命中；没有新增持久化或 shared_state。 |
| Failure / None | 无效 profile、局部 bind 异常、HTTP400、不可解析响应沿原 unknown；新增 mock 断言 total=unknown=1、judged=0、faithfulness=None、degraded=true 和零/一次预期 HTTP，没有第二次自由文本修复。取消与工作预算结构未改。 |
| Publication | JSON/SSE × source on/off × 正确/错误来源 × single on/off E2E 保留完整两声明、两次 judge、原来源正文、完整 coverage/分数与发布检查边界。 |
| Input provenance | 离线逐对象比较确认新协议前15个 source case 与原协议整体相等，后12个 general case 与原协议整体相等；共27例、26事实。source 使用 production helper；general 逐字使用 context_blob，不加 source wrapper。 |

### Evidence and Experiment Limits

- 已阅读原红绿日志：`entail-contract-red.log` 为16 failed/16 passed；`entail-contract-green-final.log` 为128 passed；最新 `entail-contract-profile-red.log` 为4 failed/58 deselected，`entail-contract-profile-green.log` 为20 passed/42 deselected；`entail-contract-trust-green.log` 为67 passed。这些证明对应 mock 契约，不是模型质量结果。
- 本轮执行 `uv run --frozen pytest tests/unit/test_judge_budget_policy.py tests/unit/test_trust_semantics.py tests/e2e/test_answer_publication_api.py -q -k "single or structured_verdict_types or source_identity or real_grounding_semantics"`：**51 passed, 143 deselected in 8.73s**，日志 `/tmp/entail-contract-critic-tests-20261029.log`。得知主 Agent 已启动全矩阵后未再执行 pytest；全矩阵结论由主线日志另行归档。
- 原 case 对象/分母和 F-03 的 helper 分类通过只读、无网络的 inline Python 检查；没有调用 runner 的 run/main，也没有真实模型预热。
- 协议正确要求六个新进程/隔离 cache、AB/BA/AB、0 warmup、retry 全计、完整162槽；P1 78/78事实语义、81/81 coverage与strict格式，三个 intro 保留可解析布尔及全文理由。P0 必须保留错误/未知，不能把旧90/72结果拼接进入本轮。
- probe 的 `correct` 仅为 parsed bool 与冻结标签的初步比较，**不能替代**协议要求的 rationale 全文语义审阅；全部人工判据与新 QA36 仍待执行。格式通过只证明结构约束，不能证明数值/主体/条件/来源对应正确。

### STRIDE Scope Recheck

保持既有来源身份与 untrusted 定界，未改变 Admin/SSRF/上传/PII 或新增远端发送。完整失败与原始理由保留以供复核；schema 不提升证据信任。只有本次调用局部绑定，供应端拒绝仍降级，没有新 fallback 造成调用放大。未发现本轮需新增的 STRIDE 阻断。

### Final Pre-call Clearance — 2026-10-29

F-03 已完成独立复核：探针现按完整原文直接 `json.loads`，保存 `raw_json_parse_status` / `strict_schema_valid` / `raw_format_failure_reason`；旧 `raw_schema_valid` 取同一个 strict 结果。missing/损坏JSON/围栏/尾逗号分别为 missing 或 decode_error + null；字符串布尔/缺 rationale/额外字段为 parsed + false；合法布尔及字符串理由为 parsed + true。critic 无网络纯函数复验上述八类输入通过，生产 parser、冻结标签、调用数及实际请求输入未变。

主线保存的观察字段红绿为 `entail-contract-observation-red.log` **2 failed/14 deselected** → `entail-contract-observation-green.log` **16 passed**，具体覆盖 `test_single_contract_probe_keeps_factors_and_raw_schema_separate` 与 `test_single_contract_raw_format_tracks_missing_decode_and_schema_separately`。已复读最终全后端矩阵日志：**2376 passed, 6 skipped, 3 warnings in 314.21s**，三条 warning 为现有 Swig/jieba 依赖提示；不把 warning 或 skip 写成通过项。

主 Agent 另告知此次旧全矩阵期间观察到三次 Ollama 调用。该信息须在环境记录中保留，不计本轮162、不用作候选效果或预热资格；本 critic 的51例定向测试经 mock send，后续复验仅调用纯函数。正式六个进程期间按原协议禁止其他测试、模型实验与业务/提示修改，服务当前已加载状态如实记录，不另行卸载或补发预热。

**最终裁决：无剩余实施/协议阻断，可冻结并执行 `nli-protocol-v1` 的完整162槽对照。** 累计设计 F-01/F-02 及实施 F-03 均已落实；新增开放 Critical=0、High=0、Medium=0。此准入只授权执行既定实验，不预授结果：P1 仍须78/78事实语义、81/81有效覆盖与strict格式、全部理由全文复核且逐项不退步，随后才可另行冻结新 QA36。生产默认继续关闭；新留出、Fast/混合队列及 Step3/4 不随本次准入自动通过。
