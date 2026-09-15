# Requirements

用户已授权Thinking、上下文与优化实验；承接phm-thinking-context REQ-003及backend-design §Frozen Protocol 5。只改RAG评测冷路径，不改生产配置或其他组件。

- REQ-001: WHEN 0.34后端P7仍有输出耗尽，实验 MUST 增加P13，且只将P7每次num_predict由4096改8192，保持提示、Thinking、采样、64K窗口、180秒全案预算与六次调用上限相同。
- REQ-002: WHEN 比较P13，实验 MUST 预先冻结seed1101三长度五题型15案，与新后端P7同题15案配对，保留所有失败/null，报告严格答案、工具、事实、输出耗尽、tokens、耗时及GPU采样；不将探索当留出。
- REQ-003: WHEN 运行新实验，系统 MUST 复用已校验本地权重，使用独立0.34服务和实际加载门禁，验证当前身份后清理，并保存代码/语料/二进制/模型SHA与独立评审。
