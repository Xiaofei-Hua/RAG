# RAG Project Audit and Research Comparison

> Remediation update (2026-10-03): 用户已授权并完成 25 项代码修复及新增复核边界，1371 后端 / 25 浏览器测试通过。最新状态、覆盖率限制和未提交说明见 [修复验证](../../specs/audit-remediation-20261003/validation.md) 与 [修复追踪](../../specs/audit-remediation-20261003/review/tracking.md)。下文保留修复前的审计证据与当时状态。

本报告审查当前工作树的功能正确性、安全边界、检索与生成链路、会话和文档持久化、前端、评测、测试及部署配置。结论是：项目已经具备共享检索工作流、混合召回、重排序、纠正重试、证据契约和回滚开关，但多个组件连接处仍存在可复现缺陷。优先修复数据一致性、证据传递、异步状态和评测可信度，再决定是否增加新的检索方法。

审计日期为 2026-10-03，研究资料核查截至当日。基线为 `cfeb8c0` 加审计开始时已有的未提交改动；本次没有修改业务代码、依赖锁、既有测试或部署配置，也没有提交或推送。新增的文件仅用于保存审计证据。修复方案须经用户确认，再按仓库要求进入 requirements → design → tasks、独立设计评审与红绿测试流程。

## Scope and Evidence

对当前工作树建立了包含 588 个版本控制及未忽略文件的隔离副本，其中 Python 文件 282 个。副本排除了真实环境文件和运行数据库，复用了既有虚拟环境与前端依赖。审查覆盖 `agent/`、`core/`、`api/`、`documents/`、`models/`、`web/src/`、`scripts/`、测试与工作流；重点手工追踪跨模块边界，而非声称逐行形式化证明了全部代码。

Critic 和 Defender 在独立上下文中并行审查。高优先级候选使用真实项目逻辑与假模型、假网络或内存存储复现，再由另一审查者核验。这里的“已复现”表示在明确输入和故障条件下观察到了错误行为，不表示已经攻击或修改真实服务。审计详情见 [Critic](critic.md)、[Defender](defender.md) 和 [Tracking](tracking.md)。

没有执行真实模型质量基准、生产数据库操作、真实 SSRF 请求、GPU/OCR 压测或生产部署。六项真实后端标记用例未执行，Nginx `/rag` 前缀浏览器用例未执行。实际部署拓扑、真实语料规模及多用户权限需求仍需在实施阶段确认。本报告不能保证不存在其他缺陷。

## Findings Requiring Priority

本报告合并为 25 项问题与门禁缺口：1 Critical、18 High、6 Medium。不是 25 个已证明可远程利用的漏洞；其中包含受控复现的正确性缺陷、静态工作流前置缺口和实际依赖审计失败。Defender 的 26 项中，DEF-21/22 在本报告合并为 AUD-08。以下编号在本轮审计内固定，修复状态均为 `open`。严重性与修复顺序分开：例如 SSRF 按仓库安全基线属于 Critical，但存在明确的开关和调用前提。

| ID | Severity | Finding | Trigger and evidence | Location |
| --- | --- | --- | --- | --- |
| AUD-01 | Critical | 外部 HTTP 工具的实际连接地址检查可被跳过 | 开启外部 API 工具，预检 DNS 返回公网地址，而实际连接落到内网；HTTP/1.0 或关闭连接的响应使 `conn.sock` 变成 `None`。假 socket 复现返回内网标记，且未执行 peer 检查。工具默认关闭，不能表述为默认匿名网络入口 | `agent/mcp/tools_registry.py:407-427` |
| AUD-02 | High | 文档删除失败仍报告成功，并删除注册表定位信息 | Milvus 删除抛错后 API 继续删除 registry，返回 `success`；会出现列表中已删除、向量库仍有数据、难以再次定位清理的情况 | `api/routers/documents.py:726-763` |
| AUD-03 | High | Redis 会话删除失败仍返回成功 | 假 Redis 删除失败，`clear_session=True`，恢复读取仍有两条消息；上层 API 也未正确处理删除结果 | `core/memory/redis_memory.py:379-398` |
| AUD-04 | High | 切换会话后旧流覆盖新会话回答 | 旧请求开始后调用 `loadHistory`，随后旧流的 done 到达；当前 session 仍是新会话，但新会话回答变成旧会话文本 | `web/src/stores/chat.ts:163,277-281,306-320` |
| AUD-05 | High | 高相关证据展开为父文档后超预算，误报知识库为空 | 一个高分命中展开成约 3500 个汉字的父段，估算 2334 tokens，超过 2048 的证据预算；真实 retrieve → generate 探针得到 retrieved=1、kept=0、model_calls=0，并返回“暂无相关文档” | `agent/skills/retrieve/skill.py:654-672`；`core/retrieval/evidence.py:260-265`；`agent/skills/generate/skill.py:170-182` |
| AUD-06 | High | 模型可选的非检索工具没有正确执行路径 | 默认工具集中有 calculator 等工具，但所有 tool calls 都进入 RetrieveSkill；模型请求 calculator 时 calculator_calls=0，实际发起文本检索 | `agent/harness/orchestrator.py:395-407`；`agent/skills/retrieve/skill.py:737-753` |
| AUD-07 | High | 评测把拼接后的 ToolMessage 当成单条证据 | 两个真实格式化 chunk 被提取成一个 context、一个 source，hash 与两个原始 chunk 均不相等；还忽略生成实际保留的 `generation_evidence`，把预算丢弃的内容交给 judge | `agent/eval/runner.py:144-162` |
| AUD-08 | High | 评测门禁可以在执行失败或指标失踪后通过 | 两个成功用例变成一个成功和一个 error，均分仍为 0.8，比较结果 PASS；faithfulness 从 0.95 变为 None 仍 PASS；无 baseline 且所有用例失败时 CLI 返回 0 | `agent/eval/runner.py:297-306`；`agent/eval/history.py:229-285`；`scripts/run_eval.py:120-149` |
| AUD-09 | High | 热缓存命中返回共享可变对象 | 第一次缓存命中后修改返回 Document，下一次命中读到修改内容。现有回归只测试修改冷调用结果，漏掉 warm-hit → mutation → warm-hit | `core/retrieval/hybrid_retriever.py:683-691` |
| AUD-10 | High | 结果缓存缺少 collection 与 embedding 身份隔离 | 两个 collection 的同配置 retriever 查询相同文本，A 预热后 B 返回 A 文档，且 B 后端未被调用；这是多实例或重新配置时的边界缺陷，不等同于已证明默认跨租户泄露 | `core/retrieval/hybrid_retriever.py:659-680` |
| AUD-11 | High | 异步检索的执行诊断从子任务丢失 | Hybrid 在 gather 子 Task 设置 ContextVar，workflow 在父 Task 读取；真实 `aretrieve` 返回 accept，但通道状态为 `{}`、检索身份为 None，降级诊断也可能不准确 | `core/retrieval/workflow.py:359-377,531-554` |
| AUD-12 | High | 异步查询变换执行同步模型调用 | async workflow 直接调用同步 `_transformed_queries`；multi-query 最终调用 `llm.invoke`。探针确认变换运行在事件循环内；弱证据触发重试时可拖住同一 worker 的其他请求 | `core/retrieval/workflow.py:359,475-491`；`core/retrieval/query_transform.py:93` |
| AUD-13 | High | Redis 正常保存的会话不会出现在列表 | 成功保存更新 Redis registry，但 `list_sessions` 只读 SQLite。探针得到 persisted=True、history_count=2、listing=([],0) | `core/memory/redis_memory.py:212-213,249-260,371-377` |
| AUD-14 | High | 部分 grounding 判定缺失却被标为完全正常 | 两条硬事实中一条 supported、一条 judge 返回 None；同步与异步均得到 faithfulness=1.0、total=1、degraded=False。问题是隐藏了未评估覆盖率，而不是应把 None 算成 0 | `agent/guardrails/grounding_guardrail.py:145-160,214-236` |
| AUD-15 | High | 持久化路径 monkeypatch 没有真正隔离全部存储 | MemoryStore、EscalationManager 构造函数在定义时捕获默认路径；测试只改模块属性，getter 仍连接原默认路径。用完全替换的 sqlite connect 捕获参数，未连接真实数据库 | `agent/memory/store.py:19,242`；`agent/feedback/escalation.py:18,145`；`tests/conftest.py:139-152` |
| AUD-16 | High | 纠正重试绕过 RAPTOR 关闭开关 | `RAPTOR_ENABLED=false`、摘要问题且证据为空时，retry plan 仍硬设 use_raptor=True，并调用 RAPTOR store。关闭开关没有约束完整控制流 | `core/retrieval/planner.py:105-107`；`core/retrieval/workflow.py:433` |

### Minimal Fix Direction

1. **AUD-01**：把 peer 校验移到发送 HTTP 请求之前；连接绑定已批准地址，或对实际 peer 做严格校验；无法获得 peer 时拒绝请求。限制响应读取体积。保持工具默认关闭，并为关闭连接、DNS 改变及读取上限分别加入回归。
2. **AUD-02、AUD-03、AUD-13**：先定义删除和列表的真实持久化契约。必要存储删除失败时保留可重试定位信息，不返回完整成功；用明确状态或 tombstone 表达待清理。Redis 会话内容和列表索引必须由一致的数据源更新、读取，并覆盖故障恢复后的读取。
3. **AUD-04**：切换/新建会话时终止旧流；所有回调核对请求 generation 与消息 ID。旧请求的 `finally` 也不能清掉新请求的运行状态。回归同时覆盖旧 token、旧 done 和旧 error 迟到。
4. **AUD-05**：父文档展开必须服从证据预算，并保留命中子片段作为回退。整条证据超预算时删除的现有契约可以保留，但不能无条件丢失已找到的有效 child。区分“知识库无命中”和“无法装入上下文”。不建议通过任意截断绕过引用一致性约束。
5. **AUD-06**：明确检索工具与普通工具的分发规则。每个 tool_call 必须有对应结果；若当前版本不支持某工具，不应向模型暴露可调用能力。需同时验证同步、异步与多工具调用。
6. **AUD-07、AUD-08、AUD-14**：检索评测消费结构化 retrieval evidence，生成忠实度评测消费实际 generation evidence；保留原始 chunk ID。质量分、执行成功率、评估覆盖率与 judge 可用率分别计量。缺基线不等于通过回归验证，指标缺失不等于零分，也不等于无回归。
7. **AUD-09、AUD-10、AUD-11**：明确结果对象所有权，缓存命中返回独立副本或不可变对象；身份键包含 collection、embedding/head 指纹与索引版本。执行诊断随结果显式返回，再由 workflow 聚合，避免跨 Task 反向读取 ContextVar。
8. **AUD-12、AUD-16**：使用真实异步变换或受预算约束的线程隔离；为请求设总 deadline。retry 可以改变策略，但不能越过管理员关闭的能力边界。
9. **AUD-15**：构造参数使用 None，再在调用时解析模块级路径；对全部持久化 getter 断言最终连接位置。测试应禁止意外访问真实模型与非临时数据目录。

## Additional Findings

这些项目同样需要处理，但应按实际启用条件安排，避免把可选功能问题写成默认路径必然失效。

| ID | Severity | Finding and evidence | Location and next action |
| --- | --- | --- | --- |
| AUD-17 | High | 同步线程池未传播请求 ContextVar；相同 `use_ppr=True` plan，在同步/异步 graph 调用得到 `[False, True]`。影响显式开启 PPR 的路径 | `core/retrieval/hybrid_retriever.py:1258-1261,1606-1612`；优先显式传递 plan，或正确复制每个线程任务上下文 |
| AUD-18 | High | 首次本地 BGE-M3 模型加载期间，第二个并发请求把 loading 当成先前失败，立即抛 RuntimeError；第一个请求随后可成功 | `models/bge_m3_embeddings.py:169-173`；用共享初始化 future/条件变量区分 loading 和 failed，配故障及超时回归 |
| AUD-19 | Medium | stale processing 被标为 failed 后，去重查询仍拒绝同文档再次上传 | `api/routers/documents.py:269,293-299`；`documents/document_registry.py:78-90`；失败态应有幂等重试入口，不能只依赖人工删除 |
| AUD-20 | Medium | 管理页两个 POST 没有管理员凭据；模式切换收到 401 后仍改变 UI 显示。其余文档接口不应被误报为同一个 401 缺陷 | `web/src/views/AdminView.vue:331-341`；保留后端鉴权，提供明确凭据路径并检查 response.ok |
| AUD-21 | Medium | LLMConfig 的显式 model_name 被配置默认值覆盖 | `models/llm_models.py:77-78`；区分未传值与显式参数，并固定优先级契约 |
| AUD-22 | High | MCP 检索序列化往返丢失 rerank 元数据和 chunk_id；探针相关性从约 0.9933 变成 None | `agent/mcp/retrieval_server.py:275-295`；`agent/skills/retrieve/skill.py:772-791`；当前默认 Graph 不经过此往返，需针对自定义 MCP 调用修订版本化证据 schema |
| AUD-23 | Medium | 真实评测工作流的声明与执行条件不一致 | `eval-regression.yml:33`、`benchmark-regression.yml:29` 实际使用 ubuntu-latest；没有完整的模型/语料/评测历史准备。均为手动工作流，不能称为自动 PR 质量门禁。指定真正具备模型的执行环境，先做 readiness，再准备有指纹的 baseline |
| AUD-24 | Medium | ResourceWarning 的 error 配置被后面的 default 规则覆盖 | `pyproject.toml:113-115`；使用 pytest 自身 apply_warning_filters 实测 ResourceWarning 不抛错。调整规则优先级，并用一个配置契约回归证明生效 |
| AUD-25 | Medium | 当前前端依赖审计门禁返回失败，命中两个公告 | `package-lock.json:1733,2351`、`.github/workflows/e2e-ui.yml:75`；见下节。锁定兼容修复版本后重复安全渲染测试，不需仅因公告抬高 manifest 下限 |

### Dependency Advisory Reachability

在当前锁文件上实际执行生产依赖审计，得到 exit 1、1 个 high 和 1 个 moderate。包的公告等级不直接等同于本项目的可利用等级。

| Package | Locked version | Advisory and patched version | Project exposure |
| --- | --- | --- | --- |
| DOMPurify | 3.4.12 | [GHSA-55q2-fjhq-7xh7](https://github.com/advisories/GHSA-55q2-fjhq-7xh7)，修复版 3.4.13 | 公告依赖 IN_PLACE 与删除元素的 hook。当前 ChatView 用字符串输入与标签白名单，没有该配置；未证明该公告在当前页面可利用 |
| nanoid | 3.3.16 | [GHSA-2v37-7h3g-55p8](https://github.com/advisories/GHSA-2v37-7h3g-55p8)，3.x 修复版 3.3.18 | 公告涉及 customAlphabet/customRandom 的零长度。当前 web/src 未发现该调用；它是传递依赖。已证明审计门禁会失败，未证明可从业务输入触发 DoS |

遵循 AGENTS.md 的 CVE 策略：优先在现有兼容范围内刷新锁定版本，不因公告单独提高依赖下限，不使用 `@latest`，不直接关闭 audit 门禁。

## Verification Results

| Check | Result | Interpretation |
| --- | --- | --- |
| Python collection | 1216 collected，1210 selected，6 deselected | 六个真实模型/真实后端标记用例未执行 |
| Unit plus in-process E2E plus perf | 首轮完整运行 1202 passed、8 failed，114.90 秒 | 七项因子进程 PATH 找不到 uv；一项因隔离副本没有 Git 元信息而拒绝不可信 benchmark；未将其登记为产品 bug |
| Targeted environment recheck | 上述两个测试文件 17 passed，14.20 秒 | 补齐副本独立 Git 元信息与工具 PATH，未修改项目代码；八个失败全部消失。综合两次结果，1210 个选中用例均得到通过证据，但没有把它伪称为一次全绿运行 |
| Frontend build | vue-tsc 与 Vite 均通过 | 使用仓库既有 Node 20.20.2 工具链与锁定依赖 |
| Playwright | 21 passed、1 skipped，8.0 秒 | 私有 loopback 端口、fake 后端；跳过需要 Nginx 的前缀部署用例。首次浏览器 revision 不匹配已补齐后重跑 |
| Production npm audit | 失败，2 个公告 | 详情见 AUD-25，不能报告“全部检查通过” |
| Coverage with branches enabled | 综合覆盖 72.77%；行覆盖 75.50%；分支覆盖 62.66% | 当前真实门槛是 60；根 AGENTS.md 写 80，二者需对齐。不能把综合 73% 当成分支 73% |
| Selected coverage gaps | runner 52%；documents route 53%；Redis memory 61%；grade skill 35%；workflow 72% | 数字为 coverage 的综合显示值。说明测试密度和覆盖点仍不均匀，不等于这些文件必然有相同比例的 bug |

最初使用本机默认 embedding 自动选择时，小文件上传测试停在真实摄入路径，因此中断了该次运行。切换为 CI 明确使用的 API embedding 配置及离线模型设置后完成全量。`tests/unit/test_audit_stage3_limits_upload.py:88-98` 只断言“不等于 413”，即使接口失败也可能通过；结合 client fixture 没有替换摄入 embedding/Milvus 的情况，应补强密封性和成功语义。

### Commands and Evidence Location

测试在 `/tmp/rag-audit-20261003-dy8ylghh` 中执行。副本使用审计开始时的源文件；Git 元信息仅在副本中补齐，没有操作原仓库分支或索引。详细机器摘要保存在 [verification.json](verification.json)。临时原始日志可能被系统清理，因此本报告保存关键命令、结果与复现输出。

```bash
cd /tmp/rag-audit-20261003-dy8ylghh
export PATH=/home/outsiderzz/.local/bin:/home/outsiderzz/.local/rag-phm-tools/node-v20.20.2-linux-x64/bin:$PATH
export EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export OPENAI_BASE_URL=http://127.0.0.1:9/v1

uv run --frozen --no-sync coverage run --branch -m pytest \
  tests/unit/ tests/e2e/ tests/perf/ -q -o faulthandler_timeout=30 \
  -m 'not requires_ollama and not requires_backend'

uv run --frozen --no-sync coverage run --append --branch -m pytest \
  tests/unit/test_ci_dependency_routing.py \
  tests/e2e/test_benchmark_matrix_child_e2e.py -q -o faulthandler_timeout=30

npm run build
# 浏览器运行使用独立启动的 RAG_E2E_FAKES=1 后端与随机 loopback 端口。
# E2E_BACKEND_URL 为该实际服务地址，E2E_NO_WEBSERVER=1。
node node_modules/@playwright/test/cli.js test --config=web/playwright.config.ts
npm audit --omit=dev --userconfig=/dev/null --registry=https://registry.npmjs.org/ --json
uv run --frozen --no-sync coverage json -o audit-coverage.json
```

本轮的独立缺陷探针是定位证据，尚未作为永久回归测试提交。后续修复必须先把相应场景固化到 `tests/`，记录红 → 绿，而不能用本报告代替实现门禁。

归档前重新计算审计开始时 588 个源文件的 SHA-256，全部与快照清单一致，未发现新增修改或丢失。该核对覆盖原有未提交文件内容；本轮新增的审计档案不在旧清单内。

## Comparison with Current Research and Frameworks

以下对照基于论文原文页面、作者论文或官方文档。2026 年论文按预印本对待；它们说明可实验的方向，不证明换框架就能改善本项目。没有在当前模型、私有语料和硬件上重新测量论文收益，不引用论文中的提升数字作为本项目承诺。

| Reference | Verified capability or method | Current project | Recommendation |
| --- | --- | --- | --- |
| [VikingRAG，2026-09-10](https://arxiv.org/abs/2609.11390) | 结合语义和文档目录访问，根据证据缺口进行多轮检索，并研究轨迹复用与按需升级 | 已有 parent store、planner、一次纠正重试；父文档预算和缓存身份仍有错误 | 先修 AUD-05/09/10，再实验“先读命中 child，证据不足时按章节取上下文”；轨迹复用必须有文档版本和权限身份 |
| [A-RAG，2026-02-03](https://arxiv.org/abs/2602.03442) | 将 keyword search、semantic search、chunk read 三种分层工具暴露给模型，使模型参与检索决策 | 已有 Harness、MCP 和固定 workflow，但非检索 tool calls 尚未可靠分发 | 先修 AUD-06，再以默认关闭实验提供 search/read 工具；对单问题工具数、token 和总耗时设上限。不能直接假定本地 Qwen3:14b 获得论文收益 |
| [LayerRAG-Bench，2026-07-29](https://arxiv.org/abs/2607.27353) | 分别检查证据、工具契约、授权和会话状态；单看 groundedness 会漏掉错误会话或过时证据 | 本轮正好发现跨会话写入、工具未执行、诊断丢失和评测证据错位 | 将这些故障加入“上传 → 检索 → 生成 → 展示 → 删除/恢复”的跨层故障矩阵，避免仅检查最终回答非空 |
| [Knowledge-Gap Canaries，2026-08-26](https://arxiv.org/abs/2608.26385) | 通过确认知识库没有答案的问题，检查系统是否应拒答，并区分检索、生成和拒答策略失效 | 已有 accept/weak/conflict/empty 和拒答路径，但错误拒答与合理拒答未成为完整门禁 | 将“已知有答案却拒答”和“已知无答案却编答”分开计量；惩罚权重由业务风险确认，不能直接照搬论文评分 |
| [TREC RAG 2026](https://trec-rag.github.io/) | 分开定义 retrieval 与 RAG 任务，要求最终答案由检索证据支撑，提供端到端评测工具和开发数据 | 已有检索 benchmark 和 eval，但 AUD-07/08 使生成指标不够可信 | 保留检索 Recall/nDCG，再增加答案证据覆盖、引用准确性、拒答准确性和完整执行率；使用本地导入的数据，不为内网应用增加在线依赖 |
| [LangGraph 官方持久化文档](https://docs.langchain.com/oss/python/langgraph/persistence) | 区分 thread 内 checkpoint 和跨线程 store；强调持久存储与保留策略 | 采用 SQLite checkpointer 和多种会话/长期记忆存储，已有请求状态隔离机制 | 继续使用现有编排框架；补齐请求、会话、长期记忆和前端流的生命周期契约。是否迁移 Postgres 取决于明确的多 worker 需求 |
| [LlamaIndex IngestionPipeline 官方文档](https://developers.llamaindex.ai/python/framework/module_guides/loading/ingestion_pipeline/) | 以 doc_id/ref_doc_id 和 document hash 管理重复、更新与处理缓存 | 已有 document registry 和 content hash，但 failed/retry/delete 的状态转换不闭合 | 借鉴稳定文档身份和状态机，不必整体替换框架；为失败上传、覆盖更新和多索引删除设计可恢复操作 |
| [Microsoft GraphRAG 官方文档](https://microsoft.github.io/graphrag/) 与 [HippoRAG 2](https://arxiv.org/abs/2502.14802) | 前者提供结构化图与社区层次的检索方式；后者研究 PPR、篇章融合和关联记忆 | 本项目已有可选 graph/PPR/RAPTOR，且已有资料明确标为实验性 | 修复关闭开关与 sync/async 一致性；仅针对关系推理和跨文档归纳任务做真实语料对照，保持未过收益门禁的能力关闭 |

已有基准材料也不支持“所有查询统一增加通道”：`docs/specs/retrieval-benchmark-expansion/benchmark-results.md` 记录不同数据分布的最优方法不同，MIRACL-zh 是五个查询的 sampled-local，专门通道是 synthetic fixture，不能推广为完整生产结论。SciFact/NFCorpus/FiQA 的公开检索结果和现有 AB/BA 方法值得保留，但不替代当前私有业务集。

## Proposed Implementation Sequence

### Stage A Correctness and Recovery

先处理 AUD-01/02/03/04/13/19/20：安全工具边界、删除与重试、Redis 列表、前端跨会话流和管理操作结果。每个缺陷用最小修复与独立回归闭合，避免在同一个 PR 重写存储架构。数据删除是否必须同步完成、失败时的对外状态码和恢复入口，需要在设计中明确。

### Stage B Evidence and Evaluation

处理 AUD-05/06/07/08/14/15/24/25：确保工具真的执行、有效证据没有在预算处理中丢失、评测看到生成使用的真实证据；同时修复可用率门禁、测试密封性和依赖审计失败。先构建可信的测量基础，再宣称质量提升。

### Stage C Retrieval Runtime

处理 AUD-09/10/11/12/16/17/18/21/22/23：缓存身份和所有权、诊断显式传递、异步执行、可选能力开关、初始化并发、配置优先级和真实评测执行环境。对常见、降级与并发路径分别测延迟，不能只报告 warm cache 的平均值。

### Stage D Measured Research Experiments

保留现有 FastAPI + LangGraph + shared workflow。建议先用约 50 条人工确认问题验证新评测契约，再建立至少约 200 条分层业务问题作为实验集；这些规模是本轮工程建议，不是论文规定。分层至少包含直接事实、跨文档关系、长文档章节、无答案、冲突版本和多轮会话。

对照 dense-only、当前 hybrid/reranker、按需章节读取与有预算的 agentic 检索。语料、模型、索引身份和请求输入一致，每个变体用独立进程/存储，区分 cold/warm；报告质量、拒答、执行覆盖、P50/P95、token、模型前向次数和置信区间。图和视觉通道只在适用问题子集上评估。默认开关的改变必须由本项目真实测量决定。

## Decisions Awaiting Confirmation

建议首先确认按 Stage A → B → C 分批修复已复现问题，Stage D 作为独立实验工作。确认后为每个可独立合并的批次补齐三段式 spec 和设计评审；本报告不视为已批准改变 API、持久化模型、性能预算或默认检索策略。

建议保持以下默认决策：保留现有框架；不可用指标继续使用 None 并另报 coverage/degraded；缓存/诊断使用显式身份和结果契约；文档与会话删除失败必须可见、可重试；未经真实收益证明的可选检索能力保持关闭。

真实内网模型配置、在线费用预算、多用户权限边界和部署规模，应在涉及它们的阶段逐项确认，而不是通过推测调整生产设置。
