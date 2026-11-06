# Defender Report — Engine Parallel Capacity

**Date:** 2026-11-06  
**Decision:** 无已证实的Critical/High阻断；允许在既定范围内实现并冻结8 API诊断。尚无并发收益或默认资格。  
**Scope:** 独立读取三段式、确切协议并核对官方该版执行路径；未读取另一评审，未调用GPU/模型，未修改tracked文件或HEAD。

## Independent Decision

| Point | Evidence / verdict |
|---|---|
| 同版本分母 | N1/N2均为官方0.40.15、同权重和同CONTROL-only策略；旧0.24只作背景，不能算并发收益分母。两臂common及arm策略相同，只有服务并行容量1/2变化（design.md:8–11）。 |
| 原任务完整 | 协议17篇corpus、两题全部原字段/manual与mixed-load-diagnosis完全一致；应用并发两臂均2，Deep先发/Fast固定30秒后到，N1/N2/N2/N1共8 API。无删题、改输入、跳过检查或语义标签送入模型。 |
| 实际容量 | 配置2不等于已得到2个执行槽。设计要求启动/实际槽日志、每槽context、完整offload与错误观测，无法确认即停，合适（design.md:14）。新版整体内存不能锁死旧版字节数。 |
| 成本与资源 | num_ctx每请求4096、原SDK/工作预算及judge并发2不变；保留重试、通知、取消与所有未执行None。OOM/部分GPU不靠改量化或缩context补跑；只清理自有隔离服务（design.md:9、11、14–15）。 |
| 20%阈值 | 两轮同方向且Fast有效正文中位等待至少下降20%，适合作为是否值得下一阶段验证的事前实用门槛，不是统计显著性或默认认证。无需所有内部字段、逐token输出或Deep时延都全面更优；总完工、调用与资源成本单列取舍（design.md:18–19）。 |
| 反例与停止 | 原双NLI可能占满双槽，N2未必能及时服务Fast；设计已诚实承认。失败关闭本精确候选，不自动试3/4/8槽，不引入业务调度器，边界合理（design.md:6、19）。 |

## Source Verification

官方该版 scheduler 从并行设置取得容量，runner按每请求NumCtx×并行数分配总上下文并传递-np，而ContextLength返回每请求NumCtx。因此N2的总上下文可为8192、每槽仍为4096，不应误当缩减单请求上下文；设计应按实际启动/槽日志核验。此处支持实施检查方法，不证明尚未运行的本机N2已有收益。[scheduler](https://github.com/ollama/ollama/blob/v0.40.15/server/sched.go#L510)、[runner](https://github.com/ollama/ollama/blob/v0.40.15/llm/llama_server.go#L337)

## Result Interpretation

按两轮对应配对判断方向，并用同新版N1/N2的Fast有效正文中位数计算下降比例；任何相关值为None时，保留不可用身份，不代入0、限额或仅成功子集计算20%。即使恢复可用，也需分别报告恢复，不能编造数值速度比。

“Deep原预算阻断允许保留None”应理解为同新版N1/N2共同失败仍可观察Fast干扰，不能豁免N1已有有效答案、N2却新增阻断或丢失答案的退步。事实、条件、来源、语言及可用性均以当前配对结果审查；不要求先修好旧U5全部缺陷。

本实验识别并行配置及其实际资源安排的整体效果，不证明某个kernel、排队占比或纯执行槽机制的单因果。首chunk等待仍不等于精确引擎排队。通过仅支持另冻的新题/孤立验证；现有默认、发布及取消边界保持，未授权自动上线。

本报告先完成独立判断；若随后收到具体critic finding，再按事实、可触发性、范围与等价缓解逐项回应，不预设另一评审结论。
