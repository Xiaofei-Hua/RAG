# Design

## Status

v1，2026-11-06。范围已获用户确认；编码前执行独立并行 critic/defender 轻量评审。

## Evidence and Changes

| Evidence | Change | Requirement |
|---|---|---|
| `utils/env_utils.py` / `.env.example` 默认 `qwen3.5:9b`，根规范仍写 Qwen3:14b | 更新当前默认说明；保留技术报告明确标注的历史模型数据 | REQ-001 |
| `pyproject.toml` coverage=60，mypy 非阻断，warnings 仅 ResourceWarning=error；根规范描述不同 | 标明实际基线与未来目标，不修改配置或放宽已存在门禁 | REQ-001 |
| eval/benchmark workflow 仅手动触发，schedule 注释掉 | 修正根规范中的 PR gate 描述和当前测试入口 | REQ-001 |
| tests README 的 `test_skills.py agent` / `::TestName` 与现有函数/CLI 不匹配；文件 docstring 使用旧目录 | 换为真实 `registry` / `test_registry`，统一 locked uv 调用，说明 pytest 的真实模型 opt-in | REQ-001 |
| `agent/skills/{agent,generate,grade,rewrite}/skill.py` docstring 引用不存在的 `graph/` 文件 | 描述当前职责；技能文档与实际 evidence/token-budget 输入输出一致；补全 tools 分支 | REQ-001, REQ-003 |
| `tests/conftest.py` 顶部称应用无 factory，`api/main.py` 已提供 `create_app()` | 更新 fixture 说明，保持 patch 和隔离行为不变 | REQ-001 |
| `.pre-commit-config.yaml` 安装注释使用 pip 且包名为 precommit | 改为 uv / pre-commit 说明，hook 版本和执行配置不变 | REQ-001 |
| `.github/workflows/tests.yml` nightly 的三个 `uv run` 未 frozen/no-sync | 沿用已存在的 `_assert_run_commands_do_not_sync` 契约覆盖 nightly；三个调用加 flags | REQ-002 |
| `tests/unit/test_skills.py` 的 `pytest.importorskip` 属性访问结果未使用、异常被吞；`time` 无引用 | 删除无效探测和 import，保留脚本 CLI、pytest markers 与真实模型测试 | REQ-003 |
| `core/.DS_Store` 为被 Git 跟踪的操作系统文件，`.gitignore` 已忽略同名产物 | 删除该单一产物，不清理任何运行时数据 | REQ-003 |

检查中若发现同一当前文档的命令或来源引用仍过时，可在上述范围内修正；不把历史实验
中的旧模型名、旧数值或旧命令批量替换为新值，也不把未验证的死代码推断当作删除依据。

## Hypothesis and Benefit

当前文档与已验证入口一致，可减少使用不存在的测试目标、旧架构路径或错误 CI 预期的成本。
nightly 调用复用显式同步后的环境，避免每次调用重复依赖处理。此处不宣称检索质量、延迟、
吞吐或模型成本提升；无算法/因子变更，不增加 benchmark 或消融实验。
运行时性能预算和 token 预算保持原值。

## Architecture and Contracts

只改变文档、无执行作用的片段及冷路径 CI 调用参数。业务架构、API、shared_state 所有权、
请求身份、持久化路径、兼容与降级策略均沿用现有实现。CI 显式安装步骤和 job 触发条件保持原样。
`--no-sync` 用于安装已完成的 CI 执行阶段；本地说明应先显式安装所需 extras，再使用该选项。

## Validation

1. 扩展已有 CI 契约测试检查 nightly，修改 workflow 前定向执行并记录失败行。
2. 修改后重跑同一用例，确认由红转绿。复用现有技能布局和技能 smoke 测试验证残留删除。
3. 最终执行 `uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q -m 'not requires_ollama and not requires_backend'`，日志落 `/tmp/`，按结果定位失败，避免无理由反复全量运行。
4. 核对变更文档中的本地路径、示例目标与事实来源，执行 `git diff --check`。
5. 不涉及前端逻辑或 UI，Playwright 不适用；不启动真实服务或运行模型评测。若环境条件影响验证，单独记录，不把未运行报告为通过。

## Review and Rollback

按测试规范/冷路径轻量评审，critic 和 defender 使用独立子 Agent 并行读取证据，最终按
`docs/specs/prompts/` 格式归档裁决和追踪。Critical/High 按仓库门禁解决后才编码。
回滚只反向应用本批文件片段，不回退整份已被其他工作修改的文件；无需迁移或 feature flag。

## Invariants and Security

热路径、None≠0、shared_state、降级矩阵和安全基线均无行为变化。无需新防御封装或门禁。
不读取/输出真实 `.env`、token 或 key。保留现有 `AGENTS.md` §1.5 和其他未提交/并行工作；
不提交、重置、清理其文件。最终结果是可供审查的工作区 diff，不自动提交或推送。
