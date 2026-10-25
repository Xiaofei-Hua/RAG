# Defender Review — fast-citation-no-think

**Review target**: `requirements.md` / `design.md` v1→v3 / `tasks.md` / `validation/{protocol,regression,paired-corpus}.json`，以及 Fast、profile、用途绑定、来源检查与测量入口。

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
