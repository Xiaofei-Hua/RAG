# Readiness Research Notes

## Observed Generation Failure
当前 P4 QA36 冻结运行期间只做只读研究。r1-I1-c1 / comparison 的完整请求耗时180s，generate span约160.110s，实际物理响应第9条 CancelledError、没有正文，reasoning字段54358字符并重复同一决策片段。不是首段已经输出后网络显示迟缓；这是正式正文未生成。r1-I1 holdout_multisource第一次generate约60.734s、17559 reasoning字符、无正文，随后原路径第二次generate成功；全部原重试/成本保留，不通过删槽改善统计。本轮候选完整结果尚待齐36，不能归因于P4或单独生成参数。

[Qwen3.5-9B官方卡](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices) 给出按模式的采样建议；general thinking使用temperature1.0/top_p.95/top_k20/min_p0/presence_penalty1.5/repetition_penalty1.0，并指出presence penalty有助于减少无尽重复，但过大可能混合语言或降低效果。本项目当前实际temperature0与此不同。官方推荐不是本项目效果保证，也不能把Qwen3.5与Qwen3参数混用。旧rag-evidence-led-answer设计已承诺如继续失败就单列采样因子，不能继续把所有失败当成提示措辞问题。

本地0.24 openai/openai.go静态核实：seed、temperature、top_p、presence_penalty可映射到native options；未指定top_p会显式变为1.0，而非保留模型默认。没有top_k字段，不能发送一个被忽略的extra_body.top_k并声称复现官方全套参数。真正试验时要报告可实现的参数组合、实际wire和作用用途，并把官方全套与有限API子集区分。当前不改任何配置、接口或生产参数。若候选端到端仍出现该已复现退步，按用途隔离设计最小生成采样对照，不影响已通过的no-think judge，不以随机性或单次成功替代多轮质量。

## Serial Runtime and Step 3
本地实际构建源码tests/integration/_ollama_runtime_build/ollama-0.24.0/server/sched.go:419–423明确qwen35等架构强制numParallel=1；llm/server.go:1610先等待同runner的semaphore，1618在完整Completion返回后释放。故同模型长思考会占用唯一执行位。这是排队机制的源码证据，仍不把c4-c1墙钟差值或首网络chunk延迟直接称为已测模型队列时间。

研究入口[Woosuk Kwon主页](https://woosuk.me/)→[PagedAttention论文](https://arxiv.org/abs/2309.06180)→[vLLM调度文档](https://docs.vllm.ai/en/latest/configuration/optimization/#chunked-prefill)。借鉴区分prefill、decode、请求等待与显存预算，调度偏好能影响吞吐和首token/逐token延迟的取舍。该方法属于模型执行层；不能把应用层async并发等同于continuous batching，也不为了试验绕过Ollama对该架构的串行约束或整体迁移运行时。[Ollama FAQ](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests)另说明并行上下文增加显存成本。

后续仍需合格精确组合的混合Fast/Thinking真实负载，分离应用等待、runner等待与服务时间。现有observer仅有物理HTTP/首chunk和请求operation span，无法独立测sem.Acquire等待。可评估最小隔离观察：记录runner acquire前后及释放时刻，与请求关联，仅计时不调序；或若已有明确背压记录满足原设计分支，仍列实际服务与等待证据。禁止用TotalDuration减若干字段的剩余时间武断称纯排队。公平/取消/限流实验仍待资格，不提前开发第3步。

## Paragraph Publication and Step 4
现有模型流实际到达时序可用于离线重放完整段落，但首次字符不是首次可独立成立、带引用且检查完成的段落。Thinking源映射行可能紧随事实单列，首个引导语也不算有用正文；须合并事实/来源/条件并核对之后的限定或否定。生成fallback/重写的首草稿不能提前发布。

当前同GPU单执行位意味着边生成边调用同模型judge会排队到生成结束；单纯拆UI段落不自然获得“已核验首段”的并行收益。此为架构推论，需实际重放/成本验证。Fast现有依据核验为degraded/None，发布前仍有原PII/输出检查；不能为了提速把这个未知改成高置信或true。分别评估两模式已有检查契约下完整段落的潜在收益，不泛化成两模式均可立即流出。第4步仍要求原完整质量及后置限定不推翻前段、首受检段P50目标-30%；若当前契约/运行时无法满足，应明确边界，不制造资格。
