# Critic 报告 — FlagEmbedding Deployment Hardening

**评审对象**: `docs/specs/flagembedding-deployment-hardening/design.md` (v1)
**评审模式**: 完整 critic（BGE-M3/query representation 热路径 + 部署门禁）
**评审日期**: 2026-08-25
**独立性**: findings 由独立 critic 子 Agent 核验并返回，本文件按标准 schema 归档其结果。

## 摘要

- Critical: 3 条
- High: 5 条
- Medium: 0 条
- Low: 0 条
- 结论: **必须修订出 v2，Critical/High 裁决闭合前不得编码**

## Findings

### F-01 — Bare-metal 原地 sync 无法兑现旧 release 保留承诺

`issue (blocking, must-fix)`

- **id**: F-01
- **severity**: Critical。按模板 §2(a)，REQ-FDH-005 的目标 SHALL 在该方案下仍不成立：
  smoke 失败时正式 `.venv` 已被原地修改。
- **location**: `docs/specs/flagembedding-deployment-hardening/design.md:105-115,152-164,227-242`；
  `deploy.sh:143-161`；发布失败与回滚不变量。
- **symptom**: bare-metal `deploy.sh` 在 runtime smoke 前已对当前项目 `.venv` 执行 sync；强制
  smoke 失败后，不能继续使用原环境，也没有自动恢复步骤。
- **impact**: 升级窗口内旧应用可能无法重启；设计宣称的“旧 release/数据保留”与真实拓扑冲突，
  使目标部署 bug 未闭合。
- **root_cause**: v1 把 WSL 的 versioned staged release 语义错误推广到原地 bare-metal 入口。
- **recommendation**: 要么在 sibling staging venv 完成 sync+smoke 后再发布，要么收窄
  REQ-FDH-005，明确 bare-metal 只保证 smoke 在模型/服务操作前失败且 `.venv` 可由 frozen sync 重建，
  不宣称自动保留旧 release。
- **verification**: 预置旧 venv/data canary 并强制 verifier 失败；若选择事务方案则断言 canary 不变；
  若收窄契约则静态测试必须断言文档不再承诺原子回滚，并断言模型/服务操作未发生。
- **status**: open

### F-02 — Offline upgrade 在 smoke 前覆盖目标，失败不会自动恢复

`issue (blocking, must-fix)`

- **id**: F-02
- **severity**: Critical。按模板 §2(a)，REQ-FDH-005/008 对 offline 的“保留旧 release/data”
  目标在方案下仍可复现失败。
- **location**: `docs/specs/flagembedding-deployment-hardening/design.md:112,163,237-242`；
  `scripts/install_offline.sh:66-111`；offline integrity/rollback 契约。
- **symptom**: upgrade 先生成 tar backup，随后覆盖 target tree 并原地 sync `.venv`；新增 smoke 若失败，
  `set -e` 只退出，不自动解压 backup。
- **impact**: 目标目录处于部分升级状态，操作者需手工恢复；与设计承诺冲突并扩大新 smoke 的失败面。
- **root_cause**: v1 未区分“存在可恢复备份”和“旧 release 自动保持可运行”两种语义。
- **recommendation**: 使用 sibling staging + 成功切换，或收窄需求为“upgrade 在任何 mutation 前生成并校验
  rollback archive，smoke 失败不宣告成功且给出人工恢复路径”；不得继续声称自动保留 target。
- **verification**: 强制 offline verifier 失败；事务方案断言 target 全字节不变，备份方案断言 backup 在
  target mutation/smoke 前创建、成功消息不出现且文档给出恢复命令。
- **status**: open

### F-03 — Smoke 不校验锁定版本/API，且当前 adapter 使用错误设备参数名

`issue (blocking, must-fix)`

- **id**: F-03
- **severity**: Critical。按模板 §2(a)，旧版/不兼容版可通过 proposed smoke，目标 bug 会推迟到
  首次 `encode()`；同时当前 FlagEmbedding 1.4.0 constructor 的公开参数是 `devices`，代码传入
  `device` 后被 `**kwargs` 吞掉，配置不会控制 target devices。
- **location**: `docs/specs/flagembedding-deployment-hardening/requirements.md:61-71,73-83`；
  `docs/specs/flagembedding-deployment-hardening/design.md:63-88`；
  `models/bge_m3_embeddings.py:175-181`；FlagEmbedding 1.4.0
  `M3Embedder.__init__(..., devices=..., **kwargs)` / `encode(...)` contract。
- **symptom**: `--skip-sync` 环境装有错误版本但 payload/class callable 时 probe 通过；或者
  `BGE_M3_DEVICE=cpu` 被作为无效 `device` 属性保存，FlagEmbedding 仍自动选择 CUDA/全部设备。
- **impact**: 新环境仍可能首请求失败；CPU/单卡约束失效可触发 OOM 或不可预测的多设备执行。
- **root_cause**: v1 把“distribution/class 存在”误当成“与 lock 及 adapter 调用契约兼容”。
- **recommendation**: 从当前 release `uv.lock` 读取并精确比较 FlagEmbedding 版本；runtime smoke 使用
  `inspect.signature` 验证 constructor 的 `devices` 与 encode 的 `return_dense/return_sparse/`
  `return_colbert_vecs/max_length`；adapter 改传 `devices=self.device`。
- **verification**: fake distribution 版本漂移、缺参数的 fake class 均 fail；constructor spy 断言只收到
  `devices`；真实冻结环境 signature smoke 通过。
- **status**: open

### F-04 — WSL cached release 绕过 staged deploy smoke

`issue (blocking, must-fix)`

- **id**: F-04
- **severity**: High。按模板 §2(a)，缓存/进程重启边界未覆盖，常见复用路径可激活损坏环境。
- **location**: `docs/specs/flagembedding-deployment-hardening/design.md:103-115`；
  `deploy_wsl.sh:322-357,688-700`；release cache invalidation 门禁。
- **symptom**: `.rag-release`、uvicorn、web index 存在时 `prepare_release()` 直接返回，不再运行 staged
  `deploy.sh`；site-packages 后续损坏时同 commit 部署仍跳过 smoke。
- **impact**: 损坏 release 可被报告为 already current，问题留到运行时。
- **root_cause**: v1 仅通过新 stage 继承 smoke，没有在每次 activation/no-op verification 前重验。
- **recommendation**: `prepare_release` 返回后、model/GPU/activation 之前始终使用该 release venv 执行
  runtime verifier；cached 与新 release 共用相同命令。
- **verification**: 构造有效 marker 但缺 payload/版本漂移的 cached release，断言不激活、不报告 current、
  旧 active release 不变。
- **status**: open

### F-05 — 外层 factory probe 可被 direct BGE singleton 路径绕过

`issue (blocking, must-fix)`

- **id**: F-05
- **severity**: High。触及 core 降级矩阵的请求级查询表示，按模板附加约束不得低于 High。
- **location**: `docs/specs/flagembedding-deployment-hardening/design.md:117-124`；
  `models/bge_m3_embeddings.py:449-467`；`core/retrieval/hybrid_retriever.py:1138-1144`。
- **symptom**: 只在 `_get_local_embeddings()` 探测时，`get_bge_m3_embeddings()` 仍可直接创建 adapter，
  native sparse/兼容低层路径直到前向才发现缺包。
- **impact**: 错误仍远离安装入口；不同调用路径产生不同诊断时序。
- **root_cause**: v1 未枚举两个实际 BGE adapter factory 和 `_ensure_flag_model` 防线。
- **recommendation**: 两个 factory 共用轻量 require，并在 `_ensure_flag_model` 前保留 defense-in-depth；
  不在 constructor 本身强制，以便无模型依赖的 fake 单元测试构造 adapter。
- **verification**: 两个 factory 均在 adapter 发布前 probe；direct sparse path 缺包时不抛出检索边界、
  BM25 存活、不调用 DashScope、无 synthetic 0。
- **status**: open

### F-06 — Metadata 异常没有完整映射为稳定 degraded status

`issue (blocking, must-fix)`

- **id**: F-06
- **severity**: High。按模板 §2(a)，环境损坏边界和必要回归测试缺失；原始异常可能逃出热路径诊断。
- **location**: `docs/specs/flagembedding-deployment-hardening/requirements.md:61-65,79-83`；
  `docs/specs/flagembedding-deployment-hardening/design.md:63-88`。
- **symptom**: `distribution.files is None`、METADATA 版本读取异常、`locate_file()` OSError 等未被逐一规定，
  实现容易抛原始异常或把损坏环境判 healthy。
- **impact**: 部署错误不稳定，可能泄露绝对路径/第三方文本；运行时 fail-safe 状态不一致。
- **root_cause**: v1 只定义 distribution missing 和单一 payload missing 的 happy-path 分支。
- **recommendation**: 所有 metadata/files/path/version 异常映射到枚举 reason、
  `available=False,degraded=True`；日志/CLI 只输出 reason 与异常类，不输出原始文本。
- **verification**: 注入 `files=None`、UnicodeError、OSError、缺 init/m3 payload；断言稳定状态、退出码和
  secret/path canary 不出现在 stdout/stderr。
- **status**: open

### F-07 — Offline bundle smoke 没有验证新建 cache venv

`issue (blocking, must-fix)`

- **id**: F-07
- **severity**: High。按模板 §2(a)，离线缓存失效路径未覆盖，existing fake-uv test 无法证明真实 closure。
- **location**: `docs/specs/flagembedding-deployment-hardening/design.md:109-115,197-225`；
  `deploy.sh:214-223`；`tests/unit/test_deployment_contract.py:370-495`。
- **symptom**: 若只在主项目 `.venv` 执行 smoke，主 venv healthy 但 bundle cache 漏 FlagEmbedding 时仍可
  产出制品；现有 round-trip fake uv 总是成功。
- **impact**: 气隙目标安装才发现缺 artifact，无法联网修复。
- **root_cause**: v1 没把 verifier 绑定到 bundle builder 的隔离 `UV_PROJECT_ENVIRONMENT`。
- **recommendation**: cache sync 后、删除临时 venv和生成 hash 前，用该 cache venv 运行 runtime verifier；
  target sync 后使用 target venv 再验，且 `--offline --no-sync`。
- **verification**: 主 venv healthy 但 cache 缺 Flag 时 bundle build 失败；完整 cache 在禁网模式
  build→install→smoke 成功；测试不得访问 registry。
- **status**: open

### F-08 — Representation failure 未折叠到 execution/workflow degraded

`issue (blocking, must-fix)`

- **id**: F-08
- **severity**: High。触及 query representation 热路径和“不可用≠0”不变量；按模板附加约束不得低于 High。
- **location**: `core/retrieval/query_representation.py:24-72`；
  `core/retrieval/hybrid_retriever.py:471-514,862-868`；`core/retrieval/workflow.py:494-562`。
- **symptom**: FlagEmbedding/probe 失败时 representation 是 `degraded=True` 且向量为 None；若 BM25 返回文档，
  `_publish_execution()` 只看 budgets/documents，workflow 只看 plan/decision/filter，顶层可能仍是
  `degraded=False`。
- **impact**: 请求虽然安全返回存活证据，但诊断把依赖不可用误报为完整可用，违反降级可观测性契约。
- **root_cause**: representation 状态未并入 `RetrievalExecutionInfo`，execution 状态也未并入 workflow result。
- **recommendation**: `_publish_execution()` 折叠 `channels.representation.degraded`；workflow `_result()`
  折叠 `execution.degraded`，继续保持 `relevance_score=None` 而非 0。
- **verification**: Flag probe/encode 失败 + BM25 有结果时：请求不抛、证据非空、dense unavailable、
  execution/workflow degraded=True、缺失向量/相关性为 None、无 DashScope 调用。
- **status**: open

## Positive evidence

`praise (non-blocking)`：critic 核验确认 FlagEmbedding 1.4.0 是当前 BGE-M3 dense/sparse/ColBERT
真实依赖，local/API-only frozen export 隔离与 lock artifact hash 已有可靠测试；保留依赖的主决策正确。
