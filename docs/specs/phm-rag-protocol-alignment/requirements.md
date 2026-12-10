# Requirements

## Intent and Scope

表面需求是提高16GB下Thinking、工具调用与RAG的可交付能力；本质需求是先确保提示与供应端协议真正表达应用意图，才能评价模型能力。用户已授权根据调研和测试优化RAG；仅修改本仓库，保持其他PHM组件原版。此前九案和原生实验完整保留，不事后重算。

- REQ-001: WHEN general profile相关性判断采用json_mode时，系统SHALL明确要求JSON对象及binary_score字段，其值仅yes或no；未知字段和空对象SHALL保持既有保守处理，异常SHALL保持各分支现有降级行为。
- REQ-002: WHEN显式选择Ollama兼容接口时，RAG的LangChain模型工厂SHALL把最终有效输出预算序列化为该供应端支持的max_tokens；未选择时SHALL保持原OpenAI序列化行为。
- REQ-003: WHEN用户配置或调用覆盖输出预算时，两个模型工厂的同步、异步、工具和结构化输出请求SHALL保留预算数值、Thinking选项、消息和工具契约，只规范化预算字段。
- REQ-004: WHEN交付协议修正时，系统SHALL提供永久单元、进程内HTTP E2E与prompt golden红绿证据，并在原九案完成及独立传输正负控后开展新的真实对照；新对照SHALL独立登记，不替代原失败。
- REQ-005: WHEN发布本修正时，文档SHALL区分应用请求预算、实际后端预算、上下文窗口、Thinking输出消耗和整体HTTP期限，SHALL重算相关prompt签名并记录影响。

不在本最小修复中改变模型权重、全局Thinking默认、Grade解析器、重试/纠正上限、检索策略、外部PHM组件或最终留出门槛。GenerateSkill独立max_generation_tokens配置不在此工厂字段修复范围，测试必须说明实际调用路径。
