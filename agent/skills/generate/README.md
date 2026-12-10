# Generate Skill

生成只读取本轮预算内的最终证据。Fast 和 Thinking 共享本地策略。[部署与回退](../../../docs/deployment/BOUNDED_LOCAL_RAG.md)及[合并验证](../../../docs/specs/main-integration/validation.md)记录适用范围。

## Bounded generation

在合格的本地 Qwen3.5:9b 通用配置中，控制调用最多 256 token，最终作答最多 2,048 token，使用一次结构化生成。每段原文各占一个引用编号，即使文件名相同也保留位置。模型繁忙、截断或核验失败时不追加生成。跨节点以 `generation_outcome` 或 `model_queue_outcome` 传递完成状态，无法核验时保留未知分。

`LOCAL_RAG_SEGMENTED=true` 默认只让未改写、非比较的合格中文流程题进行原文条款分类。条款分类和单段选择温度为 0，常规结构化生成为 0.7。保留所问规则、步骤、记录与适用条件。正常结束后才发布核验过的正文，进度事件不含模型草稿。关闭该开关后仍使用完整的有界生成。

`LOCAL_RAG_SINGLE_PASSAGE=true` 时，个人自适应合成与本地有界配置同时生效才可选择原句。原有单句分支要求至少 0.9 的独立重排概率。Thinking 首轮另对同对象、同单位且尾词相同的不同限定属性核对语义，要求独立分已知、单路检索、原文完整、无改写或降级。若展开父段，只有父子段内容、来源、版本和重排实测值一致才进入属性核对。两条分支都只用一次生成。判否时保留缺项原因和未知置信度，判词与草稿不直接发布。关闭本项不改变流程分类。[回归和适用边界](../../../docs/specs/thinking-attribute-support/validation.md)

补检后，若各轮原问不变、只使用检索工具、最终原件完整且符合上述属性条件，仍用一次 `GroundedAnswer`，温度为 0，最多 256 token。将依据限定为原件首句，拒绝额外条件、错引、无效判词和未正常结束的响应。仅发布原句或带引文的缺项说明。早停关闭或已改写两次时仍可核对。[实验与限制](../../../docs/specs/thinking-rewrite-support/validation.md)

## Inputs
- 通常从 HumanMessage 提取问题。Thinking 确认可比补检无进展时使用脱敏原问，保留用户限定的主体和条件。
- `shared_state.retrieval_evidence` / `tool_evidence`：检索与工具的结构化证据，由 Generate 按 token 预算选择
- 未提供结构化证据时，兼容从消息提取上下文；历史和记忆按现有策略注入

## Outputs
- AIMessage：包含候选答案和可选的 reasoning；经 harness 必经输出检查后对外发布
- `shared_state.generation_evidence`：实际用于生成的证据集合；拒答/终止路径清空
- grounding、来源与置信度元数据；不可用信号不当作 0 分

## Standard generation settings
| 参数 | 默认值 | 说明 |
|------|--------|------|
| max_retries | 2 | 最大重试次数 |
| retry_delay | 1.0 | 重试间隔(秒) |
| max_context_length | 2500 | 兼容消息路径的字符截断上限（关闭 token 预算时使用） |
| max_context_tokens | 2048 | 上下文 token 预算；设为 0 时，兼容消息路径使用字符上限 |
| max_generation_tokens | 6144 | 生成输出预算，受模型与请求预算约束 |
| min_relevance_threshold | 0.3 | 最大重排概率的分流阈值；信号可用且低于阈值时，结合意图决定拒答或通用回答 |

默认值以 `GenerateSkillConfig` 为准；`config.yaml` 只列出部分配置。
