# Dependency Profile Closure — Design (v1)

> 对应 `requirements.md` 的 REQ-DPC-001～REQ-DPC-012。编码前须完成独立 critic/defender 评审，
> Critical/High finding 闭合后形成 v2。

## 1. Decisions and Evidence

### 1.1 Reproduced dependency drift

| Finding | Local evidence | Decision |
|---|---|---|
| production 混入 mypy | 当前 deploy 等价 export 含 `mypy==2.1.0`；加 `--no-dev` 后消失 | 删除重复 dependency group `dev`，production 入口仍显式 `--no-dev` 防未来回归 |
| frozen lint 无法执行 | 当前 `.venv`/`uv.lock` 无 ruff/pre-commit；`uv run --frozen ruff` 无 executable | 用 `uv add --optional dev` 纳入两项工具；pre-commit 文案改为 frozen uv |
| Tesseract closure 缺口 | `ocr` export 有 Paddle/Pillow、没有 pytesseract；代码直接 `import pytesseract` | 把 pytesseract 加入 `ocr`，系统 binary 保持外部前置 |
| ColPali closure 缺口 | `colpali_engine` 只有运行时 import，没有任何 dependency/extra | 新增 `colpali` extra 和显式 deploy flag，不污染默认 local profile |
| CUDA source 缺口 | ColPali 声明 torchvision；项目仅把 torch 路由到 cu132 | torchvision 与 torch 共用 `pytorch-cu132` source，并锁定官方匹配版本 |
| 诊断不一致 | Office parser 与 pre-commit 提示 pip；reranker 保存/返回原始异常 | frozen uv 指引；公共状态只保留稳定 reason/异常类型 |

上游兼容调研以 2026-08-25 的官方元数据为基线：

- `colpali-engine 0.3.18` 要求 Python 3.10～3.14、torch `>=2.2,<2.14`、transformers
  `>=5.3,<6`，与当前 lock 的 torch 2.12.1+cu132、transformers 5.5.4 相容；
- PyTorch 官方 2.12.1/cu132 组合对应 torchvision 0.27.1+cu132；
- `pytesseract 0.3.13` 要求 Pillow，项目 OCR closure 已经通过 PaddleOCR 闭包锁定 Pillow。

Primary references:

- https://pypi.org/pypi/colpali-engine/json
- https://pypi.org/pypi/pytesseract/json
- https://pytorch.org/get-started/previous-versions/
- https://download.pytorch.org/whl/cu132/torchvision/

### 1.2 Non-goal boundary

ColPali 仍是默认关闭的实验通道。新增 extra 只让显式选择变得可部署，不代表真实模型 promotion。
Tesseract 系统 binary、语言包和 ColPali/Paddle 模型权重仍由受信系统/资产流程准备，Python verifier
不伪装成这些资产的完整 forward test。

## 2. Dependency Graph

```text
base / api-only / dev
  └─ no torch, no ColPali

local-models
  ├─ torch 2.12.1+cu132
  ├─ transformers 5.5.4
  ├─ sentence-transformers / FlagEmbedding
  └─ no ColPali unless explicitly selected

colpali (always combined with local-models by deploy entry points)
  ├─ colpali-engine 0.3.x
  ├─ torchvision 0.27.1+cu132
  └─ peft + runtime closure

ocr
  ├─ paddlepaddle / paddleocr
  ├─ pytesseract
  └─ Pillow

doc
  └─ python-docx / python-pptx / beautifulsoup4 + existing closure
```

`[dependency-groups]` 只保留特殊的 `ci-build` allowlist；普通开发依赖只属于 optional `dev` extra。

## 3. Components

### 3.1 `pyproject.toml` and `uv.lock`

依赖变更必须通过 uv 命令产生：

```bash
uv remove --group dev mypy
uv add --optional dev 'ruff>=0.16.4' 'pre-commit>=4.6.2'
uv add --optional ocr 'pytesseract>=0.3.13'
uv add --optional colpali 'colpali-engine>=0.3.18,<0.4.0' 'torchvision>=0.27.1,<0.28.0'
```

随后在 `[tool.uv.sources]` 把 torchvision 与 torch 一起绑定 `pytorch-cu132`。若 uv 命令对现有无关包
产生升级，必须回退并使用 `uv lock --upgrade-package` 的相反策略保持旧 lock；只允许新增闭包所必需的
解析变化。

### 3.2 `scripts/verify_optional_dependencies.py`

新增持久化 cold-path verifier：

```text
python scripts/verify_optional_dependencies.py \
  [--profile ocr] [--profile doc] [--profile colpali] [--offline]
```

profile contract：

| Profile | Runtime imports/API | Explicitly not executed |
|---|---|---|
| `ocr` | `paddleocr.PaddleOCR`、`pytesseract.image_to_string`、`PIL.Image.open` | engine constructor、模型下载、OCR forward、tesseract binary invocation |
| `doc` | `docx.Document`、`pptx.Presentation`、`bs4.BeautifulSoup` | 打开/解析用户文档 |
| `colpali` | `torchvision` import、`colpali_engine.models.{ColPali,ColPaliProcessor}` callable | model `from_pretrained`、权重读取、GPU forward |

错误只输出 `profile`、stable reason、`type(exc).__name__` 与 frozen uv 修复命令；不输出 `str(exc)`。
无 `--profile` 是 usage error。多个 profile 按确定顺序验证，任一失败即非零；不缓存全局状态。

### 3.3 Deployment entry points

`deploy.sh` 新增 `WITH_COLPALI=false` 与 `--with-colpali`：

1. production extras 从 `--no-dev --extra local-models` 开始；
2. 根据 flag 添加 ocr/doc/colpali extra；
3. sync 后先运行既有 FlagEmbedding smoke；
4. 若有 optional profile，再用同一目标 venv 运行 optional verifier；
5. 之后才进入模型资产、前端与 systemd 操作。

`deploy_wsl.sh` 只负责把 `--with-colpali` 传入 staged `deploy.sh`；cached/new release 都由 stage 内 sync
和 main 中 release smoke 覆盖。为防 cached release 的 optional profile 被后来损坏，WSL main 在
`prepare_release` 返回后按本次 flags 对 release venv 重跑 optional verifier，顺序位于模型/GPU/activation 前。

offline bundle metadata 增加 `WITH_COLPALI=true|false`。builder cache venv 与 target venv 的 sync 都显式
`--no-dev`，并各运行 optional verifier `--offline --no-sync`。installer 对 `WITH_OCR/WITH_DOC/
WITH_COLPALI` 只接受严格 `true|false`，避免任意非 false 值扩大 profile。

### 3.4 Runtime actionable errors

- `documents/format_parsers.py`：错误分别指向 `--extra doc`，不提 pip；
- `documents/ocr_engine.py`：Python 缺包指向 `--extra ocr`；Tesseract executable/language data 的
  `pytesseract.TesseractNotFoundError`/`TesseractError` 转为稳定、区分系统前置的 `OCRUnavailableError`；
- `core/retrieval/visual_retriever.py`：缺 `colpali-engine`/torchvision 时指向
  `--extra local-models --extra colpali`，仍由视觉边界降级；
- `core/retrieval/reranker.py`：`_load_error` 和 fallback metadata 保存
  `reranker_load_failed:<ExceptionType>` / `reranker_predict_failed:<ExceptionType>`；日志同样不打印原文；
- `models/bge_m3_embeddings.py` AutoModel load 日志只打印异常类型。

异常链可保留用于本地 traceback，但公共 message/status/metadata 不包含第三方原文。

## 4. State and Degradation Contracts

本变更不新增 `shared_state`、messages 或持久化路径。optional verifier 只在进程外部署冷路径运行。

| Failure | Safe result | Score semantics |
|---|---|---|
| production dependency group 漂移 | export regression 阻断；生产命令显式 `--no-dev` | 不涉及 score |
| selected optional profile 缺包/ABI import 失败 | release smoke 非零，服务不发布 | 不涉及 score |
| runtime reranker load/predict 失败 | 保持输入相关性顺序，`rerank_applied=false` | 不创建 rerank 0；上游 score 原样保留 |
| ColPali runtime 失败 | 视觉通道 degraded/empty，文本/OCR/hybrid 保持 | 不写视觉 synthetic score |
| OCR/Office profile 缺失 | 仅对应摄入失败并给出 actionable error | 不影响已索引检索 |

## 5. Security and Supply Chain

- 依赖只从 frozen lock 与既有受信 index 解析；不新增 VCS、直接 URL、remote installer 或 `@latest`；
- torchvision 复用显式 cu132 source，API-only export/leak gate新增 colpali/torchvision/peft；
- verifier 不输出异常原文、env、index URL、model token 或绝对路径；
- offline verifier 必须带 `--offline --no-sync`，不得通过 smoke 偷偷修复环境；
- 不自动把 local/ColPali 失败切到远程 API。

## 6. Performance Budget

| Path | Budget |
|---|---|
| 未选择 optional profile 的默认 deploy | 除已有 Flag smoke 外零新增 import |
| doc verifier | wall < 2 s，RSS < 256 MiB |
| ocr verifier | wall < 15 s，RSS < 1.5 GiB |
| colpali verifier | wall < 20 s，RSS < 2 GiB |
| steady request path | 零新增 dependency probe；只改变失败文案 |

## 7. Test Matrix and Red→Green

### Unit

- production/local/offline exports 不含 dev tools；optional dev export 包含 pytest/coverage/mypy/ruff/pre-commit；
- OCR export 直接包含 pytesseract，ColPali export 包含 colpali-engine/torchvision/peft，API-only/dev/
  local-models-only 全部排除 ColPali closure；torch/torchvision source 均为 cu132；
- optional verifier success、missing module、missing callable、sanitized exception、offline guidance、多 profile；
- deploy/WSL/offline `--with-colpali` 传递、严格 metadata、builder/target 双 smoke 与 fail-before-success；
- Office/OCR/ColPali actionable error 不含 pip/secret/raw exception；
- reranker load/predict 失败保留顺序和真实 upstream score，status/metadata 不含 raw error/0 分；
- changed Python 文件运行 Ruff check/format。

### In-process E2E

扩展 API-only `/live`、fake-backed `/health`、`/api/retrieval` import guard，断言不导入 FlagEmbedding、
colpali_engine、torchvision、paddleocr、pytesseract、docx 或 pptx。

### Regression

- `tests/unit/test_ci_dependency_routing.py`
- `tests/unit/test_deployment_contract.py`
- `tests/unit/test_wsl_deployment_contract.py`
- optional verifier/runtime adapter 新单元用例
- `tests/e2e/test_deployment_smoke.py`
- 完整 `tests/unit/ tests/e2e/`；不涉及前端，不运行 Playwright。

## 8. Rollout and Rollback

Rollout：锁文件与 profile tests 先行，部署 flag 和 smoke 后接，最后更新文档。Git 提交前运行完整矩阵，
推送 `fix/deployment-dependency-closure`，不直接更新 main。

Rollback：删除新 `colpali` extra/flag/verifier 并恢复旧 lock 即可；默认 `COLPALI_ENABLED=false`、模型资产、
embedding schema 和数据都未改变。`--no-dev` 与安全错误文案可独立保留。真实 cold-cache cu132、完整
offline bundle、Tesseract system binary 和 ColPali GPU model forward 作为发布环境证据，不在单元测试中伪造。
