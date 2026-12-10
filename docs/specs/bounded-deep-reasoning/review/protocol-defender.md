# Protocol Defender Review

## Decision

**APPROVED_FOR_COLD_PROBE_IMPLEMENTATION_AND_EXECUTION**。无 Critical / High / Medium findings。该结论仅准入已定义的离线判别探针：完成协议冻结及既定工具红绿验证后，执行一次开发集校准和冻结留出评估；不准入产品适配或默认开启。

独立读取 AGENTS.md、defender 模板、requirements/design/tasks 与 protocol-v1.md/json、development-v1.json、holdout-v1.json；未读取另一评审，未运行模型、测试或修改产品。审阅日期：2026-11-07。

## Input And Label Review

| 范围 | 独立核对结论 |
| --- | --- |
| 原 27 条 entail 输入 | 原记录、claim、人工标签保持。15 条 kept-set 的证据编号、来源、正文及 source-on 包裹完整对应；12 条原 context_blob 逐字保留。没有把旧裸上下文冒充本轮 source-on 输入。 |
| 原 20 条 batch 输入 | 原记录、claim、context 保持。原 10 项 manual-only 显式映射为离线 expected=null；不参与硬标签校准，不能解释为运行时 Unknown 合格。 |
| 原 6 条 outline 输入 | 与 scene-2-H1 原 HTTP 收据第 5–10 行的 claim/context/attempt 对应一致；5 条事实为 true，“结论：不能”缺少独立指代，保留 manual-only。 |
| 开发集总计 | 53 条＝27 true＋14 false＋12 manual-only。历史重复保留为开发诊断，不增加独立质量样本数。 |
| 新留出 | 24 条＝12 对正负样例、12 true＋12 false；中英文各 12 条，六类各 4 条。逐对证据与直接算术支持冻结标签。 |

明确核对：原来源编号错配/越界/虚构来源不能因事实数值正确而获支持；原 mixed 句 c13 的上下文外因果断言仍为 false；0 毫秒与 0 秒的已测量记录等价，单位文字差异不能否定相同偏差。裸上下文缺少文件名映射的来源片段继续 manual-only，没有补入模型看不到的元数据。

新留出的数值、主体/版本、条件/否定、缺证据、单位/零值、跨文档关系均有明确边界。75 分钟＝1.25 小时；未提供保修或质量的记录不支持虚构具体值；不同负载下的续航记录不建立同负载优劣。这里的 false 表示“不受所给证据支持”，不额外断言现实世界必然相反。

## Calibration And Measurement Review

- 仅以开发集第一轮 41 个硬标签，在预声明六个阈值中选择最小合格值；0 错误误放与正、负各至少 80% 的条件同时成立。Unknown 保留在各自分母，不能靠弃答提高通过率。
- 没有合格阈值时固定 0.90 只作诊断，开发集 NO-GO 不得被留出结果反转；留出不参与调参。三轮是同一样本的时间/稳定性重复，不是三倍独立证据。
- semantic neutral/contradiction 按冻结概率规则归为不支持；低置信度、超长、载入/推断失败及非有限概率保留 Unknown 与原因。离线 manual-only 与运行时 Unknown 不混用。
- 完整 context/claim pair、512 上限、禁截断、FP32、固定 revision 与 class mapping 均已写明；不存在把过长输入裁短后仍宣称原题合格的通道。
- 每批完整计时覆盖分词、CUDA 同步、forward 与结果映射；只有真实完整 16 条批次进入对应 P50/P95，尾批单列，不把批时延除以条数冒充单条延迟。载入/预热单列，300 秒外部上限及单轮失败停止边界明确。

## Scope

80% 是决定是否值得设计适配器的有限可行性门槛，不是默认发布质量门槛；0 误放只表示本有限冻结集未观测误放。即使通过，中文多来源泛化、真实请求覆盖、完整发布检查与应用延迟仍未得到验证。

旧 9B 数据不是配对速度分母；本探针只能报告候选的实际批量成本与分类行为。当前协议没有用检查数量、历史模型误判或增加 Unknown 代替质量改善，也没有重新要求所有旧问题全部完美。无需扩大模型、输入表达或实验矩阵。
