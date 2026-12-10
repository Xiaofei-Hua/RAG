# Critic Report — RAG Budget Resumption

**Review object**: `resumption.md`、`phm-thinking-context-rag-budget-interim.json`、主报告 Interim 段及 `t1-b4096/late-terminal-and-cleanup` 原始证据。  
**Review mode**: 独立冷路径结果/恢复审查，只读 JSON、原始响应、日志与 SHA。  
**Review date**: 2026-09-15

## Summary

- Critical: 0；High: 0；Medium: 1（派生勘误已验证）；Low: 0。
- 恢复准入：可在重新冻结准入材料并核验新进程/空初始驻留后，仅继续原 T0-B8192、T1-B8192 六案。原三案不重跑，九案分母、条件、顺序、180 秒及评分不变。
- 最终 provider 计数的派生文字错误 F-01 已更正并独立读回。实际终态证明完整覆盖全部 16 条，恢复准入结论保持；原超时未改分。

## Finding

### F-01 — Distinguish provider count at deadline from the eventual total

**suggestion (result wording corrected; non-blocking for isolated resumption)**

- **id**: F-01。
- **severity**: Medium；按 critic 模板 §2(a)，是统计字段时间范围欠定义。原始记录齐全、原超时保持 null、实际清理已覆盖全部请求，未造成 High 级遗漏后台任务的恢复失效。
- **location**: 修前 `docs/specs/phm-rag-thinking-budget/resumption.md:5`、`docs/research/phm-thinking-context.md` 的 `RAG Temperature and Budget Interim`；涉及 REQ-002 的全部请求/失败分母和 REQ-003 的终态证据。
- **symptom**: 文本称“全部14次provider终态（两fast各一次，图12次）”，但目录及 `observed-request-terminal.json.all_provider_records_terminal` 实际均含16条。原 case-3 截止时列12条图请求，截止后新增 `5b893ac74f9144bc9abcdab49fbeb145`（05:00:59.497632 UTC）和 `4f672bf20b0a4d22bfac8dd4a891b301`（05:01:07.970042 UTC）。
- **impact**: 把截止时的请求集合当成最终总量，会漏描述后台继续派发的两次调用，误导总 tokens/耗时与截止边界；不应以14为最终生成分母。
- **root_cause**: 原客户端截止快照与晚到终态集合使用同一个计数口径。
- **recommendation**: 仅更正派生 artifact、报告和恢复说明：截止时14=fast2+图12；最终16=fast2+图14，其中2条截止后新增。原 case-3 的12条集合、null、时间与所有 raw 均保持，新增单列 late provider IDs / 计数。
- **verification**: 对比三份原 case 的 provider ID 并集（14）与实际目录/终态证明（16），差集精确为上述两ID；逐一核对原请求时间、响应终态与内部 SHA。该只读核对已完成，无需重新推理。
- **status**: accepted-by-defender；派生修订已由本 reviewer 独立核验，commit/tracking 收尾待主 Agent 归档，不提前标 closed。

### Correction Verification

2026-09-15 再次只读核对：报告与 `resumption.md` 已分别写明截止14、最终16及两条晚发；artifact 新增 `provider_requests_at_deadline=14`、`final_provider_requests=16` 与上述两个精确 late IDs。修订后的 artifact SHA 为 `52ae397bfb9cd3ccf4e889027ba17176e0d379a7eadf0406c547c595b9ea1c4b`。

92 项原来源 SHA 均仍匹配；case-3 原 SHA、status=null、未捕获 body、measurement_available=false 保持。九案/三已尝试/六未执行的历史分母未改，晚到200未被重评分；恢复仍只覆盖原剩余六案。未运行测试、服务或推理。

## Verified Evidence

初次核对的 **92 项源 SHA 全部相符**。两份 fast 原 HTTP body 的 SHA 与记录一致，目标事实为17天、11天及 SYN-INSPECT-BALANCE，原来源编号均出现；HTTP200及26.0167/6.3711秒与派生行一致。这里仅确认预登记事实/来源诊断，不把整个回答扩判为无任何其他措辞问题。

第三案原记录仍为 `TimeoutError`、`status=null`、空的未捕获 body、`measurement_available=false`、`provider_terminal_verified=false`，耗时180.0859秒。恢复证明引用的原 case SHA `c8dd512d1e53007d25bcf9e0456fe339f55495c6a4ee3cda57c663599ab4583b` 与当前字节一致。原 `controller-error.json` 与 `cleanup-pending.json` 保留，后两条件当时未派发；不能把历史未完成状态覆盖为成功。

独立读取 **16 条最终 provider 响应**，均完整非流式 JSON，内部 request/response SHA、usage、实际 T1/high/4096 参数与终态记录一致。新增两次分别于05:01:07.966309、05:01:13.370757 UTC结束。原 RAG 日志的唯一未完成正式 handler 随后记录199051.6ms、HTTP200，与串行条件和时间关联一致；provider session_id 为 null，不能称为直接会话头绑定。

观察时日志前缀27734字节 SHA `7a995ba17f964d8a3c5801f8c8cc7256a06ca051e542ec557f052cb2a7f68293` 可从最终28169字节日志重放，最终日志 SHA 也相符。晚到200只证明 handler 后来结束：没有捕获其 HTTP body，不能从内部生成片段重建交付答案或给原案补分。第三案335个资源样本最后到179.9703秒，不能代表其后约19秒的完整资源测量。

## Cleanup and Remaining Six Cases

RAG 原 owner PGID79651及成员79651/79655/79690，与停前核验和停止回执逐字段一致；recorder PGID79642及成员79642/79645同样一致，均绑定原boot/PID/start/cwd/argv。原日志分别含实际 Python server 79655、79645 的退出记录。独立的后置复核记录端口8000/11436关闭、原0.24.0版本保留、`/api/ps.models=[]`。

该空状态是复核时已不驻留；首次手动控制器失败/中断与后续完成记录都保留，没有证据支持声称成功发送过显式卸载。恢复说明正确区分“原中止时未确认”与“后续已取得终态并隔离”。

`praise (non-blocking)`：恢复仅推进原尚未执行六案，保留同一九案分母，不重试第一条件或利用晚到日志改分。新运行须重新记录源码/配置/恢复材料SHA及当前身份；旧 shared proof 不能代替新进程驻留证据。若再超时，继续按原规则停止派发、保留null和未执行列表，待新的终态与隔离证明后另记恢复，不以health/ps或等待时长猜测完成。

本轮未运行测试、模型、服务或下载，只写本报告；恢复准入不是剩余六案质量或最终PHM验收通过。
