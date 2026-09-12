# Requirements

## Intent and Scope

表面需求是优化 RAG 部署、统一最新 Web 分支，并比较 16GB 显卡上的不同规模模型。本质需求是让 PHM 平台在同一张 RTX 5070 Ti 上可靠运行知识检索与 OpenCode 工具任务，能够复现模型选择依据、定位部署故障并回滚。

用户已确认完整实施范围，采用单用户、RAG 与 OpenCode 共用显卡。现有工作区不变；交付在 `/home/outsiderzz/Projects/PHM-integration/` 的隔离工作区。关联项目允许直接 clone。首次查证日期为 2026-09-12。

## Requirements

- **REQ-001** WHEN 建立集成工作区，THE SYSTEM SHALL 使用最新 Web 开发线 `PHMgogogo/PHM_frontend:dev`（`e9e2ca6c478a00f1104f5d1375abfb741d92fb05`），记录各组件 SHA，保留两个原有工作区；RAG 基线为包含 Web 契约修复的 `cfeb8c0c31b8ebb8448b99fb79b96b21169a697b`，不得虚构不存在的 Web 分支。
- **REQ-002** WHEN 部署 RAG 为 PHM 组件，THE SYSTEM SHALL 复用 frozen Python 依赖与已有后端入口，提供不安装第二套 Web UI 的操作路径、明确端口、就绪检查与回滚步骤。
- **REQ-003** WHEN Web 访问知识库、任务或 OpenCode，THE SYSTEM SHALL 分别转发到 RAG、PHM_entity、OpenCode，保留各自协议，避免所有请求落入 PHM 主业务 `/api`；服务目标由环境配置，不在业务代码嵌入机器地址。
- **REQ-004** WHEN OpenCode 使用知识库，THE SYSTEM SHALL 提供可实际运行的只读检索工具，通过现有 HTTP retrieval API 获取证据；内部 Python MCP registry 不得宣称是外部 MCP 传输。
- **REQ-005** WHEN 生成本机部署配置，THE SYSTEM SHALL 为 RAG 与 OpenCode 指向同一 Ollama 模型别名及显式上下文，提供单模型、单并发的显存策略，保留输出预算和检索模型余量，不覆盖既有配置或输出密钥。
- **REQ-006** WHEN 评测候选模型，THE SYSTEM SHALL 比较至少 4B、8/9B、14B 与 27B 边界，重点包含 Qwen3.5-9B，核查更新候选；分别记录官方能力、内存估算与本机实测，不混用证据。
- **REQ-007** WHEN 测量上下文，THE SYSTEM SHALL 覆盖 8K、16K、32K、64K，以及资源允许的 128K/256K；记录请求窗口、实际 prompt token、GPU/CPU 分配、峰值显存、prefill/decode 吞吐、延迟、截断与失败状态，保留输出空间。
- **REQ-008** WHEN 评测任务支撑能力，THE SYSTEM SHALL 覆盖工具选择与参数、连续调用及结果消费、中文证据问答、信息缺失拒答、长上下文多位置检索，以及实际 OpenCode 工具任务；自建测试不得宣称为 BFCL/SWE-bench 标准成绩。
- **REQ-009** IF 模型未下载、超时、OOM、响应格式不兼容或资源采样不可用，THEN THE SYSTEM SHALL 使用显式状态与 null 记录缺失指标，禁止把不可用计为能力 0 分；能力错误与基础设施错误分开统计。
- **REQ-010** WHEN 给出选型建议，THE SYSTEM SHALL 同时报告可加载窗口和通过任务测试的实用窗口，并列出共享 RAG 资源条件、样本量、模式、量化、服务版本、局限与备选，不以模型标称窗口等同本机可用窗口。
- **REQ-011** WHEN 交付，THE SYSTEM SHALL 提供来源完整的中文调研报告、原始 JSON 结果、可重复运行的脚本、部署配置与命令，完成单元、进程内 E2E、涉及 Web 的 Playwright，以及独立 critic/defender 评审归档。

## Exclusions

本期不重写算法管理或 Java 数据模块、不迁移现有向量数据、不把单机开发入口宣传为多租户生产部署，也不替换 PHM 的身份认证系统。真实 secret 缺失时不编造凭据；模型下载与测量允许持续运行，未完成项明确留在任务清单。
