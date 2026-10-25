# Requirements

## Scope

承接用户持续消除质量与耗时阻碍、优先不增加模型调用的授权。真实Thinking诊断已复现正确来源行因NLI输入丢文件名/证据编号映射而被判false；质量门槛保持，补齐核验依据。暂不改变声明拆分或新增类型系统，不追求把非命题标题一律判true。

- REQ-001: WHEN GROUNDING_SOURCE_CONTEXT_ENABLED=true且Generate有实际保留的结构化generation_evidence，在线核验 SHALL 接收该kept-set原顺序编号、来源和保留正文，不能补回裁剪/撤回资料或历史消息。
- REQ-002: WHEN 开关关闭或走既有无结构化证据的legacy路径，核验输入 SHALL 保持原行为；新开关默认false。
- REQ-003: WHEN 开启且结构化证据格式化失败，核验 SHALL 保留全部原声明为未知、degraded=true、raw_score=None，不能退成虚假0或完美支持。
- REQ-004: WHEN 核验，系统 SHALL 保留原声明列表/顺序/分母、prompt/布尔解析、并发/重试/超时/调用预算与检查后发布；不增加模型调用。
- REQ-005: WHEN 验证，正确来源映射 SHALL 被支持，错误编号/来源/实质事实 SHALL 不被支持；无独立事实的引导句保留原始判定与分母作诊断，不能伪造true或删除。
- REQ-006: WHEN 任一实际质量、覆盖或逐项指标退步，候选 SHALL 保持默认关闭；只有真实多轮输入与完整QA对照通过才可为3/4 readiness提供证据。
