# Independent Defender Review

2026-12-02。独立检查当前代码和既有验收记录，按事实、触发条件、成本、适用范围与替代方案裁决。[Critic findings](critic.md)

| ID | Decision | Independent check | Scope and alternative |
|---|---|---|---|
| F-01 | accepted | 在真实 Fast 生成准备中，独立重现了两种预算裁剪方式。只剩负 logit 片段时，仍得到供生成的上下文。独立重跑原有判定得到 weak。[最终判定](../../../../core/retrieval/coverage.py#L101) | 结论止于发给模型的证据。优先保住支撑片段，并在裁剪改变证据时重新判定，可沿用已有评分。 |
| F-02 | accepted | 真实工作流上，只有排序分、无重排的相同材料两轮后仍 weak，提供 0.95 的有效重排信号后首轮 accept。Thinking 的可选逐片评分位于该共享检索之后，grade 会优先遵守终态。[评分位置](../../../../agent/skills/retrieve/skill.py#L395) · [终态处理](../../../../agent/skills/grade/skill.py#L84) | 限默认 API-only 的共享路径和普通文档。低层直接检索有自己的契约。可先对少量候选试用独立判别，测误放与误拒。 |
| F-03 | accepted | 以 Aster、Birch 重新构造输入，首轮强 A、次轮强 B。后端接到四次查询，最终只有 B，同范围联合证据经真实判定为 accept。[批次替换](../../../../core/retrieval/workflow.py#L208) | 保留首轮证据需要重新确认发布和冲突。已有范围、片段身份及覆盖检查可复用。 |
| F-04 | accepted | 实际评分器在意图正确、来源数满足条件的受控输入上，把空答和无关答都判为 18/18 合格。两组的分布均为 16 道 0.7、2 道 1.0。[逐题通过线](../../../../agent/eval/runner.py#L296) | 范围为默认 golden 的无 judge 评分。独立正式答卷和均值回归比较采用各自口径。可用现有语义判词校验新内容指标。 |
| F-05 | accepted，限结构化索引 | 独立对读结果转换和冲突判定做四格对照。即使输入 hit 含区域，默认转换也丢掉区域。不同区域默认误报，补字段后解除。同区域两版在两种设置下都判真冲突。[读出字段](../../../../documents/milvus_db.py#L693) · [冲突条件](../../../../core/retrieval/authority.py#L25) | 需存在家族、active 状态、权威及不同修订。critic 另以真实 Milvus Lite 验证端到端字段读写。补回已有字段即可查询原数据。 |
| F-06 | accepted，收益待量化 | 给真实混合检索、MMR、选择器和工作流注入已知候选及确定向量。开 MMR 多编码三片段，中间顺序 A、C、B。关 MMR 零次正文编码，两种最终均为 A、B、C。[编码位置](../../../../core/retrieval/mmr.py#L93) | 仅限输出数等于候选数、不同父段且分数无并列的探针。复用较宽候选池时，应保留原有可选多样性路径。 |

## Limits on broader claims

- 仓库已有请求级总时限、模型总数与分阶段上限。建议研究“每次控制调用新获得了什么证据”，保留在复杂问题上增加计算的能力。[预算实现](../../../../core/request_budget.py#L110)
- 风量两题确有同证据、开关生成的消融。其他正式问题走常规回答路径。能据此确定的是窄任务快路的覆盖，迁移到新属性或新句式的收益仍要独立测量。[计算分支](../../../../core/retrieval/comparison_plan.py#L79) · [消融记录](../../rag-qualified-latency/validation.md#L62)
- 冻结版在正式集 60/60，迁移复验 10/12，早期封存后复验 4/9，后续全新盲测 9/9。九槽下 P95 为最慢样本，应分别报告题集和个例。[迁移与盲测](../../shared-rag-workflows/validation.md#L44)
- 旧框架原型用同机同权重完成问答，但两者的检索、提示与交付契约均有差异。本次证据支持保留同机原型作基线。[框架运行条件](../../personal-rag-architecture/validation.md#L62)
