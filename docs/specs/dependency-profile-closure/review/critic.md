# Critic 报告 — dependency-profile-closure

**评审对象**: `docs/specs/dependency-profile-closure/{requirements.md,design.md,tasks.md}`
(`design.md` v1)
**评审模式**: 完整 critic + FMEA + STRIDE
**评审日期**: 2026-08-25

## 摘要

- Critical: 5 条
- High: 3 条
- Medium: 1 条
- Low: 0 条
- 结论: **必须修订出 v2，当前不得进入编码**。F-01 是不可满足的验收条件；F-02、F-03
  使显式 ColPali 部署在已有 release/离线资产路径下仍失败；F-04 直接违反“不可用不等于 0”；
  F-05 会从无需 Admin 鉴权的 health 响应泄露配置路径或带凭据 URL。

## Conventional Comments

- **praise (non-blocking)**: v1 正确复现了默认 dependency group 污染，并保留 production
  `--no-dev` 作为未来漂移的纵深防御；这是可由 export 测试稳定固化的边界。
- **praise (non-blocking)**: `colpali-engine 0.3.18` 的 Python、torch、transformers 元数据与
  torch 2.12.1 / torchvision 0.27.1 的 cu132 配对调研正确；配置的阿里云 flat index 也实际提供
  CPython 3.10～3.14 的 `torchvision-0.27.1+cu132` wheel。
- **praise (non-blocking)**: 设计没有新增 `shared_state`/持久化状态，并明确保留 reranker 上游顺序、
  ColPali 文本/OCR fallback 以及“不写视觉 synthetic score”，方向符合热路径降级矩阵。
- **praise (non-blocking)**: builder/target 双 venv、严格布尔 metadata、API-only 进程内 E2E 与红绿证据
  均进入了测试矩阵；下面 findings 是补齐这些门禁的实际可判定条件，不否定该结构。

## Findings

### F-01 — issue (blocking, must-fix): `peft` 被错误当成 ColPali 独占依赖，验收条件不可满足

- **id**: F-01
- **severity**: Critical。按严重性量表 §2(a)，REQ-DPC-005 在方案下仍必然失败；若为使测试变绿而
  移除 `peft`，还会破坏保留的 FlagEmbedding 本地路径，属于引入新 Critical 失效。
- **location**: `docs/specs/dependency-profile-closure/requirements.md:74-79`、
  `docs/specs/dependency-profile-closure/design.md:45-54`、`:149-151`、`:169-171`；事实来源
  `pyproject.toml:75-81`、`uv.lock:1347-1360`。触及依赖 profile 隔离与 REQ-DPC-005/011。
- **symptom**: 在当前 lock 执行
  `uv export --frozen --format requirements-txt --no-hashes --no-dev --extra local-models | rg '^peft=='`
  已输出 `peft==0.19.1`；`uv tree --frozen --no-dev --package peft --invert` 明确显示
  `peft <- flagembedding <- rag-project (extra: local-models)`。因此即使完全按 v1 新增 `colpali` extra，
  “local-models-only SHALL NOT 引入 peft”仍不可达。
- **impact**: CI 要么永久红，要么实现者被迫错误移除 FlagEmbedding 的已锁闭包，导致 BGE-M3 fresh
  deployment 再次在运行时缺依赖；目标 BUG 会回归。
- **root_cause**: 设计把上游共同依赖 `peft` 误建模成 `colpali-engine` 的 profile-exclusive leak marker。
- **recommendation**: 把 `requirements.md:78-79`、`design.md:45-54,149-151,169-171` 和对应 tasks
  改为：base/dev/API-only 排除 `colpali-engine`、`torchvision` 和 torch；local-models-only 只排除
  `colpali-engine`、`torchvision`，明确 `peft` 由 FlagEmbedding 合法拥有。不得为满足隔离测试移除
  FlagEmbedding 的传递闭包。
- **verification**: 新增 export 回归：base/dev/API-only 均不含 `peft/torchvision/colpali-engine`；
  local-models-only **必须含** `peft` 且不含 `torchvision/colpali-engine`；local-models+colpali 必须含三者。
  同时保留真实 `scripts/verify_flagembedding.py --runtime-import` 回归。
- **status**: open

### F-02 — issue (blocking, must-fix): WSL release 身份未包含 optional profile，重跑 smoke 不能补装依赖

- **id**: F-02
- **severity**: Critical。按 §2(a)，同 commit 变更 `--with-colpali` 的常见路径仍无法完成
  REQ-DPC-006 的“同一 release 中同步 local-models+colpali”；方案只把延迟运行时错误前移为部署失败，
  没有闭合显式部署目标。
- **location**: `docs/specs/dependency-profile-closure/design.md:104-120`；当前身份契约
  `deploy_wsl.sh:322-355`、调用点 `deploy_wsl.sh:697-704`。触及 REQ-DPC-002/006/010 与 release
  缓存失效边界。
- **symptom**: 先在 commit C 不带 optional flag 部署，`$RELEASES_DIR/C/.rag-release` 即被缓存；随后仍在
  commit C 执行 `--with-colpali`。`prepare_release()` 在 `deploy_wsl.sh:327-329` 直接返回旧 venv，marker
  只记录 commit/lock hashes，不记录 `WITH_OCR/WITH_DOC/WITH_COLPALI`。v1 所提 main smoke 只能因缺包
  非零退出，不会执行 sync。反向顺序还会让无 flag 部署复用带额外依赖的 release，违反默认不污染。
- **impact**: 操作者无法在不制造新 commit/手工删 immutable release 的情况下启用 ColPali；OCR/doc
  同样受影响。虽然 activation 前 fail closed，但目标发布仍不可达，且旧服务继续运行会掩盖“新配置未生效”。
- **root_cause**: release cache key 只有 source commit，设计误把“完整性 smoke”当成“profile 物化/缓存身份”。
- **recommendation**: 在 `design.md:104-120` 定义 canonical profile identity，例如
  `local-models;ocr=<bool>;doc=<bool>;colpali=<bool>` 的安全 hash；release path 或 marker 必须包含该身份，
  `prepare_release` 仅在 commit、lock hashes、profile identity 全部相等时复用。profile 不同时创建新的 staged
  immutable release，不要原地修改旧 venv。marker 同时记录严格布尔值，main smoke 只负责损坏检测。
- **verification**: 在 `tests/unit/test_wsl_deployment_contract.py` 加双向序列测试：default→colpali 与
  colpali→default，同 commit 必须产生/选择不同 profile release，各自 fake-uv sync 恰好一次，marker
  匹配；删掉 colpali 包后的精确 profile cache 必须在 activation 前失败且不切换 `current`。
- **status**: open

### F-03 — issue (blocking, must-fix): ColPali 下载脚本只保存 adapter，离线本地加载必缺 base 模型

- **id**: F-03
- **severity**: Critical。按 §2(a) 及 FMEA（S=4, O=5, D=4, RPN=80），仓库公开的默认资产准备
  路径在 v1 下仍稳定地产生不可用 ColPali；dependency smoke 又无法检测，目标 BUG 延迟到首次视觉摄入。
- **location**: `docs/specs/dependency-profile-closure/requirements.md:15-17,42-49`、
  `docs/specs/dependency-profile-closure/design.md:33-37,93-102,192-199`；实际路径
  `scripts/download_colpali.py:9-30`、`core/retrieval/visual_retriever.py:493-519`。触及 ColPali build/retrieval
  降级矩阵和 REQ-DPC-006/007/010/012。
- **symptom**: `scripts/download_colpali.py` 只对 `vidore/colpali-v1.3` 调用一次 `snapshot_download()`。
  官方 `adapter_config.json` 的 `base_model_name_or_path` 是
  `vidore/colpaligemma-3b-pt-448-base`，adapter repo 没有 `config.json` 或 base sharded weights；base repo
  则另含 `config.json`、两个 `model-*.safetensors` 和 index。当前 adapter 对该目录执行
  `ColPali.from_pretrained(..., local_files_only=True)`；transformers 5.5.4 的
  `maybe_load_adapters()` 会改为解析上述远端 base ID，气隙目标又没有该 cache，因此失败。v1 verifier
  明确不加载/检查资产，所以会先宣告 profile 通过。
- **impact**: 按 README/脚本准备并打入 offline bundle 的模型在目标机首次视觉摄入才降级为空/OCR，
  `--with-colpali` 形成“依赖已验收、能力不可用”的假成功，正是本 feature 要消灭的问题类型。
- **root_cause**: v1 把模型权重整体排除在闭包外，却没有识别默认模型是 PEFT adapter+独立 base 的双仓资产。
- **recommendation**: 保持“deploy 不自动下载模型”边界，但把**显式调用**的
  `scripts/download_colpali.py` 纳入 v2：固定或解析并记录 adapter/base 两个 immutable revision，准备自包含的
  `adapter/`、`base/` 与无 secret manifest（或生成等价的完整本地 checkpoint）；runtime 必须显式从本地
  base 加载并应用本地 adapter，所有调用保留 `local_files_only=True`。`--with-colpali`/offline builder 在
  `COLPALI_ENABLED=true` 时应在发布前只读校验 manifest、adapter 权重、base config/index/全部 shards；缺失时
  给出资产准备指引而非 uv 指引。不要用 dependency import smoke 冒充 model forward。
- **verification**: 用 fake `snapshot_download`/临时小文件做无网络测试：adapter config 指向远端 base 时，
  preparer 必须同时解析两个 pinned revision 并写 manifest；删除任一 base shard、篡改 manifest hash 或只保留
  adapter 时，bare/WSL/offline 均在发布/成功消息前失败；fake `ColPali`/PEFT loader 断言 runtime 参数全是
  bundle 内本地路径且 `local_files_only=True`。真实 GPU forward 继续作为 release-only evidence。
- **status**: open

### F-04 — issue (blocking, must-fix): Tesseract 的未知置信度仍被写成 synthetic `0.0`

- **id**: F-04
- **severity**: Critical。直接违反根 `AGENTS.md` §0 规则 3 与 `core/AGENTS.md` §3：“不可用永远不得
  报告为 0”；FMEA 为 S=4, O=5（Tesseract adapter 固定返回 `None`）, D=4，RPN=80。
- **location**: `docs/specs/dependency-profile-closure/requirements.md:100-104`、
  `docs/specs/dependency-profile-closure/design.md:135-145,165-176`；实际实现
  `documents/ocr_engine.py:129-141`、`documents/pdf_parser.py:47-55,158-180`。触及 OCR 摄入热路径与
  REQ-DPC-009/011。
- **symptom**: `_extract_with_tesseract()` 成功时始终返回 `OCRResult(..., confidence=None)`；
  `parse_pdf_to_documents()` 用 `page.ocr_confidence or 0.0` 写 metadata，因此“该引擎没有 confidence 信号”
  被稳定伪装成 0 分。真实数值 `0.0` 和不可用 `None` 也无法再区分。v1 测试矩阵只明确覆盖 reranker/visual
  score，没有覆盖该字段。
- **impact**: 下游评测、筛选或 UI 会把 Tesseract 的有效文本误解为置信度最差；回归门禁也会把
  “信号不可用”计入数值，污染质量判断。
- **root_cause**: 设计声明了全局非 0 不变量，却没有审计 OCR metadata 的现有 falsy-coalescing 写法。
- **recommendation**: 在 v2 tasks 增加 `documents/pdf_parser.py:178` 修复：原样保留
  `page.ocr_confidence`，`None` 仍为 `None`，不得用 `or 0.0`；若外部 schema 需要数值，新增独立
  `ocr_confidence_available=false` 而不是伪造值（当前 metadata 可直接接收 `None`，优先最小修复）。
- **verification**: 在 `tests/unit/test_pdf_parser.py` 新增 Tesseract-style `confidence=None` 用例，断言
  OCR 文本被索引、metadata 值 `is None` 且没有任何 synthetic 0；另加真实 `confidence=0.0` 用例确保
  0 仅在 adapter 真正返回 0 时保留。进程内 E2E fake ingestion 断言序列化仍为 JSON `null`。
- **status**: open

### F-05 — issue (blocking, must-fix): 公开 health 仍直接返回/记录 reranker 路径和带凭据 URL

- **id**: F-05
- **severity**: Critical。REQ-DPC-008 的目标信息泄露在方案下仍可复现，且违反根 `AGENTS.md` Secret/Env
  基线；该 health endpoint 明确无需 Admin key，属于不可接受的信息泄露，不可用“仅内部日志”降级。
- **location**: `docs/specs/dependency-profile-closure/design.md:122-133,147-153`；实际公开边界
  `core/retrieval/reranker.py:30-35,93-127,134-155`、`api/routers/admin.py:5-10,85-87,137-154`。
  触及 REQ-DPC-008 与 STRIDE Information Disclosure。
- **symptom**: v1 只把 `_load_error`/fallback metadata 改成 reason+异常类型，却保留 status 的
  `model`、`model_source` 以及 init/success 日志的原值。可复现：为 `RerankerConfig` 提供一个存在的绝对
  `model_path` 和 `model_name='https://user:credential@example.invalid/model'`，`status()` 分别原样返回
  URL 与绝对目录，初始化 debug 日志也打印目录；`/api/admin/health` 将整个 dict 放入 `details`。
- **impact**: 未认证调用方可获取部署目录、内部模型标识或嵌入 URL 的凭据；日志聚合系统也永久保存同样
  数据。清理异常原文并不能消除该独立泄露源。
- **root_cause**: 设计把“异常原文”当成唯一敏感源，没有追踪公开 status 的其他配置字段和成功/初始化日志。
- **recommendation**: 在 `design.md:122-153` 明确 public-safe status schema：只返回
  `model_source_kind=local|hub`、稳定 reason/安全异常类型以及不可逆 fingerprint；不得返回 raw
  `model`/`model_source`。reranker init/load 日志同样只写 kind+fingerprint。原始路径仅保留在进程内私有
  config，不进入 health、document metadata 或日志。安全异常类型必须像现有 Flag probe 一样经过标识符
  allowlist。
- **verification**: 在 `tests/unit/test_admin_health_contract.py` 使用绝对路径、含 userinfo/query 的 URL 和
  `RuntimeError('token=... /private/path')`，请求未认证 `/api/admin/health` 并检查 caplog/JSON/文档 metadata：
  三种原文均不存在，只出现 source kind、fingerprint、stable reason 和 allowlisted exception type。
- **status**: open

### F-06 — issue (blocking, must-fix): optional verifier 只检查 class callable，未验证代码实际调用的方法

- **id**: F-06
- **severity**: High。按 §2(a)，这是 runtime/ABI 边界和必要回归测试缺失；显式 profile 在常见安装路径
  正确，但 API 漂移/损坏路径仍会通过 release gate，且随后触及 ColPali 热路径，严重性不得低于 High。
- **location**: `docs/specs/dependency-profile-closure/design.md:84-102,165-176`；实际所需 API
  `documents/ocr_engine.py:54-81,129-141`、`core/retrieval/visual_retriever.py:501-536`。触及
  REQ-DPC-007/010/011 与 ColPali 降级矩阵。
- **symptom**: 一个仅提供 callable `PaddleOCR`、`ColPali`、`ColPaliProcessor` 的 fake module 会通过 v1
  verifier；但运行时代码还要求 `PaddleOCR.ocr`、`ColPali.from_pretrained`、
  `ColPaliProcessor.from_pretrained/process_images/process_queries` 和 model `forward`。任一方法缺失都只在
  首次 OCR/视觉请求暴露。该缺口与上一轮只检查到类却漏掉 FlagEmbedding 构造参数的 BUG 同型。
- **impact**: fresh/cached/offline release 可以在 smoke 绿后进入服务，首次使用才降级；operator 获得错误的
  “profile verified”信号。
- **root_cause**: verifier contract 按“能 import 的符号”设计，没有从 adapter 调用点反推最小 API surface。
- **recommendation**: 扩充 `design.md:93-102` 的契约表：不实例化模型，但用 `getattr`/`inspect.signature`
  验证上述 class/instance methods 的 callable 性；Paddle constructor 至少允许当前新/旧参数或 `**kwargs`，
  ColPali 两个 `from_pretrained` 必须存在，processor 三个处理方法必须存在。每个失败映射独立 stable reason，
  不输出 signature/exception 原文。
- **verification**: verifier 单元测试逐个提供“类存在但缺 `.ocr`/`.from_pretrained`/`.process_queries`/
  `.forward`”的 fake module，均须非零且 reason 精确；完整 fake API 通过，并断言 constructor、权重读取和
  forward 调用计数始终为 0。
- **status**: open

### F-07 — issue (blocking, must-fix): `--offline`/“不实例化”没有阻止 import-time 网络访问

- **id**: F-07
- **severity**: High。按 §2(a)，offline/安全边界缺必要失效路径；REQ-DPC-007 明确要求 smoke 不访问网络，
  而第三方 top-level import 的副作用不受 v1 控制。离线 bundle 仍可能连接、挂起或产生遥测。
- **location**: `docs/specs/dependency-profile-closure/requirements.md:87-91,106-117`、
  `docs/specs/dependency-profile-closure/design.md:84-102,118-120,147-153`。触及 REQ-DPC-007/010/011 和
  supply-chain/DoS 边界。
- **symptom**: `uv run --offline --no-sync` 只约束 uv，不约束随后 Python 进程里的 `socket`/HTTP；v1 的
  `--offline` 也只作为 verifier 参数出现，没有定义任何网络 deny 行为。若 `paddleocr`、torchvision 或其
  传递模块在 import 时做版本检查/遥测，smoke 仍能访问网络；不调用模型 constructor 不能证明无网络。
- **impact**: 气隙验收的“绝不联网”不可证明；在线部署可能因第三方 endpoint/DNS 卡住发布，或泄露环境
  元数据。网络恰好不可达时还可能让同一 lock 的 smoke 非确定性红/绿。
- **root_cause**: 设计把“本仓库没有显式下载调用”等价成“第三方 import 没有网络副作用”。
- **recommendation**: 在 `scripts/verify_optional_dependencies.py` 进程内安装可恢复的 deny-network guard
  （至少阻断 DNS、`socket.create_connection` 与 `socket.socket.connect`），并设置适用的 HF/transformers
  offline env；所有模式都启用，因为 REQ-DPC-007 不是仅 offline bundle 的约束。连接尝试映射
  `network_access_attempted` 并非零退出，finally 恢复 monkeypatch。若选择 OS sandbox，须同时覆盖 WSL、
  bare metal 和 CI，不能仅依赖不可移植的 `unshare -n`。
- **verification**: 启动一个 loopback listener，给 verifier 注入 import 时尝试连接它的 fake optional
  module；断言 listener 从未 accept、verifier 非零、stderr 无 host/port/原始异常。正常 fake modules
  在 deny guard 下全部通过；同一测试分别覆盖有/无 `--offline`。
- **status**: open

### F-08 — issue (blocking, must-fix): OCR/visual 外层仍可记录第三方原始异常，sanitization 未端到端

- **id**: F-08
- **severity**: High。按 §2(a)，安全异常的边界路径未闭合；这些是 OCR/ColPali optional adapter 的常见
  初始化/OOM/模型缓存失败路径，且变更触及热路径，严重性不得低于 High。
- **location**: `docs/specs/dependency-profile-closure/design.md:122-133,165-176`；未纳入方案的传播点
  `documents/ocr_engine.py:47-81,129-141`、`documents/pdf_parser.py:415-429`、
  `api/routers/documents.py:553-581`。触及 REQ-DPC-008/009 和 OCR/ColPali 降级矩阵。
- **symptom**: v1 只规范 Python 缺包、两个 Tesseract 异常及 reranker/BGE。PaddleOCR constructor 的第二
  fallback、`.ocr()` 第二调用仍可抛任意第三方异常；`pdf_parser.py:428` 用 `{}` 记录 `str(exc)`。
  视觉 helper 的外层 `api/routers/documents.py:580-581` 也打印 raw `exc`。注入包含本地 cache path、
  presigned URL 或 token 的异常即可绕过“只打印异常类型”的设计声明。
- **impact**: 摄入虽然按矩阵安全降级/失败，但 secret、绝对路径或带凭据 URL 进入日志；同一错误在 leaf
  被部分清洗、又在 outer boundary 重新泄露，难以靠单点单测发现。
- **root_cause**: sanitization 只枚举已知异常类型，没有定义从第三方 adapter leaf 到 API/background task
  的端到端安全错误契约。
- **recommendation**: 在 v2 定义结构化、public-safe optional dependency error（stable reason + allowlisted
  exception type）；OCR constructor/forward 的所有第三方异常先映射，再由 `pdf_parser.py` 仅记录 reason/type；
  visual ingestion outer catch 同样只记录 type/reason，不记录 raw exception。异常链可私下保留，但任一
  `log.*(exc)`/`str(exc)` 都不得跨出 adapter boundary。分别保留 OCR 跳过对应页、visual 不发布半成品的降级。
- **verification**: fake Paddle constructor、Paddle `.ocr`、ColPali encoder/renderer 分别抛包含
  `/private/path`、`https://user:pass@host`、`token=value` 的异常；caplog、registry/document metadata 和
  health JSON 全部断言无原文，且 OCR/visual 降级结果无 synthetic score、旧 visual generation 仍 active。
- **status**: open

### F-09 — suggestion (blocking): `uv lock --upgrade-package` 被描述成“保持旧 lock”的相反策略

- **id**: F-09
- **severity**: Medium。按 §2(c)，主方案可行但依赖变更操作欠定义；该命令语义会允许目标包升级，和
  “保持旧 lock”相反，可能扩大非必要 lock diff，但通常会在 review 被发现，未直接破坏热路径不变量。
- **location**: `docs/specs/dependency-profile-closure/design.md:69-82`；根 `AGENTS.md` §9 Dependency &
  Release。触及 REQ-DPC-001/003/005 的可维护性与供应链可复现性。
- **symptom**: `uv lock --help` 对 `--upgrade-package` 的定义是“Allow upgrades for a specific package”；
  v1 却要求在出现无关升级时使用它的“相反策略保持旧 lock”。实现者无法据此判断应升级哪个包或如何
  恢复原解析，容易把额外升级混入本 bug fix。
- **impact**: lockfile 可能出现与缺陷无关的版本漂移，增加 review/CVE/ABI 面积，并违反本仓库 bug-fix
  最小边界；但不必然发生，因此定为 Medium。
- **root_cause**: 混淆了“有意升级单包”的 resolver flag 与“新增依赖时复用现有 lock preferences”。
- **recommendation**: 把 `design.md:80-82` 改成可执行流程：所有新增依赖用 `uv add --optional ... --no-sync`；
  默认依赖解析复用现有 lock，不传 `--upgrade`/`--upgrade-package`；审计 package/version/source diff
  allowlist。只有某个现有包因新闭包约束**必须**变更时记录冲突证据并显式允许该变化；
  `uv lock --upgrade-package X` 只用于用户确认的有意升级。
- **verification**: 保存变更前 lock 的 package/version/source 集合，运行设计命令后用测试比较：除
  ruff/pre-commit/pytesseract/colpali/torchvision 及解析器证明的必要闭包外，现有包版本/source 不变；
  `uv lock --check` 与各 profile export 均通过。
- **status**: open

## FMEA 表

| 组件 | 失效模式 | 失效影响 | 失效原因 | 现有控制（设计中的缓解） | S | O | D | RPN | 建议 |
|---|---|---|---|---|---:|---:|---:|---:|---|
| profile export | local-models 的合法 `peft` 被判泄漏 | 永久红灯或破坏 FlagEmbedding | 共同闭包被当成独占闭包 | export 测试（但期望错误） | 4 | 5 | 2 | 40 | F-01：修正 ownership/断言 |
| WSL release cache | 同 commit 复用错误 optional venv | 显式部署失败或默认 profile 被污染 | cache key 无 profile | activation 前重跑 smoke | 4 | 3 | 2 | 24 | F-02：profile identity 进入 immutable release key |
| ColPali asset | adapter-only bundle 缺 base shards | smoke 绿、首次视觉摄入失败 | 双仓 PEFT 资产未建模 | runtime local-only + 视觉降级 | 4 | 5 | 4 | 80 | F-03：自包含双仓 manifest/本地 loader |
| OCR confidence | `None` 被写为 `0.0` | 质量/回归信号被污染 | falsy coalescing | 无 | 4 | 5 | 4 | 80 | F-04：保留 `None` |
| reranker health | raw path/credential URL 被公开 | 未认证信息泄露 | status 非错误字段未清洗 | 仅清理 `_load_error` | 4 | 3 | 4 | 48 | F-05：kind+fingerprint schema |
| optional verifier | 缺实际方法仍通过 | 发布后首次调用才降级 | 只检查 class callable | import smoke | 4 | 2 | 4 | 32 | F-06：按调用点检查 API surface |
| verifier network | import-time 联网 | 气隙边界失真/发布挂起 | `uv --offline` 未约束 Python | 不实例化模型 | 3 | 2 | 4 | 24 | F-07：deny-network guard |
| optional error | raw exception 在 outer log 泄露 | secret/path 进入日志 | leaf-only sanitization | 已知异常部分映射 | 3 | 3 | 4 | 36 | F-08：端到端 structured error |

共因分析：同一个错误假设——“import smoke 等于完整能力验收”——同时击穿 F-03（资产不完整）、F-06
（API 不完整）和 F-07（网络副作用）。因此 v2 必须把 dependency metadata、API surface、asset manifest、
network denial 分成四个独立门禁，不能继续用一个 `import callable` 结果代表全部。

## STRIDE 表

| STRIDE 类 | 本方案结论 | 需要的闭环 |
|---|---|---|
| Spoofing | 不新增调用方身份或 Admin 权限；未发现身份伪造路径 | 保持 verifier 为本地进程、不得接受远端插件入口 |
| Tampering | offline SHA256 与严格 metadata 是正向控制；但 ColPali adapter/base 缺资产级 manifest | F-03：revision+文件 hash manifest，缺 shard fail closed |
| Repudiation | release marker 不能证明使用了哪个 optional profile | F-02：marker 记录 canonical profile identity 与 lock hashes |
| Information Disclosure | public health/log 仍能返回路径、credential URL、raw adapter exception | F-05/F-08：kind+fingerprint、stable reason、allowlisted type |
| Denial of Service | import-time 网络/DNS 可挂住发布；错误 WSL cache 使显式 profile 永久失败 | F-02/F-07：profile cache key、deny-network 与有界 smoke |
| Elevation of Privilege | 未新增外部 installer、VCS/direct URL 或服务权限变化 | 保持 frozen uv；不得把 verifier 失败改成自动远程安装/远程 provider |

## 可复现证据摘要

以下只读命令已在评审工作树执行，未修改业务代码、规格正文或测试：

```bash
uv export --frozen --format requirements-txt --no-hashes --extra local-models \
  | rg -i '^(mypy|peft|torch)=='
uv export --frozen --format requirements-txt --no-hashes --no-dev --extra local-models \
  | rg -i '^(mypy|peft|torch)=='
uv tree --frozen --no-dev --package peft --invert
uv add --project <temporary-copy> --optional colpali \
  'colpali-engine>=0.3.18,<0.4.0' 'torchvision>=0.27.1,<0.28.0' --no-sync
curl -fsSL https://mirrors.aliyun.com/pytorch-wheels/cu132 \
  | rg 'torchvision-0.27.1.*cu132'
curl -fsSL https://huggingface.co/vidore/colpali-v1.3/raw/main/adapter_config.json
curl -fsSL https://huggingface.co/api/models/vidore/colpaligemma-3b-pt-448-base
```

上游 primary evidence：

- `colpali-engine 0.3.18` metadata：<https://pypi.org/pypi/colpali-engine/0.3.18/json>
- torchvision cu132 artifacts：<https://download.pytorch.org/whl/cu132/torchvision/>
- adapter 的 base pointer：
  <https://huggingface.co/vidore/colpali-v1.3/blob/main/adapter_config.json>
- adapter 官方模型卡及加载示例：
  <https://huggingface.co/vidore/colpali-v1.3/blob/main/README.md>
