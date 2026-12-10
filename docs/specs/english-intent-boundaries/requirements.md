# Requirements

## Scope

表面需求是公开 benchmark 的英文题进入正确路由；本质需求是普通英文单词不能被误识别为问候。真实开发集 `Which contest...`、`...Chicago...` 已出现无 intent 模型调用的 general_chat，原因是 `hi in text`。用户已授权按顺序完成核心问题修复，此项作为实际评测发现的独立最小修复，不与批量核验实验合并解释。

- REQ-001: WHEN 英文问候关键词仅出现在更长单词内部 THEN keyword classifier SHALL 返回未确定，继续现有模型分类。
- REQ-002: WHEN 输入包含独立问候词或既有中文问候 THEN classifier SHALL 保留已支持的问候快捷路由。
- REQ-003: WHEN 修复接受验收 THEN 交付 SHALL 提供公开题真实前后路由记录及单元/JSON/SSE 回归，不把此收益归于批量核验。

不扩展混合问候与实质问题的全局意图策略，不修改领域关键词、模型 prompt、REST API 或安全边界。
