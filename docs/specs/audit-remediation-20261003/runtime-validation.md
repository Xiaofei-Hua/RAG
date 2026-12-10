# Runtime Remediation Validation

## Scope and Status

覆盖 REQ-009/010/011/012/016/017/018/021（AUD-09/10/11/12/16/17/18/21）。用户已授权全部修复，独立 Critic/Defender 通过 design v2 后开始编码。当前为 `implemented / verified`，未创建 commit，不能据此标记已合并或四列齐全的 `closed`。

所有业务编辑限定于 `core/retrieval/{hybrid_retriever,workflow,planner}.py` 与 `models/{bge_m3_embeddings,llm_models}.py`；保留已有未提交改动。永久回归位于 `tests/unit/test_audit_runtime_repairs.py`、`tests/e2e/test_audit_runtime_api.py`，诊断聚合黄金契约位于 `tests/fixtures/audit_runtime_diagnostics.json`。未增加依赖或修改真实数据库、模型资产。

## Requirement Evidence

| Requirement | Change | Regression evidence |
| --- | --- | --- |
| REQ-009 | 缓存命中也深拷贝 Document 与嵌套 metadata；复制失败时绕过缓存 | sync/async cold → warm mutation → warm 均保持原内容，底层只执行一次 |
| REQ-010 | key 包含实际 URI、collection、已加载 embedding 指纹或不触发模型加载的配置来源；模型/head 和索引版本参与隔离；未知/不可序列化身份绕过缓存 | collection/model/head/URI 参数矩阵、未知身份重复实时检索、禁止属性加载模型；API 上传两个 collection 后分别检索不会命中对方缓存 |
| REQ-011 | workflow 首选显式 outcome；旧实现 wrapper 在实际 task/线程中清空、调用、捕获、finally reset；逐 query/facet/retry 汇总，并保留无诊断调用的未知槽位 | 原生 async、sync-only worker、旧签名、无 info、失败、并发与 retry；golden 固化 any-degraded、混合通道状态 `partial`；完整 cache-hit 必须所有调用均已知且命中 |
| REQ-012 | 有变换的异步请求使用 `asyncio.to_thread`；保持变换失败回原 query | 实际运行线程检测、Event 控制变换阻塞期间事件循环继续推进、异常回原 query |
| REQ-016 | RAPTOR 纠正计划仍受 `RAPTOR_ENABLED` 约束 | sync/async 关闭时空证据重试不实例化 store、不启用 summary；开启时仍可用 |
| REQ-017 | 每个同步检索线程各自 `copy_context().run` | 相同显式 plan 的 sync/async graph 都获得 use_ppr=True 与相同 facets |
| REQ-018 | Flag/Auto 各自初始化锁；等待同一次加载；Auto 仅在 tokenizer 就绪后发布；失败保持粘性 | Event 固定并发成功/失败；Flag 只构造一次；Auto 返回完整 pair；QueryRepresentation 失败保留 dense/sparse=None、degraded=True |
| REQ-021 | 删除覆盖显式 model_name 的 post-init 赋值，保留已有动态默认工厂 | 未指定取配置默认，显式 LLMConfig/custom factory 模型不被覆盖 |

AutoModel 修改前并非只凭同构代码推断：红测把 tokenizer 初始化暂停，第二调用直接返回 `(model, None)`，未等待完整初始化。该可复现同因缺陷才被纳入 REQ-018 修复。

## Execution Environment

测试在 `/tmp/rag-fix-20261003-xjiustm7` 隔离副本执行，源码按本组所属文件同步。使用已有虚拟环境与 `/home/outsiderzz/.local/bin/uv run --frozen --no-sync`，开启 API embedding/离线模型模式，以 fake manager、fake LLM 和 tests/conftest.py client 运行，不依赖真实 Milvus/Ollama。PATH 显式包含 uv 所在目录，未输出密钥。

## Red and Green Results

| Phase | Command after `uv run --frozen --no-sync` | Result | Log |
| --- | --- | --- | --- |
| Red unit | `python -m pytest tests/unit/test_audit_runtime_repairs.py -q` | 21 failed / 3 passed；覆盖全部 8 项的原缺陷 | `/tmp/rag-fix-20261003-xjiustm7/runtime-red.log` |
| Red API | `python -m pytest tests/e2e/test_audit_runtime_repairs.py -q` | 1 failed；collection-b 实际返回 collection-a 文档 | `/tmp/rag-fix-20261003-xjiustm7/runtime-e2e-red.log` |
| Green initial | `python -m pytest tests/unit/test_audit_runtime_repairs.py tests/e2e/test_audit_runtime_api.py -q` | 25 passed | `/tmp/rag-fix-20261003-xjiustm7/runtime-green.log` |
| Green diagnostics boundaries | 同上，增加显式 outcome/异常/旧签名/黄金契约/Event 回归后 | 32 passed | `/tmp/rag-fix-20261003-xjiustm7/runtime-completion-green.log` |
| Green concurrent failure | `python -m pytest tests/unit/test_audit_runtime_repairs.py -q -k initialization` | 5 passed / 28 deselected；增加 Flag/Auto 并发失败分支 | `/tmp/rag-fix-20261003-xjiustm7/runtime-initialization-completion.log` |
| Review boundary red | `python -m pytest tests/unit/test_audit_runtime_repairs.py -q -k cache_hit_requires_diagnostics` | 2 failed / 2 passed / 33 deselected；已知命中 + 未知诊断在 sync/async 均误报完整命中 | `/tmp/rag-fix-20261003-xjiustm7/runtime-cache-coverage-red.log` |
| Review boundary green | `python -m pytest tests/unit/test_audit_runtime_repairs.py tests/unit/test_retrieval_frontier_workflow.py tests/e2e/test_audit_runtime_api.py tests/e2e/test_retrieval_workflow_e2e.py -q` | 59 passed；包含全部 37 unit + 1 API 新增场景及 21 项既有 workflow 回归 | `/tmp/rag-fix-20261003-xjiustm7/runtime-cache-coverage-green.log` |
| Existing regressions | 见下方完整命令 | 79 passed | `/tmp/rag-fix-20261003-xjiustm7/runtime-existing-regressions.log` |

API 文件在红测后改名为 `test_audit_runtime_api.py`，避免 pytest 非 package 导入模式下与 unit 同 basename 冲突。新增永久场景最终共 37 unit + 1 API；独立复核的边界修复后，这 38 项与 21 项既有 workflow 场景一轮通过。既有回归命令：

```bash
uv run --frozen --no-sync python -m pytest \
  tests/unit/test_stage23.py::TestRetrievalCache \
  tests/unit/test_retrieval_frontier_workflow.py \
  tests/unit/test_retrieval_frontier_planner.py \
  tests/unit/test_retrieval_frontier_graph_ppr.py \
  tests/unit/test_retrieval_frontier_representation.py \
  tests/unit/test_retrieval_benchmark_channels.py \
  tests/unit/test_retrieval_m3_modernization.py \
  tests/unit/test_flagembedding_dependency.py \
  tests/e2e/test_retrieval_workflow_e2e.py -q
```

存在三个既有第三方 warning（SWIG 两项、jieba 的 pkg_resources 一项），未通过过滤隐藏。AST 解析和本组 `git diff --check` 通过。当前测试环境未安装 ruff，因此本组没有宣称 lint 已通过；最终全量矩阵和独立实现复核由主 Agent 汇总执行。未执行 GPU、真实模型性能或生产检索验证，不将 fake 结果外推为模型质量收益。

## Review Notes and Patch Boundaries

缓存身份构造不访问 embedding_function 属性、不连接数据库；已有 embedding 才复用其 fingerprint。配置来源与已初始化模型指纹切换时可能额外一次冷缓存 miss，这是安全身份更新，不能复用不明身份条目。`partial` 表示聚合的通道状态不全相同或部分调用未发布诊断；具体降级仍独立由 any-degraded 决定。独立 Defender 发现并实际复现的 Medium 覆盖遗漏已用新红测固定：每次调用保留 execution 槽位，未知保持 `None`，只有所有调用均已知且命中才能声明完整 cache-hit；覆盖不全时 identity 为 `None`。全部未知的旧 retriever 保持 `None` / `{}` 兼容语义，不合成 0 分，也不因诊断缺失拒绝有效证据。

Defender 对该边界独立复验：11 项诊断定向回归通过；另以 mixed / all-known / all-unknown / all-failed × sync / native async / sync-only worker 共 12 场景确认输出、父 ContextVar 恢复及工作树/隔离副本内容一致。实现复核记录见 `review/runtime-implementation.md`，当前状态为 verified，不声称 commit / merge closed。

建议拆分 C1 缓存/线程上下文（REQ-009/010/017）、C2 workflow/开关（REQ-011/012/016）、C3 模型初始化/配置（REQ-018/021）三个可独立审查 patch，并按需求拆分本组测试文件中的对应场景，满足 PR 行数限制。没有提交、发布或部署。
