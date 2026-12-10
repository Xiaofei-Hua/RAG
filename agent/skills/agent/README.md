# Agent Skill

规划工具调用；默认绑定 MCP 工具，不可用时回退检索工具。模型未调用工具时执行有界检索提醒，
仍未调用则返回安全提示。满足条件且显式开启直接检索策略时，可复用意图结果跳过模型决策。

## 输入
- 用户消息列表
- 绑定的 MCP/检索工具及请求级意图、历史和记忆信息

## 输出
- AIMessage：包含 tool_calls（交给 ToolsSkill 分派）或安全终止提示

## 配置
| 参数 | 默认值 | 说明 |
|------|--------|------|
| max_retries | 2 | 最大重试次数 |
| retry_delay | 1.0 | 重试间隔(秒) |
| message_window | 10 | 发送给 LLM 的最近消息数 |

## Bounded Local Controls

合格本地9B/general控制调用限制为256 tokens并关闭隐藏思考；队列满/超时通过ModelBusyError终止本次请求，不参与表中的普通故障重试/默认评分。Rewrite的历史指代消解同样必须传播busy。相关性评估是检索控制，不是生成后逐句事实核验。配置与回滚见[本地生成指南](../../../docs/deployment/BOUNDED_LOCAL_RAG.md)。
