# Defender Preliminary — FlagEmbedding Deployment Hardening

**预核验对象**: `requirements.md` / `design.md` / `tasks.md` v1
**预核验日期**: 2026-08-25
**独立性声明**: 本报告在未读取、未等待 critic findings 的前提下完成；它不代替正式
`defender.md` 的逐条裁决。

## 1. Preliminary conclusion

保留 FlagEmbedding 与消除 `requirements.txt` 双重事实源的主方向有充分代码和锁文件依据。
FlagEmbedding 1.4.0 不是可删的闲置依赖：当前 BGE-M3 的 dense 查询、训练 sparse head 和
ColBERT head 均经过 `BGEM3FlagModel` 前向。本地冻结环境也证明顶层类可导入，实测
wall 6.83 s、peak RSS 976160 KiB，所以 v1 的冷路径预算基本可信。

但 v1 还不应直接进入编码。预核验发现三个需在正式评审中闭合的设计边界：

1. **潜在 High — 旧 release 保留承诺未落到裸机/离线更新拓扑**：两个入口都在
   runtime smoke 前改写目标代码或 `.venv`，单纯把 smoke 插到 sync 之后不能保证
   REQ-FDH-005 的“保留旧 release”。
2. **潜在 High — WSL 已存在 release 可绕过继承的 smoke**：`prepare_release()` 对带 marker
   的 release 直接返回，同 commit 复用后的 distribution 损坏/导入不兼容不会再被
   staged `deploy.sh` 发现。
3. **门禁级测试/状态缺口 — 两个 BGE factory 及 degraded 传播未完整覆盖**：
   `_get_local_embeddings()` 之外还有 `get_bge_m3_embeddings()` 可直接构造 adapter；且当
   query representation 失败但 BM25 存活时，当前 execution/workflow 的顶层
   `degraded` 未必折叠 representation 的失败。必须用永久回归测试锁定“不抛出、
   存活腿继续、缺失向量为 `None`、不伪造 0 分、不自动外发”。

## 2. Fact basis and 5-step pre-check

| 设计主张 | 步骤 1：事实核验 | 步骤 2：可触发边界 | 步骤 3–5：成本、范围与等价替代 | 预判 |
|---|---|---|---|---|
| FlagEmbedding 是 BGE-M3 本地能力的真实依赖 | `pyproject.toml:75-80` 将其置于 `local-models`；`models/bge_m3_embeddings.py:167-181` 导入/创建 `BGEM3FlagModel`，`:251-315` 用同一对象输出 dense/sparse，`:328-358` 输出 ColBERT | 默认 BGE-M3 或 native sparse/ColBERT 启用时必然可达；dense 也不是当前独立的 transformers 路径 | 删除后需重写 adapter/复现 head，成本高且可能改变向量契约；无等价低成本替代 | **supported** |
| `pyproject.toml` + `uv.lock` 是唯一依赖事实源 | `requirements.txt:4-5` 仍主动宣传 `pip install -r`，且 `:35-45` 只列 ST/transformers/torch；`uv.lock:1347-1364` 锁定 FlagEmbedding 1.4.0 与 sdist/wheel hash | 只要操作者相信根文件的安装说明就可触发部分本地栈 | 删除漂移文件成本低；对非官方 pip 消费者是可见删除，CHANGELOG + frozen uv 迁移是合理缓解 | **supported** |
| local 包含、base/dev/API-only 排除本地栈 | `tests/unit/test_ci_dependency_routing.py:124-150` 已对冻结 export 建立契约；本次实际 `uv export --frozen` 也验证 base/dev/API-only 无 FlagEmbedding/torch/ST/transformers，local 全部包含 | 所有 profile export/sync 都可直接触发 | 复用并加强现有 export gate 即可 | **supported** |
| metadata/payload probe 可在不导入 torch 时发现缺包/残包 | 已安装 1.4.0 的 distribution files 真实包含 `FlagEmbedding/__init__.py` 和 `FlagEmbedding/inference/embedder/encoder_only/m3.py` | 删除 distribution 或任一 payload 文件即可构造；`distribution.files is None` 也是合法异常边界 | 低成本。实现必须检查 `files` 和 `locate_file(...).is_file()`，建议同时覆盖顶层 `__init__.py`，否则“入口可导入”的轻量近似不完整 | **supported with bounded revision** |
| production/offline runtime import 可作为发布前门禁 | 当前冻结环境执行 `from FlagEmbedding import BGEM3FlagModel; callable(...)` 成功；实测 6.83 s / 976160 KiB | 包与 torch/transformers 闭包版本不兼容时可达；不实例化模型，不验证权重/GPU | 预算与当前事实吻合；与已有 asset/GPU smoke 组合而非取代它们 | **supported** |
| API-only 可保持零 FlagEmbedding/torch | `run.sh:64-69` 只在 local 分支选 `local-models`；`Dockerfile:45-50` 使用 api-only installer，`:65-71` 显式设 API provider；现有 export gate 禁止本地栈 | API-only 启动/请求可达，新 probe 若只用标准库且不被 API 分支调用，不会触发重 import | 无需新机制；保留 import guard E2E | **supported** |
| `--skip-downloads` 仅表示模型资产 | `deploy_wsl.sh:61-70` 当前 help 只说 local models/assets；`:345-348` 无论 flag 都先运行 staged `deploy.sh` 及 uv sync，`:359-381` 才用 flag 禁止 BGE/reranker 下载，`:698-700` 禁止 Ollama pull | 空 Python/npm cache 的新环境使用该 flag 仍会联网，高概率可达 | 保持 CLI 兼容、改 help/guide 并引导 offline bundle 是等价低成本缓解 | **supported** |

## 3. Potential High boundaries requiring design closure

### PH-01 — Bare-metal/offline smoke 不具有设计所承诺的事务边界

- **步骤 1 核验**: `deploy.sh:143-149` 先在正式 `PROJECT_DIR` 创建 `.env`并就地 sync
  `.venv`；这之后才有可插入 runtime smoke 的位置。`scripts/install_offline.sh:66-90`
  对 upgrade 做 tar backup 后已覆盖目标树，`:101-109` 再就地修改目标 `.venv`；失败时
  `set -e` 退出，没有 trap 恢复。
- **步骤 2 触发**: 锁定 artifact 损坏、磁盘中途耗尽、runtime import 依赖不兼容均会在
  旧树/旧 venv 已被改写后触发。`docs/deployment/offline.md:56-58` 也明确要求操作者失败后
  手工解压备份，证明“自动保留可用旧 release”现在不成立。
- **步骤 3 成本/影响**: 影响是生产升级失败后无法直接启动旧版，预判至少 High；
  修复为中高成本，不是新增一行 verifier 能闭合。
- **步骤 4 范围**: REQ-FDH-005 显式覆盖裸机/WSL/离线，不能作为历史问题简单转出。
- **步骤 5 等价替代**: 二选一才可闭合：
  1. 优先：sync + smoke 在同文件系统的 sibling staging release/venv 完成，成功后再原子发布；
  2. 若本 feature 不授权重构裸机/离线 installer，则必须收窄 REQ-FDH-005 和 rollback
     文字，如实声明只有 WSL staged release 自动保留，离线 upgrade 仅保留已校验备份并
     需人工恢复。这不与当前的 SHALL 等价，需用户/设计者显式选择。

### PH-02 — WSL cached release 绕过 runtime smoke

- **步骤 1 核验**: `deploy_wsl.sh:327-329` 只检查 marker、`uvicorn` 可执行和前端 index 即返回；
  只有新 stage 才在 `:345-348` 运行 `deploy.sh`。
- **步骤 2 触发**: 同 commit release 创建后，人工删除 payload、损坏 site-packages 或导入闭包即可触发。
  v1 只让 WSL “继承 staged deploy.sh smoke”，因此复用分支不可达该门禁。
- **步骤 3 成本/影响**: 可在服务切换前使用 release venv 直接运行同一 verifier；约 7 s/1 GiB
  的冷路径成本低于激活损坏 release 的影响。
- **步骤 4 范围**: 属于 REQ-FDH-005 和“环境损坏时可操作诊断”。
- **步骤 5 等价替代**: 把 WSL verifier 放到 `release="$(prepare_release ...)"` 之后、
  `prepare_local_models`/激活之前，而不只依赖新 stage 内的 `deploy.sh`。新 stage 的重复 smoke
  可通过让 `deploy.sh` 和 WSL 调用同一函数/脚本来保持单一契约。

## 4. Hot-path and factory boundary

### 4.1 Existing degradation is real, but the design must name both factories

`models.embedding_models._get_local_embeddings()` 不是唯一 adapter 构造口：
`models/bge_m3_embeddings.py:449-467` 的 `get_bge_m3_embeddings()` 也可直接创建
`BGEM3Embeddings`，并被 `core/retrieval/hybrid_retriever.py:1138-1141` 的兼容 sparse 路径调用。
`HybridRetrieverConfig.enable_query_reuse` 默认为 false（`:167-169`），低层无 plan 调用会到达该路径，
因此这不是理论上的不可达分支。

最小且对等的实现选择是把轻量 `require_flagembedding(runtime_import=False)` 放到
`BGEM3Embeddings.__init__` 或者两个 factory 共享的单一 helper，而不是只在
`_get_local_embeddings()` 中插入。API-only 只要不构造该 class 就不会受影响。

### 4.2 No-throw fallback exists

- `core/retrieval/hybrid_retriever.py:1456-1474` 会捕获 embedding factory/representation 的任何异常，
  返回 dense/sparse/colbert 缺失且 `degraded=True` 的 request-local representation。
- `:1050-1053` 遇到 `dense=None` 时返回空 dense 腿；`:1133-1143` 遇到 sparse 缺失时转
  legacy BM25；`:630-643` 和 `:1610-1614` 也对各腿异常密封。
- `core/retrieval/hybrid_retriever.py:500-510` 在无分数时用 `relevance_score=None`，
  `core/retrieval/corrective.py:55-63` 对评分不可用返回 `weak + degraded=True`，不伪造 0。

因此“factory ImportError 必然逃出热路径”是错误结论；现有密封是真实的。但 v1 的
测试矩阵只写了 factory 早失败，没有明确写一条“FlagEmbedding probe 失败 + BM25 存活”的
完整回归。另外，`HybridRetriever._publish_execution()` 在 `:862-868` 只传入
`budgets.degraded`，没有折叠 `channel_results.representation.degraded`；workflow 的
`core/retrieval/workflow.py:494-562` 也没有把 `execution.degraded` 并入顶层值。这不会伪造 0
分，且 per-channel status 仍会显示 unavailable，但在 BM25 有结果时可能使顶层
`degraded=False`。正式评审应决定 REQ-FDH-007 要求的“标为不可用”是否包含顶层传播；
若包含，必须修设计和测试。

## 5. Offline closure

离线依赖闭包的基础实现是真实的：

- `deploy.sh:214-221` 使用隔离 `UV_CACHE_DIR` 和临时 venv 执行 frozen local sync，因此会预热
  FlagEmbedding 及其选定的兼容 artifact/运行时闭包；
- `deploy.sh:254-260` 将 cache 内文件纳入 `SHA256SUMS` 后再打包；
- `scripts/install_offline.sh:35-64` 先验平台/ABI/全包 hash，`:101-109` 使用 bundled cache
  执行 `uv sync --frozen --offline`，缺 artifact 时 uv 会 fail closed。

所以不需要新造 wheelhouse，也不应把 wheel 提交进 Git。但“bundle 可构建”和“bundle 在
目标机可导入”之间仍需 runtime smoke。最强闭包是在 builder 的隔离 cache venv 内跑一次、
在 target offline sync 后再跑一次；只在 builder 既有项目 `.venv` 中跑 smoke 不能证明新建
bundle cache 的 artifact 可用。这是低成本的 defense-in-depth，应在 design 的 ordering 中明示。

## 6. Performance and security boundaries

- 轻量 probe 必须仅使用 `importlib.metadata`/`pathlib`，不调用 `find_spec` 的嵌套
  module 路径，避免隐式导入父包。
- runtime smoke 只证明 Python 导入闭包，不实例化 `BGEM3FlagModel`，因此不会读取模型权重或
  访问网络；权重完整性/GPU 仍由已有 model asset 和 CUDA smoke 负责。
- verifier 的失败文案只保留稳定 reason、异常类型和 frozen uv 修复命令，不输出原始
  exception text、index URL 或任何 env 值，这与 v1 安全边界一致。
- 当前实测支持 `<15 s` / `<1.5 GiB` 冷路径预算；但 1 GiB RSS 意味着不能在
  `/health`、request 或并发 worker 内重复导入。

## 7. Required test additions before implementation is defensible

1. probe：`PackageNotFoundError`、`files=None`、RECORD 有路径但磁盘缺文件、缺 `__init__.py`、
   缺 `m3.py`、版本不可读、healthy，失败均为 `available=False/degraded=True`。
2. runtime require/CLI：顶层 import 失败、`BGEM3FlagModel` 非 callable，stderr 不含 canary secret/原始
   exception message，且修复命令带 `--frozen --extra local-models`。
3. factory：`_get_local_embeddings()` 与 `get_bge_m3_embeddings()` 都在 adapter 构造时触发轻 probe；
   非 BGE local 不要求 FlagEmbedding；API-only 不导入 probe/package。
4. hot path：FlagEmbedding 不可用、dense 失效、BM25 有结果时，请求不抛出，返回存活证据，
   dense channel unavailable，sparse contributed，不出现 synthetic 0，且不调用 DashScope。
5. deployment ordering：裸机、新 WSL release、cached WSL release、offline first install/upgrade 分别断言
   verifier 使用的精确 venv，且位于模型下载/制品发布/服务激活/成功消息之前。
6. offline 事务性：在 runtime smoke 故意失败时，比对旧 release 代码、`.venv`、`.env`、
   `data/` 的指纹；如果选择“备份 + 人工恢复”契约，则测试和文档必须与收窄后的
   requirement 一致。

## 8. Honest finite boundaries

- 顶层 class import 不证明模型权重可加载、CUDA kernel 匹配或训练 head 完整；本 feature 只能与
  已有资产/GPU gate 组合提供完整发布信心。
- 离线 bundle 仍绑定 OS/Python patch/ABI，不是跨平台 wheelhouse；新 probe 不能改变该边界。
- FlagEmbedding 1.4.0 自身带来 accelerate/datasets/ir-datasets/peft/protobuf/ST/torch/transformers
  闭包（`uv.lock:1350-1359`）；保留完整 BGE-M3 能力意味着 local 新环境仍需下载这些
  锁定 artifact。本修复消除的是人工补装和首请求才失败，不是 local 栈的必要下载体积。
- 删除 `requirements.txt` 会打破仓库外未声明的 pip 自动化；CHANGELOG 和迁移命令可缓解，
  但无法使这类非官方消费者无感。
