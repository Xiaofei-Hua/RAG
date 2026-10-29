# Defender Report — Deep Generation No Think

**Date**: 2026-10-29  
**Scope**: requirements/design/tasks、原温度诊断协议的两份 Thinking 请求、该轮 A 结果及本地 0.24 backport 参数/解析源码。先独立评估，再与 critic 交叉。未运行模型、测试或业务 helper，未改生产或 HEAD。

## Verdict

独立设计审查 **0 Critical / High / Medium / Low finding**，可进入冻结 12 槽协议、临时探针红绿及实施审查。仅改变最终资料生成的 `reasoning_effort=none`，是作用于当前引擎的独立最小因素。没有必要扩大这次样本或增加模型预检。

这只允许验证两份已曝光输入上的完整生成与占用时间。即使通过，也不授予所有 Thinking 节点关闭思考、复杂问题质量、应用受检首正文、QA/新留出、默认或第 3/4 步资格。比较计划的零生成收益与此参数实验分账。

## Evidence and Causal Assessment

| Boundary | Independent evidence and judgment |
|---|---|
| 参数真正生效 | 本地 `openai/openai.go:625–653` 将 reasoning_effort=none 转为 Think=false；`model/parsers/qwen35.go:47–64` 据该值进入 content 模式。两份原 actual_payload 均无优先级更高的 reasoning 字段。与前轮未被 native 消费的 penalty 不同，此参数具有明确执行路径。 |
| 原因描述 | 已读温度诊断三个 A 场的六条 Thinking 结果：比较一次约 59.97 秒空 stop，另两次约 31.38/30.02 秒完整；多源约 22.07/21.89/17.87 秒。设计对当前失败及成本的描述有实际依据；不能由单次温度试验推断所有采样配置都无效。 |
| 唯一因素 | A 使用原两份完整 system/user、证据、T0、stream、预算字段及 runtime；N 只加 none。不修 max_completion_tokens，不加 top_p/penalty，不改提示。前置 agent/grade 和后置 judge 在本轮没有执行，不能将其质量或成本报告为本轮通过。 |
| 公平计数 | 两题×两臂×三轮=12，一次 HTTP/槽、无重试，六场相同原 16-token 预热独立记账。交错顺序、fresh worker 和共同 60 秒限额沿前轮；后者是诊断界限，不是生产 180 秒可用率。 |
| 完成与全文质量 | 正常 stop/DONE、无错误与非空正文后还须逐条人工审阅；比较关系、双来源、禁止强度及非 USB-C 范围均保留。新增措辞、特殊 token、无据内容不能因 none 或更快而放过。关闭 reasoning 分类不等于已证明交付正确。 |
| 缺测与效用 | 候选 6/6 全质量且无配对退步为前置；A 缺正文时全组首正文分位保持 None，只记录符合冻结定义的完成率改善。两臂全部六槽可用才按线性 (N−1)q 算 P50≤0.8/P95≤1.05，不挑成功子集。raw 首正文不等于用户受检正文，字符不代替缺失 token。 |

`candidate_overrides` 是临时探针的协议扩展，不是生产用途策略。原 43 项验证不能自动证明新增 N 分支；已列实际 HTTP 唯一字段差异及旧温度协议不变的红绿步骤，实施后再审即可。审阅时新 12 槽文件尚未落盘，本报告不冒称已核对一个不存在的冻结文件；这是现有 tasks 的待办，不是新增门禁。

## Adjudication and Limits

| Finding | Decision |
|---|---|
| 本人独立发现 | 无 |
| critic 交叉 | 已正式复读 `review/critic.md`；其 0 finding、参数实际生效及小诊断范围与本人的独立源码/数据判断一致，无额外修订。 |

没有需新建 backlog 的范围外 finding。两份输入都是资料重述/直接比较，成功不能证明多步推理或多义问题可关闭隐藏思考。当前先诊断、通过后才另写用途隔离与广题验证设计的顺序合理；失败保留原结果，不将 12 槽拼回旧失败 QA，也不以 ComparisonPlan 的成功覆盖此因素失败。
