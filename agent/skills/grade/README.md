# Grade Skill

评估检索文档与用户问题的相关性。

## 输入
- 用户问题（从 HumanMessage 提取）
- `shared_state.retrieval_evidence` 的结构化证据；未提供该列表时兼容从 ToolMessage 提取
- `shared_state.retrieval_diagnostics` 和改写次数/请求预算，用于终止判定

## 输出
- `next_action` 通常在相关时为 `generate`，不相关时为 `rewrite`。同范围补检无进展且按原问核验明确为否时，返回 `generate` 和 `early_stop=true`，保留 `is_relevant=false`。未知判词不会触发早停。
- metadata：包含相关性判定与降级信息；判定不可用时 `is_relevant=None`、`degraded=true`

Grade 是条件边，不写共享状态。检索终态、精确人工纠错以及次数/预算边界可直接路由到
Generate，由其生成回答或安全终止文案，不能把 `next_action="generate"` 单独理解为证据充分。

首次补检只有重排实测分上升且核验仍明确否定时，对符合属性核对资格、原问指明标题的请求再查一次本地发布清单。同名主文件唯一且全部已发布块都已取回才能省去下一轮改写。未知结果、同名歧义、读取失败或仍缺其他块时保留原流程。[实测与回退](../../../docs/specs/thinking-rewrite-support/validation.md)

当本请求的核验、改写都按轮次正常完成，改写有实际文本且已用完正的改写额度时，Grade 使用原有 `forced=true` 终点。默认两次改写后仍读取第三轮检索结果。没有新的相关性结论，不再发起无法改变路由的核验。重试占额、空改写、零额度或真实预算拒绝保留原有处理。[边界测试和实测](../../../docs/specs/thinking-budget-and-acceptance/validation.md)

## 配置
| 参数 | 默认值 | 说明 |
|------|--------|------|
| max_retries | 2 | 最大重试次数 |
| retry_delay | 1.0 | 重试间隔(秒) |

## Bounded Local Controls

合格本地9B/general控制调用限制为256 tokens并关闭隐藏思考；队列满/超时通过ModelBusyError终止本次请求，不参与表中的普通故障重试/默认评分。Rewrite的历史指代消解同样必须传播busy。相关性评估是检索控制，不是生成后逐句事实核验。配置与回滚见[本地生成指南](../../../docs/deployment/BOUNDED_LOCAL_RAG.md)。
