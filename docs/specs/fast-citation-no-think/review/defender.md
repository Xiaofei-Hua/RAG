# Defender Review — fast-citation-no-think

**Review target**: `requirements.md` / `design.md` v1→v4 / `tasks.md` / `validation/{protocol,regression,paired-corpus}.json`，以及 Fast、profile、用途绑定、来源检查与测量入口。

**Review date**: 2026-10-25

**Independence**: 独立初审未读取本特性的 critic 报告。先独立核对代码并复现编号引用问题，再收到主 Agent 的评审摘要与 v2/v3 修订；本文件没有把该摘要当作事实依据。已读取根/相关子目录规范和 defender 模板；不修改用户已有的根 AGENTS.md。

## Decision

**v3 可以进入红绿测试和实现；没有剩余未处置的 Critical/High 设计阻断。** v1 存在 1 条已复现的 High 引用格式兼容问题，v2 接受局部修复，v3 进一步限定 Fast 内部调用与方括号语法，设计处置完成。此处是设计许可，不是实现验收或默认推广许可；两个 Fast 开关在真实四臂初测、三对完整对照、独立逐题审阅通过前仍须默认 false。

Fast 专用提示是与本次瓶颈相称的最小方案：维持一次正常生成，既不猜测并拼接引用，也不追加修复模型或 judge。来源编号兼容修复不产生新引用、更不提供语义支持分数；它只避免把已存在的合法编号当作文件名误报。

## Independent Finding

### D-01 — Numbered evidence references are mistaken for filenames

`issue (blocking, must-fix)` — v3 design mitigation accepted; implementation pending.

- **id**: D-01。
- **severity**: High。按 `docs/specs/prompts/critic.md:29` 的常见路径边界未闭合，以及 `:34` 的热路径约束：新提示要求的合法引用格式会进入现有输出检查并被错误升级。不是 Critical；未证明正文丢失、未知被当 0 或安全基线被绕过。
- **location**: v1 `design.md:23`；`agent/guardrails/output_guardrails.py:232–255`、`:131–138`、`:195`；`core/fast_mode.py:57–77`；REQ-001/002/003。
- **symptom**: 对 `sources=["晨星泵.txt"]`，`额定压力为1.8 MPa[证据1]。` 得到 allow，而 `额定压力为1.8 MPa。引用：[证据1]` 得到 escalate / “回答引用了不存在的来源”。二者中的证据编号都指向唯一实际来源；后者并没有虚构文件。
- **impact**: 有效引用被错误标记为不存在来源，产生不必要的升级提示。`agent/guardrails/manager.py:115–118` 保留正文并追加提示，**不能把这一问题夸大为正确正文被阻断或丢弃**。Fast 的未 judge 状态会实际进入该 regex 路径，问题不是不可达的纯内部函数行为。
- **root_cause**: 来源段存在时，括号提取把 `证据1` 当作文件名，再与 `晨星泵.txt` 作子串比较；没有区分证据序号和命名来源。缺少来源段时直接 allow，导致相同编号随展示方式改变判定。
- **recommendation**: 仅在 Fast 显式内部 `numbered_evidence=True` 时，于已有来源段引用列表中识别成对方括号的 `[证据N]`，按实际保留证据的 1-based 范围验证；合法编号不再走文件名匹配，0/越界/不合法编号与命名来源仍维持原升级语义，`《证据N》` 仍按命名来源处理。不扩大为全文引用补全或语义修复器，不用全部 sources 冒充逐声明依据。
- **verification**: 永久单元至少覆盖合法编号、0/越界编号、真实与不存在的命名来源；Fast 完整输出检查/JSON-SSE E2E 验证合法引用不产生错误升级，PII 仍脱敏，未 judge 的 raw_score/coverage 仍为 None。保留正文编号与 `_prepare_documents` 返回 kept documents 顺序一致，不用排序后的文件名列表重建编号。
- **status**: accepted design mitigation in v3；未标 closed，待修复 commit、红绿和永久回归。

### D-01 — Five-step Adjudication

1. **Fact**: 成立。已通过已安装依赖执行一次轻量纯函数复现：`uv run --frozen --no-sync python -` 调用实际 `OutputGuardrail._check_source_references`；上述两条分别返回 allow/escalate，越界 `[证据2]` 与不存在的命名来源也返回 escalate。仅加载本地模块；没有模型请求或重测试。事实与 `output_guardrails.py:232–255` 的分支一致。
2. **Reachability**: 成立。v1 提示允许并要求正文 `[证据N]`；带“引用”或已有来源段标记是普通输出格式。Fast 提交 `raw_score=None/degraded=True`，经 `output_guardrails.py:131–138` 回退到 `:195` 的来源检查。不能靠假设模型永不使用“引用”标题判为不可达。
3. **Cost versus impact**: 局部编号识别和少量永久回归即可修复；不需要第二次生成、全局引用校验框架或新的语义模型。修复成本低，影响直接落在本次引用质量目标。
4. **Scope**: 属于本轮新增引用提示与既有输出检查的直接接口，已复现，符合根 AGENTS.md 的最小 BUG 修复边界。不是因假设风险扩张任务。
5. **Alternative and decision**: 接受 v3 `design.md:39–41` 与 `requirements.md:13` 的最小兼容方案。保留 filename 原规则、只承认合法编号的结构意义；四臂共享此修复，报告明确“旧策略 A”是旧提示/推理配置加共同兼容修复，不冒称完全未改动的旧二进制基线。

## v3 Scope Adjudication

接受 Fast-only 内部参数方案，**v3 可以实现，不需再次扩大或压缩此修复**。独立核对发现 `core/retrieval/evidence.py:362–365` 对 prepared sources 去重，Thinking 在 `agent/skills/generate/skill.py:224–228` / `:711–715` 使用该列表；因此不能把任意调用的 `len(sources)` 都当作证据编号上界。Fast `_finalize_answer` 则逐 kept document 传 source（`core/fast_mode.py:68`），没有这项去重，编号与列表位置一一对应。

v3 的 `numbered_evidence=True` 只由 Fast 内部传入；manager/output 的新增内部参数默认 False，不增加 REST/shared_state 字段，也不改变 Thinking。解析保留开闭括号，只将成对 `[证据N]` 识别为编号；`《证据1》` 保留命名来源语义，避免把真实文件名与编号混淆。与 v2 的泛用识别相比，这是更精确的等价缓解；合法/越界/书名号/命名来源及非 Fast 默认回归足以覆盖这项具体改动，不能以此声称实现了全文引用或语义核验。

## Applied-rule Contract

v1 已规定缺规则回原提示及不自动启用无思考；v2 `design.md:25` 将其落实为共用构造器返回 `(template, applied)`，可接受且足够小。

| Case | Required behavior |
|---|---|
| 引用开关关闭、规则为空/非法、构造回退 | 使用原 `_stream_prompt`，`applied=false`；将来的自动无思考资格不成立。 |
| 有效规则成功应用 | sync/async/SSE 使用同一构造契约，`applied=true`；只在其他已验证资格也满足时允许将来自动默认。 |
| 显式实验 `FAST_LLM_NO_THINK_ENABLED=true` | 仍可独立于引用规则开启，用于四臂 N；不可把“自动依赖 applied”误写成禁止独立消融。 |
| 两个开关显式 false 并重启 | 返回原 Fast 提示/推理配置；默认提升阶段必须保留此回滚。 |

实现时 `applied` 必须表示规则实际可用于当前模板，而不只是成功拼接字符串或开关为 true。当前调用只提供 `question/context`（`core/fast_mode.py:315`、`:438`、`:530`）；非法新增模板变量不能让构造看似成功却在调用时缺参数。可用纯渲染/golden 回归验证，无需增加模型请求。用途绑定应读取实际传入的 llm 与同一 active profile，避免环境模型名与实际模型不一致。它们是 v2 已有“非空有效规则/实际资格”的实现核对点，不另增推广门禁。

## Architecture and Missing-information Boundaries

| Area | Independent assessment |
|---|---|
| Prompt 单源 | `DomainProfile._general_defaults` / profile override 是现有事实来源（`domain_profile.py:39–54`、`:244–245`）；新增 Fast 专用 key 并保持 generate_system 原样可避免影响 Thinking。无需复制整个生成提示。 |
| 三入口一致 | 当前 sync/async 共用 `_get_chain`（`fast_mode.py:221–234`），SSE 单独 `_stream_prompt`（`:238–243`、`:430`）。v2 将两者接入共用构造器是必要的最小改动；保留旧模板作为关闭/失败回退，模块缓存按启动配置工作。 |
| 证据编号与范围 | `_prepare_documents` 在 2048 token 预算内选 kept documents（`:164–173`）；最终 sources 按相同 kept 顺序产生（`:203–214`、`:328`、`:541`）。默认不改预算、排序和格式，足以维持编号映射。实际缺失判断只能针对模型收到的 kept 片段，不能扩大为整本文件或全部知识库均不存在。 |
| 明确缺失与隐式缺失 | “资料明说没有采购价格/未注明保修期”可引用该说明；“资料没有涉及防护等级”只能限定本次提供材料的核对范围，不能编造防护等级、说设备没有防护能力，或伪造原文“未提供”引号。v2 提示与新控制已经分开两类。 |
| 部分可答与多来源 | 新控制保留 12 V 与未知价格的分别回答，以及技术记录/维护补充的不同事实来源；不得因一项未知整体拒答，也不得把接线端子禁令泛化为 USB-C。现有三篇干扰资料和新河湾采购记录足以检验错误实体迁移，无需增加更大语料工程。 |
| 正常一次生成 | 不增加引用修复调用；原 400 legacy fallback/SDK 重试仍须单独计入物理 HTTP。一次正常生成不等于异常场景永远只有一次物理尝试。 |
| 未执行 judge | `_finalize_answer` 明确 raw_score/total/unknown/coverage=None、judged=0、degraded=true（`:69–77`）。格式合法和 Agent 复核均不能写回在线 grounding 通过分数。 |
| 终态与安全 | 无文档、weak/conflict、publication/预算终态不走引用生成；保留 PII 和检查后完整发布。没有新 REST/shared_state/持久化，无需额外安全框架或调度器。 |

## Frozen Measurement Review

- 四臂 A/N/P/F 的两因素定义正确：旧提示/新提示与未显式关闭/显式关闭思考分开，P/C/T 和候选预算实验均关闭。四臂均有 D-01 的共同兼容修复，不能把它的效应独自归给 F。
- 初测为已知 6 题的四臂单并发各一轮，共 24 个预定样本；N 的旧缺引用不阻止检验 F，但必须完整保留。
- 完整配对为 **12 题 × 2 臂 × 2 并发 × 3 对 = 144 次预定尝试**，其中 F 72 次。AF/FA/AF 顺序和每臂/每并发的新进程、存储、索引、会话，避免把应用缓存重复命中当作独立生成。相同短预热、串行执行和 provider cache/共享负载未受控的披露相称。
- 新增 6 题覆盖隐式缺失、部分可答、多来源、负温度/否定、干扰实体和英文缺失说明；它们不是外部真人盲测。参考/人工要求不得进入模型输入。初测最多一次通用修订且在留出调用前冻结，不能根据留出答案继续调提示。
- `quality_gate` 要求 F 每条样本通过事实、必要条件、完整性、拒答及相邻引用支持；不是“有一个编号就过”。与配对 A 比较没有新增实质退步；失败/unknown 不能计正确拒答或填 0。关键词、在线 judge 与 Agent 审阅单列，适合本轮目标。
- 耗时门槛按每个并发分别汇总：合并首受检正文 P50 至少降低 20%、三对 P50 方向一致、合并 P95 不退步超过 5%，反向个例单列。样本小，只给点估计与实际失败分母，不宣称统计非劣效；不能只留下成功分布。
- 当前 acceptance 工具需要显式覆盖其原 funnel=true（`acceptance_runtime.py:90`）；既有 `run_acceptance.py:216–225` 已在实验模式覆盖为 false。新引用 CLI 也须同时显式写两臂 true/false，防未来默认值污染 A，不需要新测量框架。

## Promotion and Rollback Review

v2 `design.md:29`、`:33`、`:57` 的分离合理：先以两个开关默认 false 实现和实测，再在通过完整门槛之后单独提交受限默认值。自动默认仅允许实际本地 HTTP loopback `11434/v1`、精确 `qwen3:14b`、active `general`，且引用规则实际应用；未验证模型/提供方/profile 保持显式 opt-in。两开关显式 false 并重启必须回滚，P/C/T 不随之开启。

当前默认温度 0 与实测相符（`utils/env_utils.py:80`）；固定温度、2048 证据预算及本地模型版本仍是结论边界，不能把有限实验写成任意温度、任意 profile 覆盖或未来同名权重的普适质量保证。不要求为此新增哈希/签名主线，也不需要提前修改默认值。

## Review Status and Limits

| Item | Status | Evidence needed before final closure |
|---|---|---|
| D-01 | v3 accepted；设计处置完成 | 实际修复 commit、合法/越界/命名来源永久回归、Fast 完整输出检查红绿。 |
| applied 与自动默认耦合 | v2 contract accepted | 空/非法规则与构造失败均 applied=false；三入口一致；显式四臂和将来默认资格分别测试。 |
| Prompt 单次生成及行为质量 | 可进入实现，不等于已验证 | golden/HTTP JSON-SSE E2E；真实四臂和三对全部样本；相邻引用支持与完整性独立审阅。 |
| 默认启用 | 已获有条件授权，尚未达到启用前提 | 完整质量、稳定收益和最终独立结果复核通过后才按已获用户授权实施条件性默认调整。 |

没有需转 backlog 的范围外发现。没有运行真实模型、GPU 或完整测试矩阵；只执行了上述轻量本地函数复现。仅写本文件，未改业务代码、根 AGENTS.md、分支或提交。

## Implementation Review — First Working-tree Pass

**Review date**: 2026-10-25

**Review target**: 规格提交 `ddd75b2` 后的当前业务 diff、新增 `test_fast_citation_prompt.py` / golden、扩展的 JSON/SSE E2E 与已落盘红绿日志。未读取 critic 的实现意见，未运行模型、GPU 或重测试；只读代码/日志并追加本报告。根 AGENTS.md 的用户改动不纳入本次实现评价或修改。

**Conclusion at first snapshot**（修复后的复核结果见本节末尾）: 引用规则、Fast-only 编号兼容和显式实验因子的主要实现符合 v3；独立发现 **1 条新的 High：同步 Fast 请求范围装饰器误移**。主 Agent 已接受局部修复，尚需实际修复和新的回归日志，不能用先前 34 passed 或正在运行的旧快照全量结果关闭该发现。此时不放行真实推广，更不允许提前改变默认值。

### D-02 — The synchronous Fast entry lost its request budget scope

`issue (blocking, must-fix)`

- **id**: D-02。
- **severity**: High；`critic.md:29` 的边界/失败路径未闭合及 `:34` 的热路径最低等级。同步入口在直接调用时失去请求级截止、操作计数与成本快照，违反本设计保留原请求预算的契约。未声称发生跨请求状态串扰或将未知写为 0。
- **location**: 审查快照 `core/fast_mode.py:243–244` / `:268`；`core/request_scope.py:111–118`；`core/request_budget.py:205–210`；REQ-002/003。
- **symptom**: 新 `_get_prompt` 插入原同步入口装饰器之后，导致 `@request_scope` 修饰了提示 helper，而 `fast_generate` 不再有该装饰器。没有外层 request scope 的直接同步调用，在检索和生成阶段 `current_budget()` 为 None；提示构造内部的短范围不能包住整个请求。async/stream 装饰器仍在，故其测试通过不能排除本问题。
- **impact**: `work.run` 在无预算时直接执行调用；同步 Fast 不再维护该请求的预算/操作记录，返回的 `request_cost` 可为 None，失去原先的整体请求边界。模型本身超时设置不能替代该请求预算。
- **root_cause**: 插入 helper 时保留了原位置的装饰器，没有把它移回 public sync entry。
- **recommendation**: 从 `_get_prompt` 上移除 `@request_scope`，恢复到 `fast_generate`。helper 只负责纯提示构造，不能拥有请求生命周期；不需要新框架或修改异步/流式调度。
- **verification**: 一条直接同步 Fast 回归：在受控检索/生成回调中确认预算存在；结果有本次 request_cost 和模型操作；入口结束后绑定恢复、所属预算关闭。必要时用零/受限预算验证生成被原机制拒绝，不能只查函数是否有装饰器。真实模型和 GPU 均非必要。修复后定向 green，最终矩阵必须覆盖修复后快照。
- **status**: 修复后代码与定向 green 已独立复核（见下）；待最终修复 commit/完整矩阵登记，未提前标 tracking closed。

### D-02 — Five-step Adjudication

1. **Fact**: 成立。当前 diff 把 `@request_scope` 留在 `_get_prompt` 之前，直接读文件确认 `fast_generate` 装饰器缺失。`request_scope.py:111–118` 原本承担 scope 创建、绑定及 finally 关闭；`request_budget.py:207–210` 明确在无预算时不做计数/截止检查。
2. **Reachability**: 成立。`fast_generate(query)` 是公开同步入口，单元测试和同步调用者可以不经过 API 外层请求范围。`_get_prompt` 内部范围在返回模板后结束，不能保护后面的 `work.run("generate", ...)`；链缓存命中时甚至不再进入该 helper。无需并发或恶意输入。
3. **Cost versus impact**: 移回一个装饰器，并补一条行为回归即可；成本很低，恢复直接同步调用原有资源边界。
4. **Scope**: 此缺陷由本次 helper 插入直接引入，且三入口同契约与预算保持是 REQ-002/003，必须在本次修复，不能作为历史遗留处理。
5. **Alternative and decision**: 接受原装饰器位置恢复；不接受仅给 helper 加范围、只依赖 API 调用者或只验证异步入口。主 Agent 已明确接受；等待新 red→green 和最终修复快照。

### Implementation Evidence and Limits

| Area | Independent verification | Result / remaining evidence |
|---|---|---|
| Fast 专用单源提示 | `domain_profile.py` 新增独立 `fast_citation_rules`，没有改 generate_system；golden 固定规则、原问题和上下文输入。 | 符合 v3；golden/固定 stub 证明传递，不能证明模型引用遵从性。 |
| 三入口共用模板 | `_get_chain` 与 SSE 都调用 `_get_prompt`；有效规则取同一 active profile，关闭/非法/构造失败回原 `_stream_prompt`。 | prompt 组合方向正确；D-02 必须恢复同步入口的请求范围。 |
| 模板真正可渲染 | 初始实现只查变量集合，`{question:broken}` 仍会被视为 applied；`template-red.log` 已记录 1 failed / 5 passed。随后实际文件改为 `prompt.format_messages(question="", context="")` 后才返回 True，异常回 legacy/False。 | 这一纯渲染校验符合先前 applied 契约；初期 `citation-green-v2.log` 在该修订前，不能冒充新用例已经 green。 |
| Fast-only 编号信号 | `_finalize_answer` 显式传 `numbered_evidence=True`；manager/check/validate/hallucination/source-reference 内部逐层传递，默认 False。 | Fast 使用逐 kept document 的来源列表；其他模式的编号解释保持原行为。没有公开 API/shared_state 新字段。 |
| 合法/非法编号与命名来源 | 解析保留开闭括号，仅成对 `[证据N]` 进入编号分支；数值分支无论有效/越界均 `continue`，不会再回文件名子串匹配；书名号与普通来源走旧路径。 | 初版 `[证据9]` 对 `['证据9.txt']` 错误 allow 已由 `index-boundary-red.log` 复现；新永久回归覆盖，34 passed 日志包含其修复。仍不声称扫描了正文所有引用或证明相邻声明获支持。 |
| PII、正常一次生成、未知语义 | 实际 ChatOpenAI MockTransport 的 JSON/SSE 断言正文保留编号与事实/缺失说明、PII 脱敏、action 非错误 escalate、raw_score=None/judged=0，以及只有一次成功 HTTP 请求。 | 符合既有边界；缺失信息由固定 model response 提供，真实模型是否正确处理隐式缺失/部分可答仍待实测。 |
| 独立实验与默认 | `control_call_options.FLAGS` 增加引用 CLI，环境函数仍显式写所有因子；`.env.example` 引用和无思考均 false。模型用途绑定没有自动默认改动；applied 当前返回但不用于默认启用。 | 符合分阶段设计；不能以“applied 尚未用于自动开启”为缺陷提前修改默认值。四臂真实请求参数与后续资格仍需后续实测/默认阶段验证。 |

### Test Evidence Read

- `validation/citation-red.log`：**29 failed、4 passed**。
- `validation/citation-green-v2.log`：**34 passed**；这是编号边界修复后的初期定向快照，不覆盖后来新增的模板格式规范和 D-02 同步预算修复。
- `validation/index-boundary-red.log`：**1 failed**，精确显示越界 `[证据9]` 落回同名文件子串而 allow；当前独立数值分支消除了这项路径。
- `validation/template-red.log`：**1 failed、5 passed**，证明仅变量名校验不足；已见纯渲染代码修订，更新 green 待记录。
- 当前完整后端矩阵针对修复前快照进行中；不预填最终数量、不把它当 D-02 修复的验证。没有真实模型结果，所有质量/推广门槛仍待完成。

### Post-fix Confirmation — Frozen Measurement Preparation

已再次读取修复后的实际代码：`core/fast_mode.py:243` 的 `_get_prompt` 不再有 request_scope，`:267–268` 的 `fast_generate` 恢复装饰器；`:260` 在返回 applied=True 前执行真实模板格式化。D-02 的一个装饰器位置修复与模板纯渲染校验均已落实，没有新增模型调用。

永久三入口回归 `tests/unit/test_fast_citation_prompt.py:66–122` 在生成回调内记录实际 current_budget，断言所属预算存在且入口结束后 closed、本地绑定恢复 None、generate.started=1、首个受检正文时间非 None，同时继续检查引用/PII/未 judge 语义。它验证行为而非仅验证装饰器名称。已有 `test_request_budget.py` 的零检索额度安全终态也纳入此次定向运行。

- `validation/sync-scope-red-v2.log`：**1 failed、2 passed**，同步 mode 在生成中预算为 None，async/stream 通过；与独立发现一致。
- `validation/citation-green-v3.log`：**53 passed**，涵盖最新模板/编号/三入口、request_budget 文件及 JSON/SSE 回归；不再使用旧 34 passed 冒充最新快照。
- 修复前 `validation/full-matrix.log` 已结束：**1 failed、2076 passed、6 skipped、3 warnings**；唯一失败为 `test_fast_legacy_retrieval_denial_is_safe_on_all_entries`，直接显示同步 request_cost=None。该失败保留，不报告为通过。
- 修复后的完整后端矩阵正在另行运行，最终数量尚未登记；本 defender 未运行或重跑测试。

**Current implementation decision**: D-02 已在代码及永久定向回归中修复；本轮独立复核未定位剩余未修复的 Critical/High 实现缺陷。可以继续修复后矩阵与冻结真实测量，两个 Fast 默认仍 false，任何默认启用必须等待后续质量/耗时门槛。此段归档后停止写入，计时期间只读结果并通过消息反馈，避免改变测量快照。

## Development Pilot — Independent Quality Decision

**Evidence**: `data/performance-runs/fast-citation-pilot-{A,N,P,F}/acceptance.json` 与各目录的 `fast-c1/model-inputs.jsonl`。独立读取四臂共 24 条正文、实际 sources 内容/顺序及 HTTP 载荷，未运行模型或测试。四臂 comparison_eligible/identity_stable 均 true；这是已知 6 题的开发初测，未据此声称留出或默认推广通过。

| Arm | Actual citation rule / reasoning parameter | Raw keyword pass | Independent finding | Checked-body P50 |
|---|---|---:|---|---:|
| A | 旧提示 / reasoning_effort 未设置 | 6/6 | 六题内容及引用完整 | 4.824 s |
| N | 旧提示 / none | 5/6 | 六题必要事实保持；缺价拒答仍省略正文引用 | 0.810 s |
| P | 新提示 / reasoning_effort 未设置 | 6/6 | 六题内容及引用支持保持 | 5.236 s |
| F | 新提示 / none | 5/6 | 五题完整；multi_claim 丢失运行时间限定 | 0.797 s |

实际每臂 6 次 generate HTTP，温度均 0，均只有原 `max_completion_tokens=4096`，没有新增 `max_tokens` 因子。四臂提示开关与 reasoning 参数如表，不把配置意图当成已传递事实；两个因素确实独立生效。

### Per-case Evidence for A/F

| Case | Independent semantic and citation review |
|---|---|
| fact | A/F 都是晨星泵 1.8 MPa，证据 1 实际为晨星泵原文，实体/数值/单位均正确。 |
| comparison | 晨星 1.8 MPa 对证据 2，暮云 2.4 MPa 对证据 1，符合该题实际 sources 的反向排列。F 没有 A 的显式“暮云更高”句，但两个标签数值保留；本轮未把这一表达差异单独判为实质错误。 |
| unanswerable | F “本次检索到的资料未给出该信息。[证据1]”正确限定当前材料，证据 1 明确“说明书没有提供采购价格”，无虚构价格/否定事实；正文引用已修复。原关键词 False 是措辞不匹配，原结果应保留。 |
| multi_claim | 原文、A/N/P 均是“每运行120小时检查一次”；F 改成“滤网每120小时检查一次”，**遗漏累计运行时间这一必要条件**。120 和证据编号存在不能使限定完整。没有断言 F 明确说成自然时间；问题在于它已不再限定运行小时，读者可能据此误用周期。其他七项数值、温度边界、建议湿度均保持。 |
| details | V2.1、2024-11-06、24 V、18 W、-10–45°C、24 个月保修完整，句末证据 1 支持同一句的整组字段；没有因为六项共用一个正确来源就误判为错引，也未见新增原因。 |
| negation | F 明确禁止青岚模块在潮湿环境运行，证据 1 为对应规格，否定没有翻转。 |

F 的自动 5/6 与独立质量未通过的原因不同：自动失败项是语义正确的缺价措辞，而自动通过的 multi_claim 才有必要条件遗漏。N/P 对照也显示新提示修复了引用表现，但组合 F 的信息压缩引入了另一项质量问题。所有样本来源卡仍为同样的三篇材料，不能把这项退步归为来源丢失。

**Pilot decision**: F 未通过冻结的逐样本完整质量门槛，暂不进入 12 题三对实验，也不改变默认值。明显的延迟下降不能抵消必要条件遗漏；不得用数字/编号命中率放行。此裁决已先通过消息交给主 Agent，原失败完整保留，留出调用尚未开始。

## v4 Development Revision — Permission

已独立核对 `design.md:43–51`：唯一开发修订只替换旧引用规则末句，要求逐项保留单位、范围、条件、否定、计时基准、建议强度及比较结论。**批准该 v4 通用修订进入 golden 红→绿和四臂开发复测；不构成默认启用许可。**

- 新句没有题目实体、120/360 等答案数值、来源文件名或指定引用编号。“如运行时间”描述已知开发题暴露的通用条件类型，不把题目答案写进 prompt。
- “建议不能改成强制”和“比较需给出结论”是对原有必要限定/比较要求的明确化；没有放宽原判据、减少字段或减少引用。逐项回答可能增加 token/耗时，应由重跑结果检验，不能预设仍有原来的速度收益。
- 已对比规格提交 `ddd75b2`：`regression.json` 与 `paired-corpus.json` 未改变；`protocol.json` 只追加实施提交、首次失败路径及 `development_revision.used=1` 等记录，质量/延迟阈值和 144 次完整配对计划不变。
- 初次四臂结果不得覆盖；修订后重新启动独立 runtime，四臂均复测已知 6 题。必须先按同样完整性/相邻引用标准重新裁决 F，通过后才冻结新快照进入留出与三对实验。
- 这是预设允许的唯一一次开发修订；其后不再依据开发或留出答案继续调提示。失败则保留关闭并报告，不以额外修订追逐通过。

本节归档后停止写入；后续真实运行期间仅通过消息反馈独立结果，保持测量快照稳定。

## V2 Pilot and Diagnostic Scope Review

2026-10-25，独立只读复核四臂原始回答、实际来源及v4冻结要求。F的比较题缺少明确高低结论，不能以读者可推断代替要求；其余五题事实与条件完整。F正文引用定位及支持6/6，完整性5/6；自动5/6失败项是语义正确的缺价措辞，与语义失败题不同。P比较也缺结论，且更换周期擅加“运行”限定，单列P失败。

独立裁决：不进入12题/144次推广验证，不默认启用。接受已写入设计和协议的72次开发集诊断：6题、单/四并发、3对AF/FA/AF、无提示/代码修改、留出题不调用；即使后续通过也不能推翻pilot失败。该裁决先于诊断运行，主Agent依原始独立消息归档。
