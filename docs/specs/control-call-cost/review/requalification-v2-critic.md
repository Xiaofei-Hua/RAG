# Critic Review — Control Requalification v2

**Date**: 2026-11-06
**Scope**: `docs/specs/control-call-cost/design.md` 的 Control Requalification v2 / Review Clarification v2.1、`validation/requalification-protocol-v2.json`、`tasks.md`，以及 `docs/specs/rag-evaluation-decision-gates/design.md`。
**Mode**: 冷路径实验协议评审，采用完整发现 schema；无生产代码、状态契约或安全边界修改，不将热路径 High 下限套用于本次统计说明。无需 FMEA / STRIDE 扩展。

## Decision

可在首请求前完成冻结，执行计划中的默认关闭隔离实验。未发现尚未缓解的 Critical / High 问题。曾发现一处 Medium 统计口径差异，已由 v2.1 明确可执行替代并完成静态复核；不要求更改 runner、重跑完整测试或追加模型请求。

| Severity | Found | Remaining design blockers |
| --- | ---: | ---: |
| Critical | 0 | 0 |
| High | 0 | 0 |
| Medium | 1 | 0 |
| Low | 0 | 0 |

本结论只认可新协议的可执行性。它不证明控制因子已达收益或质量门槛，不补齐旧 D2 v3 第三轮，不认证默认启用，也不替代 Fast 或独立留出资格。

## Findings

### F-CQ2-01 — 冻结线性分位数不能直接使用旧执行器汇总

- **id**: F-CQ2-01
- **severity**: Medium — `suggestion (blocking)`，对应 critic 模板 §2 的「方案基本正确但契约欠定义」。原始测量足够，问题位于冷路径指标汇总与裁决映射；不修改或损害热路径，不升级为 High。v2.1 替代已消除阻断。
- **location**: `docs/specs/control-call-cost/validation/requalification-protocol-v2.json:408-412`；`scripts/load_test.py:34-39`；`scripts/acceptance_support.py:26-52`；`scripts/control_call_options.py:35-50`。关联根 `AGENTS.md` §0.1 收益验证和 §0「不可用不得当作 0」。
- **symptom**: 原协议冻结 linear `(N-1)q`，但现有 runner 经 acceptance_support 导入的 percentile 实际采用 nearest-rank；`summary` 还先筛选成功请求。若直接将已有 `summary` 或 `all_attempts` 分位数抄入最终门槛，会使用不同的估计量，且部分输出会遗漏失败。例如排序后的 18 个值为 1 至 18 时，linear P50=9.5、P95=17.15，nearest-rank P50=9、P95=18。该差异由源码确定，无需模型复现。
- **impact**: 临界结果可能按错误口径越过 P50≤0.75 或 P95≤1.05 的晋级边界；原始记录本身不丢失，逐条重算可避免。没有生产用户行为变化。
- **root_cause**: 新协议改变了最终聚合规则，而复用的旧执行器仍输出既有诊断汇总，初版未明确两者的权威顺序。
- **recommendation**: 在协议 `metrics_and_gate` 和设计对应段落明确：`summary.*`、`all_attempts.*`、`runner_exit` 仅为诊断；最终从 `(arm, round, case_id)` 原始 samples 提取两臂各 18 个计划槽，保留实测失败，对 ttft_ms 与总延迟使用 linear `(N-1)q`。任何缺测保持 None，不能删槽或补零取得资格。继续以完整逐题审阅取代 `quality_pass` 自动语义判定。无需更改当前 runner。
- **verification**: 本轮已静态核对 `requalification-protocol-v2.json:412` 和 `design.md:106-107`，上述替代均已写入。验收时从原始 18 槽重算；可使用上列 1 至 18 的纯算术例子核对估计量，再核对一槽 None 时资格保持未定、一条实测失败不被按 `ok` 筛掉。这里记录验证方法，没有运行新测试或模型。
- **status**: accepted-by-defender — 独立 defender 已核对同一源码事实并认可 v2.1 替代可执行；父任务已在首调用前落实修订。本报告不伪造未产生的修订 commit，冻结提交由 tracking 归档。

## Evidence and Executability

### Quality

`praise (non-blocking)`：原 manual 的关键事实、实体单位、明确比较关系、建议强度、否定和正文引用继续保留。开发题中的 `holdout_multisource` 已明确为暴露题；未将其重新包装为盲测。

`quality_gate.user_quality/control_and_tools/grounding` 要求检查原问题、实际控制判定、同 ID 的工具请求/结果、最终 kept 证据及完整输出。既有 `run_acceptance.quality()` 只检查关键词、来源元数据和简化拒答；v2.1 明确其结果与 `runner_exit` 不代表完整语义契约，因此不构成门槛放宽。最终必须保留逐题人工/Agent 复核，而不是由自动布尔值决定。

对 judge 的区分有实际边界：错放、错拦、错误警示或置信度均计实质问题，只有已确认不影响下游结果的内部措辞才能作诊断。合法拒答/终态的 None 和缺失 usage 不补成正确或满覆盖。共享的非目标基线缺陷单列，候选新增实质错误仍阻止推广。未发现以“风格”或“内部”免除必要任务的条款。

### Factor and Causality

两臂只在 `CONTROL_LLM_NO_THINK_ENABLED` 不同。`options_for_entry()` 合并共同配置与臂配置，再经 `FLAGS` / `policy_environment()` 传入每场新进程。共同检索、生成、P4 judge 和标题规则一致；联合规划与直接派发均关闭。

`core/intent/classifier.py:120-133` 与 `agent/skills/grade/skill.py:66-76` 在结构化 Runnable 构造后绑定用途；`models/llm_models.py:175-221` 将控制开关只映射至 intent/grade，保留同一输出限额和有界 BadRequest 回退。agent/rewrite 不在用途绑定集合。该静态结论仍需实验原始 HTTP 证明实际生效，协议已要求记录而非仅凭配置宣称。

3 轮的 D2/C2、C2/D2、D2/C2 共 36 个计划槽和每场新进程/存储可执行。当前 case_order 与 cases 顺序一致，6 题均具备旧诊断器需要的字段；未发现本次数据无法被现有 runner 消费的问题。六道重复开发题只能支持有限的描述性判断；协议没有把 18 次重复称为 18 个独立题，也没有用不显著冒充非劣效。

`praise (non-blocking)`：观察候选错误先停止推广，随后依实际配对和调用链判断归因；证据不足保持未定。该顺序避免把随机单次失败直接称为因子因果，也没有允许待归因错误直接乐观晋级。

### Timing and Runtime

`scripts/load_test.py:51-103` 的计时从获得单并发执行槽后发起真实 SSE 请求开始，首次非空正文 token 为 ttft_ms，保留完整正文、终态、错误和总时延。当前是单并发端到端处理时间实验，未宣称测量排队等待或第 3 步收益。标题/草稿不被新协议重新定义为受检首段。

原始 response probe 记录物理尝试的用途、请求参数、实际响应、状态、时间和不完整/异常收尾；不能将逻辑 operation 次数替代物理 HTTP。并发 judge 的阶段贡献须按实际墙钟区间理解，协议已要求该口径。六次短原生预热与零输出预载单列，不进入 36 次问答的成功分母。

只读 preparation 记录确认原隔离 backport 版本、预载返回 `done_reason=load`，随后 `size == size_vram == 8649499264`、context_length=4096。该记录支持准备阶段已恢复，不代替整个实验期间的驻留证据；协议已规定读取实际 native 日志、api-ps 和场次 ollama_after，并在 partial GPU 再现时停止、保留缺槽。没有为未知运行风险新增额外门禁。

### Scope and Invariants

本次只改变文档与新测量协议；没有 shared_state 写入、生产持久化或接口变更。既有 None/降级、预算/取消、PII、来源归属和检查后发布契约继续适用。源不变时复用已报告的 2587 passed / 6 skipped 矩阵是合理的；该数字由父任务与现有证据提供，本次没有重新执行或冒称独立重验。

候选即使通过本次门槛，也只获得预先冻结独立留出与混合负载验证资格。若不通过或证据不足，保持默认关闭；不要求本性能因子一并修复所有历史问题，也不无限扩展题集、重复轮次或设计阶段。

## Review Boundaries

已读取根 AGENTS、critic 模板、core/tests 相关规范及本报告列出的协议与执行代码。未运行模型、测试或 live 请求；未读取 `comparison-plan-unseen-v1` 的 case/corpus/protocol；未修改生产代码、协议或 runner；未创建 commit。只写入本评审报告。
