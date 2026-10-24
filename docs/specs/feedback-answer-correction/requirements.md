# Requirements

## Intent and Scope

表面需求是在回答下提交正确答案；本质需求是让已确认的人工知识可追溯地影响后续同范围提问。用户于 2026-10-15 确认推荐方案：管理员立即生效、普通提交待审核、跨会话且按领域/知识范围隔离、精确匹配的已审核纠错可以独立支撑答案。当前分支保留已有未提交改动，本功能不提交无关改动。

## EARS Requirements

- REQ-001: WHEN 用户纠错一条回答，系统 SHALL 保存原问题、适用问题、原答案、正确答案、说明、依据、领域、过滤范围、适用版本和消息关联；不依赖评测抽样记录存在。
- REQ-002: WHEN 普通用户提交纠错，系统 SHALL 保存为 pending；WHEN 经现有 require_admin 鉴权的管理员提交或审核，系统 SHALL 发布 active；非法管理凭据 SHALL 被拒绝。
- REQ-003: WHEN 已点赞或点踩的回答被纠错，系统 SHALL 仍允许纠错；WHEN 重试相同提交，系统 SHALL 返回同一记录而非重复发布。
- REQ-004: WHEN 后续问题进入检索，系统 SHALL 只选择当前领域、相同知识过滤范围、适用版本匹配的 active 示例；最多三条且总计不超过 1200 tokens。
- REQ-005: WHEN 问题精确匹配已审核纠错且知识库无证据，系统 SHALL 允许以显式人工来源生成；WHEN 仅语义相似，系统 SHALL 不借此解除无证据/冲突终态。
- REQ-006: WHEN 人工纠错与文档证据可能矛盾，系统 SHALL 显示冲突提示并保留两类来源，不静默覆盖知识库结论；结构化版本冲突 SHALL 保持 conflict。
- REQ-007: WHEN 使用纠错，Thinking、Fast、同步、异步和流式路径 SHALL 使用相同选择契约，且继续经过输出护栏；纠错 SHALL 不产生伪造满分或冒充文档来源。
- REQ-008: WHEN 管理员编辑、停用或审核纠错，系统 SHALL 记录版本历史并立即影响后续请求；并发修改 SHALL 使用版本检查避免覆盖。
- REQ-009: IF 纠错存储或匹配失败，系统 SHALL 标注 degraded 且相关分数保持 None，继续原有安全 RAG 路径；写入失败 SHALL 明确报错，不显示已生效。
- REQ-010: WHEN 前端提交或管理纠错，系统 SHALL 展示 pending/active/disabled、错误与来源信息，且凭据不写入持久化浏览器存储。
- REQ-011: WHEN 人工内容被保存或注入，系统 SHALL 对 PII 脱敏、限制长度，并把纠错作为不可信数据定界；普通调用 SHALL 无法指定 active 或跨领域发布。
- REQ-012: WHEN 功能交付，系统 SHALL 提供单元、进程内 E2E、Playwright、prompt golden、故障/并发回归及可重复执行的验证记录。

## Non-goals

本期不微调模型、不自动修改源文档、不自动将普通反馈发布到 golden 数据集、不建立新的用户/租户鉴权系统。按现有管理员凭据管理权限。
