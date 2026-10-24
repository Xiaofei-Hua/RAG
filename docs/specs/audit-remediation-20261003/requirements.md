# Requirements

## Authorization and Scope

用户在阅读 `docs/audits/2026-10-03/report.md` 的问题及 A → B → C 修复建议后明确要求“全部进行修复”。本 spec 覆盖 AUD-01 至 AUD-25；保留现有框架、公开成功响应、None 分数语义和默认关闭的实验通道。研究实验属于独立工作，不凭论文结果更改默认策略。本次保留审计前所有未提交修改，不自动发布、部署或清理真实数据。

表面需求是修复全部已确认问题；本质需求是让操作结果反映真实存储状态，证据和身份贯穿链路，失败可以安全降级，测试与评测能够识别退化。

## EARS Requirements

| ID | Audit | Requirement |
| --- | --- | --- |
| REQ-001 | AUD-01 | WHEN 外部 HTTP 工具连接完成，系统 SHALL 在发送请求之前校验实际 peer；未知或禁止地址 SHALL 拒绝，响应读取 SHALL 有界。 |
| REQ-002 | AUD-02 | WHEN 文档主索引删除失败，API SHALL 返回可重试失败并保留 registry 定位；仅在必要删除成功后 SHALL 返回成功。 |
| REQ-003 | AUD-03 | WHEN 任一配置的会话内容后端删除失败，系统 SHALL 返回失败并保留恢复入口，两个删除 API SHALL 传播失败而非 success。 |
| REQ-004 | AUD-04 | WHEN 切换或新建会话，系统 SHALL 取消旧请求并丢弃旧 token/done/error/finally 对当前会话的影响。 |
| REQ-005 | AUD-05 | WHEN 父证据超过生成预算而命中 child 可容纳，系统 SHALL 回退到可溯源 child；真实召回 SHALL 不被误报为知识库无文档。 |
| REQ-006 | AUD-06 | WHEN 模型产生普通、检索或混合工具调用，系统 SHALL 正确分派每项且保持 tool_call_id 配对；失败 SHALL 转为安全工具结果。 |
| REQ-007 | AUD-07 | WHEN 运行评测，检索指标 SHALL 使用结构化原始证据，生成 judge SHALL 使用实际 generation kept-set，保留 chunk identity。 |
| REQ-008 | AUD-08 | WHEN 执行失败、样本集合变化或 judge 指标失踪，回归比较 SHALL 明确拒绝不可比或退化结果；无 baseline SHALL 不掩盖本轮失败。 |
| REQ-009 | AUD-09 | WHEN 返回缓存命中，调用方修改内容或嵌套 metadata SHALL 不影响后续请求。 |
| REQ-010 | AUD-10 | WHEN collection、embedding/head 或索引身份不同，缓存 SHALL 使用不同命名空间；无法构造身份 SHALL 安全跳过缓存。 |
| REQ-011 | AUD-11 | WHEN 多 query 异步检索完成，workflow SHALL 从每个任务显式取得并合并该次 execution diagnostics，不读取其他请求状态。 |
| REQ-012 | AUD-12 | WHEN 异步纠正需要查询变换，系统 SHALL 避免在事件循环上执行阻塞模型调用，并保留失败时原 query 回退。 |
| REQ-013 | AUD-13 | WHILE Redis 正常可用，保存的会话 SHALL 出现在列表中；跨 Redis/SQLite 的同一会话 SHALL 合并、去重并保持准确分页。 |
| REQ-014 | AUD-14 | WHEN 部分 claim 不能评估，grounding SHALL 保留 None 语义、标记 degraded 并暴露未评估覆盖率，不隐瞒缺口。 |
| REQ-015 | AUD-15 | WHEN 模块级持久化路径被替换，默认构造器和 getter SHALL 在调用时使用替换后的路径。 |
| REQ-016 | AUD-16 | WHILE RAPTOR 被关闭，首次计划和纠正计划 SHALL 都不启用 RAPTOR。 |
| REQ-017 | AUD-17 | WHEN 同步并行检索执行给定 plan，各线程 SHALL 取得本请求 plan，sync/async 的 PPR 语义 SHALL 一致。 |
| REQ-018 | AUD-18 | WHEN 首次 BGE 加载并发，后续调用 SHALL 等待同一初始化结果，不把 loading 当 failed；失败 SHALL 保持安全降级。 |
| REQ-019 | AUD-19 | WHEN 上传已 failed 或处理超时，系统 SHALL 允许使用稳定身份安全重试，同时仍检查实际索引中的重复。 |
| REQ-020 | AUD-20 | WHEN 管理操作需要凭据，UI SHALL 提供仅内存中的凭据入口；非成功响应 SHALL 显示失败且不改变成功状态。 |
| REQ-021 | AUD-21 | WHEN 调用方显式设置 model_name，系统 SHALL 保留该选择；未指定时 SHALL 使用配置默认值。 |
| REQ-022 | AUD-22 | WHEN 检索经过 MCP 序列化往返，系统 SHALL 保留白名单中的证据 identity、相关性与 rerank provenance；未知分数 SHALL 仍为 None。 |
| REQ-023 | AUD-23 | WHEN 手动真实评测工作流执行，系统 SHALL 选择具备模型条件的 runner，检查 readiness 并取得显式可信 baseline；缺失前置 SHALL 清晰失败。 |
| REQ-024 | AUD-24 | WHEN pytest 捕获 ResourceWarning，配置 SHALL 真正使其失败，而非被通用 default 覆盖。 |
| REQ-025 | AUD-25 | WHEN 在当前兼容依赖范围内更新锁文件，生产和开发依赖审计 SHALL 通过，并保持构建和 Markdown 安全渲染回归通过。 |

## Acceptance

每项必须有永久 regression，涉及 API 的场景经过进程内 client，前端场景经过 Playwright 和截图。记录红 → 绿；最终运行单元/进程内 E2E/perf、构建、浏览器、依赖审计。真实模型、生产数据和远端 CI 未执行的部分如实说明，不代替 readiness 检查。门槛和 None 契约不得为得到绿色而削弱。
