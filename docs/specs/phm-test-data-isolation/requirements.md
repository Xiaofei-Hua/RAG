# Requirements

## Scope

这是已授权 PHM 交付的最终测试修复。首轮后端 1398 passed，但独立字节检查发现 RAG 自有 parent_store.db 和 agent_memory.db 被测试写入；原工作区未改。表面需求是通过回归，本质需求是测试不能污染测评环境。模型矩阵已结束，原始模型结果不变。

- **REQ-001** WHEN 测试重定向模块级数据库路径，THE SYSTEM SHALL 在构造 MemoryStore / EscalationManager 时解析当前路径，显式传入路径的行为保持不变。
- **REQ-002** WHEN Markdown 小文档解析用例写入父文档，THE TEST SHALL 使用已有 tmp_data_dir fixture；不能写当前工作区 data。
- **REQ-003** WHEN 验证修复，THE SYSTEM SHALL 在临时 cwd 内复现默认参数绑定问题，并通过真实进程内反馈 HTTP 验证共享数据库路径，测试只进 tests。
- **REQ-004** WHEN 收尾，THE SYSTEM SHALL 保留第一轮字节变化事实与红绿日志，在全量复测前后比较运行数据库字节和逻辑快照，模型/provider 原始文件不得重评分或改写。
