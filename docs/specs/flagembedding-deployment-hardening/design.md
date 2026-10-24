# FlagEmbedding Deployment Hardening — Design (v2)

> 对应 `requirements.md` 的 REQ-FDH-001～REQ-FDH-012。v2 已接受并纳入
> `review/critic.md` F-01～F-08 与 `review/defender.md` 的全部 Critical/High 裁决。

## 1. Decisions and Non-goals

### 1.1 Confirmed decisions

| Decision | Choice | Rationale |
|---|---|---|
| FlagEmbedding | 保留在 `local-models` | 默认 BGE-M3 dense/native sparse/ColBERT 真实依赖它，直接删除会改变向量与检索能力 |
| Python source of truth | `pyproject.toml` + `uv.lock` | 仓库强制使用 uv；消除手工 requirements 漂移 |
| Missing dependency behavior | 部署 fail-fast；运行时返回可操作 ImportError，由既有检索边界降级 | 不静默切 API，避免数据外发；不创建不兼容向量 |
| Verification depth | 开发启动做 metadata/payload probe；生产/离线再做一次 runtime import | 开发热启动避免约 1 GiB 的重型 import；发布前验证真实导入兼容性 |
| Compatibility | 精确匹配 `uv.lock` 版本并验证 adapter 所需 signature | class callable 不足以阻止旧版/不兼容版推迟到首请求失败 |
| WSL `--skip-downloads` | 保持 CLI，修正文案为“仅模型资产” | 避免不必要 breaking rename；完全气隙已有独立 bundle 入口 |
| API-only | 保持零 FlagEmbedding/torch | 不扩大镜像和数据边界 |
| Bare-metal rollback | 原地 sync；只承诺模型/服务操作前 fail-fast | 当前入口没有 staged venv，不虚构自动回滚 |
| Offline rollback | mutation 前校验 backup；失败后人工恢复 | 当前 installer 不是原子 release switch；不得输出成功 |

### 1.2 Explicit non-goals

- 不实现 transformers dense fallback。FlagEmbedding 缺失属于损坏的 local release；在未知 adapter
  差异下切换 encoder 可能污染已有 Milvus 向量空间。
- 不在稳态请求热路径执行 distribution 扫描或完整 import；检查发生在 adapter singleton 构造、部署阶段，
  以及绕过 factory 直接构造 adapter 后的首次 lazy model load 防线。
- 不新增 `shared_state`、持久化、collection 字段、环境变量或用户 secret。

## 2. Current Failure Paths

### 2.1 Supported uv path

```text
deploy_wsl.sh
  -> prepare_release()
  -> staged deploy.sh
  -> uv sync --frozen --extra local-models
  -> FlagEmbedding 1.4.0 installed
  -> no explicit package/runtime smoke
  -> service activation
  -> first BGE-M3 forward imports BGEM3FlagModel
```

依赖安装本身正确，但“sync 成功”与“运行时 class 可导入”之间没有门禁。

### 2.2 Legacy split-brain path

```text
requirements.txt (advertises pip install)
  -> torch/sentence-transformers installed
  -> FlagEmbedding absent
  -> local stack looks partially present
  -> BGE-M3 adapter constructed lazily
  -> first request raises ModuleNotFoundError
  -> operator manually installs an unpinned package
```

删除该非权威文件，永久测试断言仓库根不再出现这一入口。

## 3. Components

### 3.1 `models/flagembedding_dependency.py`

新增无第三方 import 的依赖探针：

```python
@dataclass(frozen=True)
class FlagEmbeddingStatus:
    required: bool
    available: bool | None
    degraded: bool
    version: str | None
    expected_version: str | None
    reason: str | None
    exception_type: str | None

def inspect_flagembedding(*, required: bool = True) -> FlagEmbeddingStatus: ...
def require_flagembedding(*, runtime_import: bool = False) -> FlagEmbeddingStatus: ...
```

检查顺序与稳定状态：

1. `required=False`：返回 `available=None, degraded=False, reason="not_required"`；
2. 从当前 release 的 `uv.lock` 读取 `name = "flagembedding"` package block 的精确版本；lock 不存在、
   不可读或条目缺失分别映射稳定 reason；
3. `importlib.metadata.distribution("FlagEmbedding")` 并读取 version；distribution 缺失、metadata/version
   解码异常、版本与 lock 漂移均返回 `available=False, degraded=True`；
4. distribution `files` 必须非空，并确认 `FlagEmbedding/__init__.py` 与
   `FlagEmbedding/inference/embedder/encoder_only/m3.py` 均在 RECORD 中且磁盘上是文件；`files=None`、
   `locate_file()` 的 IO 异常或任一缺失都映射稳定 reason；
5. metadata/payload 完整才返回 `available=True, degraded=False`；
6. `runtime_import=True` 时额外执行 `from FlagEmbedding import BGEM3FlagModel`，确认 callable，并用
   `inspect.signature` 验证 constructor 含 `devices`，`encode` 含 `max_length`、`return_dense`、
   `return_sparse`、`return_colbert_vecs`。不实例化 class。

所有边界异常只保存稳定 reason 和 `type(exc).__name__`；不保存/输出 `str(exc)`、绝对路径、env 值、
token 或 index URL。`require_flagembedding()` 抛出专用 `ImportError`，附 frozen uv 修复命令；完整 runtime
import 只在部署/离线冷路径执行。模块只依赖标准库，并暴露独立 runtime class loader 以便密封测试。

### 3.2 `scripts/verify_flagembedding.py`

持久化部署检查器，不是一次性验证脚本。CLI：

```text
python scripts/verify_flagembedding.py [--runtime-import] [--offline]
```

- 默认 metadata/payload probe；
- `--runtime-import` 验证 `BGEM3FlagModel` 与 adapter signature；
- `--offline` 只改变失败提示为 bundled cache 的重建/恢复路径，不触发联网或 sync；
- 成功只打印 package/version 与检查级别；失败写 stderr、退出 1；
- 不加载 BGE-M3 权重、不读取/打印 secret、不访问网络。

### 3.3 Installation entry points

| Entry point | Profile | Verification | Ordering |
|---|---|---|---|
| `run.sh --profile local` | `dev,local-models` | lightweight；即使 `--skip-sync` 也执行 | backend start 前 |
| `run.sh --profile api-only` | `dev,api-only` | 不执行 | — |
| `deploy.sh` | `local-models` | `--runtime-import` | sync 后、模型/前端/systemd 前 |
| `deploy_wsl.sh` | release venv | 每次 `prepare_release` 返回后都执行 `--runtime-import` | cached/new release 的 model/GPU/activation/no-op 前 |
| offline bundle build | isolated cache venv | `--runtime-import --offline` | cache sync 后、临时 venv 删除与 bundle hash 前 |
| `install_offline.sh` | target offline venv | `--runtime-import --offline` | target sync 后、成功消息前 |
| API-only Docker/CI | `api-only` | 不执行 | 保持零 local stack |

所有 Python 命令使用 `uv run --frozen --no-sync`；离线 builder/installer 附 `--offline`。builder smoke
显式绑定其 `UV_PROJECT_ENVIRONMENT` 与 `UV_CACHE_DIR`，target smoke 绑定目标 venv，避免误验主项目环境。

发布语义按真实入口区分：bare-metal verifier 失败发生在模型准备、前端构建和 systemd 操作之前，但原地
`.venv` 可能已变化，需 frozen sync 重建；WSL 使用 versioned staged release，失败不得切换 active；offline
upgrade 必须在任何 target mutation 前创建并校验 rollback archive，失败不宣告成功并输出文档化的人工恢复路径。

### 3.4 Runtime factory diagnostic

`models.embedding_models._get_local_embeddings()` 的 BGE 分支和
`models.bge_m3_embeddings.get_bge_m3_embeddings()` direct singleton 在发布 adapter 前都调用同一轻量
`require_flagembedding(runtime_import=False)`；`BGEM3Embeddings._ensure_flag_model()` 在真实 import 前再保留
一次 defense-in-depth。probe 不放入 constructor，避免破坏不需要真实模型依赖的 fake adapter 测试。

适配 FlagEmbedding 1.4.0 时，constructor 从错误的 `device=self.device` 改为
`devices=self.device`；其余 max length、fp16、dense/sparse/ColBERT 输出契约保持不变。

失败不自动切 DashScope：显式/auto local 已选择本地数据边界，静默外发是不可接受的行为变化。
异常由现有 query representation / hybrid retrieval 边界按降级矩阵处理；不可用信号不产生相关性 0 分。

### 3.5 Degraded propagation

`HybridRetriever._publish_execution()` 把 `channels.representation.degraded` 折叠进
`RetrievalExecutionInfo.degraded`；`RetrievalWorkflow._result()` 再把 request-local execution degraded
折叠进 workflow 顶层。BM25 等存活通道保留真实 score；缺失 dense/relevance 仍为 `None`，不会创建 0。

## 4. Data and State Flow

```text
pyproject.toml + uv.lock
         |
         v
uv sync local-models ----> installed distribution + payload
         |                              |
         v                              v
verify_flagembedding.py ------> available | degraded(reason)
         |                              |
   release continues              fail before publish

first local BGE factory
         |
inspect metadata (once)
   | available                 | unavailable
   v                           v
BGEM3Embeddings            actionable ImportError
                               |
                     existing retrieval degradation boundary
```

本变更无跨节点状态、无 `messages`/`shared_state` 写入、无持久化。`FlagEmbeddingStatus` 是进程内短生命周期
值，不缓存，避免 package environment 在测试替换后出现陈旧状态。

## 5. Failure and Degradation Matrix

| Failure | Behavior | User-visible action |
|---|---|---|
| local frozen sync 无法取得 FlagEmbedding | sync 非零，停止当前 staged release | 修复 registry/cache；重跑同一 uv/deploy 命令 |
| distribution 不存在 | probe `available=False, degraded=True`；部署失败 | `uv sync --frozen --extra local-models` |
| distribution payload 损坏 | reason=`missing_runtime_payload`；部署失败 | 删除损坏 venv/cache 后按 locked profile 重建，不单独 pip |
| runtime import/signature 不兼容 | production/offline smoke 非零 | 只报告稳定 reason/异常类型，按 lock/profile 重建 |
| bare-metal runtime smoke 失败 | 模型/前端/systemd 前停止；原地 venv 可能已变化 | `uv sync --frozen --extra local-models` 重建，不承诺自动回滚 |
| WSL cached/new release smoke 失败 | 不下载模型、不激活、不报告 already current | active release 保持不变，修复 stage/cache 后重试 |
| offline upgrade smoke 失败 | 不输出成功；mutation 前校验 backup 保留 | 按文档人工恢复 backup；不宣称 target 自动未变 |
| 运行中 environment 被破坏 | BGE factory 可操作 ImportError；检索保留成功通道/安全终态 | health/log 排障后重建 release |
| representation 不可用、BM25 存活 | evidence/真实 BM25 score 保留；execution/workflow `degraded=True` | dense/relevance 缺失值保持 `None` |
| trained sparse/ColBERT heads 缺失 | 不属于 package probe；沿用 dense + BM25、ColBERT 不贡献 | 运行 `download_bge_m3.py` 补齐模型资产 |
| API-only | status `available=None`（若调用 probe 时 required=False）；不安装/导入 | 使用 DashScope provider |
| offline cache 不完整 | `uv sync --offline` 非零，不尝试网络 | 在匹配在线机构建完整 bundle |

“FlagEmbedding 不可用”不是检索得分，任何路径不得写入 synthetic 0。

## 6. Interface and Compatibility Impact

- **Python dependency contract**：FlagEmbedding placement/version 不变；新增可复用 probe API。
- **CLI**：不新增必填 flag。`--skip-downloads` 行为不变，只修正文案。
- **HTTP/MCP/shared_state**：无变更。
- **Embedding/collection**：无模型、维度、fingerprint、schema 或数据迁移。
- **Adapter compatibility fix**：把被 `**kwargs` 吞掉的 `device=` 修正为 1.4.0 公开的 `devices=`；
  这是设备选择修复，不改变 embedding 表示。
- **Breaking migration**：删除根 `requirements.txt` 对非官方 pip 消费者是可见删除，CHANGELOG 标
  `[breaking]`；迁移命令为 `uv sync --frozen --extra local-models`。官方入口不受影响。

## 7. Security Impact

本变更不触及 CORS/Admin/SSRF/上传/Milvus filter/提示注入/PII 基线，因此不触发 STRIDE 强制模式。
仍落实以下供应链与信息边界：

- frozen lock 和既有 registry routing 是唯一下载来源；不新增远程 installer、fallback index 或 `@latest`；
- probe 不打印 package URL、环境变量值、secret 或第三方原始异常文本；
- API-only 不因探针而导入本地栈；
- 离线 verifier 使用 `--offline --no-sync`，缺包 fail closed；
- 不自动从 local 退到远程 API，避免未经授权的数据外发。

## 8. Performance Budget

| Check | Budget | Notes |
|---|---|---|
| metadata/payload probe | wall < 100 ms，RSS 增量 < 20 MiB | `importlib.metadata` + 单文件存在性；开发启动/首次 factory |
| runtime import smoke | wall < 15 s，peak RSS < 1.5 GiB | 当前环境实测约 7.4 s / 0.95 GiB；仅部署/离线冷路径 |
| request path | 稳态 0 次新增 probe | 正常 factory 在构造时已检查；绕过 factory 时首次 lazy load 额外轻检一次，之后无开销 |

若 runtime import 超预算，只能把它移到更早的发布 worker/独立进程，不能降级为在服务请求中首次验证。

## 9. Test Matrix and Red→Green Evidence

### Unit

- `inspect_flagembedding`：not-required、lock 缺失/损坏、missing distribution、version 漂移、
  `files=None`、version 解码异常、path IO 异常、缺 init/m3 payload、healthy；所有失败均
  `degraded=True`、无 synthetic score/原始错误文本。
- `require_flagembedding`：runtime import failure、非 callable、constructor/encode signature 缺失均使用
  稳定、无 secret 的错误文案和 uv 修复命令。
- BGE-M3 outer/direct factory 均在缺包时早失败；`_ensure_flag_model` 保留防线；非 BGE local 不要求
  FlagEmbedding；constructor spy 只收到 `devices`。
- 根 `requirements.txt` 不存在；仓库部署文档/脚本不含 `pip install -r`。
- deploy/run/offline 三入口的 verifier 顺序与 `--runtime-import`/`--offline --no-sync` 契约；offline
  builder 必须使用隔离 cache venv，installer 必须使用 target venv。
- cached/new WSL release 都在模型/GPU/activation/no-op 前重验；失败不切 active。
- representation 失败 + BM25 存活时 evidence/真实 score 保留，execution/workflow degraded 为 true，
  dense/relevance 缺失保持 `None`，且不调用 DashScope。
- dependency export：local 包含 FlagEmbedding；dev/API-only 排除（复用并增强既有测试）。
- WSL `--skip-downloads` help/guide 明确只跳过模型资产。

### In-process E2E

- 在 `EMBEDDING_PROVIDER=api` 并设置 FlagEmbedding import guard 时，通过 `client` 访问 `/live`、
  `/health` 和一个 fake-backed retrieval endpoint，断言请求完成且没有触发 FlagEmbedding import。

### Regression

- `tests/unit/test_ci_dependency_routing.py`
- `tests/unit/test_deployment_contract.py`
- `tests/unit/test_wsl_deployment_contract.py`
- `tests/unit/test_embedding_provider.py`
- `tests/unit/test_retrieval_m3_modernization.py`
- `tests/e2e/test_deployment_smoke.py`

不涉及前端，不运行 Playwright。所有测试使用 fake/metadata monkeypatch，不访问模型或 registry。
红灯命令与失败摘要记录到 `review/verification.md`；实现后用同一命令转绿。

## 10. Rollout and Rollback

### Rollout

1. 先合并 probe 与红灯测试；
2. 接入 local 安装入口；
3. 删除 requirements 并同步文档/CHANGELOG；
4. 在已有 uv cache 和 cold-cache 预生产各构建一次 staged release；真实 cold-cache/GPU 验证作为
   发布证据记录，不在无网络 PR 测试中伪造；
5. 运行 local runtime import smoke 与 API-only export leak gate。

### Rollback

- 代码回滚可恢复旧脚本/probe；FlagEmbedding dependency placement 和 embedding 数据未变化；
- 删除的 requirements 如需临时取证可从 Git 历史读取，但不得恢复为部署入口；
- WSL 新/缓存 release 在 smoke 失败时不会激活，保留上一 verified active release；
- bare-metal 原地 venv 与 offline target 不具有自动事务回滚：前者以 frozen sync 重建，后者使用已校验
  archive 人工恢复；
- 无数据库/schema/collection rollback。

## 11. Invariant Checklist

- [x] 测试只进入 `tests/`。
- [x] 无 `shared_state`/messages/state ownership 变化。
- [x] 不可用不映射为 0 分；probe 使用 `available` 三态与 `degraded`。
- [x] 热路径异常沿用安全降级，不自动外发、不混用 embedding 空间。
- [x] 持久化契约无变化。
- [x] uv frozen/profile/lock 单一事实源保留。
- [x] API-only 零本地模型栈保留。
- [x] 单元 + 进程内 E2E；无前端故无需 Playwright。
