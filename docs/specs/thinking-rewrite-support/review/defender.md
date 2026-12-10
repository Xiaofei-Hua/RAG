# Defender review

2026-12-10 独立复核 [critic](critic.md) 与 v2。三项 High 均接受，修订后可进入实现，须验证后关闭。

| ID | Severity | Decision | Design |
|---|---|---|---|
| F-01 | High | accepted | v2 §Review decisions 1 |
| F-02 | High | accepted | v2 §Review decisions 3 |
| F-03 | High | accepted | v2 §Review decisions 2 |

## F-01

`agent/skills/retrieve/progress.py:66–94,119–128` 只能看见相邻命中。再次检索可命中同一文件另一块。`documents/document_registry.py:255–275` 只核对精确文件名。误拒成本高，收紧停止条件在范围内。采用具名主名唯一、全篇及版本同一视图核对，限明确否定后的候选，异步移出事件循环。无标题、不同扩展名冲突或不可用继续原路。验证必须使用上升分，否则旧停滞逻辑会掩盖结果。

## F-02

`core/local_rag_generation.py:28–46,67–69` 接受附加条件及未明确正常结束的响应。完整结构可承载无依据事实。专项提示和解码只增加本地工作，要求单条精确首句、空条件、明确结论、每段来源为 1 且正常结束。仅发布有效原文或缺项说明，不再调用模型。必须实测同义问法与未见属性。

## F-03

`agent/skills/retrieve/progress.py:106–113` 在触顶或关闭开关时没有进展标记，`agent/mcp/tool_calls.py:121–126` 只取最近批次，`agent/skills/retrieve/skill.py:775` 成功工具回复没有名称。完整轨迹检查开销与本轮次数成正比。逐轮核对原问、纯检索调用、成功回复和对应 ID，允许无名称，拒绝真实历史与混用。早停独立验证实际查询和转换信息。保留改写计数及原有完整生成协议。
