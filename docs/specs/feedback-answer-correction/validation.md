# Validation

## Outcome

Date: 2026-10-15。Branch: `feat/feedback-answer-correction`。功能已实现并完成规格/独立评审/回归；保留开始任务时已有的未提交工作，没有自动创建 commit 或 PR。

| Check | Result |
|---|---|
| Python unit + in-process E2E + perf | **1544 passed, 6 skipped**, 108.26s |
| Playwright Chromium 全套 | **30 passed, 1 skipped**, 7.9s；后端重启至最新代码后再次运行 |
| TypeScript + Vite production build | passed |
| Ruff 0.11.13 对本次涉及的 Python 文件 | All checks passed |
| Git diff whitespace check | passed |
| 独立 Stage A 最终增量复核 | 23 passed；无新阻塞 |
| 独立 Stage B/C 实现复核 | 20 passed；两项 High 已有永久回归 |

Python 报告有3项第三方依赖警告（Swig 类型和 pkg_resources），未通过修改依赖隐藏。Playwright 跳过的是需要另行配置带前缀部署地址的既有可选测试；本次全部纠错浏览器用例通过。真实 Ollama/Milvus 的质量基准未执行，模型与向量边界使用 fakes；真实 graph、workflow、API、SQLite、模板渲染与输出检查参与生成回归。

## Commands

Working directory: `/home/outsiderzz/Projects/RAG`。现有环境保留已有 extras，使用 `--no-sync` 避免验证期间改变用户环境；uv.lock 未修改。

```bash
uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q
uv run --frozen --no-sync python -m pytest tests/unit/test_feedback_corrections.py tests/unit/test_correction_evidence.py tests/e2e/test_feedback_correction_api.py tests/e2e/test_correction_generation.py -q
```

Ruff 未预装于现有虚拟环境，因此通过 `uv run --frozen --no-sync --with ruff==0.11.13 ruff check <本次涉及文件>` 在临时工具环境运行，未写项目依赖。前端使用已安装的 Node/npm：

```bash
cd /home/outsiderzz/Projects/RAG/web
npm run build
E2E_BACKEND_URL=http://127.0.0.1:8766 E2E_NO_WEBSERVER=1 ../node_modules/.bin/playwright test --config=playwright.config.ts
```

浏览器后端为独立8766测试服务，启动环境 `PYTEST_RUN=1 RAG_E2E_FAKES=1 DEPLOYMENT_ENV=development`。测试管理员凭据仅通过同一个 `ADMIN_API_KEY` 环境变量交给测试后端与 Playwright，不在此记录其值。测试完成后停止该服务，原8000服务未重启。

## Red to Green Evidence

| Stage | Initial red | Green / final coverage |
|---|---|---|
| A storage/API | 11 failed：缺新模块/路由 | 新增存储/API测试通过；最终矩阵全部通过 |
| B evidence/memory | 6 failed, 2 passed：空库精确、故障诊断、冲突提示、FACT/legacy隔离 | 修复后与A共22 passed，后续增加真实graph/HTTP和特殊工具覆盖 |
| Implementation critic | 3 failed, 11 passed：阶乘、504版本饿死、legacy原文落盘 | 永久用例修复；critic再次独立验证通过 |
| C UI isolated | 点踩后纠错入口不可见导致失败 | 点踩后仍可纠错，表单/状态/管理/错误/并发/来源全通过 |
| Specific version | 1 failed：新通用记录挤占具体版本 | 具体版本优先，exact只选最具体的一条；最终矩阵通过 |
| Vote channel | 1 failed：新纠错记录吃掉投票去重通道 | 独立去重后通过；58条相关回归通过 |

首次浏览器尝试意外复用了原8000服务，未作为有效红绿证据。随后在8766与临时数据上重新获得有效 red/green。首轮全矩阵6项失败来自需要同步的旧记忆测试、请求状态测试和接口文档；第二轮发现special工具无纠错时行为改变，已修复并以原回归验证。最终全矩阵无失败。

终端完整日志保留于 `/tmp/correction-*.log`，关键结果在本文件永久记录。永久测试位于 `tests/`，没有散落验证脚本。

## Golden and Signature

新增 `tests/fixtures/correction_prompt.json` 固化人工纠错系统规则与恶意定界符转义后的上下文。普通文档模板未改，人工问答与知识文档均使用现有不可信证据定界。

| Profile | Aggregate generate/intent/per-doc prompt SHA1 (12) |
|---|---|
| general | `588be349634d` |

启动日志和 `/api/chat/prompt-status` 继续按实际提示词重算签名，既有签名契约回归通过。

## Use and Rollback

重启实际后端以加载新接口，前端 dist 已构建。回答下点“纠错”，补全适用问题和完整答案；普通提交显示待审核，管理员可在表单立即发布或进入“系统管理 → 纠错示例”审核。纠错可修改、停用、查看历史；管理凭据不持久化。

精确匹配的已审核纠错可单独支撑空库回答；字符近似匹配是保守的参考选择，不等价于任意语义改写都能命中。跨领域、不同 source-filter 范围、版本/型号条件不符不匹配。复杂filter或原weak/conflict终态不被近似示例放行。人工与文档并用时固定提示可能差异，不宣称已自动证明矛盾。

设置 `FEEDBACK_CORRECTIONS_ENABLED=false` 并重启后端，关闭示例参与检索；保留表和历史供恢复。旧CORRECTION不会自动发布，需补问题并审核。辅助评测回流是best-effort，当前未实现持久化outbox或失败自动重试。

## Merge Readiness

`review/tracking.md` 记录全部发现、修复和永久测试；技术问题均已验证。因未创建commit，严格门禁的commit列待未来拆分提交时填写，不伪标 `closed` 或已可合并。现有用户工作未被整批暂存、提交或重置。


## Live Playwright Walkthrough — 2026-10-15

用户要求自行启动并截图验证后，已保留原运行配置并重启真实8000服务，确认OpenAPI包含纠错接口，当前配置真实模型可用。前文“原8000未重启”描述的是开发期验证，现已按本次授权更新。

一次性Playwright脚本完整走过15个关键节点，最终结果 `1 passed (17.8s)`。与先前全fake UI测试不同，此次使用真实生成实现和当前配置真实模型；检索边界为受控隔离空库，SQLite/会话/推理/纠错数据均在独立临时路径，没有写入正式知识库演示记录。

证据：初始回答缺少资料 → 对话页直接提交60天正确答案 → pending → 管理员审核active → 新会话真实模型输出60天并展示人工来源/无伪造分数 → 修订90天并保留历史 → 新会话输出90天且不含60 → 停用 → 新会话回到无资料而不输出60/90 → 错误凭据401且保留草稿。

截图保存于 `tests/e2e_ui/screenshots/correction-walkthrough-20261015/`：15张步骤原图、overview.png、index.html互动图集、evidence.json、README.txt以及zip下载包。过程图按web规范不进git。截图视觉检查发现人工来源长ID越界，已作最小CSS换行修复、重新构建并重新跑完全部15步获得最终截图。

验证后删除tests/e2e_ui内的一次性脚本与临时数据库，停止8766隔离服务。真实8000服务持续运行；8767提供本地只读截图图集，支持点击放大和左右切换。完整日志留在 `/tmp/correction-walkthrough-playwright-final.log` 与 `/tmp/correction-walkthrough-backend-final.log`。
