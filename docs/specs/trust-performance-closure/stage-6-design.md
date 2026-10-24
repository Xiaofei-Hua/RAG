# Stage 6 Detailed Design

## Scope

落实 REQ-010/011，并补齐 REQ-002 离线评测的完整覆盖语义。已有阶段代码在当前 dirty 工作区上验收；不把小型受控数据称为人工业务盲测，不推导与顶尖系统的未经测量排名。

## Metric Contract

- 离线 faithfulness、hallucination_score、context_recall 与已修复 context_precision 一致：仅完整判定时给整体数值，任何未判断声明均返回 None，并报告 total/judged/unknown/coverage。保留原公共 tuple 返回形态，在 rationale 写明覆盖，汇总从 None 排除时仍必须报告已评分分母。尚未发布的本次整体修复统一以 metric_semantics_version=2 交付，旧数据不补写成新版本。
- SSE 成功要求 HTTP 200、非空已检查正文、唯一正常 done、无 error，token 拼接与 done.full_response 一致。首个非空 token 才是 client_checked_body_ms；缺失为 None，不能以结束时间/0代替。进度/status不计正文；HTTP/中断失败单独列出，不进入成功延迟分位数。
- 保留每请求 answer/sources/answer_validation/retrieval diagnostics/request_cost 原始字段。模型操作计数来自 Stage 3，不将 cache hit 计作新的实际推理。server_ready 与客户端计时分列，不宣称已测浏览器绘制时间。
- 每个 mode/concurrency 预先固定 attempted/succeeded/failed/quality_evaluable/quality_pass/unknown 分母。失败和未判定样本不从全计划质量通过率中消失；同时给已判定子集通过率，不能相互替代。无成功样本时延迟分位数为 None。

## Isolation and Identity

- 配对检索 benchmark 增加 publication registry 和原件资产路径隔离，禁止污染已有生产记录；运行前后验证固定 corpus digest，保留 AB/BA 与 cold/warm 的既有报告。代码摘要须包含本次未提交的新文件，不能只 hash git diff。
- 新 acceptance runner 在全新临时工作目录内启动单独 loopback HTTP 服务；强制关闭浏览器 fakes，路径重定向涵盖 document/embedding/parent/graph/visual/RAPTOR、originals、session/checkpoint、memory/feedback/inference/eval/judge cache。使用独立 SQLite 会话后端，避免连接共享 Redis。模型沿用已安装本地真实模型，记录模型名/内容digest、embedding/reranker模型配置摘要和硬件信息，绝不导出凭据。
- runner 只导出限定 JSON 字段/自建验收语料的回答；内部库留在隔离目录，不删除或迁移用户数据。cleanup 仅关闭自己启动的进程及持有的连接，不停止共享 Ollama/其他服务。
- 启动子进程在任何业务 import 前禁用 dotenv 自动发现，强制 local embedding、loopback Ollama，禁止远程 API fallback。逐项核对生效落盘路径处于新建根目录，包括 LEGACY_MD_DIR、graph backup 和 judge cache；仅更换 cwd 不算隔离。
- 身份同时区分 configured 与 loaded：Ollama 保存实际内容 digest，embedding/reranker 保存已解析 revision 或权重摘要，并做运行前后核对。无法确认的身份标为 unknown，不宣称配对可比。源码摘要覆盖未跟踪业务源码。cold 仅指新 HTTP 进程/应用缓存冷，不能声称共享 Ollama/GPU 模型冷；共享推理服务外部负载不可观测时明确注明。

## Measurements

- 检索质量：已有 builtin_general 固定语料+qrels，AB/BA各隔离进程，至少3 repeats；记录 recall、MRR、nDCG 和 precision@k 的 qrels 上限，缓存预热结果不能替代完整回答耗时。
- 端到端：固定可读验收集至少含普通事实、双方面比较、语料无答案、较长多声明回答；每例有确定来源与关键词/拒答规则。Fast/Thinking 分别运行并发1/2/4；初次冷状态与后续 warm 状态明确标记；同批使用不同 session，以免会话锁替代服务并发。样本量、失败率、规则通过率与 p50/p95 全部报告，不能用少数样本的 p95 宣称生产容量。
- 记忆：真实 embedding 下 0/50/500 条，冷/暖查询记录延迟与 embed_documents/embed_query 数量，证明热缓存复用。只测当前实现的受控成本，不伪造历史全链路对照。
- 功能门禁必须满足：预算不会越界、不可用!=0、缺方面不强答、失败摄入不可见、原件/引用闭合。真实模型输出若不满足受控质量规则则保留失败证据、分析并修复可复现实现原因；模型不确定性与人工标注不足单独说明。

## Verification and Review

先对缺失判定、SSE error后done/空token/截断、隔离目录拒绝复用/摘要包含未跟踪源码写红测试。单位/进程内E2E/性能全矩阵与完整Playwright和正式模型计时窗口互斥；只在失败或新改动时定向重跑。若计时期间出现已知其他负载，报告 contended，不充当安静基线。关键UI交互截图已归档。critic/defender独立复评代码与报告，不把没有实测的指标列为达标。

已有用户未提交改动不自动纳入提交；评审表区分“实现验证接受”与要求修复commit的合并closed状态，未产生commit时不伪填修复SHA。阶段交付给出可审阅文件和验证记录，保留该版本管理事实。

## Rollback

测量工具只追加，回滚不触碰生产数据。离线评分回滚不能恢复部分核验的满分语义；若模型/服务不可用，报告失败/未知且保留原始日志，不伪造性能数字。

## Real-run Concurrency Repair

2026-10-22 首次真实 HTTP 验收在两份文档并发入库时，六个隔离服务均在 BGE-M3 首次 encode 后退出；内核记录 `libcuda.so.1.1` SIGSEGV。配对检索及单线程记忆测量正常。已安装 FlagEmbedding 的 `encode_single_device` 每次调用执行共享 `self.model.to(device)`，仅序列化构造不能保护首次设备迁移和并发编码。

在 REQ-005/006/007 范围内，对同一 BGE-M3 适配器的 FlagModel encode 增加实例级互斥，覆盖 hybrid batch、query representation 和 ColBERT document 三个入口；不更改向量内容、检索策略或异常降级。独立 AutoModel late chunking 保留已有信号量。互斥等待在线程工作区内，沿用请求预算对等待方的超时处理；不在事件循环上新增阻塞。代价是同一模型不再并发前向，后续真实并发测量反映此成本。

复评补充：复用 `sync_budget_lock`，锁等待受剩余请求时间约束，取得锁后再次检查请求状态；已停止/关闭的排队请求不得再启动 GPU 编码。无请求预算的摄入仍正常串行，异常释放锁。回归覆盖 A 持锁、B 排队后预算关闭、释放 A 后 B 不编码且 C 可继续。

先用双线程共享状态模型覆盖三条入口之间的重入红测试与异常释放，再实现并重跑真实 HTTP 并发摄入和问答。原始失败保留为 unknown；工具补存服务退出码，不能将未发送的请求计为已测延迟。该修复改变源码身份，正式配对基线在最终代码上重新生成。

## Real-run Facet and Probe Repair

修复并发后的 v2 smoke 已完成真实并发摄入、原件哈希恢复与四次正常 SSE。比较例被错误拒答：planner 将“比较晨星泵和暮云泵的额定压力，并分别给出数值。”拆成三个方面，第三项是表达要求而不是证据要求。仅在已有至少两个非空实质方面时，移除完整匹配限定表达句式的尾项（如“并分别给出数值”）；仍保留“并给出工作温度”“并分别给出数值误差”等包含额外事实要求的尾项，不降低逐方面支持门槛。加入 planner golden 及共享 workflow 受控比较正反例；真实语料保持原问句不改题。

同轮身份探针被已注册的 SPA catch-all 截获返回 HTML，测量被正确判为不可比较。隔离 runtime 将仅验收用探针显式置于 catch-all 之前，并在有 SPA 的进程内 HTTP 测试中断言 JSON 响应；不修改生产应用路由或放宽未知身份门禁。

## Real-run Grade Format Repair

v3 完整 48 次 SSE 均完成，但 Thinking 24 次仅 16 次通过受控规则、8 次因预算拒绝保持未知。独立源码复核发现 general 默认 grade 提示要求裸 yes/no，而调用方使用 `json_mode`；该模式不自动向提示注入字段结构。计时结束后的隔离诊断，用同一语料和结果来源重建上下文，八参数题得到原始 `{"相关?":"yes"}`，经 `Grade(extra="ignore")` 变成两个 None，再被判成 False。该诊断证明字段丢失缺陷，不冒充抓取了 v3 当时未记录的原始响应。

REQ-001/005/010 最小修复：

- general 的两个 grade 提示明确唯一 JSON 字段 `binary_score` 和 yes/no 值，说明显式缺失信息仍与问题相关；领域自定义提示继续由 profile 覆盖。增加渲染 golden，重算并记录提示签名，启动聚合签名加入 grade system/human。
- GradeSkill 解析结果改为 `bool | None`：只识别既有已知字段与完整判定值；字段缺失、非法类型、矛盾字段或不确定文本保持 None，不靠全文 yes 子串。原 `Grade.is_relevant` 的兼容便捷属性不用于热路径解析。
- JSON 模式直接保留原对象交给三态解析，不先经 `Grade(extra="ignore")` 丢弃 `score/relevant/relevance` 等兼容字段；使用安装版 `with_structured_output(method="json_mode")` 的 `JsonOutputParser`。真实解析链的同步/异步回归覆盖兼容字段冲突和合法单字段；保留公开 Grade 模型及属性兼容。
- 未知结果返回 PARTIAL、`is_relevant=None`、`degraded=true`；按既有有限 rewrite 路由降级，不放宽到自动支持。provider 反复异常也返回 None，不伪造 True。现有 metrics hook 对 None 不记录 0/1，新增永久断言。预算终态及最终证据/输出检查保持原边界，不新增 shared_state 键。
- 先有 prompt/错键/矛盾/异常 sync-async/指标未知红测试，再实现。补进程内 API 回归，真实诊断保留规范 JSON 正判和真正无关负判；最后重新跑完整固定 48 请求、记忆、配对基线和最终矩阵，不更改问题、质量规则或预算来获得通过。

`GradeSkill._parse_relevance` 和结果 metadata 的未知值由 False/故障兜底 True 改为 None；在 CHANGELOG 标注该兼容影响。回滚不得恢复未知为确定判定，必要时继续保守路由和显式降级。
