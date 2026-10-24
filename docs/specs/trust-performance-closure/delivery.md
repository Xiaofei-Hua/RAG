# Delivery Baseline

## Outcome

完整组合基线：`1f293a5051`。已有修改已整理为 27 个本地依赖归档提交，尚未推送或创建 PR。
任务前临时快照已在 WSL 环境重启时丢失，无法再字节级恢复前后归属；当前完整工作区持久恢复点为 `refs/codex/recovery/pre-performance-20261024`（`5a9bfda6ac87e5d0d15ddbcfc525304ab55317bd`）。该恢复点包含旧开发、新修复及性能设计初稿，不是旧任务开始前的代码。

## History Boundaries

这些提交是现有交织修改的归档切片，按基础模块到入口/界面排序；中间提交不声称独立可发布。回退整个本轮优化应使用完整组合基线，不单独反转被后续依赖的基础模块。后续 PR 必须另外选择可独立验收且符合规模上限的范围，不能把整个归档历史打成一个功能 PR。

| Order | Commit | Scope |
|---|---|---|
| 1 | `7f61df294c` | docs(engineering): prioritize measured capability and performance gains |
| 2 | `a4150e6a7d` | docs(delivery): archive prior designs and validation evidence |
| 3 | `0d60ef47ab` | fix(deployment): preserve dependency profile and model startup fixes |
| 4 | `39268cdaa9` | feat(runtime): add bounded request work accounting |
| 5 | `4ef24ec338` | fix(runtime): own asynchronous work and request scopes |
| 6 | `4b99af9990` | perf(memory): reuse document vectors and isolate lifecycle workers |
| 7 | `3ebb6c4018` | feat(feedback): preserve versioned corrections and scoped evidence |
| 8 | `b8fe837414` | feat(api): expose correction lifecycle and feedback |
| 9 | `04c5e8ef1c` | fix(tools): preserve structured tool results across graph execution |
| 10 | `5fbb70c61b` | fix(judge): preserve unknown decisions and full claim coverage |
| 11 | `302d60d899` | fix(eval): enforce coverage-aware regression metrics |
| 12 | `b1eea90246` | feat(documents): persist originals and publication generations |
| 13 | `57ecc3d8f7` | fix(documents): retain canonical manifests through storage lifecycle |
| 14 | `8aad947306` | fix(retrieval): bind facet support to retained evidence |
| 15 | `a678c6d986` | fix(retrieval): filter publication visibility across hybrid channels |
| 16 | `89dad5ff59` | fix(retrieval): carry coverage and budgets through shared workflow |
| 17 | `fcbe456b29` | fix(reranker): normalize logits and reuse exact scores |
| 18 | `b3fa51c645` | perf(benchmark): add controlled reranker study |
| 19 | `2731c1ef55` | fix(embedding): serialize shared native inference |
| 20 | `0dbe885c8a` | fix(grade): preserve JSON tri-state and bounded correction |
| 21 | `0fcd7c394b` | fix(skills): respect request budgets and final evidence coverage |
| 22 | `2b5d366aec` | fix(publication): check answers before releasing or persisting them |
| 23 | `1742b64342` | fix(api): integrate checked responses and durable document publishing |
| 24 | `cca8b28d54` | feat(web): expose correction workflow and versioned citations |
| 25 | `ee2372cecf` | feat(acceptance): isolate real model runtimes and measurements |
| 26 | `aa5f978446` | feat(acceptance): compare controlled quality latency and memory costs |
| 27 | `1f293a5051` | test(runtime): retain cross-layer regression coverage |

## Validation

本次归档未修改业务代码。提交前运行：

```bash
cd /home/outsiderzz/Projects/RAG
uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ tests/integration/test_document_manifest_milvus.py -q -rs
```

结果：1842 passed、6 skipped、3 warnings，180.84 秒；另有退出 SWIG warning。跳过项需显式真实 Ollama 模式。日志：`../thinking-performance/validation/delivery-python.log`。
既有完整 UI 验证为 32 passed / 1 skipped、前端构建通过，归档日志保留于 `validation/stage5-ui-*`；本次未再改前端或重跑浏览器。
既有 48 请求真实验收和 paired 检索实验继续作为历史证据，环境重启后的新性能对照会重新测量，不把历史冷暖状态当作当前状态。

## Rollback

使用独立 checkout 查看 `1f293a5051` 可获得优化前完整组合代码。`5a9bfda6ac` 作为恢复快照留存；不对现有有修改的工作区执行强制覆盖。所有24项评审的实现、集成和永久回归提交已填入 `review/tracking.md`。
