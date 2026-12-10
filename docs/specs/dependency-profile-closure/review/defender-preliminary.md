# Defender Preliminary — Dependency Profile Closure

**评审对象**: `requirements.md` / `design.md` / `tasks.md` v1  
**评审日期**: 2026-08-25  
**状态**: 独立事实核验；尚未读取 critic 最终 findings，以下编号仅用于 preliminary 对照，不替代最终裁决 ID。

## 1. Independent Fact Check

| 诊断 | 核验结论 | 证据 | 初步裁决 |
|---|---|---|---|
| production 默认混入 `mypy` | **属实** | `pyproject.toml:55-68` 与 `pyproject.toml:191-200` 重复声明 `mypy`；`deploy.sh:131-149`、`deploy.sh:219-224`、`scripts/install_offline.sh:104-124` 未带 `--no-dev`。实测 `uv export --frozen --no-emit-project` 含 `mypy==2.1.0`，加 `--no-dev` 后消失。 | 接受删除 dependency group `dev`，production/offline 入口仍显式 `--no-dev`；这是低成本且可回归验证的最小修复。 |
| frozen Ruff/pre-commit 不可执行 | **属实** | `pyproject.toml:56-68` 的 optional `dev` 仅有 pytest/coverage/mypy；`uv.lock` 无 `ruff`/`pre-commit`；实测 `uv run --frozen --no-sync ruff --version` 与 `pre-commit --version` 均以 exit 2 报 executable 不存在；`.pre-commit-config.yaml:4` 仍提示被规范禁止的 pip。 | 接受把两个发行包加入 optional `dev` 并更新指引，但 v2 应处理 Ruff 双版本问题，见 P-09。 |
| Tesseract Python closure 不完整 | **属实** | `pyproject.toml:86-91` 的 `ocr` 仅含 Paddle；`documents/ocr_engine.py:129-140` 直接 import `pytesseract` 和 Pillow；`uv export --frozen --no-dev --extra ocr` 无 pytesseract。PyPI 0.3.13 metadata 声明 `Pillow>=8.0.0`，且官方说明 Tesseract executable 是独立系统前置。 | 接受把 pytesseract 纳入 `ocr`；一个 OCR flag 同时准备两种 engine 的额外体积是明确取舍，不是正确性缺陷。 |
| ColPali Python closure 不完整 | **属实** | `pyproject.toml:55-102` 无 colpali extra；`core/retrieval/visual_retriever.py:493-518` 运行时 import `torch`、`colpali_engine.models.ColPali/ColPaliProcessor`；当前 lock 无 `colpali-engine`/`torchvision`。 | 接受隔离 extra 与显式 flag；默认关闭、未选择时不导入的边界合理。 |
| torch/torchvision CUDA source 需成对 | **属实** | `pyproject.toml:203-222` 只路由 torch。PyTorch 官方 2.12.1 表明确列 torchvision 0.27.1，cu132 index 同时提供 `torch-2.12.1+cu132` 与 `torchvision-0.27.1+cu132`。 | 接受将 torchvision 绑定同一 explicit cu132 index；runtime import 仍需作为 ABI smoke。 |
| Office/reranker/BGE 原始异常传播 | **属实且范围比 v1 设计所列更宽** | `documents/format_parsers.py:24-95` 给出 pip 指引；`core/retrieval/reranker.py:125-127,217-219` 保存、记录并写入 metadata 的 `str(exc)`；`models/bge_m3_embeddings.py:228-232` 输出原始 AutoModel 错误。另见 `api/routers/documents.py:580-581`、`documents/pdf_parser.py:427-428` 的外围 raw exception 日志。 | 接受稳定 reason + 安全异常类型，但 v2 必须枚举所有公共/外围传播点，而不只改 adapter 内部。 |
| 上游 ColPali 版本兼容判断 | **元数据层属实** | PyPI `colpali-engine 0.3.18`：Python `>=3.10,<3.15`、torch `>=2.2,<2.14`、transformers `>=5.3,<6`、peft `>=0.18,<0.21`；当前 lock 为 torch 2.12.1+cu132、transformers 5.5.4、peft 0.19.1。PyTorch 官方将 torch 2.12.1 对应 torchvision 0.27.1。 | 依赖求解层可接受；真实 import、模型资产和 GPU forward 仍是不同证据等级，不能据此声称模型可运行。 |
| 既有降级边界 | **大体属实** | reranker load/predict 失败走 `_fallback_documents` 并保留输入顺序（`core/retrieval/reranker.py:157-183,217-219`）；视觉模型失败由 `VisualRetrievalResult(degraded=True, ...)` 回退 OCR/空通道（`core/retrieval/visual_retriever.py:253-280,306-379`）。 | 设计应保留这些边界；同时修复 P-06 的 `None -> 0.0` 违规。 |

Primary sources:

- https://pypi.org/pypi/colpali-engine/0.3.18/json
- https://pypi.org/pypi/pytesseract/0.3.13/json
- https://pytorch.org/get-started/previous-versions/
- https://download.pytorch.org/whl/cu132/torchvision/
- https://huggingface.co/vidore/colpali-v1.3/raw/main/adapter_config.json
- https://huggingface.co/api/models/vidore/colpali-v1.3
- https://huggingface.co/api/models/vidore/colpaligemma-3b-pt-448-base
- https://raw.githubusercontent.com/illuin-tech/colpali/v0.3.18/colpali_engine/models/paligemma/colpali/modeling_colpali.py

## 2. Preconditions for a Defensible v2

### P-01 — `local-models-only` cannot exclude `peft`

- **事实**: REQ-DPC-005 (`requirements.md:74-79`) 要求 `local-models-only` 不引入 peft，但
  `FlagEmbedding 1.4.0` 自身依赖 peft（`uv.lock:1347-1359`）。实测
  `uv export --frozen --no-dev --extra local-models` 含 `flagembedding==1.4.0`、`peft==0.19.1` 和
  `torch==2.12.1+cu132`。
- **触发**: 每个受支持的本地 BGE-M3 安装都必然触发，与是否选择 ColPali 无关。
- **潜在裁决**: `accepted`。把隔离断言改为未选择时无 `colpali-engine`、`torchvision` 及仅由 ColPali
  新增的闭包；明确 peft 已由 FlagEmbedding 共享，不能作为 ColPali 泄漏哨兵。继续坚持当前断言会让
  正确的 local profile 测试永久失败。

### P-02 — WSL cached release identity omits optional profiles

- **事实**: `deploy_wsl.sh:322-329` 仅以 commit 构造 `$RELEASES_DIR/$commit`，marker 命中即返回；
  `WITH_OCR/WITH_DOC` 只在新 stage 时传给 `deploy.sh`（`deploy_wsl.sh:345-348`）。v1 只计划在返回后重跑
  verifier（`design.md:114-116`），不会给复用 venv 安装本次新增 extra，也不会从先前带 extra 的 venv
  移除本次未选择的 extra。
- **触发**: 同一 commit 先不带 flag 部署、再带 `--with-colpali`（或 OCR/doc）部署，smoke 只会失败；反向
  顺序则默认 profile 复用被污染的 venv。若该 cached release 正在服务，原地 sync 还会破坏 inactive-release
  隔离。
- **潜在裁决**: `accepted`，影响至少 High。最小等价修复是把严格 profile fingerprint
  (`WITH_OCR/WITH_DOC/WITH_COLPALI`) 纳入 release 目录 identity 与只读 marker；只复用完全相同的
  commit+profile，绝不原地改变可能处于 active 的 venv。cached/new 两条路径都重跑 metadata/runtime smoke。

### P-03 — ColPali downloader only fetches the adapter, so offline assets are incomplete

- **事实**: `scripts/download_colpali.py:22-30` 只对 `vidore/colpali-v1.3` 执行一次 snapshot；当前
  Hugging Face `adapter_config.json` 的 `base_model_name_or_path` 是独立仓库
  `vidore/colpaligemma-3b-pt-448-base`。adapter repo 有 `adapter_model.safetensors`，没有 base 的两片
  `model-*.safetensors`；base repo 才有 `config.json` 与完整权重。runtime 却对同一目录调用
  `ColPali.from_pretrained(..., local_files_only=True)`（`core/retrieval/visual_retriever.py:504-518`）。
  colpali-engine 0.3.18 的 `ColPali.from_pretrained` 只转交 Transformers loader；气隙环境无法按 adapter
  config 再获取远端 base。
- **触发**: 严格按 README 运行现有下载器后断网，并启用 ColPali；首次 `_ensure()` 必然缺 base model。
  optional package import smoke 不读取资产，因此会误放行伪完整部署/离线 bundle。
- **潜在裁决**: `accepted`，影响 Critical。保持“不得自动下载”的边界，最小修复为：显式 downloader
  原子准备 `base/` + `adapter/` + 不含绝对路径的 manifest；runtime 从本地 base 构造 `ColPali` 后
  `load_adapter(local adapter)`，processor 从 adapter 目录加载，全部 `local_files_only=True`。保留对真正
  merged/full legacy checkpoint 的只读兼容，但 adapter-only legacy 目录必须 stable fail。部署/offline
  在宣告 `--with-colpali` 成功前做不读权重的资产布局校验；单元测试使用假 snapshot，不下载模型。

### P-04 — Optional verifier contract is too shallow for the code it is meant to protect

- **事实**: v1 只要求 `ColPali/ColPaliProcessor` “callable”（`design.md:95-100`），但 runtime 实际调用
  `from_pretrained`、processor 的 `process_images/process_queries`，P-03 修复后还调用 `load_adapter`。
  OCR runtime 还调用 `PaddleOCR.ocr` 以及需要捕获的 pytesseract error classes。仅 class callable 无法发现
  与上一轮 FlagEmbedding `device`/`devices` 同类的 API drift。
- **触发**: 发行包仍能 import class，但删除/改名任一上述方法；smoke 通过，首次请求失败。
- **潜在裁决**: `accepted`，影响 High。用 `inspect.signature`/静态 callable 检查代码实际使用的方法，
  不实例化模型；至少覆盖 `ColPali.from_pretrained/load_adapter`、
  `ColPaliProcessor.from_pretrained/process_images/process_queries`、`PaddleOCR.ocr`、
  `pytesseract.image_to_string/TesseractNotFoundError/TesseractError` 与 doc callable。

### P-05 — Import-only smoke does not prove the target venv matches the frozen lock

- **事实**: v1 verifier (`design.md:84-102`) 未比较 distribution version、RECORD/payload 与 `uv.lock`。
  bare/offline 新 sync 通常能靠 uv 保证，但 WSL cached release 走 `--no-sync`；一个可 import 的旧版本、
  损坏 metadata 或残留文件仍可能通过。上一轮 FlagEmbedding probe 已在
  `models/flagembedding_dependency.py:121-259` 建立 exact lock/version/RECORD 模式。
- **触发**: cached venv 被手工覆盖为仍提供同名 class/method 的不同版本，或 dist-info/关键 payload
  漂移而 import 命中残留文件。
- **潜在裁决**: `accepted`，影响 High。复用 stdlib-only exact-lock 模式核对每个 profile 的直接
  distributions 和关键 payload，再做 runtime API import；不要用 smoke 隐式 sync 修复。对于 native/ABI
  import 失败，reason 应区分 `missing_distribution`、`version_mismatch`、`payload_missing`、
  `runtime_import_failed`，避免把所有问题误导成一次 uv sync 即可解决。

### P-06 — OCR unavailable confidence is currently synthesized as zero

- **事实**: Tesseract adapter 有意返回 `confidence=None`（`documents/ocr_engine.py:129-141`），但 PDF
  metadata 用 `page.ocr_confidence or 0.0`（`documents/pdf_parser.py:165-180`），把“未提供”改写为 0。
- **触发**: 任一成功的 Tesseract OCR 页面都会触发。
- **潜在裁决**: `accepted`。保留 `None` 或省略该 metadata 键，并增加“不可用不等于 0”的回归断言；
  这直接受根 `AGENTS.md` Critical Rule #3 与 REQ-DPC-009 约束。

### P-07 — Reranker/status and outer optional boundaries still expose paths/raw text

- **事实**: 即使按 v1 修改 `_load_error`，`Reranker.status()` 仍返回可能为绝对路径的 `model_source`
  (`core/retrieval/reranker.py:134-155`)，且 `/api/admin/health` 是公开只读 endpoint
  (`api/routers/admin.py:6-10,85-86,137-154`)。外围 OCR/visual ingest 仍打印 `exc`
  (`documents/pdf_parser.py:427-428`、`api/routers/documents.py:580-581`)；v1 §3.4 未列这些调用点。
- **触发**: 配置绝对 `RERANKER_MODEL_PATH`，或 optional adapter/asset/native import 报错含本地路径、URL。
- **潜在裁决**: `accepted`。status 改为稳定 `source_kind=local|model_id`/安全 model id，不返回本地路径；
  所有 optional 外围日志只写 stable reason + exception type，actionable 固定指引由受控代码生成。

### P-08 — Third-party import output can bypass the verifier sanitizer

- **事实**: `design.md:101-102,147-152` 只约束捕获后的异常文本。PaddleOCR、torchvision、ColPali 的
  module import 可以在抛错前直接写 stdout/stderr 或 warning，当前设计没有捕获这些 side effects。
- **触发**: native loader/第三方初始化先输出环境路径、index/model URL，再抛 ImportError/OSError。
- **潜在裁决**: `accepted` 或 `defended-with-alternative`。在每个 import probe 内捕获 stdout/stderr 与
  warnings，成功时丢弃，失败时只输出本项目 stable envelope；等价方案是隔离子进程并只转发结构化结果。

### P-09 — Ruff remains two independently pinned toolchains

- **事实**: v1 计划把 Ruff `>=0.16.4` 锁入 uv，但 `.pre-commit-config.yaml:16-21` 的 remote
  `ruff-pre-commit` 仍固定 `v0.6.9`。直接 Ruff gate 与 pre-commit gate 因规则实现版本不同可能给出不同结果，
  且首次 pre-commit 仍需拉取 hook repo。
- **触发**: 使用两版本之间行为发生变化的规则/formatter，或气隙开发机首次运行 remote hook。
- **潜在裁决**: 至少 Medium；若 critic 提升为 High，则接受。最低成本是将 Ruff hooks 改为本地/system
  hook，统一执行 `uv run --frozen --no-sync ruff ...`；若保留 remote hook，v2 必须明确它是第二份独立 pin，
  不能声称所有 lint 由 uv.lock 单一锁定。

## 3. Decisions Defensible Without Expansion

- **不自动启用、不自动下载模型**可守：依赖 extra、模型资产、真实模型 promotion 是三类证据；修复 P-03
  应改显式下载器与 fail-closed asset validation，而不是让 runtime 联网。
- **OCR 合并为一个 `ocr` extra**可守：它让公开 `--with-ocr` 同时支持两个现有 engine，代价是 Tesseract-only
  安装也携带 Paddle 闭包。拆为 `ocr-paddle`/`ocr-tesseract` 能省体积，但会扩大 CLI/metadata/文档矩阵，
  当前没有正确性收益足以要求拆分。
- **不运行真实 OCR/VLM forward 的部署 smoke**可守：构造模型会读数 GB 权重并可能触网，超出冷路径依赖
  验收预算；但必须补足 P-03 的资产布局验证，并把真实 PaddleOCR/Tesseract/ColPali forward 列为发布证据。
- **热路径继续降级而部署冷路径 fail closed**可守：两者服务不同目标。已运行服务不能因 optional channel
  故障外抛；操作者显式选择 profile 时，发布前 smoke 应阻断伪成功。

## 4. Honest Boundaries

- 未执行真实 cold-cache cu132 安装、完整 offline round-trip、Tesseract binary/language pack 调用、
  PaddleOCR model constructor/forward 或 ColPali GPU forward；这些不能由 import smoke替代。
- PaddleOCR 3.7.0 + PaddlePaddle 3.3.1 存在上游 CPU forward 报告；当前 `PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=0`
  仅是已有兼容缓解，不构成目标机 forward 证据。
- torchvision 0.27.1 与 torch 2.12.1 的官方版本配对成立，但项目使用的阿里云 cu132 mirror 是否在目标
  时点完整、目标 GPU 是否含所需 `sm_xx` kernel，仍需 cold-cache/目标机验证。
- ColPali 模型仍是实验通道；依赖与资产闭包修复只证明“可部署”，不证明真实领域质量或 promotion。
