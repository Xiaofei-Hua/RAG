# FlagEmbedding Deployment Hardening — Requirements

## Problem Statement

表面问题是：项目复制到新环境后，本地 BGE-M3 部署会出现缺少或需要额外下载
`FlagEmbedding` 的情况，操作者可能在应用首次检索失败后才手工补装。

本质问题是依赖事实源和部署验收没有完全闭合：

- `pyproject.toml`/`uv.lock` 已把 FlagEmbedding 纳入 `local-models`，但遗留
  `requirements.txt` 仍宣称可以通过 `pip install -r` 部署，且没有声明 FlagEmbedding；
- 官方本地安装入口执行 frozen sync 后，没有验证 FlagEmbedding distribution、BGE-M3 runtime
  module 和 `BGEM3FlagModel` 导入是否可用；
- BGE-M3 运行时在依赖缺失时直到首次前向才失败，错误与正确的 `uv` 修复命令距离过远；
- WSL `--skip-downloads` 实际只控制 BGE/reranker/Ollama 模型资产，名称和文档容易被误解为
  Python/npm 依赖也绝不联网。

目标不是移除 FlagEmbedding，而是保留本地 BGE-M3 dense/native sparse/ColBERT 能力，让所有受支持
的本地安装路径从唯一依赖事实源自动安装、在发布前验收，并在环境损坏时给出不泄露敏感信息的可操作诊断。

## Scope

### In Scope

- 保留 `flagembedding>=1.4.0` 于 `local-models` extra，并保留锁文件中的确定版本和哈希。
- 删除误导且未被官方入口消费的根 `requirements.txt`；Python 依赖只由
  `pyproject.toml` + `uv.lock` 管理。
- 新增轻量 distribution/payload 检查和可选 runtime import smoke，供本地开发、裸机/WSL、离线安装复用。
- 校验安装版本与 `uv.lock` 一致、适配器调用所需 API signature 一致，并修正 1.4.0 的
  `devices=` 参数适配。
- 在 BGE-M3 local factory 构造阶段提前报告缺失/损坏的 FlagEmbedding，而不是等到首次模型前向。
- 本地在线部署与离线安装的 fail-fast 顺序、API-only 隔离、WSL flag 文案、部署文档和 CHANGELOG。
- 单元测试、进程内 E2E、Shell 静态契约与红→绿证据。

### Out of Scope

- 移除 FlagEmbedding、重写 `BGEM3FlagModel` 或以 transformers 自行复现 sparse/ColBERT heads。
- 改变 embedding 模型、维度、归一化、Milvus collection schema、已有向量或检索排序。
- 把 Python wheels 直接提交进 Git；气隙分发继续使用现有 checksum-verified offline bundle。
- 让 `--skip-downloads` 变成新的全依赖离线安装器；完全气隙场景继续走 `docs/deployment/offline.md`。
- 修改 API-only Docker 的零 torch/零 FlagEmbedding 契约。
- 前端或 Playwright 改动。

## EARS Requirements

### REQ-FDH-001 — Authoritative dependency source

**WHERE** Python 依赖被声明或安装，**THE SYSTEM SHALL** 只以 `pyproject.toml` 与 `uv.lock`
作为事实源，并 **SHALL NOT** 提供或引用手工维护的 `requirements.txt`/`pip install` 部署路径。

### REQ-FDH-002 — Retain FlagEmbedding in the local profile

**WHEN** 导出或同步 `local-models` profile，**THE SYSTEM SHALL** 包含锁定的 FlagEmbedding 及其
运行时闭包；**WHEN** 导出 base/dev/API-only profile，**THE SYSTEM SHALL NOT** 引入
FlagEmbedding、torch、sentence-transformers 或 transformers 本地模型栈。

### REQ-FDH-003 — Automatic local installation

**WHEN** 操作者运行受支持的 local 开发、裸机、WSL 或离线安装入口，**THE SYSTEM SHALL** 通过
`uv sync --frozen --extra local-models`（离线时附 `--offline`）自动安装 FlagEmbedding，且不得要求
操作者在应用报错后执行额外的 `pip install`。

### REQ-FDH-004 — Lightweight installation inspection

**WHEN** 检查本地模型依赖，**THE SYSTEM SHALL** 使用不加载模型权重、不访问网络的检查确认
FlagEmbedding distribution 存在、安装版本与当前 `uv.lock` 的精确版本一致，且顶层入口与 BGE-M3
runtime module payload 都实际存在；**WHEN** metadata、RECORD、版本或路径读取发生任何异常，检查
**SHALL** 返回稳定枚举原因、异常类型和结构化 `available=False, degraded=True`，不得抛出原始环境文本
或伪造数值分数。

### REQ-FDH-005 — Pre-publication runtime smoke

**WHEN** 裸机/WSL release 或离线安装完成 frozen sync，**THE SYSTEM SHALL** 在下载模型、切换服务或
宣告成功前验证 `BGEM3FlagModel` 可导入，并验证 constructor 的 `devices` 以及 `encode` 的
`max_length`、`return_dense`、`return_sparse`、`return_colbert_vecs` 调用契约；失败时 **SHALL** 非零退出
并给出 frozen uv 修复提示。**WHEN** WSL staged release 验证失败，旧 active release **SHALL** 保持不变；
**WHEN** bare-metal 原地验证失败，系统 **SHALL** 在模型/服务操作前停止并明确 venv 需通过 frozen sync
重建，不得虚假承诺原子回滚；**WHEN** offline upgrade 失败，系统 **SHALL** 保留 mutation 前已校验的
备份、不得宣告成功，并给出人工恢复路径。

### REQ-FDH-006 — Development startup guard

**WHEN** `run.sh --profile local` 启动（包括 `--skip-sync`），**THE SYSTEM SHALL** 在启动后端前执行
轻量 FlagEmbedding 安装检查；**WHEN** profile 为 `api-only`，**THE SYSTEM SHALL NOT** 检查或导入
FlagEmbedding。

### REQ-FDH-007 — Runtime actionable failure and safe degradation

**WHEN** local BGE-M3 factory 发现 FlagEmbedding distribution 缺失或 payload 损坏，**THE SYSTEM SHALL**
在创建 adapter 时给出不含 secret/原始环境值的可操作 `ImportError`；检索层现有降级路径
**SHALL** 将组件标为不可用并保留安全的存活通道，**SHALL NOT** 把不可用映射为 0 分或自动外发到 API provider。
**WHEN** query representation 不可用但 BM25 等通道仍返回证据，representation 的 degraded 状态
**SHALL** 传播到 execution 和 workflow 顶层，同时保留存活通道的真实分数以及缺失相关性 `None`。

### REQ-FDH-008 — Offline closure

**WHEN** 构建 local offline bundle，**THE SYSTEM SHALL** 把锁定 FlagEmbedding wheel/sdist 及运行时闭包
预热到受校验的 uv cache，并在删除 builder 隔离 cache venv 前用该 venv 执行 runtime smoke；**WHEN**
安装该 bundle，**THE SYSTEM SHALL** 仅以 `--offline` 同步并使用目标 venv 执行同一 runtime smoke，
缺失缓存时 fail closed 而不是联网解析。

### REQ-FDH-009 — Honest download flag semantics

**WHERE** `deploy_wsl.sh --skip-downloads` 被说明或显示帮助，**THE SYSTEM SHALL** 明确该 flag 只禁止
BGE-M3、reranker 与 Ollama 模型资产下载，Python/npm frozen sync 仍可能使用网络；完全气隙部署
**SHALL** 引导至 offline bundle，不得承诺该 flag 能在空依赖缓存的新环境中完成零联网安装。

### REQ-FDH-010 — No embedding contract change

**WHEN** FlagEmbedding 安装正常，**THE SYSTEM SHALL** 继续使用现有 `BGEM3Embeddings`、1024 维 dense、
训练 sparse/ColBERT heads、embedding fingerprint 与 collection compatibility 契约，不得触发索引迁移。
**WHEN** adapter 创建 FlagEmbedding 1.4.0 model，**THE SYSTEM SHALL** 用其公开 `devices=` 参数传递
现有 CPU/单卡/多卡配置，不得把无效的 `device=` 吞入 `**kwargs`。

### REQ-FDH-011 — Verification matrix

**WHEN** 本修复交付，**THE SYSTEM SHALL** 提供：依赖 probe/factory/脚本契约单元测试、通过 FastAPI
`client` fixture 的 API-only 不导入 FlagEmbedding 进程内 E2E，以及现有 dependency routing、部署、
WSL、embedding provider 回归测试；测试还 **SHALL** 覆盖 cached WSL release、builder/target 两次离线
smoke、`devices=` 适配与 representation→execution→workflow degraded 传播；不得访问 Ollama、Milvus、
Hugging Face 或 package registry。

### REQ-FDH-012 — Documentation and migration

**WHEN** 操作者查看 README、环境示例、bare-metal、WSL 或 offline 文档，**THE SYSTEM SHALL** 明确
FlagEmbedding 由 `local-models` 自动安装、模型权重由独立下载器准备、API-only 不包含本地栈，以及
从遗留 `requirements.txt` 迁移到 `uv sync --frozen --extra local-models` 的命令。
