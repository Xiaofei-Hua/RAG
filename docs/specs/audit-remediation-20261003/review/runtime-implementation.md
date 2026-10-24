# Runtime Implementation Review

## Scope and Verdict

独立复核日期：2026-10-03。评审者为 A 组实现者，未参与运行时组实现。本轮只读业务代码，对照 design v2、runtime-validation.md 与原审计 REQ-009/010/011/012/016/017/018/021。检查当前工作树而非只看 HEAD diff，避免把用户原有改动误归属本次修复。

未发现运行时组残留的 Critical/High。发现 1 项 Medium 的多查询诊断覆盖缺口 RIR-01，原实现者已补齐 unknown execution 槽位及永久回归，独立复验通过；本次范围内无剩余实现阻塞。本报告不把设计接受或本地绿色等同于已提交/合并。

## Findings

### RIR-01 — Unknown child executions can be reported as a complete cache hit

- **id**: RIR-01
- **severity**: Medium
- **location**: `core/retrieval/workflow.py:345`、`:468`、`:596`、`:626`（首次实现复核时位置）
- **symptom**: 成功但未发布 execution 的旧 retriever 子调用被转换为 `executions=()`。多个 facet 的其余调用发布 cache_hit=True 时，最终 all(...) 只覆盖已知 execution，错误声称本次所有调用命中缓存，identity 也只表示一个已知子调用。
- **impact**: 兼容旧 retriever 且各分支 execution 覆盖不一致时，诊断可过度声称缓存完整命中；查询文档未丢失，父请求上下文未串扰。默认 Hybrid 的每次调用都会发布 execution，因此不提升为默认主链路 High。
- **root_cause**: 聚合保存了已知诊断列表，却没有保存实际子调用数量或未知槽位。
- **recommendation**: 每次调用保留一个 execution 槽位，允许 None；完整 cache hit 必须所有槽位均已知且全部命中。任何 unknown 时不能声称完整 identity；已有通道诊断标 partial，全部未知保留 None/{} 的兼容语义。未知诊断不等于失败，更不转为数值 0。
- **verification**: 独立 inline 探针使用 `plan.facets=('first','second'), retry_budget=0`。同一个旧 retriever 对 first 发布 `RetrievalExecutionInfo(identity='first', statuses=(('dense','cache_hit'),), cache_hit=True)`，对 second 只返回 Document；两条证据 relevance=.99。sync 与 async 均实际输出 `degraded=False, should_generate=True, retrieval_cache_hit=True, retrieval_identity='first'`。每个任务先清空/最终 reset，所以不是旧父 ContextVar 污染。待修复永久回归应断言 cache_hit=False、identity 未知/覆盖不完整，文档和原有安全降级语义保留。
- **status**: accepted / implemented / independently verified；无 commit，不冒称四列齐全的 closed。补丁在 `workflow.py:345`、`:468` 保留每次调用槽位，在 `:596`、`:597`、`:635` 区分已知与完整覆盖。独立复验见下文。

## Five-Step Decision

1. 事实成立：两个 wrapper 明确丢弃 None execution，而聚合只对剩下的元素执行 all。
2. 可触发：实际 RetrievalWorkflow sync/async 与 fake 旧接口复现；兼容缺少 execution 的 retriever 本就在设计范围内。
3. 成本与影响：Medium 的可观测性错误，修复为局部聚合覆盖语义，成本低。
4. 范围：属于 REQ-011“每次执行显式诊断”和 runtime-validation“每次执行均命中才完整缓存命中”的约定。
5. 替代：unknown 槽位或独立总调用计数均可等价修复，不需要改存储、引入新服务或将旧接口整体判故障。裁决 accepted。

## Independently Checked Controls

| Requirement | Code Evidence | Independent Result |
| --- | --- | --- |
| REQ-009 | `hybrid_retriever.py:733` cache_get 与 `:749` cache_put | 两边深拷贝并捕获复制错误；永久 sync/async warm mutation 回归重跑通过 |
| REQ-010 | `hybrid_retriever.py:692` backend identity；`documents/milvus_db.py:286` lazy constructor、`:458` 配置来源 | 以真实 MilvusManager + fake 配置创建 key，embedding_function PropertyMock 调用 0、_connect 调用 0、_embedding_fn/_client 均 None。已加载 head 指纹切换改变 key；不可序列化 head 使 key=None 安全绕过 |
| REQ-011 | `workflow.py:326`、`:350`、`:443`、`:472` | 原生 task 与 sync-only worker 均在实际执行上下文 clear/capture/reset；独立 all-failed sync/async 输出 degraded=True、should_generate=False、cache_hit=False，父 ContextVar 精确恢复 |
| REQ-012 | `workflow.py:398`、`:538` | 变换移到 to_thread，原 helper 失败回原 query；Event 受控阻塞期间其他协程继续推进，永久回归重跑通过 |
| REQ-016 | `planner.py:96` for_retry | enable_raptor 重试与全局开关相交；关闭时 summary_weight=0，开/关和 sync/async 回归通过 |
| REQ-017 | `hybrid_retriever.py:1638`、`:1652`、`:1661` | 各 submit 独立 copy_context().run，不复用同一个 Context 对象；显式 PPR/facets 的 sync/async 一致性回归通过 |
| REQ-018 | `bge_m3_embeddings.py:169`、`:197`、`:232` | Flag 初始化双检锁；Auto 始终锁住完整 model/tokenizer pair 后发布。Event 控制成功和失败分支均只构造一次，等待者不提前返回半成品 |
| REQ-021 | `llm_models.py:62` | model_name 使用动态 default_factory，post-init 仅填 API defaults，不覆盖显式参数；配置/custom factory 永久回归通过 |

BGE 失败不在底层编码器内伪造向量：QueryRepresentationProvider 捕获加载失败后 dense/sparse/colbert 为 None、degraded=True；Hybrid 的 dense/sparse/graph 外层与 Markdown late-chunking 边界维持已有安全回退。初始化失败是粘性的，后续请求不会反复加载；未声称锁能终止挂起的第三方构造器。

缓存身份冷态使用配置来源，实际 embedding 发布后使用已加载指纹，可能出现额外一次 cache miss；这是安全更新，不是跨身份复用。默认 Milvus 构造只保存配置，检查身份未连接存储或调用真实模型。检查中的 fake 字符串都为测试标识，未读取或输出实际密钥。

## Verification

独立 targeted run 位于 `/tmp/rag-fix-20261003-xjiustm7`，没有同步或更改运行时业务文件：

```bash
PYTHONDONTWRITEBYTECODE=1 EMBEDDING_PROVIDER=api HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
uv run --frozen --no-sync python -m pytest tests/unit/test_audit_runtime_repairs.py -q
```

结果：33 passed，2.38 秒；日志 `/tmp/rag-fix-runtime-defender-check.log`。另有两组 inline Python 独立探针：真实 MilvusManager 无加载身份探针，以及多 facet 已知/未知 execution 与全失败探针。探针没有真实模型、网络或数据库调用。

同一隔离环境独立执行 `python -m pytest tests/e2e/test_audit_runtime_api.py -q`，结果 1 passed，6.09 秒；日志 `/tmp/rag-fix-runtime-defender-api.log`。测试经实际上传与检索 API、fake manager 和真实 Hybrid 验证两 collection 不互用缓存；保留 3 个既有 SWIG/jieba 第三方 warning，未为绿色而过滤。

RIR-01 修复后先核对工作树与隔离副本的 workflow / 新测试 SHA-256 一致，再执行诊断子集：

```bash
uv run --frozen --no-sync python -m pytest tests/unit/test_audit_runtime_repairs.py -q \
  -k 'cache_hit_requires or diagnostics_do_not_inherit or legacy_retriever or explicit_outcomes'
```

结果 11 passed / 26 deselected，1.85 秒，日志 `/tmp/rag-fix-runtime-defender-coverage-tests.log`。独立 inline 探针覆盖 mixed / all-known / all-unknown / all-failed 四种诊断覆盖，分别走 sync、native async 与 sync-only worker，共 12 个场景；日志 `/tmp/rag-fix-runtime-defender-coverage-probe.log`。mixed 均输出 cache_hit=False、identity=None、dense=partial，保留 2 条文档、should_generate=True、degraded=False；all-known 才声称完整命中；all-unknown 保持 None/{}；all-failed 保持 degraded=True 和拒绝无证据生成。全部场景恢复父 ContextVar。未扩大测试到真实模型或存储。

## Limits

本报告没有重跑完整矩阵或真实模型性能测试。真实 GPU OOM、远端 Redis/Milvus 服务、部署配置和远端 CI 不在此次只读复核中。RIR-01 是兼容分支 Medium，不以假设提升严重性；其修复及 8 项原需求在本次阅读与定向验证范围内符合设计，仍由主 Agent 汇总全量回归及提交状态。
