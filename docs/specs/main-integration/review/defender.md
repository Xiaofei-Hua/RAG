# Defender review — main integration

评审日期为 2026-12-10。独立核验对象为 `docs/specs/main-integration/design.md` 及 `ad07591`、`14c6011`、`98526e9` 的实际代码。下方源码行号均按相应提交计算。

## Independent assessment

采用共享检索和统一发布路径、在模型调用处恢复本地限流的方案可行。保留以下适用条件能让两套优化同时生效。

- **Evidence** — `14c6011:core/retrieval/evidence.py:322-408` 在装入预算前筛选可见版本，子片段也要重新决定可见性。`14c6011:core/fast_mode.py:183-219,370-385` 允许一次必要的支持证据重排，随后复判并尝试比较直答。“一次准备”指生成与引用共用最终结果，允许保留这次无模型的重排。`ad07591:core/procedure_generation.py:92-147` 仅在重排概率有依据时剔除跨语言噪声，过程条款应来自同一份最终证据。
- **Publication** — `ad07591:core/segmented_generation.py:32-41,150-162` 仅让未改写、非比较的过程问题进入默认分段路径，其过程分支本来就先取得完整结果。可以先发进度，复用 `14c6011:agent/guardrails/manager.py:170-205` 的最终核验，再发正文。直接调用流式解析器的已核验前缀和中断行为仍由 `ad07591:tests/unit/test_segmented_generation.py:51-117` 保护。持久化须同时保留 `14c6011:api/routers/chat.py:623-645` 的可见来源和 `ad07591:tests/e2e/test_segmented_api.py:113-151` 的完成状态。
- **Admission and cost** — `14c6011:core/request_budget.py:207-273` 记录操作次数并约束异步等待，`ad07591:models/scheduled_chat_model.py:13-48` 提供单次传输的排队和释放。两层职责可并存。若保留 `14c6011:core/intent/classifier.py:199-206` 和 `agent/skills/generate/skill.py:410-415` 的通用异常处理，须先识别排队失败，避免降为普通分类或触发重试。排队时间、实际调用和逻辑操作分别统计。
- **Configuration** — `14c6011:core/rag_architecture.py:43-78,92-107` 和 `core/retrieval/comparison_plan.py:95-102` 分别核验原装配置和默认提示词。直接把主线三条本地提示词追加到共享分支 YAML 会使默认选路与比较直答同时失效。可将三条模板归入内置通用默认值，由 `14c6011:core/prompts/domain_profile.py:282-300` 合并，保留自定义配置退出优化的语义。自动模式尊重显式单项，强制 personal 模式按已验收组合固定，详见 `14c6011:tests/unit/test_fixed_rag_architecture.py:28-75`。只有符合 `ad07591:models/local_rag_policy.py:8-33` 的运行时才自动启用本地限额。显式序列化方言来自 `98526e9:models/llm_models.py:108-133`，与是否调度分开判定。

## Limits

本次为设计和源码核验。延迟与效果仍需由同机对照、交叉用例和测试矩阵验证。分别报告首个可见正文与完成耗时，首个状态事件不能代表首个可用答案。不同模型、不同缓存条件和小样本的 P95 不足以证明全局无回退。
