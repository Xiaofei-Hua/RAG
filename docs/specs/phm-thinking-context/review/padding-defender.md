# Padding Defender Report — phm-thinking-context

**Review date**: 2026-09-14  
**Review target**: `padding-design.md` v1、`focused_cases.py`、`focused_eval.py` 及既有配对/工具测试契约。独立阅读方案和源码；本轮仅静态核验并写本文件，未运行测试、tokenizer校准、GPU或服务，未读取本次 critic 结论。

## Admission

当前没有 Critical/High 设计阻断，可在 Phase A 完成且安全前提恢复后进入独立转换器的红→绿实现。方案只派生冻结语料，继续使用原执行器与评分器，边界合适；准入不代表真实 tokenizer 已成功生成全部72案，也不代表背景替换有收益。

## Independent Verification

| Boundary | Evidence and decision |
|---|---|
| 可定位的固定片段 | `scripts/model_capacity/focused_cases.py:98–102` 的两种工具题均只有三条独立“归档说明”；`:151–154` 使用固定开头及任务分隔符。唯一性、次序和原字节均可从冻结 content 检查，无需读取 expected 来重建提示。应保留分隔换行及完整任务后缀，拒绝缺标记、重标记或额外任务分隔符。 |
| 精确位置的定义 | 原 `evidence_positions` 在 `focused_cases.py:193–198` 保存的是前缀编码长度/正文长度的比例。转换时应直接重编码源 content 的三个前缀，得到整数目标，不能从浮点比例反算。这里对齐的是工具前的归档提示位置，不是尚未取得的工具结果事实位置。 |
| 全文计数与校准 | 使用同一 tokenizer SHA、`add_special_tokens=False` 对完整前缀反复编码，并最终复核全部三处前缀及整个 content，能够验证所声明的局部计数契约。不能把独立片段的 token 数相加代替全文编码。重复数应为非负整数；8轮及±4搜索是有界尝试，不是每个目标都必然可达的证明。任一案不能精确匹配就拒绝该派生计划，不能缩分母或边生成边开始推理。 |
| 全请求计数 | `focused_eval.py:118–125` 对实际 policy、messages、tools 重新估算。正文等 token 不代表 JSON 序列化、模型模板、真实 provider usage 或后续思考/工具回包长度相同。实际 usage 仍应逐步记录；源码定义支持设计中的这一限制。 |
| 原文与真值隔离 | 原背景 case 按字节复制，工具 DTO、expected、base_scenario_sha256、oracle_canary 不变。`focused_eval.py:192–220` 只发送 policy/content 与公开工具 schema；`focused_cases.py:203–226` 仍只在名称、参数、类型和跨轮依赖全部匹配时返回对应 DTO。转换器无理由接触模型答案或放宽原 grader。 |
| 冻结与执行兼容 | `focused_eval.py:389–426` 已核对有效 options/think/policy/schema、selection、tokenizer 及每个 case SHA；中性 ID 后缀不改变执行逻辑。派生 manifest 必须保持这些字段并重新冻结 schedule，原始与中性背景在 P5/P7 间仍应分别逐案字节相同，只有有效请求的 think 不同。转换源码副本另行归档，不依赖原执行器的固定源码快照列表。 |
| 分母与比较 | 三 seed×三长度×两工具题=18案/条件；两背景×两开关=72次新观察，对应6个基础业务场景，每场景有3长度及4条件。原背景重跑，不从 Phase A 挑选成功记录；四组都在首案前冻结。按原ID或父SHA配对并保留四组各自的中断、null和未执行项，不能称72个独立业务样本。 |

## Implementation Acceptance Conditions

永久回归应覆盖完整转换入口：源SHA/tokenizer不匹配、计划缺案或重复、非工具题、标记异常、无法精确校准、原背景字节保持，以及问题/真值/工具计划不变。密封 E2E 要通过实际执行器验证正确答案但漏工具仍失败，跨轮必须使用实际前序返回，oracle不进入请求。实际 Qwen tokenizer 的全部18个不同内容配对须在模型实测前独立复核；四组语料的病例集合和协议差异也应一起核验，不能仅凭拼接函数自身测试通过。

原 case 的 `initial_input_estimate` 来自 `focused_cases.py:155–170` 的基础 POLICY，而新的中性估算拟采用实际 P5/P7 policy。两者不能直接作同口径差值；可在派生 manifest 或生成审计中用实际 policy 对原/中性两臂重新计算预算，同时保留原 case 字节。运行器已有的每次预算与实际 provider usage 仍是运行阶段证据。

## Limits and Final Decision

重复 ASCII ` x` 是人为低词汇多样性的控制文本，并不具有“对模型无影响”的保证。它同时去掉旧设备/周期等语义干扰，改变分词和重复分布；改善或恶化只支持该固定替换的配对观察，不能单凭它归因自然长文、KV负载、普遍干扰强度或Thinking的确定性因果。固定seed仍不保证GPU位级确定。

当前局部 token 前缀与正文精确相等的要求可检验，真实模板化输入等长和所有目标一定可达尚未验证。允许按有界失败即拒绝的方案实现并取证；保持原72案计划、六次生成/180秒、资源未知为null及安全停止，不因收集完整结果绕过门禁。本消融仍属原生模拟工具探索，真实RAG/PHM建议须由独立共享资源与原版链路证据支持。本轮无需要转单的范围外缺陷；正式 critic 如提出 finding，再按五步树逐项裁决。
