# Requirements

## Scope

本阶段继续已确认的整体 PHM 评测，不更改关联组件源码。此前真实 Agent + 部分真实组件的 replay 结果保持原样。2026-09-12 再核查发现 Docker daemon 可用，DM 官方公开镜像可下载；缺少宿主机 Java 不再作为必须等待外部环境的充分条件。尝试在 RAG 自有目录和隔离容器中部署原版组件，只有实际成功证据才能关闭 live 缺口。

## EARS

- **REQ-001** WHEN 准备组件，THE SYSTEM SHALL 固定上游源码 SHA、镜像 digest 和下载 SHA，将构建、配置、数据库及算法运行资产全部放在 RAG 自有工作区，关联源码前后哈希一致。
- **REQ-002** WHEN 启动数据库及 Java 服务，THE SYSTEM SHALL 使用独占容器/网络/端口与新数据库，仅暴露 literal loopback 业务入口；不访问或修改现有实例，不使用 privileged，不打印凭据，不绕过软件许可或有效期。
- **REQ-003** WHEN 准备业务数据，THE SYSTEM SHALL 通过原版 Java HTTP 接口写入合成机型、设备、架次和 CSV，再实际读取并校验身份、时间、单位、行数与规范化数据 hash；外部数据源不可用不得冒充成功。
- **REQ-004** WHEN 业务工具请求算法依据，THE SYSTEM SHALL 使用本案真实 Java 读回数据执行原版算法的新推理，记录实例、源码版本/hash、输入 hash、执行前后状态、原始结果及完整行 ID 关联；读取旧 state 不能满足此项。
- **REQ-005** WHEN 执行整体 PHM 压力测试，THE SYSTEM SHALL 延续固定模型与原有长历史/权限/deadline/独立事实契约，真实调用 Web、OpenCode、Entity、Java/数据库、算法及 RAG，live 结果单列且任何必需链路不可用仍为 null。
- **REQ-006** WHEN 交付或停止，THE SYSTEM SHALL 提供可复现接入命令、单元与进程内 E2E 的红绿证据和真实链路原始记录，只清理经身份核验的自有资源，保留 replay 与 live 的真实边界。
