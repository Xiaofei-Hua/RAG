# Design

## Evidence and Hypothesis
已交付CONTROL-only仅意图/grade禁思考；legacy C3两题在约25秒生成后核验至180秒工作限额，真实HTTP14→22，主成本不是控制调用。A0.24 native当前load回执Parallel:1；不能外推所有Ollama/引擎。按官方[并发说明](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests)及[Qwen3.5并发问题记录](https://github.com/ollama/ollama/issues/14879)，理论并发设置与架构实际支持应分别验证；报告仅采用本机回执，不把公开问题当成本机原因证明。
假设：相同模型的长生成/核验占唯一执行位，后到快速请求的模型首响应及已检查正文等待增长。当前没有应用全局模型优先队列；judge批内并发2不意味着引擎真并行。本轮先观察，不实现全局调度器，不升级引擎。

## Frozen Scope and Schedule
复制control-call-cost/validation/control-only-legacy-smoke-v1.json的完整17篇corpus及原两题manual，分别固定ih2_06为thinking、ih2_01为fast；这是已有任务的真实混合诊断，不是新留出，也不据此推广到所有复杂度。
使用相同A0.24.0-format-backport、qwen3.5:9b、4096全GPU与原本地embedding/reranker。CONTROL=true，其余生成/检索/judge/budget实验false，temperature0，原单模型60秒/1重试/请求180秒/客户端240秒及judge并发2完整保留。模型真实SDK自身重试属于观测成本，实验不重放题目。
四个新进程/新存储场景，顺序r1 isolated→mixed、r2 mixed→isolated，每场景原2题各一次，共8API；每场景复用现有1次16token无题目预热。隔离场景按deep→fast分别独立完成，以实际发送后计时（这是服务时间参照，应用入口没有提交一个等待队列中的快速请求）；mixed场景deep在t0发送、fast在t0+30秒发送，保持固定到达过程，最大在途2。30秒取自既有约25秒生成后进入核验的观察，验证时记录实际重叠阶段；若deep已结束，仍按计划发送并保留，不能补跑更有利重叠。
到达延时是实验工作负载定义，使用事件定时触发，不把固定sleep当作单元等待断言。原API SSE与已检查正文收集复用scripts/load_test.run_one；源协议manual绝不进模型。使用现有qa_transport_probe完整HTTP捕获及request_cost阶段跨度，将预算起始时间关联到各请求。cold wrapper置于tests/integration并归档，不改业务实现。

## Metrics and Decisions
主指标：每个fast请求有效受检正文等待的同题两轮变化；同时列deep有效完成、全部请求到终态耗时、实际HTTP次数/错误/取消和输出质量。8槽只描述，不做显著性/可靠p95或20%默认资格认证。安全通知的传输首token另列，有效正文TTFT=None。
仅首chunk等待增长不能称精确队列；它包含prefill、思考及网络。若可见原深度调用仍占用、Fast调用已发送而无正文且之后才得到响应，结合Parallel:1只能给出排队机制的支持证据。未测到执行开始就不报“排队占比20%已满足”。
分别全文审查必要事实、比较、条件、引用、语言和终态。既有基线失败不因本轮共享而否定诊断；新增退步不能当提速。若两轮Fast受明显干扰且能用不改输入/工作预算的公平可取消策略改善，则为Step3隔离候选设计提供证据；若失败主要是长调用自身不完成且不能靠不抢占调度改善，则记录当前路线边界，不强推默认。
完成固定8槽停止。环境（模型不全GPU/监听不可用/身份变化）无效时保留所有已观测与未执行None并停；不把它算成语义失败。未执行调度对照不宣称调度有效。当前默认不变。

## Contracts, Review and Rollback
本轮冷路径工具仅调度自身测试请求，独立存储/真实普通API/既有观察器；无shared_state新键、API或安全策略变更。None/取消/PII/检查后发布原契约保留。只结束自有应用子进程，不影响主服务/用户数据。预先并行critic/defender审设计；新增工具定向测试模式选择、固定顺序/延迟、缺失有效正文None、失败无补跑，复用原观察器/服务测试，不为纯冷工具重复全后端矩阵。源协议和runner首调用前冻结；结果独立复核。
