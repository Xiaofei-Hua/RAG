# Defender Report — Deep Shared Generation

**Date**: 2026-10-29  
**Scope**: REQ-001–003、design/tasks、现有 Fast 提示构造与 profile、前轮冻结协议中的两份原实际 Deep 请求及完整 manual。先独立审查，再复读 `review/critic.md` 交叉。未运行模型、测试或业务 helper，未读取未揭留出，未修改生产或 HEAD。

## Verdict

**0 Critical / High / Medium / Low findings。** 可进入原定临时探针红绿、12 槽输入冻结和独立实施复核；不增加实验或防御门禁。该诊断检验“现有完整回答规则＋none”的组合是否修复已观察到的关系遗漏，并保持一次最终生成的成本收益。当前尚未证明候选质量，不能启用生产策略或授予默认、第 3/4 步资格。

## Independent Assessment

| Boundary | Evidence and judgment |
|---|---|
| 直接对应缺陷 | 前轮 N12 的三次比较只有两个数值、没有明确关系，质量失败仍保留。`core/prompts/domain_profile.py:55–97` 已有逐项回答、比较结论、对象绑定关系及条件/否定规则；复用它们具有明确假设，无需再添加提示句。 |
| 实际可复用路径 | `core/fast_mode.py:299–433` 从 active profile 构造引用、重读、紧凑证据、语言和比较 guidance；构造本身不调用模型。G 只使用该提示输出，不进入 Fast 检索、ComparisonPlan 或输出后补写。两题分别问额定压力与校准/接线端子限制，体积流量派生不适用，不能把 numeric 开关描述为本轮已检验的贡献。 |
| 输入与来源 | 已直接读前轮 `deep-generation-no-think/validation/protocol-v1.json` 的两份 `actual_payload` 和 `original_case.manual_required`。压力题原顺序是暮云证据 1、晨星证据 2；多源题分别是设备资料与维护补充。设计保留完整原上下文字符串、编号、定界、顺序及原问题，不从期望答案或新的检索结果重建，因此没有缩减问题或证据。 |
| 因果范围 | `design.md:6–10` 只允许 messages 和 reasoning_effort 两类变化，包含现有模板自带的 `/no_think`；T0、model、stream、legacy4096、运行时与预热保持。结果属于整个组合，不能拆成某一句、温度或参数的独立收益。已有 N12 不是本轮同期臂，也不能拼入新分母。 |
| 调用与准备 | 两题 × A/G × 三轮共 12 生成，六场各一次原 16-token 预热；平衡顺序、fresh worker、60 秒与单次 HTTP 无重试沿既有 probe。待做的实际 HTTP 回归需证明完整现有候选提示到达，以及两类变化之外字段不变；仅证明含有原问题不能替代该既定回归。旧 N/S 回放是此次扩展直接相关的验证。 |
| 质量优先 | `design.md:13–15` 先要求 G 6/6 正常完成、完整 manual 与全部新增文字有据、无配对退步。比较关系和双方引用、180 天、禁止强度、拆卸顺序及非 USB-C 范围均仍在原判据内；不能用正常 stop、数值正确或更快代替整题通过。 |
| 成本解释 | 全六槽可测才算线性 (N−1)q 首正文 P50/P95；缺测 None，不取成功子集。同题 G 三次全质而 A 至少一次失败只证明共同诊断时限内的完成改善。增加的提示 token 与实际完成耗时仍沿 observer 记录，缺失 usage 不能写成零。原始首正文未经过应用 NLI，不是用户受检正文。 |

## Adjudication

| Finding | Decision | Evidence |
|---|---|---|
| 本人独立发现 | 无 | 上述实际输入与现有代码核对未发现设计阻断。 |
| critic 交叉 | 无 finding 待裁决 | 已复读 `review/critic.md`；其 0 finding、组合归因、一次生成及质量先决结论与本人独立判断一致。 |

没有需要转单的范围外 finding。当前新协议与临时 G 分支仍属 tasks 中的待实施项，本报告不冒称已审其实际 wire 或模型结果。两题只覆盖已曝光的直接比较与多源资料组织；即使通过，也只允许下一步设计正式共享 builder 和 Deep 用途隔离，再验证全链路、不同调用入口及复杂留出。不会用本次组合结果覆盖旧失败、推断检索/grade/judge 已通过，或直接提前发布未受检正文。
