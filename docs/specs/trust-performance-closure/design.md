# Design

## Baseline and Decisions

在现有工作区上修复，不覆盖前序未提交工作。变更前文件副本与 SHA256 清单保存在本机 `/tmp/rag-closure-baseline-20261022-*`，阶段 diff 相对该基线核验。用户已确认全部修复范围；沿用本地模型、现有存储与安全发布约束。

采用六个独立阶段，每阶段在 tasks 中留红绿证据，复杂逻辑按仓库行数上限进一步拆分。新增 API 字段向后兼容；语义修正与原件保留行为写入 CHANGELOG/API。阶段详细设计在实现前补充，独立评审发现同步追踪。

## Stage 1 — Verdict and Coverage Semantics

REQ-001/002/003：judge 的三个布尔消费点统一复用显式解析器，JSON true/false 与明确字符串允许，非法类型/模糊文本返回 None。保留 rationale；不把未知转为不相关。

声明切分兼顾中英文句号、数字小数和编号。在线检查不再用狭窄领域关键词排除普通事实，保守纳入非平凡陈述，明确社交语/空内容无事实时为未知或不适用，绝不把零次核验写为满分。沿用 GroundingResult 的 total/judged/unknown/coverage 与 GenerateSkill 的完整性检查；sync/async 一致。将旧 no-hard-claims=1 测试改为新契约，并加入矛盾事实、英文保留期、编号步骤 golden。扩展声明后的成本由 Stage 3 的有界核验闭合，期间不宣称性能验收完成。

context_precision 使用 AP = sum(累计相关数/k * relevant[k]) / 相关总数；完整已判断且全不相关才为 0；任一判定未知返回 None+覆盖原因。有 qrels 的确定性指标不变。

### Stage 1 Gate Decisions

- 回归补充：零声明变成 unknown/SANITIZE 后，仍须叠加已启用的安全免责声明。`OutputGuardrail.validate` 不能因已有同级或更严重 action 就跳过此文本变换；保留最高 action 和 PII。只修扩展矩阵已复现的该分支，不扩展未复现的其他 sanitizers。

- 零可核验声明统一为 faithfulness=None、total=judged=unknown=0、coverage=None、degraded=True、reason=no_verifiable_claims。旧 hard-claim 启发式保留用于自反思等已有消费者；在线核验和离线幻觉指标改用全部非平凡声明，避免扩大未复现的旁支变更。
- 立即加入每回答最多 16 条核验、异步并发最多 2 的保守上限（构造参数可测），超过部分计入 total/unknown。Stage 3 追加请求总预算及运行配置；Stage 1 不单独宣称完成性能优化。
- 结构化 supported/relevant 仅接受 bool 或明确真/假字符串；数字、容器、null、含糊字符串均为未知。自由文本仅允许明确判定词边界及说明，不接受诸如 unsupported/truthful/notable 的前缀误匹配。
- 新 EvalRunSummary.metric_semantics_version=2，读取无版本历史数据显式标记 1；compare_runs 拒绝跨版本比较。所有基线导入入口使用统一解码，不允许缺字段自动冒充新版本。

## Stage 2 — Evidence Sufficiency

REQ-004：子查询来源标签不能代表支持。为每个方面记录达到相关性下限的支持身份，选择与评估使用逐方面支持。过滤/父段展开/最终 token 裁剪后再次验证保留证据，任何必要方面丢失均进入 weak 或明确证据缺口回复。最终检查不调用额外 LLM。诊断仅保存方面的稳定摘要身份，不将原始查询片段泄漏到观测指标。shared_state 新增键若需要，由 retrieve 独占生产、generate 消费、请求边界重置。

## Stage 3 — Bounded Request Work

REQ-005：首先将 workflow 的明确非生成终态在 grade 边界短路，保留 generate 的安全终态回复。引入请求级、线程安全的工作预算与单调时钟 deadline，控制内部子查询/候选重试和在线声明核验；独立请求不共享计数，线程卸载保留 context。核验有最大声明数和并发上限，未核验部分记录 unknown，不伪造完整覆盖。取消/超时停止调度新任务，不能声称 Python 线程被强制杀死。

观测区分检索、生成、核验、首个已检查正文、总耗时和实际调用/候选工作量；不能把进度 SSE 当正文 TTFT。保留完整正文核验后发布；不对原始草稿做性能捷径。具体默认预算以现有超时和隔离真机分层结果确定，并记录可回滚配置。

## Stage 4 — Memory Execution

REQ-006：异步编排通过异步生命周期接口将同步 hook 按顺序卸载，仍传播 GuardrailBlockError、按既有 reducer 合并增量。长耗时 memory 编码不占事件循环。复用向量以内容摘要+嵌入模型身份绑定，更新/删除/模型变化失效；存储路径仍为模块级属性，所有测试临时重定向。空库不触发模型；不将 CORRECTION 重新混入 FACT。

## Stage 5 — Document Lifecycle and Citations

REQ-007/008/009：原件进入受控本地资产目录，文件身份来自服务端 document id 与内容摘要，禁止信任客户端路径。主索引计数必须等于待写片段数、failed=0 才发布成功；失败保留原件并回滚/隔离部分写入，恢复复用现有 document id，防重复索引。成功完成后再更新依赖索引；原件不可用的旧记录显式降级。重建扩展到已保存原件并保留现有 md 入口。

原文访问沿用 require_admin，不公开磁盘路径，默认附件下载，禁止将上传 HTML/SVG 作为同源可执行内容打开；PDF 页码定位使用可信来源链接。删除在派生清理成功后清理该文档资产，失败保持可重试身份。HTTP/SSE SourceDocument 增量字段携带 document id/hash、page、chunk id、revision、可用性，UI 按需鉴权取原件并呈现定位信息，旧来源依然可读。安全与 UI 具体接口在此阶段编码前复评。

## Stage 6 — Reproducible Acceptance

REQ-010/011：固定小型通用验收语料，覆盖普通/比较/无答案/长答案；明确标为受控验收而非人工业务盲测。工具支持外部人工标注数据。隔离真实模型与存储运行，记录工作区源码摘要（允许 dirty 但显式标识）、模型/语料身份、缓存状态、1/2/4 并发、首段正文/总时延和质量结果。不能在未跑或不可用时写成功；原始结果归档到本 spec 的 validation/ 目录，凭据不入产物。历史成绩不覆盖。

## Invariants and Failure Policy

None 不等于 0；状态仅通过 request context/shared_state reducer；技能实例不持有请求状态；检查后的最终正文是唯一发布与持久化版本。模型、解析、向量、评测依赖失败均返回可解释的未知/安全终态。过滤条件不放宽；judge 输入保留不可信数据定界。新持久化同时加入 tests/conftest.py 与 tests/e2e_ui/_fakes.py 的路径重定向。

## Test Matrix

| Stage | Unit / Golden | In-process E2E | UI / Real runtime |
|---|---|---|---|
| 1 | 布尔格式、矛盾事实/英文/步骤、未知/AP | chat 输出核验和元数据 | 无 UI 变更 |
| 2 | 强 A 弱 B、重复证据、最终裁剪丢方面 | Fast/Thinking/MCP 终态 | 无 UI 变更 |
| 3 | 并发预算隔离、deadline、核验上限、取消 | 请求终态与耗时语义 | 隔离 1/2/4 并发 |
| 4 | 0/50/500 记忆、缓存身份、Event 响应性 | 并发请求与 hook 异常 | 实际成本仅在模型可用时记录 |
| 5 | 批次部分失败/恢复/资产路径与删除 | 上传→检索/恢复→下载/删除 | Playwright 引用/失败态截图 |
| 6 | 报告身份/指标/失败状态 | 隔离 runner 契约 | 真机原始结果；不能替代人工盲测 |

## Rollback

逐阶段保留可独立审阅 diff；新增字段保持可选，旧客户端继续工作。原件资产与兼容数据库迁移不破坏旧记录，回滚应用仍保留可人工恢复原件。不得通过恢复零核验满分、忽略批次失败或提前发布草稿作为回滚方案。指标语义变化使旧 judge baseline 不可直接比较，需显式重建相同语义版本的基线。
