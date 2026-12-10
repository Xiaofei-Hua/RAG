# Audit Remediation Validation

## Outcome

2026-10-03：原审计 25 项均已修复并通过永久回归。独立实现复核另外确认并闭合工具调用边界、缓存诊断覆盖、父段删除后重建复活、Redis 初始化失败的未知消息计数；完整依赖审计发现的开发依赖公告也已兼容修复。原审计的研究框架对照仍见 [Audit report](../../audits/2026-10-03/report.md)；本次保持现有架构和默认关闭的实验通道，没有将论文收益当成本项目实测结果。

用户原有工作树修改保留。修改处于本地未提交状态，没有部署、运行真实数据迁移或清理生产数据。每项需求、修复、回归与独立复评见 [Tracking](review/tracking.md)。

## Final Matrix

测试使用 Python 3.13、Node 20.20.2，源码副本 `/tmp/rag-fix-20261003-xjiustm7` 与原工作树同步。复用现有 Python 环境，所有 Python 命令均 `uv run --frozen --no-sync`，不改 uv.lock；LLM、Milvus 等依赖按 tests/conftest.py 替换，存储重定向到临时目录。浏览器使用专属随机 loopback 端口和临时测试鉴权值，结束后进程关闭、端口确认关闭。

| Check | Result | Evidence under isolated copy |
| --- | --- | --- |
| Unit + in-process E2E + perf | **1371 passed, 6 deselected, 3 warnings**；93.86s；exit 0 | `repair-full-matrix-final.log` |
| Coverage | **76.5215%** combined branch coverage；现有 CI `--fail-under=60` exit 0 | `repair-coverage-final.json` |
| Python lint / format | 51 个本次变更 Python 文件通过 ruff 0.6.9 check + format --check | `repair-ruff-final.log` |
| Frontend build | TypeScript 检查 + Vite build，exit 0 | `repair-web-build-final.log` |
| Playwright | **25 passed, 1 skipped**；8.6s；exit 0 | `repair-playwright-final.log` |
| Full dependency audit | **0 vulnerabilities**；包括生产与开发依赖；exit 0 | `repair-npm-all-green.json` |
| Whitespace / source preservation | `git diff --check`；与修复前逐文件快照比对；最终源码和测试副本一致 | `validation.json` 与 change manifest |

6 个后端 deselected 需要真实 Ollama/后端；1 个 UI skip 是单独的 `/rag` 反向代理部署场景，本轮未起 Nginx/Docker。3 个 warning 为既有第三方 SWIG/jieba 警告，没有屏蔽。ResourceWarning 的具体 error 规则有直接回归验证。

**Coverage limitation**：仓库 AGENTS 记载 80% 目标，当前 pyproject/CI 实际门槛是已有的 60%。本轮实际 76.52%，因此不能宣称达到 80% 或热路径 100%。没有为通过而降低门槛、删除断言、增加 coverage 排除或把不可用伪造成零分。真实 GPU/模型吞吐、回答质量、远端 runner 与 GitHub artifact 权限未实跑；readiness/baseline 的实现及分支仅由确定性回归和独立检查验证。

## Reproduction Commands

以下命令在已准备好隔离源码/环境的目录执行。用于模型无关矩阵的环境开关为 EMBEDDING_PROVIDER=api、MILVUS_SPARSE_INDEX=false、HF_HUB_OFFLINE=1、TRANSFORMERS_OFFLINE=1，测试接口指向未监听的 loopback 模型端口。

```bash
uv run --frozen --no-sync coverage erase
uv run --frozen --no-sync coverage run --branch -m pytest \
  tests/unit/ tests/e2e/ tests/perf/ -q \
  -m 'not requires_ollama and not requires_backend' -o faulthandler_timeout=45
uv run --frozen --no-sync coverage report --fail-under=60
uv run --frozen --no-sync coverage json -o repair-coverage-final.json
npm run build --workspace web
node node_modules/@playwright/test/cli.js test --config=web/playwright.config.ts
npm audit --json --userconfig=/dev/null --registry=https://registry.npmjs.org/
git diff --check
```

浏览器命令设置 E2E_BACKEND_URL/E2E_NO_WEBSERVER，使用 RAG_E2E_FAKES=1 的专属服务；管理测试通过页面凭据框使用临时测试 key。Ruff 采用仓库 pre-commit 已固定版本的临时 overlay：`uv run --frozen --no-sync --with ruff==0.6.9 ruff check <changed files>`，随后 `format --check`。未添加 Python 依赖。

## Red to Green and Independent Review

- [Tool / evidence](tool-validation.md)：HTTP state machine、ordinary/mixed tool graph、父段预算、版本冲突、严格 metadata，32 unit + 4 API 定向通过。
- [Lifecycle](review/defender.md)：文档/会话故障与重试、上传 lease、Redis 列表、UI；[独立复核](review/lifecycle-implementation.md) 的 LIF-01/02 已用原始探针再次验证。
- [Parent lifecycle](parent-lifecycle-validation.md)：12 新场景及既有回归共 44 passed；规范/旧临时/repo-md 来源处理，不误删无关同名内容，离线重建不复活。
- [Evaluation / grounding](review/critic.md)：140 项定向通过，70 项顺序隔离复查；[独立复核](review/evaluation-implementation.md) 包含 27 回归、CLI 和真实 Generate→Manager fake 链路。
- [Runtime](runtime-validation.md)：缓存/模型/上下文/降级边界最终 59 项定向通过；[独立复核](review/runtime-implementation.md) 确認每次调用诊断覆盖。

首轮全矩阵 `repair-full-matrix.log` 为 1347 passed / 7 failed：4 个 expected-dict 未含新增的 diagnostics 清空键；2 个 fake clear_session 未返回成功 bool；1 个低层异常测试未限制 legacy 路径而触发了新的安全 workflow fallback。修正替身/测试边界后保留原断言，并有 10 项定向复查，最终全矩阵通过。

首轮 UI 为 23 passed / 1 skipped / 2 failed：旧 Admin 成功测试未提供已配置凭据；旧删除用例在后台索引仍持 lease 时发起 DELETE，得到正确的 409。测试改为通过输入框使用测试凭据、轮询 indexed 且断言 DELETE=200；六项定向复查后完整浏览器矩阵通过。业务没有放宽鉴权或活跃摄入互斥。

最终截图位于隔离副本 `tests/e2e_ui/screenshots/`，包含会话隔离、管理拒绝/成功、会话 partial/error、Markdown 安全渲染和正常文档删除；人工检查新增关键状态截图没有旧会话内容串入、管理失败提示可见。服务已关闭。

## Compatibility and Release

[CHANGELOG](../../../CHANGELOG.md) 标注删除失败 503/活跃上传 409、评测摘要与缺基线失败、grounding total/coverage 的迁移含义。MCP v2 保留顶层兼容字段，增加白名单 metadata；[MCP contract](../../MCP.md) 与 agent shared_state 所有权同步。Admin key 不落本地存储。

锁版本仅更新已确认公告涉及的兼容包：DOMPurify 3.4.16、nanoid 3.3.19、brace-expansion 的 1.1.21/2.1.7/5.0.12、js-yaml 4.3.2；package.json 范围与 uv.lock 保持。旧父源无法明确归属时迁移拒绝并要求恢复来源或重新上传；本轮没有操作真实资产。

按仓库 PR 规模要求，提交时应按可独立验证边界拆分：HTTP/schema；普通工具分派；检索批次/filter/state；证据预算/MCP；文档删除；父段/rebuild；会话存储；UI；eval evidence/gate；grounding；runtime cache/diagnostics；模型/flags；依赖锁。将对应测试按 REQ 一并拆分，单个非机械 PR 不超过 800 行、复杂逻辑不超过 500 行。当前没有为满足行数伪造 commit，也未把本地验证状态写成已合并。
