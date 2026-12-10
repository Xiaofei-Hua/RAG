# Review Stages

<!-- RAG_LLM_PR -->

本次仅创建本地提交，未 push、创建远端 PR 或修改关联组件源码。原始 RAG 未提交改动保留在原工作区。以下提交是审计定位；发布时按依赖拆 PR，并对各 PR 单独检查非机械改动 ≤800 行、复杂逻辑 ≤500 行，不将整条工作分支合为一个大 PR。原生评测提交 `fe4417d` 尤其需要按下面文件组重新组织，不能直接以单个 PR 发布。

## Problem and Result

PHM Web、RAG、Entity 和 OpenCode 的入口、环境及上下文配置此前缺少统一的实际消费路径，短健康检查还可能关闭其他 Milvus manager 的 SDK 连接。现在 RAG 生成并加载隔离 bundle，用外置 Vite 配置接入原样 Web，Entity 资产写入 RAG，连接由各自 owner 回收。16GB 的模型/工具/上下文测量同时区分物理分配、原文消费、业务正确和不可用状态。

新增 PHM 长历史覆盖设备、架次、时序、算法结果、知识版本和报告，所有适配与评测代码均在 RAG。后续 live 阶段已接入原版 Java/DM、算法新推理及 RAG 当前手册；IoTDB 为实际启动的旁路服务，被测 CSV 路径使用 DM。早期回放结果保持独立，不追认成 live 实测。

## Change Groups

| Group | Local evidence | Reviewer-facing result |
|---|---|---|
| Milvus ownership | `9fb80b2` | 短期健康 manager 与长期检索 manager 连接互不关闭；含并发/reset/finalizer 回归 |
| Component launcher | `d284716` | headless schema、环境实际消费、固定 loopback、OpenCode RAG 工具及隔离 |
| Native contracts | `fe4417d` 中 `cases.py`、`contracts.py`、`selection.py` | 生成长输入/任务、保持 unknown、冻结样本和能力门槛；发布时将对应 unit 用例与 runner 用例分开 |
| Native transport | `fe4417d` 中 `backend.py` 与 deadline/ownership 用例 | 真实 usage、显存、原 digest 身份和整体请求 deadline |
| Native matrix | `fe4417d` 中 `runner.py`、CLI 与进程内矩阵用例 | 串行容量/工具实验和可复现 manifest；依赖前两组 |
| Actual OpenCode | `f164e25` | 真实模型/工具/session 归属和 AST 文件结果验证 |
| Test sealing | `5fc19b7` | 旧测试不接触运行模型、持久化 registry 与业务数据 |
| External Web / Entity | `703ef1f` | 精确代理、d.ts/cache/output 与 Entity runtime 位于 RAG；关联源码不改 |
| PHM corpus | `23f443f` | 24 份版本化长语料、独立随机源、真实 DTO 形状与隔离真值 |
| Provider recorder | `2b9979f` | 固定上游、原始请求/流、nullable usage、边界与关闭保证 |
| PHM evidence bridge | `84e9fec` | 固定业务工具、真实 HTTP、来源/单位/身份/时序/数值校验 |
| Session lifecycle | `0a27418` | 自有 user/assistant 归属、共享 deadline、明确 abort 确认 |
| PHM matrix | `7de63bd` | 真实多轮工具链与最终文件验证；依赖 corpus/bridge/session |
| Derived analysis | `727b9b0` | 每轮实际请求归属、未来摘要负控、独立 seed 分母 |
| Live specification | `fb539d7` | 原版业务链三段式与并行独立设计裁决 |
| Live database contracts | `ce59e16` | 实际业务关联、完整256行规范化与新推理输入；429行 |
| Live identity and routing | `fcfc10b` | 进程/源码/实际路由及原版 infer 的独立负控；306行 |
| Live evidence bridge | `5e52ff2` | 私有原始HTTP、公开回执与持久失败隔离；346行 |
| Live corpus and seeding | `873085d` | 新语料、原版绑定与multipart记录、手册内容hash文件名；392行 |
| Effective resources | `4af83b7` | 实际网络/端口/镜像/容器预算；201行 |
| Live matrix gate | `c59b329` | runner/analyze接入独立完整链判定，保持null与质量分离；406行 |
| Lifecycle regressions | `c1543ea` | 取消、重启与证据替换反例；442行 |
| Final persistence repair | `059f427` | 动态默认路径与旧Markdown fixture；330行，含独立评审及回归 |
| Documentation / evidence | 本文与 research/artifacts | 三段式、独立评审、原始证据、更正、配置、结果及未验证边界 |

## Specifications and Reviews

- [Component requirements](requirements.md)、[design](design.md)、[tasks](tasks.md)、[critic](review/critic.md)、[defender](review/defender.md)、[tracking](review/tracking.md)
- [PHM system requirements](../phm-system-boundary/requirements.md)、[design](../phm-system-boundary/design.md)、[tasks](../phm-system-boundary/tasks.md)、[critic](../phm-system-boundary/review/critic.md)、[defender](../phm-system-boundary/review/defender.md)、[tracking](../phm-system-boundary/review/tracking.md)
- [Milvus requirements](../milvus-client-ownership/requirements.md)、[design](../milvus-client-ownership/design.md)、[tasks](../milvus-client-ownership/tasks.md)、[tracking](../milvus-client-ownership/review/tracking.md)
- [Live requirements](../phm-live-acceptance/requirements.md)、[design](../phm-live-acceptance/design.md)、[tasks](../phm-live-acceptance/tasks.md)、[critic](../phm-live-acceptance/review/critic-implementation.md)、[defender](../phm-live-acceptance/review/defender-implementation.md)、[tracking](../phm-live-acceptance/review/tracking.md)
- [Test isolation requirements](../phm-test-data-isolation/requirements.md)、[design](../phm-test-data-isolation/design.md)、[tasks](../phm-test-data-isolation/tasks.md)、[critic](../phm-test-data-isolation/review/critic.md)、[defender](../phm-test-data-isolation/review/defender.md)、[tracking](../phm-test-data-isolation/review/tracking.md)

Issue：未创建远端 issue，本任务确认需求为实施来源。

## Validation

在 `/home/outsiderzz/Projects/PHM-integration/RAG`，Python 3.11.15 和 frozen 锁定环境下执行：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
OPENAI_BASE_URL=http://127.0.0.1:9/v1 \
PATH=/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin:$PATH \
uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q -o faulthandler_timeout=45
# 1403 passed, 8 skipped, 3 existing warnings; 107.67 s

PATH=/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin:$PATH \
node tests/e2e_ui/phm_web_adapter.mjs data/phm_component/phm-live-4b-128k
# 11 browser routes + POST + SSE; 184 tracked upstream files unchanged

uv run --frozen --with ruff==0.6.9 ruff check \
  scripts/phm_system_eval scripts/configure_phm_component.py \
  tests/unit/test_phm*.py tests/e2e/test_phm*.py \
  agent/memory/store.py agent/feedback/escalation.py \
  tests/unit/test_store_default_paths.py tests/e2e/test_store_path_sealing.py \
  tests/unit/test_rag_core_correctness.py
uv run --frozen --with ruff==0.6.9 ruff format --check \
  scripts/phm_system_eval scripts/configure_phm_component.py \
  tests/unit/test_phm*.py tests/e2e/test_phm*.py \
  agent/memory/store.py agent/feedback/escalation.py \
  tests/unit/test_store_default_paths.py tests/e2e/test_store_path_sealing.py \
  tests/unit/test_rag_core_correctness.py
# Both passed; 53 files already formatted
```

前序 Vite 实际资产构建 3.90 秒通过，前后 Web 追踪文件哈希一致；上游已有 4 项 TypeScript 错误未改，不宣称其类型检查通过。Web 原有 51 单元通过。本次浏览器检查验证受控上游下的真实代理，原版业务链由 live 模型矩阵单独验证。原生模型325条观察、早期PHM回放36案和本次live完整51案均随 [evidence index](../../research/artifacts/README.md) 保存；另留独立pilot、权限负控和旧4B部分系列，不合并分母。

前序红→绿日志在 [validation](../../research/artifacts/validation/)，涵盖 Milvus ownership、配置隔离、上下文/资源 unknown、工具顺序、deadline、报告权限/write、DTO身份与数值、未来摘要归属和重复seed分母。本次live阶段11个具名旧stdout因环境重启遗失，原评审计数和两份遗失ledger保留，不冒充现存日志。

本次首轮1398 passed后发现测试向自有memory/parent库写入，最小修复的路径反例3 failed/2 passed、parent反例1 failed→定向6 passed→第二轮1403 passed；原始日志与数据库对照在 [runtime archive](../../research/artifacts/phm-live-runtime-evidence.tar.gz) 的 validation 目录。第二轮七个主库物理SHA相同，可读SQL表逻辑一致；Milvus逻辑不可读，仅物理验证。Ollama前后无驻留模型，冻结14个模型脚本及4个配置哈希相同。三个测试文件在全矩阵后仅格式化，AST一致。

## Spec Gate

- [x] 三段式与 REQ 回指已完成。
- [x] 单元、进程内 E2E、浏览器与实际组件证据已归档，包含红绿时序。
- [x] 连接缺陷及冷路径评估保持 unavailable≠0；无新增 shared_state 键。
- [x] 独立 critic/defender 原始报告与实际提交/验证/回归 tracking 已归档。
- [x] 没有修改既有生产鉴权或管理员密钥契约；新增配置用于本机 development。
- [x] 选定PHM live链：专用gateway、原版DM/Java、合成设备/架次、完整数据读回与新算法关联证据齐备；IoTDB仅旁路启动/JDBC，模型业务质量仍按实测失败保留。

回滚仅撤回 RAG 提交或停用新 bundle；关联源码无修改。长会话结束后自有服务与模型已停止，保留数据、alias 和复测配置，既有系统 Ollama 未重启。
