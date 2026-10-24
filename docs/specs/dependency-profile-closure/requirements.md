# Dependency Profile Closure — Requirements

## Problem Statement

FlagEmbedding 修复暴露出一类更普遍的问题：代码中存在可选能力并不等于新环境能够通过唯一锁文件完整、
可验证地部署该能力。对当前依赖与部署入口的只读审计已经复现以下缺口：

- production `deploy.sh`、offline builder 和 offline installer 的 `uv sync` 未传 `--no-dev`；仓库同时
  在 optional `dev` extra 与默认 dependency group `dev` 重复声明 `mypy`，因此本地生产 profile 实际混入
  `mypy==2.1.0`；
- 工程规范要求运行 Ruff 和 pre-commit，但 `dev` extra/lock 不含 `ruff`、`pre-commit`，新环境无法执行
  frozen lint gate，`.pre-commit-config.yaml` 还提示使用被禁止的 pip；
- `PDF_OCR_ENGINE=tesseract` 是公开配置，但 `ocr` extra 没有 `pytesseract`，fresh frozen 环境会在首次
  OCR 才报缺包；
- `COLPALI_ENABLED`、`scripts/download_colpali.py` 和本地 encoder 已公开，但所有 extra 都缺少
  `colpali-engine`；代码路径只能依赖未声明的手工安装，且 `torchvision` 未路由到与 torch 相同的 cu132
  wheel 源；
- Office/HTML/OCR/ColPali 缺依赖时仍有 `pip install` 或原始第三方异常文本，不能给出一致的 frozen uv
  修复路径，也可能把本地路径、远端 URL 等环境细节传播到日志或 reranker metadata。

本质目标是让每个公开且受支持的可选能力都有唯一、隔离、锁定、可验收的依赖 profile；默认生产、
API-only 和未选择该能力的环境不得被额外依赖污染。

## Scope

### In Scope

- 清除 optional `dev` extra 与 dependency group `dev` 的重复事实源，并让所有 production/offline sync
  显式使用 `--no-dev`。
- 把 Ruff 与 pre-commit 纳入 optional `dev` extra/lock，统一 frozen uv 使用说明。
- 把 `pytesseract` 纳入现有 `ocr` extra；保留 PaddleOCR 与 Tesseract 两种 engine，明确 Tesseract
  可执行文件/语言包仍是系统前置。
- 新增隔离的 `colpali` extra，声明 `colpali-engine` 与匹配 torch 2.12.1+cu132 的 torchvision；
  `torchvision` 与 `torch` 使用同一 cu132 index。
- `deploy.sh`、`deploy_wsl.sh`、offline builder/installer 对 `--with-colpali` 的同步、metadata、runtime
  smoke 与文档闭环。
- 为选中的 `ocr`、`doc`、`colpali` profile 增加不实例化模型、不下载资产的 runtime import/API smoke。
- Office/HTML/OCR/ColPali/reranker 的缺依赖或加载失败使用稳定原因、异常类型和 frozen uv 指引，禁止
  原始第三方异常进入公共 status/document metadata。
- 依赖导出、API-only 隔离、部署脚本、offline round-trip、runtime adapter 与降级回归测试。

### Out of Scope

- 自动启用 ColPali、改变 `COLPALI_ENABLED=false` 默认值或自动下载 ColPali 模型权重。
- 安装 Tesseract 系统二进制/语言包、NVIDIA driver、Ollama 或其它系统组件。
- 把 Redis/UI/benchmark extra 并入生产默认 profile；这些能力的现有可选语义不变。
- 把 `flash-attn` 变成强依赖；它是有明确安全 fallback 的性能优化，缺失不会破坏正确性。
- 升级与本缺陷无关的依赖，或修改 embedding 模型、维度、Milvus schema、检索排序和模型资产 revision。
- 在测试中下载 Hugging Face/Paddle/Ollama 模型或执行真实 GPU forward。

## EARS Requirements

### REQ-DPC-001 — Single development dependency source

**WHERE** 开发依赖被声明，**THE SYSTEM SHALL** 只在 `[project.optional-dependencies].dev` 声明
pytest、coverage、mypy、ruff 与 pre-commit，**SHALL NOT** 同时存在 dependency group `dev`。

### REQ-DPC-002 — Production profile isolation

**WHEN** bare-metal、WSL staged release、offline builder 或 offline target 同步生产依赖，**THE SYSTEM
SHALL** 显式使用 `--no-dev`；导出结果 **SHALL NOT** 包含 mypy、pytest、coverage、ruff 或 pre-commit。

### REQ-DPC-003 — Frozen developer toolchain

**WHEN** 新开发环境执行 `uv sync --frozen --extra dev`，**THE SYSTEM SHALL** 安装锁定 Ruff 与
pre-commit，且仓库说明 **SHALL** 使用 `uv run --frozen --no-sync`，不得要求 pip 手工安装。

### REQ-DPC-004 — Complete OCR Python closure

**WHEN** 导出或同步 `ocr` extra，**THE SYSTEM SHALL** 同时包含 PaddleOCR/PaddlePaddle、pytesseract
与 Pillow Python 闭包；**WHEN** engine 为 Tesseract，系统 **SHALL** 把缺少系统 executable/language
data 与缺少 Python package 区分为可操作错误，不得声称 uv 能安装系统组件。

### REQ-DPC-005 — Isolated ColPali profile

**WHEN** 导出或同步 `colpali` extra，**THE SYSTEM SHALL** 包含锁定 `colpali-engine`、torchvision 及
其闭包，并与 `local-models` 共同使用；torchvision **SHALL** 从匹配 torch 的 cu132 source 解析。
**WHEN** profile 为 base/dev/API-only/local-models-only，**THE SYSTEM SHALL NOT** 引入
colpali-engine、torchvision 或 peft。

### REQ-DPC-006 — Explicit ColPali deployment selection

**WHEN** 操作者传入 `--with-colpali`，**THE SYSTEM SHALL** 在 bare-metal/WSL/offline builder/target
的同一 release 中同步 `local-models + colpali`，并在发布或宣告成功前执行 ColPali runtime smoke；
**WHEN** 未传该 flag，默认依赖与模型资产行为 **SHALL** 保持不变。

### REQ-DPC-007 — Optional-profile runtime smoke

**WHEN** production/offline sync 选择 `ocr`、`doc` 或 `colpali`，**THE SYSTEM SHALL** 使用目标 venv
验证该 profile 的实际 import 与代码所需 callable/class 契约；检查 **SHALL NOT** 实例化 OCR/VLM
模型、读取文档、下载权重或访问网络。失败 **SHALL** 非零退出，且发生在模型/服务发布与成功消息前。

### REQ-DPC-008 — Safe actionable runtime errors

**WHEN** Office/HTML/OCR/ColPali 运行时缺少 profile，**THE SYSTEM SHALL** 返回对应
`uv sync --frozen --extra ...` 指引；**WHEN** reranker/optional adapter 加载失败，日志、health/status 与
document metadata **SHALL** 只包含稳定 reason 和安全的异常类型，**SHALL NOT** 包含 `str(exc)`、
secret、绝对路径或带凭据 URL。

### REQ-DPC-009 — Graceful degradation invariants

**WHEN** reranker、ColPali、OCR 或 Office 解析能力不可用，**THE SYSTEM SHALL** 保留既有安全降级：
reranker 保持上游顺序、ColPali 不贡献视觉通道、OCR/Office 只拒绝对应摄入；不可用 **SHALL NOT**
产生 synthetic 0 分或自动切换到远程 provider。

### REQ-DPC-010 — Offline profile integrity

**WHEN** 构建或安装带 optional profile 的 offline bundle，**THE SYSTEM SHALL** 在 bundle metadata
记录严格布尔选择，在隔离 builder venv 与 target venv 分别以 `--offline --no-sync` 执行 smoke；metadata
值非法、cache 不完整或 import/API 不兼容均 **SHALL** fail closed，且 upgrade 失败保留已校验备份。

### REQ-DPC-011 — Verification matrix

**WHEN** 本修复交付，**THE SYSTEM SHALL** 提供依赖 export/lock、runtime verifier、部署/WSL/offline、
Tesseract/Office/ColPali actionable errors、reranker 安全降级的单元测试，以及 API-only health/retrieval
不导入这些 optional stacks 的进程内 E2E；测试不得访问 Ollama、Milvus server、Hugging Face、Paddle
model registry 或 package registry。

### REQ-DPC-012 — Documentation and release evidence

**WHEN** 操作者查看 README、development、bare-metal、WSL、offline 或 CHANGELOG，**THE SYSTEM SHALL**
能区分 Python extra、系统依赖和模型资产，列出 frozen uv 命令、`--with-colpali` 语义与回滚边界；真实
cold-cache/offline/GPU/model forward 未执行时必须作为 release-only evidence 明确记录。
