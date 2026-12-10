# Critic Report — stale-docs-code-cleanup

**Review target**: `docs/specs/stale-docs-code-cleanup/design.md` v1，以及同范围的 grade docstring、Skills 流程图和 conftest 说明补充
**Review mode**: 轻量 critic（测试规范、文档与冷路径 CI）
**Review date**: 2026-11-06

## Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- 结论：可进入编码。本文是设计与事实核验结论，不代表尚未执行的红绿测试或完整矩阵已通过。

## Findings

无已证实的设计缺陷或阻塞项。

## Evidence

| Scope | Source | Assessment |
|---|---|---|
| nightly 执行方式 | `.github/workflows/tests.yml:180-181` 已安装 ocr/dev/local-models；`:205`、`:217`、`:233` 三个执行调用缺 frozen/no-sync | 增加执行 flags 与已存在的依赖准备方式一致，不改变安装 profile、触发条件或测试选择 |
| 既有契约复用 | `tests/unit/test_ci_dependency_routing.py:175-179` 检查执行调用；`:197-198` 已定位 nightly job | 对 nightly 复用同一断言足以验证本次调用修正，无需新增文档防漂移测试框架 |
| 无效测试代码 | `tests/unit/test_skills.py:15` 的 time 无引用；`:165-168` 只访问 importorskip 属性且吞掉异常 | 删除不影响 marker 注册、pytest skip 或脚本入口；`:170-175` 的真实模型 opt-in 必须保留 |
| 测试入口说明 | `tests/unit/test_skills.py:21` 定义 test_registry，`:213` 注册 registry；`tests/README.md:39`、`:80` 使用不存在的示例目标 | 替换为现有函数/CLI 键直接闭合文档误导，保留原有脚本和 pytest 双入口 |
| 默认值与 CI 现状 | `utils/env_utils.py:79`、`.env.example:29` 为 qwen3.5:9b；`pyproject.toml:113-115`、`:142`、`:156` 分别定义 warnings、coverage 和 mypy；`tests.yml:121-124` 为非阻断类型检查 | 设计说明实际基线与未来目标，不修改现有配置或门禁强度 |
| 评测触发 | `.github/workflows/eval-regression.yml` 和 `.github/workflows/benchmark-regression.yml` 仅启用 workflow_dispatch，schedule 为注释 | 修正当前 PR gate 说明有依据；历史实验值无需重写 |
| 技能文档 | `agent/skills/generate/skill.py:629-638` 读取结构化证据，`:660-661` 使用 token budget，`:273` 发布实际生成证据；`agent/AGENTS.md` §3 描述 ToolsSkill 和普通工具分支 | 更新 README 输入输出与流程图有事实来源，不需要改动生成/检索热路径 |
| 旧架构说明 | `agent/skills/grade/skill.py:4`、`:43` 引用 graph/graph.py；`tests/conftest.py:9` 声称无 app factory，但 `api/main.py:329` 定义 create_app | 补充修正仍属于已授权的文档/docstring 范围；保留现有 fixture 接线与运行代码 |
| 系统产物 | `git ls-files core/.DS_Store` 返回该路径，`file` 识别为 Apple Desktop Services Store；`.gitignore:65` 已忽略同名产物 | 只删除此单一非业务文件有充分依据，不触及运行时数据或历史记录 |
| 已有改动 | 审查时根 AGENTS.md 的已有 diff 为 §1.5 调研规则，另有独立 review 与 integration probe 文件修改/新增 | 设计明确保留这些改动，按片段回滚方案符合共享工作区边界 |

## Test Coverage Checklist

- [x] 旧 nightly 调用可由既有断言确定性复现；计划先增加 nightly 检查，记录失败后修改 workflow，再重跑同一用例。
- [x] 无效属性访问和未用 import 的删除保留现有 smoke、marker、CLI 及真实模型测试；复用技能布局和 smoke 测试适当。
- [x] 计划最终执行单元、进程内 E2E 与 perf 矩阵，并过滤真实后端 marker；不依赖外部模型服务。
- [x] 文档命令、路径和事实来源采用人工定向核对；不新增与本次风险不相称的门禁。
- [x] 无前端逻辑或 UI 改动，Playwright 不适用。
- [x] 热路径、shared_state、None 不等于 0、降级、持久化与安全基线无行为变更；无需新增热路径测试、FMEA 或 STRIDE 工作项。

以上勾选表示设计覆盖项已核查。critic 未运行全量测试、真实服务或模型评测；测试通过与否由后续实施记录提供。

## Conventional Comments

**praise (non-blocking)**：设计把删除限制为有直接证据的无效片段与单个系统产物，同时保留兼容入口、回滚 flag、历史实验及其他工作区修改，范围与维护收益相称。

**praise (non-blocking)**：对 nightly 复用已有 CI 契约可提供直接的红绿证据；未把本次文档清理扩大为算法或防御性门禁项目。

## Implementation Review

2026-11-06 复核授权清单内的工作区 diff。技能与 fixture 的 Python 修改均为 docstring，
唯一执行片段清理为未使用 import 和无效属性探测；未修改提示词正文、热路径或调用契约。
nightly 的三个调用均含 frozen/no-sync，显式安装步骤保留；根规范和测试说明已说明本地
no-sync 的依赖安装前提及所需 extras。既有 AGENTS.md §1.5 保留。

已读取 `/tmp/rag-stale-cleanup-red.log` 和 `/tmp/rag-stale-cleanup-green.log`：前者的单个失败
准确命中 nightly 旧调用，后者为 15 passed、2 deselected。未重新运行全量矩阵，最终矩阵
结果仍由主 Agent 记录。指定文件的 `git diff --check` 通过。

本轮 Critical/High/Medium 均为 0；发现的一处 Low 文档表述已修正并核验，无未解决问题：

### F-01 — Clarify the relevance threshold's actual signal

**nitpick (non-blocking)**

- **id**: F-01
- **severity**: Low。按 critic §2，这是新增说明的准确性问题，未改变运行行为或不变量。
- **location**: `agent/skills/generate/README.md:23`；对应 `agent/skills/generate/skill.py:1246-1255`。
- **symptom**: 新表格把 min_relevance_threshold 称为全部文档相关性不足时的拒答阈值；实际分支读取 max_rerank_prob，缺失信号跳过分流，低于阈值后还根据 intent_confidence 选择拒答或通用回答。
- **impact**: 配置读者可能误以为这是通用逐文档分数阈值，或低于阈值必然拒答。仅影响说明，不构成热路径行为缺陷。
- **root_cause**: 新文档概括了旧配置注释，未完整反映 `_should_fallback_or_refuse` 的分流语义。
- **recommendation**: 将 `agent/skills/generate/README.md:23` 改为“最大重排概率的分流阈值；信号可用且低于阈值时，结合意图决定拒答或通用回答”。
- **verification**: 对照 `skill.py:1246-1255` 的 None、阈值及意图分支核验修正文案；只改说明，无需新增运行测试。
- **status**: accepted-by-defender

**Resolution**: 已重新读取 `agent/skills/generate/README.md:23`，文案已按 recommendation
修正，与实际最大重排概率和意图分流一致。修正发生在工作区、尚未提交；采用人工源码核验，
未把文档核验记为新增测试通过。
