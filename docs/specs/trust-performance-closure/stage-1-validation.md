# Stage 1 Validation

## Scope and Provenance

本轮起点为用户已有脏工作区，文件副本及 SHA256 清单位于 `/tmp/rag-closure-baseline-20261022-qm66bejt`。不把整个 HEAD diff 当成本轮修复，也没有提交既有改动。阶段提交号待分离审核；以下是实际工作区验证，不是合并门禁已关闭声明。

## Red and Green

工具前缀均为 `/home/outsiderzz/.local/bin/uv run --frozen --no-sync`。

| Step | Command after prefix | Result | Log |
|---|---|---|---|
| Baseline | `python -m pytest tests/unit/test_eval.py tests/unit/test_grounding_guardrail.py tests/unit/test_audit_evaluation_repairs.py tests/unit/test_answer_publication.py tests/e2e/test_answer_publication_api.py -q` | 132 passed | `/tmp/rag-closure-stage1-baseline.log` |
| Red | `python -m pytest tests/unit/test_trust_semantics.py tests/unit/test_grounding_guardrail.py tests/unit/test_audit_evaluation_repairs.py tests/e2e/test_answer_publication_api.py -q --tb=short` | 44 failed, 92 passed | `/tmp/rag-closure-stage1-red.log` |
| Review Red | `python -m pytest tests/unit/test_trust_semantics.py -q --tb=short` | 4 failed, 51 passed | `/tmp/rag-closure-stage1-review-red.log` |
| Green | `python -m pytest tests/unit/test_trust_semantics.py tests/unit/test_eval.py tests/unit/test_grounding_guardrail.py tests/unit/test_audit_evaluation_repairs.py tests/unit/test_answer_publication.py tests/unit/test_p2p3.py tests/e2e/test_answer_publication_api.py tests/e2e/test_e2e_replay.py -q --tb=short` | 229 passed in 4.65s | `/tmp/rag-closure-stage1-green.log` |

新增失败用例覆盖严格布尔类型、普通事实与中英文句界、零声明、句尾数值、短步骤、16/2 限额、未知分母、AP、summary 版本及 JSON/SSE/历史发布。评审新增两类失败已按先红后绿执行。原 PII 测试补入明确支持的 fake grounding，避免扩大事实覆盖后实际调用 judge；仍断言电话脱敏，不弱化 PII 检查。

标点式正反并陈额外红测试：`python -m pytest tests/unit/test_trust_semantics.py -q --tb=short` 为 5 failed / 55 passed，日志 `/tmp/rag-closure-stage1-polarity-red.log`；修复后已包含在最终 229 项绿测试中。

## Golden Changes

`tests/fixtures/audit_grounding_cases.json`：原 no_hard_claims 满分用例替换为 no_verifiable_claims（None、degraded、coverage=None）；新增普通事实不支持的 0 分 / escalate 用例。部分未知用例仍保留 raw 子集分数，但 effective=None。

## Lint and Limits

环境未安装 ruff；使用 `uv run --frozen --no-sync --with ruff==0.12.12 ruff ...` 的隔离工具环境，无依赖清单/锁文件变更。首轮针对修改文件的 check/format 已完成；最终矩阵结束前继续检查本轮全部文件。

本阶段没有真实模型性能结论。声明切分是保守规则，16/2 是工作量保护，不是最优性能配置。后续阶段仍需处理全请求预算、逐方面覆盖及真实基线。没有前端变更，不单独启动 Playwright。
