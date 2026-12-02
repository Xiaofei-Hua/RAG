# Validation

## Source and architecture

按原验收脚本统计 `agent/`、`api/`、`core/`、`documents/`、`models/`、`utils/` 和 `web/src/` 的非空业务源码行。起点 39,205 行，上轮 36,125 行，本轮 34,601 行，累计减少 4,604 行（11.74%），距 19,602 行仍差 14,999 行。本轮净减的 1,524 行中，805 行为实现、452 行为 Python docstring、267 行为独立注释。保留测试、新增回归、证据包均在业务行数口径之外。[逐目录计数](validation/lines.json) · [全仓清单统计](validation/inventory.json)

| Directory | Previous | Released | Net removed |
|---|---:|---:|---:|
| agent | 11,986 | 11,426 | 560 |
| api | 3,616 | 3,165 | 451 |
| core | 11,084 | 10,785 | 299 |
| documents | 4,021 | 3,807 | 214 |
| models | 1,244 | 1,244 | 0 |
| utils | 481 | 481 | 0 |
| web/src | 3,693 | 3,693 | 0 |

保留 LangGraph、现有混合索引、Milvus 和本地 Qwen。四套 RRF 改为一个带通道权重和稳定次序的实现，GraphRAG 一次计算实体相似度并批量回表，Fast、Thinking 与 MCP 复用检索和证据边界。同步、异步和 SSE 仍各用原生执行通道，HTTP 与图共享准备及发布过程。上传的 Markdown 和普通文本复用父子分块，评测的两个指标复用同一组判定。既有 Haystack 和 LlamaIndex 端到端原型在同套 30 题分别合格 25 和 26 题，未覆盖当前全部发布、历史及工具语义。此轮借用共享管线和按证据继续操作的设计，保留已经验证的索引和生成组件。[框架实测](../personal-rag-architecture/validation.md) · [Haystack Pipelines](https://docs.haystack.deepset.ai/docs/pipelines) · [IRCoT](https://aclanthology.org/2023.acl-long.557/)

## Component results

| Workload | Previous | Released |
|---|---:|---:|
| 默认关闭的可选检索阶段，并发 4，P95 | 0.593–0.603 ms | 0.030–0.031 ms |
| 1,200 个 96 维实体的图检索，Top 20，P95 | 0.660–0.886 ms | 0.307–0.314 ms |
| 501 条人工纠错中的精确查询，101 次，P95 | 2.842 ms | 0.026 ms |
| 两次工具检索的证据封装与解封次数 | 18 / 12 | 12 / 6 |

同一批输入对照了 156 组同步/异步工作流、120 组各四种融合、48 组图检索、288 组 Milvus 输入和异常、360 组工具批处理。64 组上传分块比较覆盖来源、父段和执行次序。OpenAPI 的 41 条既有公开路径与 schema 一致。各微测只计表中阶段，端到端耗时见下节。[检索和存储评审](review/defender.md) · [编排和 API 评审](review/critic.md)

## Actual questions

同一台 RTX 5070 Ti（16 GB）、Ollama `qwen3.5:9b`、本地 BGE-M3 与重排模型。正式集用固定 38 份原件、30 个问题，两模式各答一次，并发 4。按实际返回的正文、原件、引用与动作评题，同一组所有计划槽按完整回答的实际耗时排序。60 槽取第 57、36 槽取第 35、12 槽取第 12、9 槽取第 9。默认页脚的既有用语不参与正文语言判定。首个已核验正文与完整回答分别记录。

| Formal | Qualified (previous → released) | Previous all P95 | Released all P95 |
|---|---:|---:|---:|
| Fast | 30/30 → 30/30 | 8.671 s | 8.842 s |
| Thinking | 29/30 → 30/30 | 20.525 s | 19.750 s |
| Both | 59/60 → 60/60 | 16.554 s | 16.556 s |

所有 129 段返回引文均能在对应原件中找到。Thinking 现能用英文说明 Wren G7 安装记录未给出防护等级，并引用该原件。这道题仍执行 7 次检索和 2 次改写。两模式的自动关键词检查各通过 28/30，因此正式测试脚本返回 1。独立逐题复核按原先约定的语义和引用判分，四条自动检查未判通过的答复符合题意。原始系统 A 合格 11/60，完整耗时 P95 为 180.042 s，其合格第 57 秩不存在。只对所有计划槽计算，180.042 / 16.556 约为 10.87；合格 P95 的百倍验收没有可比较的原始分母。[原始基线](../personal-rag-architecture/validation.md)

原独立题集上轮两次为 32/36（P95 47.677 s）、31/36（180.008 s）。本轮观察为 36/36（15.780 s）、36/36（9.928 s）、交付版 36/36（22.514 s），其中 Fast 16/16、Thinking 20/20。要求逐个内部阶段均未被预算拒绝时，交付版为 35/36。两版共同合格的 31 槽配对，耗时差中位数 −0.925 s，P95 为 +1.437 s。原件取数、计算器执行与回答引用分别核对；未配置的日历写入据实说明。交付版最慢两槽中，一槽的 3 次检索合计 0.35 s，时间主要花在决策、改写与评分；另一槽是通用问答，单次生成耗时 23.68 s。

## Transfer and blinded evaluation

| Dataset | Previous qualified | Released qualified | Previous all P95 | Released all P95 | Released qualified fixed rank |
|---|---:|---:|---:|---:|---:|
| 已有独立集，36 槽 | 31/36 | 36/36 | 180.008 s | 22.514 s | 22.514 s |
| 迁移复验，12 槽 | 8/12 | 10/12 | 38.030 s | 13.788 s | 合格数不足 12 |
| 全新盲测，9 槽 | 3/9 | 4/9 | 28.035 s | 11.643 s | 合格数不足 9 |

迁移题首次运行后曾向实现者反馈失败类型，表中为修复后的复验。Fast 4/4，Thinking 6/8。两道需要从原件取数再计算的问题都执行了计算器，实际返回值及本轮工具引用可回放。失败的两题均为 Thinking。一题耗尽预算，遗漏了原件未记载营业时刻的答复，另一题将「发到工作群」误作检索字段，没有说明动作是否执行。

另用四份全新原件出六个问题，按适用模式组成九槽。开发人员在冻结前未看到题目或原件，独立评审在判分时核对了会话历史、上传状态、公开正文、引用及工具结果。Fast 1/3，Thinking 3/6。依赖原件数据的计算 2/2，肯定性查证 1/4，缺项说明 1/2，涉及外部操作的完整流程 0/1。失败包括英文问题用中文作答、颠倒纸质盖印与放置的顺序、遗漏登记步骤，以及一条此前答对的缺项查询退化为笼统拒答。该小样本中的速度改善伴随上述质量缺口。[分项结果](validation/results.json) · [逐题回答、来源与调用记录](validation/evidence.zip)

## Regression suite

真实问答业务版本为 `ddb4b56`，完整测试树为 `a86a658`，两者在七个计量目录中的业务源码逐文件相同。资料只使用受控的测试语料。离线测试在独立网络环境运行，另启动真实模型与隔离的数据目录核验在线行为。

| Scope | Command or entry point | Result |
|---|---|---|
| Python 单元、进程内 E2E、性能、真实 Milvus 及诊断集成 | `uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ tests/integration/test_document_manifest_milvus.py tests/integration/test_decoding_root_probe.py tests/integration/test_qa_transport_probe.py -q` | 3,088 passed，6 skipped，3 warnings |
| 本机 Ollama 实模 | `OLLAMA_FULL_TESTS=1 uv run --frozen --no-sync python -m pytest tests/unit/test_skills.py tests/unit/test_checkpoint_serde_compat.py tests/e2e/test_flywheel_real_judge.py -m requires_ollama -q` | 6 passed |
| Vue、Vite、Playwright | 两种 base 执行 `vue-tsc`、`vite build`、`playwright test --config=web/playwright.config.ts`，在真实反向代理下单独运行前缀用例 | 两套类型检查与构建通过，根路径 34 passed，前缀 1 passed |
| 独立 HTTP API 和系统脚本 | 隔离服务运行 `tests/api/test_*.py` 和 `tests/integration/test_system.py`，测试客户端的本机 8000 端口指向该服务 | 7 个脚本，104 项通过 |
| 接口与静态检查 | OpenAPI 表对照，变更 Python 的 Ruff 检查，Git 差异空白检查 | 通过 |

离线矩阵中的三项警告来自 SWIG 类型和 jieba 依赖。离线跳过的实模用例已在上述本机 Ollama 组执行。Web 的前缀专属用例只在前缀部署判定通过。端到端缩短百倍与 19,602 行两项目标仍未达到。[测试及执行日志](validation/evidence.zip)
