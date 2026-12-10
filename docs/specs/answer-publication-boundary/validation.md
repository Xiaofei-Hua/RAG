# Validation — Answer Publication Boundary

## Outcome

2026-10-03：本轮围绕「证据 → 生成 → 检查 → 发布 / 持久化」完成核心修复。Thinking/Fast 的模型草稿不再直接对外流出；输出检查先于普通持久化钩子，失败时使用固定安全回答。未知 grounding 保留 `None` 和覆盖信息，ESCALATE 显式提示复核并进入已有升级通路。显式策略阻断同时终结图与检查点，存储恢复前不会把悬空工具调用继续交给模型。同进程同会话的异步请求串行收尾，其他会话可独立推进。

本轮新增 **72** 项永久回归。最终后端完整可离线矩阵 **1443 passed / 6 deselected / 3 warnings**，浏览器 **25 passed / 1 skipped**。前端类型检查与构建、16 个变更 Python 文件的 Ruff 检查/格式检查通过。独立 critic/defender 设计及实现复评未发现剩余 Critical/High 实现阻塞。

仓库工作树保留全部原有修改，本轮未提交、未部署。正式 finding 状态仍为 implemented / verified、commit pending，见 [tracking](review/tracking.md)。全库 branch-enabled 综合覆盖率 **77.37%**，高于本轮前的 76.52%，通过现有配置的 60% 门禁，但**未达到 AGENTS 的 80% 目标**；未降低阈值、调整排除规则或添加忽略注释。

## Workspace and Isolation

- 实际工作树：`/home/outsiderzz/Projects/RAG`。
- 验证副本：`/tmp/rag-publication-20261003-sfai2v6d`，以本轮开始的 627 个文件 SHA-256 manifest 为基线；共享已安装依赖，源文件单独复制。
- 使用 Python 3.13 与 `uv run --frozen --no-sync`；离线模型标志开启，模型/检索使用替身，持久化指向临时目录。检查点回归另使用真实临时 SQLite/AsyncSqliteSaver。
- 浏览器使用专属随机 loopback 端口和 `RAG_E2E_FAKES=1`，未复用用户服务；专属服务已停止。测试凭据仅临时进程内生成，未写入仓库或报告。
- 最终代码、永久回归与 fixture 同验证副本逐字节一致；证据哈希与本轮变更 manifest 见 [validation.json](validation.json)。`uv.lock`、依赖清单、前端源码本轮均未修改。

## Commands and Results

以下命令在验证副本执行，环境设置 `EMBEDDING_PROVIDER=api`、`MILVUS_SPARSE_INDEX=false`、`HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`。长输出先写日志，再读取结果；没有为切换过滤条件重复运行全量矩阵。

| Command | Result | Evidence |
| --- | --- | --- |
| `uv run --frozen --no-sync coverage run --branch -m pytest tests/unit/ tests/e2e/ tests/perf/ -q -m 'not requires_ollama and not requires_backend' -o faulthandler_timeout=45` | 1443 passed，6 deselected，3 warnings；108.24s | `publication-final-matrix.log` |
| `uv run --frozen --no-sync coverage report --precision=2` | 77.37%；15790 statements，4346 branches；当前 60% 门禁通过，80% 目标未达 | `publication-coverage-final.log` / `.json` |
| `uv run --frozen --no-sync npm run build --workspace web` | TypeScript + Vite 通过 | `publication-web-build.log` |
| `node node_modules/@playwright/test/cli.js test --config=web/playwright.config.ts` | 25 passed，1 skipped；8.0s；专属 backend 已停止 | `publication-playwright-final.log` / `publication-browser-run.json` |
| `uv run --frozen --no-sync --with ruff==0.6.9 ruff check <16 changed Python files>` | All checks passed | `publication-ruff-final.log`；文件清单见 JSON |
| `uv run --frozen --no-sync --with ruff==0.6.9 ruff format --check <same files>` | 16 files already formatted | `publication-format-final.log` |
| `git diff --check` | 通过 | 最终工作树检查 |

6 项 deselected 需要真实 Ollama/后端；浏览器跳过项是独立 Nginx `/rag` 前缀部署模式。3 条 warning 来自已有 SWIG/PyMuPDF 和 jieba/pkg_resources 依赖；未将其伪报为零 warning，也未添加过滤规则。

## Red-to-Green Evidence

| Boundary | Red evidence | Repair / green evidence |
| --- | --- | --- |
| 草稿泄漏、检查异常、全部未知、升级字段、显式 block | `publication-red.log` 初轮 13 failed / 1 passed；其中 1 项是 Mock name fixture 写法错误，单独更正，不计作产品缺陷 | `publication-related2.log` 与最终矩阵；永久 golden / unit / API 回归 |
| API 正文、元数据与历史 | `publication-api-red.log`；随后把 Fast fixture 从替换整函数改为恢复实际 Fast 实现，避免假接口掩盖行为 | `test_json_sse_and_history_share_checked_answer`、checker failure、interrupted draft 回归；最终矩阵 |
| 护栏构造异常 | `publication-constructor-red.log`：4 failed；Defender 另外独立复现 Thinking/Fast 构造异常 | 固定安全 fallback；Fast 三入口维持一次生成、零 judge；永久回归与独立七入口探针通过 |
| 策略阻断检查点未终结、恢复写失败 | `publication-checkpoint-red.log`：10 failed；独立真实 AgentSkill + MemorySaver 复现下一轮工具消息协议非法 | `publication-checkpoint-green.log`：10 passed；`publication-sqlite-concurrency-green.log`：15 passed；永久四入口 SQLite / 同会话竞争 / 恢复故障回归 |
| grade 阶段成功工具消息丢失 | 中间 `publication-related2.log` 的 4 项检查点失败；仅追加恢复消息会漏掉成功 pending writes | 保留 snapshot 原消息及 ID，再追加取消结果与安全终态；Critic 八场景探针通过，最终矩阵通过 |
| 独立 wrapper 缺少图 runtime | `publication-wrapper-red.log`：sync/async 2 failed，KeyError `__pregel_runtime` | 只在获取可选 writer 时捕获 RuntimeError/KeyError；`publication-wrapper-green.log`：相关 55 passed；Defender 单独 2 passed |

首轮全矩阵 `publication-full-matrix.log` 为 1438 passed / 3 failed：两处旧 calculator 断言只接受裸 `4`，现强制输出护栏会追加既有免责声明；已保留数值和工具执行断言并补 receipt 断言。另一处是隔离副本尚未构建 `web/dist`，使 fallback `/` 进入 OpenAPI，构建后原部署契约测试通过。最终全矩阵包括后补两项 wrapper 回归，1443 项全部通过。

浏览器验证最初两次尚未进入 Playwright：第一次临时启动环境误用不受支持的 `DEPLOYMENT_ENV=test`；第二次 readiness 地址误写为 `/api/health`。分别改为已有开发模式和实际 `/health` 后通过，未修改产品配置校验或健康端点来迎合验证脚本。

## Golden Changes

- 新增 `tests/fixtures/answer_publication.json`：supported / partial / unknown / unsupported 四种判定，固化 action、提示、raw_score、覆盖与 degraded。
- `tests/fixtures/audit_grounding_cases.json` 仅将 unavailable 的 action 从 `allow` 改为 `sanitize`，因为现在会追加未完全核验提示；raw_score/effective 仍为 `null`，judged=0、unknown=2、coverage=0.0，未把未知替换为低分或高分。
- 原 Generate stream 测试改为断言固定 status、零未检查 token；正文仍在内部生成结果中，由 Harness 检查后发布。Fast 测试新增未核验提示，不放宽 PII 或空正文断言。
- JSON/SSE 对比使用相同固定模型输出验证检查边界；不要求两个真实模型请求生成逐字相同的答案。每次请求内，公开最终正文与持久化正文一致。

## Independent Review

设计 v2–v4 收敛原有 Critical 1 / High 4，实现复评再确认 High 2 / Medium 1，并补入 v5；具体论证、探针与修复追踪见 [review/tracking.md](review/tracking.md)。Critic 独立运行 70 项修复回归和真实 AgentSkill 八场景检查点探针；Defender 独立运行 66 项（4 项 SQLite 不在其执行集）与最后两项 wrapper 回归，并检查构造故障、Fast 预算、恢复失败及同/跨会话并发。主 Agent 最终矩阵包含全部 72 项新增回归。

## Compatibility and Remaining Limits

- SSE 正文需等完整生成和本模式所需检查结束，首段正文延迟增加；保留即时进度，无新增事件格式或额外模型调用。直接调用 Harness 原始 `messages/debug` 流的调用方须迁移至 `updates/custom/values`。见 [design](design.md) 与 CHANGELOG `[breaking]`。
- 对比 [NVIDIA NeMo Guardrails 官方流式输出配置](https://docs.nvidia.com/nemo/guardrails/configure-guardrails/yaml-schema/streaming/output-rail-streaming) 后，针对本项目完整答案 grounding 选择先检查再发布；没有引入新框架、替换检索算法或声称模型质量因此自动提高。
- 本轮验证控制流、故障降级、数据传播与接口一致性；真实业务数据、真实模型回答质量/延迟、生产存储性能及跨 worker 同会话竞争尚未验证。异步锁是进程内锁，不是分布式会话锁。
- 77.37% 覆盖率未达文档 80% 目标；现有依赖 warning 尚在。未执行远程 CI、真实模型 benchmark、正式提交/PR 或部署，不应将当前工作树验收描述为完整上线验收。
