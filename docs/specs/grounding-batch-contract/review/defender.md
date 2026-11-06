# Grounding Batch Contract — Independent Defender

## Decision

**同意进入默认关闭的最小实现。新增实质 findings：0；无 Critical/High 阻断。** 本报告未读取 critic，独立核了三段式、实际judge/guardrail/Prompt及已有测试。冷路径材料、精确调用数和协议尚待准备，不能记作已完成或已通过；它们须在首次真实调用前冻结，不必据此阻止当前契约修复编码。

## Independent Adjudication

| Item | Decision | Source and reasoning |
|---|---|---|
| 真实契约错位 | 确认，修复边界适当 | `judge.py:650–666`直接拼接旧`entail`后再要求`verdicts[].supported`；`domain_profile.py:170–172`的旧前缀确含未填claim/context及entailed。`_single_contract`只在单条分支生效，开启SINGLE不能修batch。 |
| 复用单条事实规则 | 可执行 | `judge.py:549–589`已有instruction-only规则校验；2–4条采用同一事实规则、唯一id/bool/rationale列表schema，可消除已观察的冲突而不修改抽取/检索。len=1继续委托原single，off/remote保留旧行为。 |
| 位置和未知 | 保留现有机制足够 | `judge.py:670–708`已按严格整数ID回填，缺失、重复、越界、非bool不变成false；新路径只追加rationale字符串要求。失败不逐项补调用，不以其他声明作证据。 |
| 预算、取消与分母 | 无需重写 | `grounding_guardrail.py:129–131、179–257`保留首16、完整原claims分母、最多两批在途及取消传播；`test_batched_grounding.py`已有上限/None/取消回归。分组减少模型操作不等于提高可核验声明上限。 |
| 局部绑定与缓存 | 合理 | `_ask/_aask`已有局部response_format绑定、预算计账与失败None，未修改共享LLM。新批提示与旧提示不同，缓存按实际prompt/既有策略分隔；不需要迁移单条缓存或新持久化。 |

以上是独立设计裁决，不是对未阅读的critic条目作接受/拒绝。

## Experiment and Quality Boundary

B1/B4共享原完整声明、证据身份、none、有效预算、单条规则、模型/runtime，两臂source-mapping共同关闭，避免把只在B1执行的本地身份判定隐藏为batch收益。B4增加ID及列表协议属于必要的批量协议差异；两臂都保留理由，因此实验评估该批量协议整体，不伪称只测网络请求数。

独立材料冻结应沿设计保留全部原split结果、位置、首16边界及尾部unknown；标题/引导语/引用碎片单列，不删除后抬分。已知零值错关系作为明确负面机制样本，必须能拒绝才能晋级，属于真实高置信错误边界；这不是要求所有理由措辞相同、raw全1或先修好全部生成。新增实质误支持/漏判仍需记录，不以正常材料的改善冲抵。

两个顺序B1→B4、B4→B1及独立缓存足以做当前有限机制判断。P50至少下降15%、P95不恶化超过10%是本次事前收益条件；样本很小，只能决定是否推进下一阶段。必须按全部冻结材料保留真实墙钟、HTTP重试、None/超时和token可得值，不能用少调用或更早缺判代表有效核验提速。旧14B、C3长思考及U5不同策略只作背景，不替代新B1分母。

冷路径通过不授予默认资格；设计所列有限正负留出与原真实API发布边界属于下一阶段。失败即收束该B4配置，不自动加B2或新采样矩阵，也不把batch失败绑住单条契约的独立裁决或已交付CONTROL。

## Implementation Scope

按已有测试计划完成新prompt/schema golden、sync/async一次调用、尾单条、local/off隔离、坏profile/绑定/模型/解析的None、位置/rationale/缓存及取消回归，并用进程内client核真实manager消费后发布即可；稳定版一次后端矩阵，不增加前端或另一个抽取框架。默认false、无新shared_state/API/持久化字段，PII与检查后发布不变。

未运行模型或测试，未改产品/协议；只写本设计评审。无需新增门槛。
