# Defender Review — Control Requalification v2

## Scope and Conclusion

评审日期：2026-11-06。独立审查对象为 `docs/specs/control-call-cost/design.md` 的 Control Requalification v2 与 Review Clarification v2.1、`validation/requalification-protocol-v2.json`、`tasks.md`，以及 `docs/specs/rag-evaluation-decision-gates/design.md`。先独立检查设计、现有用途绑定和测量入口，再对 critic 的 F-CQ2-01 裁决。

结论：**可以冻结并执行默认关闭的 36 请求探索实验**。F-CQ2-01 的事实成立，已落地的原始数据重算方案足以处理，无需更改生产源码或现有 runner。未发现其他需要阻断本次隔离实验的 Critical/High 问题。本结论不认证 C2 效果、不授权默认开启，也不将旧 D2 v3 的 12/18 已执行槽改判为完整 PASS。

首请求前仍须完成协议已有的冻结步骤：记录源提交、最终协议与 runner、全部配置和顺序；这属于已有执行前置条件，不是新增门禁。当前 `frozen_at_utc` 尚为 null，符合仍在评审阶段的状态。

## Adjudication

| Finding | Severity | Decision | Evidence and Rationale | Design Revision |
|---|---|---|---|---|
| F-CQ2-01 | Medium，冷路径统计契约欠定义 | defended-with-alternative；接受事实，采用已落地替代 | `scripts/load_test.py:34–39` 使用 `ceil(q*N)-1` 的 nearest-rank；`scripts/acceptance_support.py:29–51` 只用成功样本汇总部分延迟，不能直接代替冻结协议的线性 `(N-1)q` 与全部计划槽。现已明确这些字段仅作诊断，从 `(arm, round, case_id)` 原始样本重新计算，缺测不具资格。 | `docs/specs/control-call-cost/design.md:106–107`；`validation/requalification-protocol-v2.json:408–412` |

### F-CQ2-01 Decision Tree

1. **事实核验**：成立。旧工具的分位数实现与新协议不同；成功样本汇总也不是计划分母。以 1 至 18 的有序数值为例，旧 P50 为 9、P95 为 18；线性方法分别为 9.5、17.15。阈值附近确实可能给出不同判断。
2. **触发场景**：若直接把 `summary`、`all_attempts` 或 `runner_exit` 作为正式结果，即可触发。`scripts/run_acceptance.py:290–310` 同时输出诊断汇总和关键词通过数，`436–445` 的退出码也并非完整语义合同。不存在“既有工具已天然符合新协议”的反证。
3. **成本与影响**：属于冷路径实验决策口径，未改在线行为；Medium 合理。修订口径和最后重算是低成本处理，不必扩成生产修复、重新跑完整测试或新增模型调用。
4. **范围**：本实验正式资格判定直接依赖 P50/P95，属于范围内。
5. **替代缓解**：已在设计及机器协议落地：保留两臂各 18 个计划槽；原始 `ttft_ms` 与 `latency_ms` 分别重算线性分位数；观察到的失败保留，缺测仍为 None 且不能获得完整资格；关键词与退出码不代表语义真值。`scripts/load_test.py:93–102` 保留这些原始字段，`tests/integration/run_thinking_qa_probe.py:21–29` 将准备失败占位恢复为 None，因而无需修改 runner 即可执行该替代。

验证方式为结果阶段直接核对 36 个计划槽与原始样本、线性计算及逐题审阅，而非复用旧汇总。本次只做静态审查；尚未发生真实重验，不提前把运行后验证记为完成。

## Independent Assessment

### Benefit and Causal Scope

- `design.md:92` 将 55%–81% 控制阶段占比作为收益假设，而非宣称已经达到 25% 降幅。主指标固定为客户端收到首个非空受检正文的 P50，P95 为保护边界；逻辑调用减少不能替代真实耗时和物理成本。这与当前瓶颈相符。
- 两臂仅 `CONTROL_LLM_NO_THINK_ENABLED` 不同；`models/llm_models.py:175–220` 将该开关映射到 intent/grade，兼容参数另受独立开关控制。`core/intent/classifier.py:121–133` 在非联合规划时绑定 intent，`agent/skills/grade/skill.py:67–78` 绑定 grade。protocol 将联合规划、直接派发与 token 兼容关闭，深度生成和 P4/标题过滤固定，两臂具备可检查的单因子边界。
- `tests/integration/run_thinking_qa_probe.py:41–59` 从配置生成两臂选项；D2/C2 不命中 `62–89` 的其他实验覆盖。`scripts/run_acceptance.py:214–227` 为每场新建环境并明确关闭 funnel/direct/facets；`273–278` 只向正式 SSE 路径传题目。当前 case 顺序与协议 schedule 一致，6 道题并非 18 个独立题。
- 参数“配置相同”不能替代实际调用证据。协议要求记录输出导致的 judge/rewrite/retry/fallback 成本，`qa_transport_probe.py:17–29,134–156` 在真实 httpx 发送边界保存用途、载荷、状态和原始响应。单次候选错误不自动证明因子致错；先停止推广，再以同题输入、决策和 kept context 判定，未定仍未定。

### Runtime and Measurement

- `runtime-restored-20261106/preparation.json` 保存实际 backport 版本、空模型预载响应及 `size_vram == size`；`server.log:76–78` 记录实际 33/33 层 GPU 装载。预载在应用 embedding 之前、两臂同样 keep_alive；这针对已复现的混合 CPU/GPU 环境问题，并非假设性防御扩张。
- 上述记录只证明准备时状态，不证明未来全程驻留。协议 `placement_failure` 已要求检查实际日志及各场 `ollama_after`，失效记 runtime_invalid、未执行槽保留 None；不能挑槽重暖后拼成 PASS。
- `scripts/load_test.py:51–77,93–102` 从实际请求开始计时，只把非空 token 正文计作首段，并保留完成时延及缺失 TTFT。固定进度/标题不应据此冒充新的更快发布边界；生产完整受检正文契约保持。
- 六次短 native 预热与零 token 预载属于独立准备成本，不是 QA 成功样本。应用与存储逐场重建，但相同长驻提供方仍可能有顺序和缓存效应；AB/BA 重复只提供探索性比较，不构成冷启动、混合负载或统计等效结论。

### User Quality, Evaluator and None

- 方案仍审全部原 manual、完整正文、实体数值单位、比较关系、必要条件、建议强度、否定和可定位正文引用。候选新增实质错误阻止该范围推广；没有通过任意 2%/5% 事实损失容差绕开用户目标。
- 共享非目标缺陷须单列，不代表正确，也不要求本控制因子修复全部历史问题。内部措辞只有在确认不影响发布、阻断、警示、置信度及用户输出后才可作诊断；这不是全面豁免 judge 错误，也不再次要求每段内部推理逐次更好。依据为 `rag-evaluation-decision-gates/design.md:24–31` 及新 protocol `quality_gate`。
- 模型/usage/覆盖缺测保持 None；正确拒答和合法终态不伪造全覆盖。在线 grade 解析未知返回 None（`agent/skills/grade/skill.py:313–344`），元数据保留 degraded（`120–125`）；intent 失败保守 RAG 且置信度 None（`core/intent/classifier.py:200–224`）。本次没有修改这些路径。
- 独立 12 题仍封存；旧名 holdout_multisource 已暴露，只能算开发题。本次成功最多进入另行冻结的独立留出与混合负载，不能直接默认启用或代替 Fast 资格。

## Validation and Limits

- 已读取现有 `docs/specs/grounding-structural-headings/validation/local-validation.md`：记录完整后端矩阵 2587 passed、6 skipped、exit0；此为复用的既有证据，本审查未重跑测试。
- 未调用模型、未启动或修改服务、未改变生产代码/协议、未 commit；没有读取 comparison-plan-unseen-v1 的问题、语料或协议。
- 没有新增范围外问题需要转单。运行后仍须检查真实用途参数和控制判断、全部物理成本、实际最终质量及正式线性指标；本报告不预判这些结果。
- Review 方为独立 Agent，不宣称外部真人盲审。争议和缺测不乐观判分。后续新发现应按实际影响处理，不能仅凭可想象分支扩大任务。
