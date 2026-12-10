# Critic report — Thinking attribute support

| Item | Value |
| --- | --- |
| Scope | `docs/specs/thinking-attribute-support/design.md` v1，基准 `9bb8190f` |
| Mode | 完整评审，含生成降级 FMEA 与不可信输入 STRIDE |
| Date | 2026-12-10 |

## Summary

| Critical | High | Medium | Low | Decision |
| --- | --- | --- | --- | --- |
| 0 | 2 | 0 | 0 | 编码前在 v2 明确资格和旁路规则，交由独立辩护者裁决。 |

**praise (non-blocking)** 将属性判断放在已进入生成的请求中，复用一次合成，可保留原核验否定或未知时的补检。相关度只决定资料是否值得使用，不能证明同单位数值属于所问字段。对照应同时记录错配、只复述邻近事实、误拒同义问法、引用正确性、逐阶段调用与完整 P50/P95。本报告为静态设计评审，未进行新模型试验。

## Findings

### F-01 — Separate common eligibility from verbatim selection

**issue (blocking, must-fix)**

- **id** F-01
- **severity** High。按 `critic.md` §2 High (a)，v1 允许低于旧门槛的实测分和短尾文，但未指明复用资格的边界。若直接复用旧选择器会漏掉两道原题。v1 已要求独立分已知、可带无关正文，故这里是可执行性缺口。
- **location** `design.md:5,10-11`，`core/local_rag_generation.py:124-187,209-229`，`core/retrieval/scoring.py:39-44`，`core/AGENTS.md` §3 与 Single passage，REQ-001/002。
- **symptom** `docs/specs/thinking-retrieval-progress/additional-samples.jsonl:8,12` 中两问共用三句原文。独立复测的重排概率约为 0.583 和 0.752，均低于 0.9。后文“短期租用和长期租用”触发整段排除词“和”，旧原句正则也不接受三句。仅用高分单句替代测试资料，无法覆盖任一真实触发条件。
- **impact** 首轮继续按自由合成回答，可能错用 6 周或只复述租期。若为放行原题直接截掉尾文，还会漏掉使用条件或等义说明，造成错误拒答。
- **root_cause** 旧选择器把共同证据资格和高分整句直引规则合在一个布尔返回值中。
- **recommendation** 在 `core/local_rag_generation.py:131-187,215` 分离共同资格与旧直引门槛。新分支在旧选择之前检查已测重排分，缺测沿原路径。限制问句和主事实的结构，单独核对剩余正文，另含目标、等义、适用范围、附加量值或不可信指令时旁路。旧直引仍保持原阈值与整句要求，不改变 Fast。仅对短输入做有界扫描。
- **verification** 在 `tests/unit/` 按两组真实分数及三句原文断言进入新判断，加入高分同尾词、同义“租赁期限”、无第二数字的“免费试用期限与租用期限相同。”和“该期限仅适用于正式签约客户。”对照。后两者应保留完整生成。缺测仍为未知。按 `tests/AGENTS.md` §4–5 保存判词与提示词 golden，普通与 SSE 断言拒答有真实引用、无 6 周、置信度为 `None`、单次合成；另以真实模型验证判词方向。
- **status** open

### F-02 — Identify mixed calls before evidence filtering

**issue (blocking, must-fix)**

- **id** F-02
- **severity** High。按 `critic.md` §2 High (a)，实际可达的工具失败路径会使混合请求失去识别信号，影响生成策略和结论，涉及热路径。
- **location** `design.md:9-10`，`agent/skills/generate/skill.py:398-433`，`agent/skills/tools/skill.py:53-77`，`agent/skills/grade/skill.py:258-289`，`agent/AGENTS.md` §2、§2.1、§3，REQ-002/003。
- **symptom** 同一批模型调用包含检索和普通工具。检索返回一条可用资料，普通工具失败或返回空串。ToolsSkill 跳过该结果，留下空 `tool_evidence`。无显式动作说明时，现有 `can_quote` 仍可成立。该条件也未检查既往用户消息或记忆，单靠它无法证明请求为无历史的单一原问。
- **impact** 原应保留完整生成的混合或依赖上下文的请求会被压缩成单字段判别。模型无法说明其他所需信息，可能误拒或给出缺少限定条件的回答。
- **root_cause** 成功保留的工具结果仅记录证据，不能代表本轮实际调用集合。
- **recommendation** 在 `agent/skills/generate/skill.py:412-431` 为新判定单独计算请求级资格。参考 `agent/skills/grade/skill.py:269-286` 的用户消息、动作、记忆及 `current_tool_calls` 检查，核对原问与实际生成问题。只从 Thinking 显式传入本次资格，不修改旧直引或 grade，不调用需要文件名和注册表 I/O 的 `complete_named_source`。
- **verification** 在 `tests/unit/` 构造检索成功、普通工具失败且 `tool_evidence=[]` 的混合批次，再覆盖已有用户消息、原问不一致、改写和独立纯检索。确认仅合格原问使用新判定，其他情形保留原路径、原参数和一次合成。按 `tests/AGENTS.md` §4 覆盖不可用判词无伪零、无重试，grade 否定与未知仍可补检。
- **status** open

## Invariants and cost

| Check | Assessment |
| --- | --- |
| Skill contract | 请求数据为局部值，同步与异步共用 prepare/render。无新增单例状态，before-hook 与浅合并契约不变。 |
| State ownership | grade 保持只读，generate 独占 generation_outcome，引用由实际保留来源生成。混合工具资格见 F-02。 |
| Degradation | 资格不符保留原流程。模型输出无效或非 stop 时进入原有不可用终态，不作否定证据，忙碌按原约定透传。可信否定保留未知置信度。 |
| Coverage | 沿用输出护栏，在 HTTP、SSE 和历史中核对同一正文。模型判词不得作为正文泄露。单例并发、BM25 写入、缓存与重启逻辑均未改变。 |
| Evaluation | 不改变 judge、温度或缓存。按问题对照独立初次请求，按实际模型阶段核算开销。无新增检索、推理或存储，比较数据尚待实测。 |
| Scope | 空输入、超长输入和多段证据均沿原途径。沿用开关回滚，不引入接口、数据迁移或依赖。 |

## FMEA

评分按 `critic.md` §5 作设计期估计，不代表实测发生率。共因风险在于用旧布尔资格同时代替结构与语义判断，或把工具结果当成调用历史。回归需直接证明实际分支和最终回答。

| Component | Failure | Effect | Cause | Control | S | O | D | RPN | Verification |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Attribute selection | 原题漏入旧生成或尾部限定被忽略 | 错绑或误拒 | 旧资格和新语义混用 | v1 第 2 步，按 F-01 拆分 | 3 | 4 | 3 | 36 | 原文、同义、尾部等义或限定 |
| Request scope | 忽略普通工具 | 丢失请求范围 | 空结果遮蔽调用 | v1 第 1–2 步，按 F-02 检查本轮批次 | 3 | 2 | 3 | 18 | 失败混合批次与纯检索对照 |
| Verdict | 截断或非法判词 | 伪拒答 | 误把未知当成否定 | v1 第 3 步保留不可用终态 | 3 | 2 | 2 | 12 | 非 stop、缺字段、非法类型、无重试 |
| Publication | 发布内部判词或未检查草稿 | 正文与历史不一致 | 绕过检查 | v1 第 3–4 步复用原检查 | 3 | 1 | 2 | 6 | HTTP、SSE、历史与检查失败 |

## STRIDE

| Class | Assessment |
| --- | --- |
| Spoofing | 引用由实际保留的来源生成，模型无权自创来源。 |
| Tampering | 资料和问题按不可信输入处理，完整正文保留定界，不执行嵌入指令。 |
| Repudiation | 沿用既有生成终态和检查后的历史，不增设审计数据。 |
| Information disclosure | 不外发新数据，复用 PII 和输出护栏，不发布内部判词。 |
| Denial of service | 仅扫描有界短输入，复用一次生成，忙碌和预算耗尽沿原路终止。 |
| Elevation of privilege | 未引入工具授权或管理员接口。CORS、部署身份、SSRF、上传路径、数据库过滤与管理鉴权不变。 |
