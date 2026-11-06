# Defender Report — Mixed Load Diagnosis

**Date:** 2026-11-06  
**Decision:** 无阻断发现；允许实现并冻结所列 8 API 冷诊断，不授予调度收益或默认晋级资格。  
**Scope:** 独立审阅三段式、protocol-v1.json，并核对源协议与复用入口；未读取另一评审，未运行模型或测试。

## Evidence and Decision

| Review point | Decision and evidence |
|---|---|
| 输入及配置边界 | 新协议的 17 篇 corpus 与 control-only-legacy-smoke-v1.json 完全一致；两题全部原字段及 manual 保留，只新增 case.mode。common_flags 仅补充新出现的 JUDGE_BATCH_CONTRACT_ENABLED=false；C3 将 CONTROL 覆盖为 true，其余实验路径关闭。不存在把旧 U5 全面质量合格作为准入。 |
| 到达过程 | design.md:10 与 protocol-v1.json:157–214 固定 isolated→mixed→mixed→isolated，每场两题；deep 先发，mixed 的 Fast 在 30 秒到达。isolated 从各自实际发送开始测量，是服务时间参照，没有伪造等候中的 Fast。deep 提前完成仍保留该槽，不追补有利重叠。 |
| 有效正文与 None | design.md:14、17 明确安全通知不能计有效正文，缺失保留 None。scripts/load_test.py:75–77 的 ttft_ms 只标记传输 token；实施时应按已设计的终态/发布语义另存有效正文时间，不直接改名作为受检正文 TTFT。 |
| 队列归因 | design.md:15 已区分首 chunk 等待与精确引擎排队；Parallel:1 与重叠只能支持机制解释，不能扣出未测的执行起点或排队占比。检索/预填充/思考等混合等待也不能凭一个时间差排除。 |
| 尝试、预算及环境 | design.md:9、11、17 保留 60s/1 次 SDK 重试/180s 工作限额/240s 客户端与 judge 并发2；模型自身重试计入实际成本，实验级不重放。环境失效单列并停止，未执行保留 None；不冒称语义失败。 |
| 复用工具 | run_one 显式接收 mode 并发送普通 API（scripts/load_test.py:42–63）；qa_transport_probe.py:17–29、50–63 按预算起点和每次 HTTP 捕获时间/终态，支持本次观测。旧 run_thinking_qa_probe.py:51 仅用全局 configuration.mode，因此新 wrapper 必须采用已冻结 case.mode；设计已列“模式选择”定向验证，不可原封套旧单模式循环。 |

## Implementation Boundary

按 design.md:11、20 落实即可：新 wrapper 应完整传递协议 corpus、配置与 C3 覆盖，依据 case.mode 分别发送 thinking/fast；使用明确的场景起点安排到达并记录实际发送时间；传输 TTFT、有效受检正文时间与全部尝试分列。上述均是当前设计已有的直接行为，不新增安全封装、全量矩阵或独立交付门禁。

## Limits and Disposition

本轮检验当前 CONTROL-only 的真实混合干扰，不是调度候选对照。基线共同缺陷保留，负载新增退步独立判断；不存在以更快的通知或更快的错误答案作为性能收益。即使 Fast 两轮受影响，也只支持另行设计公平、可取消且不缩工作预算的候选；若主要是长调用自身不能完成，应记录路线边界（design.md:16–17）。

8 个 API 与四次既有无题目预热的成本明确；样本只作逐题描述，不宣称显著性、可靠 P95、排队份额或默认收益。固定槽完成即收束，产品、安全、发布及默认保持不变。本评审无 Critical/High finding，无需扩大矩阵后才编码。
