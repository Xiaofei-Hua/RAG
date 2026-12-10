# Requirements

## Intent and Scope

用户已授权全面修复，并于 2026-10-03 要求选择最核心方面继续推进。本轮选择检索证据到用户可见答案的发布边界：表面需求是修复流式与非流式不一致，本质需求是所有已承诺的检查真正约束已发送、已持久化的回答。保留现有编排与检索策略，不增加模型调用预算。

## EARS Requirements

- REQ-AP-001: WHEN Thinking RAG 正在生成正文，系统 SHALL 仅发送进度事件，直到生成与输出护栏完成后才发布正文；单次请求的 SSE token 拼接、done 与历史正文 SHALL 一致，JSON 入口 SHALL 应用相同检查边界并保存同一处理正文，未完成生成 SHALL 不发布草稿。
- REQ-AP-002: WHEN 输出包含 PII 或需要修订，系统 SHALL 在发布前应用修订，包括分片切开的敏感字段；WHEN 检查抛出异常，系统 SHALL 返回不含原始草稿的安全降级回答并明确标记降级。
- REQ-AP-003: WHEN grounding 返回 ESCALATE，系统 SHALL 保留该动作、展示人工复核提示并触发现有升级通路；升级存储失败 SHALL 不导致未加提示的回答，原消息属性 SHALL 保留。
- REQ-AP-004: WHEN grounding 部分或全部不可用，系统 SHALL 保留 None 与覆盖信息，不将缺失核验当作零分或成功核验；API SHALL 暴露原始判定与降级状态。
- REQ-AP-005: WHEN Fast sync/async/stream 生成回答，系统 SHALL 使用相同的本地输出检查和安全发布边界；SHALL 保持一次生成调用且不额外调用语义 judge，并明确语义核验未执行。
- REQ-AP-006: WHEN before-hook 抛出显式 GuardrailBlockError，系统 SHALL 停止整图并返回已有安全拦截文案，同时终结本轮检查点、配对已取消工具调用；WHEN 收尾存储失败，系统 SHALL 标记降级并在后续模型调用前重试恢复，恢复失败 SHALL 继续安全阻断；普通观测 hook 故障 SHALL 继续按既有可用性策略降级。
- REQ-AP-007: WHEN 检索为 empty/weak/conflict 或无可用生成上下文，系统 SHALL 保留现有终止行为，不调用生成模型；WHEN 并发请求使用同一 harness，发布状态 SHALL 按请求隔离，同一 thread 的运行与检查点收尾 SHALL 串行，异步不同 thread SHALL 能独立推进；WHEN 技能 wrapper 独立运行而没有图流通道，系统 SHALL 仍返回已检查结果。

## Non-goals

本轮不扩展 general-chat 的产品策略、不切换研究框架、不改变可选检索通道默认值，不声称 mock 测试证明真实模型回答质量；保留下一阶段真实业务集对照实验。
