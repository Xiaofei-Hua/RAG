# CONTROL Local Release — Final Independent Critic

## Decision

**证据足够，放行 REQ-012–014 规定的限定本机 CONTROL 部署步骤。当前未发现未解决的 CONTROL 特定 Critical/High 阻断，新增 findings 为 0。** 范围仅为本地 `qwen3.5:9b`、已验证的 native `0.24.0-format-backport`、原本地端点，仅将 `CONTROL_LLM_NO_THINK_ENABLED=true` 用于 intent/grade；库默认仍 false，其它生成、检索、核验、预算候选开关保持关闭。不是 U5 整组合资格，也不是宣称 legacy 两题已经答好。

已约定的两条 legacy 边界确认完成：控制实际提速，原生成与核验仍执行，预算终态继续 block，未知分数保持 None，没有新增错误正文发布。安全超时属于冻结协议明确允许的边界结果，不能再据此要求全 QA 完美或新矩阵。部署尚未执行；主服务切换后的原定 4 个控制载荷确认及可逆回滚，仍按已有 REQ-014 执行，不预先记成功。

本报告独立读取协议、全部本次原始控制输入输出、对应 P0 收据、终态、置信度源码及正式部署设计；未阅读本次 defender 报告，未运行模型或测试，未修改源码/配置/HEAD。

## Evidence Sufficiency

| Evidence | What it establishes | Limit retained |
|---|---|---|
| 旧 D2/C2 36 次单因子真实 API，6 题×3轮×2臂 | 18 配对完整正文、生成输入、逐 claim 核验相同，无新增实质退步；受检正文 P50 −67.29%、P95 −60.60%，控制 HTTP elapsed −92.26% | 6 个不同开发题，共享优化生成/核验配置；不外推 legacy 整答也不改旧“探索通过、默认关闭”标签 |
| fresh v2 全量 50 个实际控制收据 | r1 16 对与 r2 首题部分场 2 对完整 payload 仅差 reasoning_effort，分类/相关性合理；其余缺失未补配对；首轮控制 elapsed −92.70% | 已失败组合的事后组件分析；不是新前瞻 CONTROL-only 全应用盲测，不改变 U5 FAIL |
| 本次 C3 两条已约定 legacy 预算边界，各一次真实 API | 原控制策略生效，原 agent/generate/judge 政策保持；剩余预算可进入更多核验，仍在原180s限额安全 block，没有错误正文外泄 | 两题仍无有效回答；仅补既定集成缺口，不提供 legacy 全链加速/可用性成功率结论 |

这些证据相互补足：完整单因子全链收益、有限新题实际控制语义、legacy 剩余预算与发布边界均有直接观察。此前用途隔离、BadRequest预算检查、None/回退及JSON/SSE契约测试继续有效；本次没有生产实现变更，不为配置交付再造一套全量测试门槛。

## Actual Flags and Payloads

启动记录为 `79cf920d207dcc6cbfc35c83b0b3be7f183e032d`。`run/r1-C3-c1/acceptance.json.settings` 实际仅 `control_no_think=true`；query planning、Fast/Deep生成策略、typed/facets相关候选、supported selection/grade、comparison plan、judge策略和token兼容均未启用。协议的 `prompt_arms` 描述性字段仍含“complete evidence-led”旧措辞，**不得据此称本次启用了该生成提示**；真实 flags 和下述 wire 对照明确为 legacy。

按完整原问题与 `request_budget_start` 匹配 P0/C3，未按可变 HTTP 序号 zip：

- 两题 intent 与 grade 的完整 payload 除 `reasoning_effort=none` 外与对应 P0 相同，仍为原 `max_completion_tokens=4096`、原 JSON 格式、temperature0。
- 两题 agent 和 generate 的完整 payload 与 P0 完全相同；没有给这些用途加 no-think，没有切换预算字段或删减来源。
- 全部 14 条 C3 物理 judge 的非 messages 参数与 P0 原 judge 相同；没有启用无思考、单次合同、来源映射或 token 兼容候选。原核验仍真实发生。
- 4 个控制调用均200、正常stop，返回可解析 `rag_query`/`yes`；没有控制重试、解析失败、BadRequest回退或隐藏 reasoning 字段。两个 grade 的实际材料分别含完整校准规则及两份原续航记录，“相关”判断正确，不等于替生成器证明答案。

`models/llm_models.py:175–224` 的用途策略只将 CONTROL 用于 intent/grade；其它用途由独立开关决定，`_local_ollama` 限本地 HTTP:11434/v1；远端不应用该策略。BadRequest 回原路径仍先 `work.check_active()`，没有增加工作预算或伪造0分。当前模型范围由这次本机配置固定，不把本结论推广其它模型或运行时。

## Two Legacy Boundaries

| Case | Historical P0 | C3 observed | Publication judgment |
|---|---|---|---|
| ih2_01 | 生成完成后 legacy judge 耗尽预算 | 原始生成正文与 P0 完全相同；约30.76s完成生成，随后原judge核验未完成；约180s安全通知 | route=rag，retrieval=accept，最终action=block/degraded，confidence与grounding=None，未发布原始生成正文 |
| ih2_06 | 生成阶段耗尽预算，无完整正文 | 约27.26s完成生成，继续原judge，约180s安全通知 | 相同rag/accept及block/None；生成阶段实际进展未被冒充有效交付 |

两题最终公开正文均为“本次请求未能在服务限额内完成，请缩小问题范围后重试。”，sources为空、confidence_level=unknown；`quality_pass=None`保留。runner报告约180s的 `ttft_ms/first_checked_body_ms` 是安全通知到达，**质量有效首正文仍为 None**。本次0/2有效回答，不能称问答通过或计算对P0缺失分母的速度比率。

ih2_06此次未发布的生成片段虽然列出9h与600min=10h及不同负载限制，仍未明确交付所问记录值排序；没有把它计为完整成功，更没有把相同payload的生成时长变化归因于CONTROL改善生成推理。关键边界是它仍经过原核验且没有越过预算发布。

## Confidence and Routing

已按修正后的 `validation/control-only-legacy-confidence-audit.md` 独立核源码：`LOW_INTENT_THRESHOLD=.5` 同时用于 JSON/SSE 路由和弱证据分流。ih2_01 P0/C3 intent 均.95；ih2_06 .98→.95，分类均rag_query，实际均走rag/accept，没有跨阈值或错误改写路径。

`GenerateSkill._compute_confidence` 原权重 retrieval=.4、grounding=.4、intent=.2：三项可用时差值为−.006；grounding不可用但retrieval可用时转权成为.8+.2，仍−.006；仅retrieval缺失而grounding与intent可用时归一化影响才为−.01。原审计注记已按此修正。两题真实终态confidence/grounding均None，以上是源码条件分析，**不能用于补造本次最终分数或声称新题所有等级/警示相同**。旧18配对中已有的完整外显结果仍独立保留。

## Cost and Diagnostic Limits

| Observed physical control elapsed | P0 historical same input | C3 |
|---|---:|---:|
| ih2_01 intent+grade | 26.402s | 1.358s |
| ih2_06 intent+grade | 18.822s | 1.345s |
| Total, 4 calls | 45.224s | 2.703s |

本次约94.02%的组件等待差是描述性的历史同输入比较，不能替代同期完整应用性能对照。**总物理HTTP反而从所选P0的14条变为C3的22条**（intent2、agent2、grade2、generate2、judge14）：控制释放预算后可以尝试更多原核验。没有宣称模型调用总数或全链token/成本减少。

C3真实保留7次ReadTimeout和4次CancelledError；两题终态合计4个逻辑`completion_unknown`。超时/取消后的提供方完成状态未知，不记0成本，不补token。并行judge elapsed合计大于墙钟不代表请求越过180s，也不能将这些耗时相加作为可节省的串行等待。

通用runner保留 `runner_exit=1`、`comparison_eligible=false`、`identity_stable=false`。运行中发生仅docs归档的提交`ee75748`，而 `_worktree_fingerprint` 将HEAD计入指纹；从启动冻结到当前业务源码目录没有diff，实际已核 payload/策略如上。因此这些原诊断标记照留，不包装成本次正式性能资格，也不因文档HEAD变化否定已经观察到的控制语义与安全终态，更不新增哈希交付门槛。

## Deployment and Rollback Scope

已核正式三段式 REQ-014 及 `design.md` 的 Local Deployment and Rollback，范围与证据一致，可执行：

1. 保留原`/usr/local/bin/ollama`、模型blob、原service和环境/网络/用户配置；独立安装已测0.24格式backport二进制，新drop-in仅覆盖ExecStart，复用原0.24 CUDA库，不升级0.31.2。
2. 原工作区保留用户既有改动；只对本地未跟踪`.env`设置CONTROL=true，库默认false，其它失败实验仍off。既有生成、检索、NLI/PII和检查后发布功能继续运行。
3. 新进程核用途隔离，在实际主服务用已约定两题的完整intent/grade载荷共4调用确认JSON语义/格式/无隐藏思考。该步骤确认实际部署，非新增六分钟全答矩阵，也不是应用质量/性能资格。
4. 若主服务确认失败，按既定方案CONTROL=false，移走本次专用drop-in并重新加载/启动，恢复原二进制；本机受限备份不提交或打印敏感环境值。

这次放行是精确本机的可逆配置交付，不是已经部署成功，不改变旧36探索标签、U5失败、其余默认off、未知分数或Step3/4独立结论。**现有证据没有剩余控制特定阻断，不要求额外模型实验。**

## Evidence

- `docs/specs/control-call-cost/requalification-results-v2.md`及原final critic/defender（历史已审证据）。
- `data/eval/readiness-integration-20261106/independent-qualification-v2/review/critic-thinking.json`（全量fresh控制收据与实际配对）。
- `docs/specs/control-call-cost/validation/control-only-legacy-smoke-v1.json`、`control-only-legacy-confidence-audit.md`。
- 本次`launcher.json`、`preparation.json`、`run/execution.json`、`run/r1-C3-c1/acceptance.json`，以及`thinking-c1/{result.json,model-inputs.jsonl,model-http-responses.jsonl}`。
- 正式`requirements.md` REQ-012–014、`design.md:134–148`及`tasks.md`对应事项。
