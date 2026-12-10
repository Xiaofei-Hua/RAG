# Design

## Findings and Decisions

静态链路确认：GenerateSkill.aexecute 在 grounding 和 after-hook 前发送 token；chat router 已发送正文无法在 PII 脱敏后撤回，只会报内容不一致。Fast 三种入口未调用输出护栏。GuardrailManager 的 ESCALATE 仅写 metadata，现有升级 hook 读取另一字段 hallucination_flag。LifecycleManager 的通用异常处理还会吞掉 GuardrailBlockError。每项实施前用永久回归重现。

用户已委托选择核心推进方向，本设计沿用其全面修复授权。关键取舍：保留 SSE 事件格式，正文改为检查后发布，进度即时发送；Fast 保留一次生成调用，仅执行本地检查并声明语义核验未执行。对已判定不支持的回答沿用现有 ESCALATE 策略，提供显式复核提示，不把它伪装成已验证答案。

## Architecture and Data Flow

1. Thinking GenerateSkill 收集并移除 think 文本，运行已有异步 grounding，返回 SkillResult；生成过程仅发 status。Harness 在全部 after-hooks 完成后发最终 token，updates 同样使用最终消息。失败草稿不发布，允许既有有界重试处理未发布片段。
2. GuardrailManager 在检查异常时提供固定安全回答；正常 SANITIZE/ESCALATE 均应用处理文本。ESCALATE 添加复核提示并给现有 escalation hook 提供判定标志；升级 hook 保留原 AIMessage 的 ID/additional_kwargs。空失败消息保持失败，不得被追加免责声明变成成功回答。
3. 全部 grounding 未知也展示核验不完整提示。添加 request-local shared_state.answer_validation，由输出 guardrail 整键写入；harness 每请求清空。内容为 action/degraded/grounding 等 primitive，不含草稿或异常信息；API 原样附加 metadata.answer_validation。原 grounding_faithfulness=None 保持不变。
4. Fast 使用 GuardrailManager 的相同安全检查，传入明确 degraded/None 的未核验 assessment，禁止启动 judge。FastModeResult 新增可选 answer_validation，stream done 携带相同信息；收集完成、检查后才发 token。固定检索终态不追加未核验警告，不走模型。
5. LifecycleManager 只传播显式 GuardrailBlockError，仍吞掉非策略 hook 异常。普通 node 不吞此策略信号；invoke/ainvoke/stream/astream 在图外统一转换为清空请求状态的固定安全响应，确保 grade 条件边与普通节点阻断后都不运行后继技能。流式阻断按调用者请求的 updates/values/custom 形状发布安全终态。

## Review Revisions

- v2 / AP-D01：阻断在整图入口归一，覆盖 conditional grade；不假定普通 node catch 能自动终止图。
- v2 / AP-D02：公共 stream/astream 仅支持 values/updates/custom；拒绝 messages/debug/checkpoints/tasks 等原始内部模式，避免底层模型 chunk 绕开安全发布。非法模式在执行图前 ValueError，属于参数错误；迁移用标准 updates/custom，底层 graph 不作为面向用户的发布接口。
- v2 / AP-D03：answer_validation 必须写 result.state_updates.shared_state（整键），同时进 result.metadata；context-only 写入不能跨节点。API 转发固定 status 事件，不转发任意模型自定义文本作为状态。
- v2 / AP-D04：Fast assessment 使用 raw_score=None、total=None、judged=0、unknown=None、coverage=None、degraded=true、reason=fast_mode；表示未执行而非伪造声明数量。未知回答保留来源名规则检查后追加核验提示。
- v4 / AP-D05（替代 v3）：AgentHarness 初始化默认 input before-hook 并持有无请求状态的 GuardrailManager；输出检查成为 generate 返回后、普通 after-hooks 之前的必经阶段，factory 移除旧的可选护栏注册。检查后必须存在本次 result.state_updates.shared_state.answer_validation，否则立即固定安全降级，之后才允许 metrics/memory/escalation 消费处理结果，防止先落盘未检查草稿；不增加 judge。空失败消息不追加任何正文。已存在的 agent 无工具调用 nudge 固定终态不扩大策略范围。
- v3 / AP-D06：node/conditional 的同步异步 wrapper 接收 RunnableConfig，通过同一 helper 构造 SkillContext；优先本次 configurable.thread_id 作为 session_id/thread_id，无本次 ID 才回退静态配置。升级记录必须归属本次会话，禁止修改单例 config 模拟请求状态。
- v4 / AP-D07：来源不匹配 reason/日志仅记录固定原因与数量，不写引用原文；answer_validation 仅复制 action/degraded 与固定 schema 的 grounding，升级 metadata 同样不得保留含 PII 的引用原文；本轮相关 hook 异常日志仅记录异常类型。
- v5 / AP-D08：护栏构造异常同样进入固定安全降级；Thinking 在模型和工具执行前阻断，Fast 不重试生成或增加 judge。安全替换不依赖 GuardrailManager 成功初始化。
- v5 / AP-D09：显式阻断必须终结持久化检查点。保留 snapshot 中已有消息 ID 与成功 pending writes，仅为未配对工具调用补固定错误 ToolMessage，追加安全回答并以 generate 终点清空 next/tasks。收尾失败标记 degraded；下一轮先修复，存储仍不可用时在模型调用前安全阻断。同步运行锁与异步按 thread 的弱引用锁覆盖整轮和收尾，不跨会话锁定；这不是分布式锁。
- v5 / AP-D10：没有 LangGraph runtime 时，技能 wrapper 仍返回已检查结果；仅获取可选 stream writer 时处理 RuntimeError/KeyError，不因缺少可选流通道而丢失普通调用结果。

## Framework Comparison

2026-10-03 核对 [NVIDIA NeMo Guardrails 官方流式输出配置](https://docs.nvidia.com/nemo/guardrails/configure-guardrails/yaml-schema/streaming/output-rail-streaming)：先流式发送再检查会使已发内容不可撤回；先检查再发送则增加首 token 等待。本项目现有 grounding 对完整答案判定，推论是先采用完整答案发布边界，避免引入未经验证的分句核验与额外 judge 调用；无需替换框架或新增依赖。

## Invariants and Failure Matrix

| Situation | Result |
| --- | --- |
| PII across chunk boundaries | 完整回答检查后输出，无原始敏感 token |
| Grounding unknown / partial | effective score=None，保留 judged/unknown/coverage，提示未完全核验 |
| Grounding unsupported | ESCALATE 与提示；升级失败不去掉提示 |
| Guardrail unexpected failure | 固定安全回答，degraded=true，无原始异常或草稿 |
| Guardrail construction failure | 不依赖构造成功的固定安全替换；Thinking 不执行技能 |
| Blocked persistent run | 保留原消息 ID，补取消工具结果并终结 next/tasks；同会话下一轮可继续 |
| Checkpoint recovery failure | 安全回答且 degraded；恢复前不让模型消费残缺历史 |
| Generation failure / empty | 不发布草稿或伪成功 done；沿用错误语义 |
| Retrieval terminal | 既有拒答/冲突/空上下文文案；零生成调用 |
| Ordinary hook failure | 日志并继续；显式 policy block 例外 |
| Concurrent requests | 仅 SkillContext/SkillResult/局部变量保存发布状态 |

## Compatibility and Performance

正文 SSE 首 token 时机改变，列入 CHANGELOG [breaking]：客户端继续消费原 token/done/status，无新事件要求；禁止依赖未核验逐字草稿。仓库 HTTP 调用方继续使用 updates/custom；直接调用 Harness 原始 messages/debug 等模式的外部调用方须迁移到 updates/custom。answer_validation 是新增可选 metadata 字段；FastModeResult 新字段带默认值。输出不增加模型调用；等待时间由既有生成/grounding决定。内存仅使用原本已收集的单次回答，不存多份原始事件。Fast 同步本地检查不阻塞额外网络调用。

## Security and Rollback

STRIDE 重点为信息泄漏与错误策略绕过；禁止在日志/状态/metadata 中加入原始草稿或异常细节。测试仅使用合成 PII、fake 模型和隔离存储。回滚应按三个可独立评审 stage 回滚：显式阻断与升级、Thinking 发布、Fast 本地检查；不得通过打开旧草稿输出开关规避安全约束。保留用户原有未提交工作，不提交或部署。

## Test Matrix

红→绿：单元复现分片 PII、空输出、异常降级、未知判定、显式阻断、升级字段保留；真实 harness + client 进程内 E2E 比较 JSON/SSE/历史并验证模型调用数；MemorySaver 与临时 SQLite/AsyncSqliteSaver 验证四入口、retrieve/grade 阶段阻断、存储收尾失败与恢复，以及同会话交叠和跨会话隔离；golden 固化正常/部分/全部未知/不支持语义。保留原 public-answer sanitizer 与检索终态测试。未修改前端，现有 UI 消费事件契约用后端与现有浏览器回归检查。最终运行 unit/e2e/perf 矩阵、改动文件 lint/format，真实模型质量与跨进程同会话竞争单独报告为未验证。
