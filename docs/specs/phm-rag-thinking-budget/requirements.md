# Requirements

继承phm-thinking-context REQ-003/004/006和用户对温度、Thinking、预算优化的授权。九次真实RAG HTTP已证明T0/high/4096的一道正控问答出现上游200、4096推理耗尽、空答案与RAG502。仅用既有运行参数和记录器实验，不改业务代码或其他组件。

- REQ-001: WHEN 验证真实RAG优化，实验 MUST 在原0.24后端和相同9B模型、三份原HTTP请求下分别测试high/T1/4096、high/T0/8192、high/T1/8192，每条件三案共九案，事前冻结，不改既有none/high/default九案。
- REQ-002: WHEN 比较优化，报告 MUST 分开温度、输出预算及联合变化，保留全部HTTP错误、空答案、超时、未知usage和失败分母，不以HTTP200代替事实及来源正确。
- REQ-003: WHEN 执行，运行 MUST 有共享BGE-M3 GPU/CPU reranker当前驻留证明、单案180秒、实际供应端请求和完整采样，运行前后验证自有进程身份，生产默认与外部组件保持原状。
