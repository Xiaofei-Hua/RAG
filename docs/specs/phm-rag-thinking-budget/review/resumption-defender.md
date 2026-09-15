# Defender Report — RAG Budget Resumption

**Review date**: 2026-09-15  
**Review object**: `resumption.md`、`phm-thinking-context-rag-budget-interim.json`、主报告 Interim 与 `t1-b4096/late-terminal-and-cleanup/`。  
**Method**: 独立只读 JSON、HTTP/provider 原文、日志与 SHA；独立核验后读回 `resumption-critic.md`。未运行测试、模型、服务、下载或构建，只写本报告。

## Decision

剩余 Critical / High 为 **0 / 0**。原后台终态未知的停止条件已由原始终态与隔离清理证据解除，可重新核验并记录新进程/空初始驻留后，**只继续原 T0-B8192、T1-B8192 六案**。原三案不重发，九案分母、条件、顺序、180秒与评分不变；恢复准入不等于原超时成功或剩余六案通过。

修订后 artifact SHA 为 `52ae397bfb9cd3ccf4e889027ba17176e0d379a7eadf0406c547c595b9ea1c4b`，**92 项原始来源 SHA 全部匹配**。统计文字修订没有改动原请求、响应或超时记录。

## Original Measurement

| Case | Independently verified outcome |
| --- | --- |
| Fast 1 | HTTP200，26.0167秒；捕获的应用答案等于 provider content，预登记17天及来源编号出现。 |
| Fast 2 | HTTP200，6.3711秒；应用答案等于 provider content，11天、SYN-INSPECT-BALANCE及当前来源编号出现。 |
| Thinking 3 | 180.0859秒 TimeoutError，HTTP status/body未取得，measurement_available=false；事实/答案保持null，不补0或成功。 |

这些是指定事实/来源出现的诊断，不将整段回答的所有表述扩判为正确。第三案原 SHA `c8dd512d1e53007d25bcf9e0456fe339f55495c6a4ee3cda57c663599ab4583b` 与恢复记录一致，原 `provider_terminal_verified=false`、controller错误和cleanup-pending均保留。第三案335份资源样本最后到179.9703秒，不能代表其后约19秒的资源表现。

## Terminal and Isolation Evidence

实际最终 **16 个 provider** 均有完整非流式JSON、finish_reason和completed/200终态；逐项request/response/record SHA、T1/high/4096参数与观察记录一致。截止时集合为14个；最后两次在截止后新派发，全部晚到记录只能补充运行状态，不能移入原180秒成功窗口。provider session_id均null，归属依据为该独立条件、串行请求集合、时间与进程日志，不冒充直接会话头绑定。

原日志27734字节前缀SHA与观察记录一致，最终日志SHA也匹配。唯一未结束的正式handler后来记录199051.6ms、HTTP200，时间在最后provider完成之后；**未捕获晚到HTTP body**，因此无法从该日志或内部生成片段重算客户端答案。此处只据它确认handler结束。

RAG PGID79651的成员79651/79655/79690、recorder PGID79642的成员79642/79645，其原owner、停前核验、停止回执逐字段一致。实际共享Python **79655 / start_ticks831006** 与上述组成员一致，原前后shared配置/健康记录也一致。两日志分别记录Python server79655和79645退出。后置复核记录8000/11436关闭、原Ollama0.24.0仍在、models为空；不是单靠health、GPU0或等待时长猜测结束。

模型在复核时已空，只能确认空驻留；记录明确没有声称成功执行显式卸载。首次手动控制器exit1与后续复核分开保留，不把中断写成成功。上述终态、同身份停止和端口隔离足以解除继续派发的未知条件；不证明未捕获的原答案可用。

## F-01 Adjudication

| ID | Severity | Decision | Verification |
| --- | --- | --- | --- |
| F-01 | Medium | accepted；派生更正已核验，提交/tracking另归档 | 截止14=fast2+图12；最终16=fast2+图14。报告、resumption与artifact现已区分，两条late ID具名，原case集合不改。 |

1. **Fact**：critic事实为真，本 reviewer 独立得到相同目录/终态集合差异。
2. **Reachability**：把截止集合当最终集合会漏述两次后台新调用，但实际清理证明已覆盖全部16条，未遗漏活跃请求。
3. **Cost / impact**：更正派生文字成本小，影响是统计时间范围；无需重新推理或改原分。
4. **Scope**：属于本次中间结果及恢复证据解释，不能推成新的模型失败根因。
5. **Alternative**：接受最小勘误，保留原14条快照并新增最终16/late2字段。差集精确为 `5b893ac74f9144bc9abcdab49fbeb145`、`4f672bf20b0a4d22bfac8dd4a891b301`；修订后92项源SHA仍一致。

## Resume Limits

新恢复记录应冻结原登记、当前源码/配置、此次终态材料和评审SHA；每个剩余条件重新获取本次owner及共享CUDA embedding/CPU reranker证明。只使用原两个条件的新目录，不复用原history或expected，不重跑第一条件。若再超时，仍停后续、保留null/未执行列表；待该次终态与隔离证据齐备后另记恢复。不得把本次成功清理回执当作下次身份或新模型质量证明。无新增范围外问题。
