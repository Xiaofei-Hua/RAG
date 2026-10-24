# Stage 2 Detailed Design

## Scope

落实 REQ-004：纠正“某方面召回过文档即覆盖”的判断，并保证生成只使用实际保留的证据。沿用已授权的修复范围；不增加模型判定调用或新检索通道。

## Evidence Contract

- 新内部模块 `core/retrieval/coverage.py` 维护方面标识和纯函数检查。方面标识为“严格 FilterScope.fingerprint + 规范化方面文本”的 SHA256 截断值。RetrievalPlan 增加 scope_fingerprint，由 workflow 解析真实 filter 后写入并随 retry 保留；公开诊断使用标识，不把整段问题复制进元数据。同方面同 scope 可合并；不同工具过滤范围绝不共用支持，kept-set 丢失某 scope 全部证据必须 weak。
- 每次 facet recall 由 workflow 新建 `facet_support` 记录：`facet_id`、`score`（现有 rerank_probability / grade_score / 显式 rerank_applied 的 raw logit 转换；无分数为 None）、`content`（被评分片段的精确文本）。先清除缓存文档上的旧方面记录，只标本次召回方面。不凭 matched_facets 标签授予支持。
- 支持记录只有在 score≥0.35、content 非空且完整出现在当前证据正文中才有效。超过现有 wire 文本上限 4000 字符的 witness 不截短冒充原评分对象，记未知。该阈值是现有工程策略，不宣称已校准概率。
- `plan.to_metadata()` 增加 `facet_ids`。`evaluate_evidence` 要求所有方面至少有一个有效支持记录；任意缺失为 weak，分数未知增加 degraded，不能由其他方面的高分补足。
- `matched_facets` 保留为内部召回来源兼容标签。selector 在存在支持记录时优先有足够支持的片段；facet 文档按 child 身份去重，避免尚未展开 parent 时丢掉不同方面的孩子。普通无方面选择维持原父段去重规则。
- 同一 child 被本轮多个方面召回时，先按 child 身份且正文相同合并支持记录，再选择；同 facet + witness 去重并取已知最大本轮分数。相同 ID 但正文不同不可混合。合并发生在 workflow 创建本轮记录之后，不接受缓存里的旧记录。

## Transformation and Finalization

- parent_store 展开父段时合并对应孩子的支持记录；最终检查逐条确认 witness 仍在父段正文里。父段缺失或 token 超限退回 child_evidence 后，只承认这个孩子正文仍包含的 witness。不同 child 不得仅因相同 parent_id 自动互相支持。
- `recheck_coverage(documents, diagnostics)` 返回新诊断，保留 conflict/weak/empty 等既有终态，绝不将先前失败恢复成 accept。没有 facet 的请求原样兼容；facet_count>0 却缺 facet_ids 的历史或畸形诊断降级 weak。
- retrieve 是 `retrieval_diagnostics` 的唯一常规写者，在父段展开、注入、评分和过滤完成后，以及多工具结果合并后，调用纯函数重检。多工具合并合并 required facet IDs，不能只保留第一个调用的要求。
- generate 在 normalize/prepare_evidence 的 token kept-set 上重检。独立新键 `generation_coverage` 由 generate 唯一写入，每次生成及新请求重置；只保存 required/supported/missing/unknown 与 should_generate/state/degraded，不改变 retrieval 原始诊断。不足则返回已有安全终态提示，不调用生成模型。
- Fast 的 sync/async/SSE 在 prepare_evidence 后执行相同检查，返回实际 kept-set 的 sources 和一致终态；MCP 默认共享 workflow 的检查，元数据白名单允许 facet_support 以支持后续 kept-set 检查。
- 安全提示不把方面哈希展示为可读缺口；无法给出原文方面时只说明资料不足。完整输出检查后发布正文的约束保持。

## Failure and Rollback

支持分数缺失、记录畸形、裁剪或父段不含 witness 均为未知/不足；保留安全终态，不抛出热路径异常。支持记录限制为现有 64 项 wire 上限，不增加持久化。旧记录不会自动获得新支持。沿用 workflow 既有回滚开关；回滚路径不声称具备新方面覆盖保证。

## Test Matrix

- 单元红绿：强 A + 弱/未知 B 不得 accept；全部强才 accept；同步/异步 workflow 一致；缓存旧标签不能回流；同父段不同孩子、父段缺失、仅一个 child fallback、删除 B、token 丢 B、跨工具方面并集；纯 legacy 单方面不受影响。
- 进程内 E2E：真实图与 Fast JSON/SSE 的低 B/kept-set 缺 B 不调用生成，历史保存同一安全终态；必要处 fake 模型、存储与 tokenizer，无 Ollama/Milvus。
- Golden：覆盖诊断 required/supported/missing/unknown 和终态快照。无前端改动，Playwright 留至 Stage 5。

## Invariants and Security

记录是检索过程的来源证据，不是文档作者可自报的权限或事实。workflow 覆盖旧标记，消费端校验类型/数值/正文一致性；生成仍把文本当不可信材料。没有新文件、网络或鉴权接口。新 shared_state 键按整键替换，无单例请求状态。
