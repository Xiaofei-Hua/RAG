# Review Stages

<!-- RAG_LLM_PR -->

本次仅创建本地提交，未 push、创建远端 PR 或修改关联组件源码。原始 RAG 未提交改动保留在原工作区。以下提交是审计定位；发布时按依赖拆 PR，并对各 PR 单独检查非机械改动 ≤800 行、复杂逻辑 ≤500 行，不将整条工作分支合为一个大 PR。原生评测提交 `fe4417d` 尤其需要按下面文件组重新组织，不能直接以单个 PR 发布。

## Problem and Result

PHM Web、RAG、Entity 和 OpenCode 的入口、环境及上下文配置此前缺少统一的实际消费路径，短健康检查还可能关闭其他 Milvus manager 的 SDK 连接。现在 RAG 生成并加载隔离 bundle，用外置 Vite 配置接入原样 Web，Entity 资产写入 RAG，连接由各自 owner 回收。16GB 的模型/工具/上下文测量同时区分物理分配、原文消费、业务正确和不可用状态。

新增 PHM 长历史覆盖设备、架次、时序、算法结果、知识版本和报告，所有适配与评测代码均在 RAG。真实 Java/DM/IoTDB 和新算法执行尚未接入，回放结果明确不算完整 PHM 实机验收。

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
| Documentation / evidence | 本文与 research/artifacts | 三段式、独立评审、原始证据、更正、配置、结果及未验证边界 |

## Specifications and Reviews

- [Component requirements](requirements.md)、[design](design.md)、[tasks](tasks.md)、[critic](review/critic.md)、[defender](review/defender.md)、[tracking](review/tracking.md)
- [PHM system requirements](../phm-system-boundary/requirements.md)、[design](../phm-system-boundary/design.md)、[tasks](../phm-system-boundary/tasks.md)、[critic](../phm-system-boundary/review/critic.md)、[defender](../phm-system-boundary/review/defender.md)、[tracking](../phm-system-boundary/review/tracking.md)
- [Milvus requirements](../milvus-client-ownership/requirements.md)、[design](../milvus-client-ownership/design.md)、[tasks](../milvus-client-ownership/tasks.md)、[tracking](../milvus-client-ownership/review/tracking.md)

Issue：未创建远端 issue，本任务确认需求为实施来源。

## Validation

在 `/home/outsiderzz/Projects/PHM-integration/RAG`，Python 3.11.15 和 frozen 锁定环境下执行：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
OPENAI_BASE_URL=http://127.0.0.1:9/v1 \
PATH=/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin:$PATH \
uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q -o faulthandler_timeout=45
# 1315 passed, 8 skipped, 3 existing warnings; 100.21 s

PATH=/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin:$PATH \
node tests/e2e_ui/phm_web_adapter.mjs data/phm_component/phm-system-4b-64k
# 11 browser routes + POST + SSE; 184 tracked upstream files unchanged

uv run --frozen --with ruff==0.6.9 ruff check scripts/phm_system_eval scripts/configure_phm_component.py tests/unit/test_phm*.py tests/e2e/test_phm*.py
uv run --frozen --with ruff==0.6.9 ruff format --check scripts/phm_system_eval scripts/configure_phm_component.py tests/unit/test_phm*.py tests/e2e/test_phm*.py
# Both passed
```

Vite 实际资产构建 3.90 秒通过，前后 Web 追踪文件哈希一致；上游已有 4 项 TypeScript 错误未改，不宣称其类型检查通过。Web 原有 51 单元通过。RAG 原生模型 325 条观察、9B 24 案 PHM、4B 12 案 PHM 及权限负控均随 [evidence index](../../research/artifacts/README.md) 保存；模型失败和超时不因工程测试通过而删除。

红→绿日志按问题归档在 [validation](../../research/artifacts/validation/)，涵盖 Milvus ownership、配置隔离、上下文/资源 unknown、依赖工具顺序、deadline、真实报告权限/write、DTO 身份与数值、未来摘要归属和重复 seed 分母。测试前后运行 registry 哈希一致，Ollama 无模型被测试加载。

## Spec Gate

- [x] 三段式与 REQ 回指已完成。
- [x] 单元、进程内 E2E、浏览器与实际组件证据已归档，包含红绿时序。
- [x] 连接缺陷及冷路径评估保持 unavailable≠0；无新增 shared_state 键。
- [x] 独立 critic/defender 原始报告与实际提交/验证/回归 tracking 已归档。
- [x] 没有修改既有生产鉴权或管理员密钥契约；新增配置用于本机 development。
- [ ] 完整 PHM live：等待专用 gateway、DM/IoTDB、合成设备/架次与新算法执行关联证据。

回滚仅撤回 RAG 提交或停用新 bundle；关联源码无修改。长会话结束后自有服务与模型已停止，保留数据、alias 和复测配置，既有系统 Ollama 未重启。
