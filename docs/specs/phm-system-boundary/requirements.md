# Requirements

## Scope Amendment

2026-09-12 用户要求尽量只改 RAG，其他组件不是本团队开发范围；新增长上下文测试数据并评估整体 PHM 极限。此前单模型/RAG/短 OpenCode 结果保留为基线。PHM_frontend 已恢复最新 dev `e9e2ca6`，旧适配补丁仅归档到 RAG，后续实现、数据、测试全部进入 RAG。

## EARS

- **REQ-001** WHEN 适配最新 PHM Web，THE SYSTEM SHALL 在 RAG 内生成外置 Vite 配置并加载上游 Web 原配置，仅覆盖部署代理与绑定，不修改其他仓库源码。
- **REQ-002** WHEN 生成整体系统长数据，THE SYSTEM SHALL 产生可复现的设备、架次、时间序列、算法结果、版本化知识与会话历史，包含相似标识、无关记录、时间/单位边界和跨位置证据；真值保存在模型不可读目录。
- **REQ-003** WHEN 设定 8K/16K/32K/64K/96K/128K 历史梯度，THE SYSTEM SHALL 用固定 revision/tokenizer hash 实测输入大小，保留每个文件及提示 hash，区分数据规模、实际输入 token、模型已分配窗口和压缩后的有效历史。
- **REQ-004** WHEN 执行 PHM 闭环，THE SYSTEM SHALL 从实际 OpenCode session API 进入设备定位、数据查询、算法依据、RAG 检索、文件报告流程，并保存每轮真实工具事件、模型归属、token usage、compaction、最终字段/来源/证据链评分。
- **REQ-005** WHEN 实际服务不可用，THE SYSTEM SHALL 将整体 PHM live 验证标为 infrastructure_unavailable、score=null；接口契约回放明确标 synthetic_contract_replay，full_system_verified=false，不代替 live 结果。
- **REQ-006** WHEN 测量系统极限，THE SYSTEM SHALL 报告首个失败点（输入拒绝、截断、自动压缩、事实丢失、错误设备/版本、工具失败、超时或资源不足），并区分按需读取大文件与实际长历史入模。
- **REQ-007** WHEN 访问测试系统，THE SYSTEM SHALL 只使用显式配置的端点与自有合成数据，工具不得自由构造 URL/SQL/命令，禁止读取真值或其他工作区文件；外部 secret 不内联进报告/日志。
- **REQ-008** WHEN 交付，THE SYSTEM SHALL 提供数据生成器、固定最小 fixture、回归测试、真实 OpenCode 压力结果、live 就绪检查和完整 PHM 接入命令，记录未完成的外部前置条件。

## Evidence Boundary

当前机器有 RAG、OpenCode、PHM_entity，尚未验证达梦/IoTDB、Java 数据服务与指定算法实例。已向用户询问现有测试环境入口；独立进行数据、适配和回放压力工作，等待信息不会自动视为 live 环境可用。
