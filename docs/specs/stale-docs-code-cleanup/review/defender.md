# Defender Report — stale-docs-code-cleanup

**Review target**: `docs/specs/stale-docs-code-cleanup/review/critic.md`，设计 v1 及同范围的 grade/Skills/conftest 文档补充
**Review date**: 2026-11-06
**Review mode**: 独立并行事实核验，随后读取 critic 最终报告并复核

## Decision Table

| Finding ID | Severity | Decision | Evidence | Design revision |
|---|---|---|---|---|
| — | — | 无需逐条裁决；critic 无 findings | 独立核验结果见下表，与 critic 的 0 Critical / 0 High / 0 Medium / 0 Low 一致 | 无阻塞修订 |

可按已确认范围进入编码。此结论只批准设计和清理边界，不表示实现、红绿测试或最终矩阵已验收。

## Independent Verification

以下行号对应编码前核验的工作区状态；后续文档编辑可能使行号移动。

| Claim | Evidence | Assessment |
|---|---|---|
| nightly 三个旧调用应复用已准备依赖 | `.github/workflows/tests.yml:181` 显式同步 ocr/dev/local-models；`:205`、`:217`、`:233` 的执行调用没有 frozen/no-sync | 对执行阶段补 flags 有前置条件支撑；保留安装步骤和触发条件即可，不需扩大依赖配置修改 |
| 既有测试可以提供直接回归契约 | `tests/unit/test_ci_dependency_routing.py:175-179` 已逐行检查 frozen/no-sync；`:197` 已读取 nightly job | 对 nightly 调用同一 helper 是最小测试扩展；先红后绿可直接覆盖本批唯一执行行为变化 |
| marker 探测与 time 为无效残留 | `tests/unit/test_skills.py:15` 仅导入 time；`:165-168` 仅取 `pytest.importorskip` 属性，结果未使用且异常被吞 | 删除不会执行或取消 skip；实际 marker、skipif 与脚本调用逻辑在相邻独立代码中，应完整保留 |
| 文档使用的测试目标过时 | `tests/README.md:39`、`:80` 的 TestName/agent 无对应目标；`tests/unit/test_skills.py:21` 定义 test_registry，`:213` 注册 registry | 替换为真实函数与 CLI 键可闭合问题；pytest 实际 opt-in 还由 `tests/conftest.py:38-46` 控制，说明不能只写 marker 选择 |
| 根规范的当前配置描述失实 | `utils/env_utils.py:79` 与 `.env.example:29` 为 qwen3.5:9b；`pyproject.toml:113-115` 仅 ResourceWarning 为 error，`:142` 为 60；`.github/workflows/tests.yml:121-124` 启用非阻断 mypy | 区分实际基线与目标符合清理范围；不得借文档修改调整配置或降低已有测试要求 |
| 评测当前不是 PR 自动门禁 | `.github/workflows/eval-regression.yml:17`、`benchmark-regression.yml:20` 启用 workflow_dispatch，schedule 仍为注释 | 修正现状说明有依据；不据此改动历史实验结论或 workflow 触发方式 |
| 技能说明应反映结构化证据与 token 预算 | `agent/skills/generate/skill.py:629-638` 读取 retrieval/tool evidence；`:660-661` 计算 token 预算；`:669-676` 仍保留 legacy messages 路径 | 更新文档时应描述结构化证据主路径并保留兼容说明，不能把旧说明修正扩展为删除兼容代码 |
| Skills 流程遗漏 tools 分支 | `agent/skills/README.md:26-29` 省略 ToolsSkill；`agent/harness/orchestrator.py:479-492` 明确分流到 retrieve 或 generate | 修正流程图与当前能力列表是文档清理；不需改注册/接线代码 |
| 旧架构 docstring 可直接修正 | `agent/skills/{agent,generate,rewrite}/skill.py` 分别在 `:47`、`:92`、`:42` 引用旧 graph 路径；`grade/skill.py:4`、`:43` 同样引用旧来源 | 用当前职责替换过时来源描述，不改变技能执行行为 |
| conftest 的 factory 说明错误 | `tests/conftest.py:9` 声称无 create_app；`api/main.py:329` 定义 factory，`:483` 创建模块级 app | 只修说明并保留现有 singleton monkeypatch/fixture 接线足以闭合该文档问题 |
| 单个系统产物没有业务用途 | `git ls-files core/.DS_Store` 返回该文件；`file` 识别 Apple Desktop Services Store；`.gitignore:65` 已忽略该名称 | 可以删除此单一文件，不代表允许清理 data、历史记录或未跟踪的其他工作文件 |

## Decision Process

critic 没有提出 findings，故不存在需要套用五步树的发现条目。没有为了形成裁决而虚构发现，
也没有仅依据 critic 结论批准设计：上表事实与触发路径已独立读取源码核验。

对清理方案本身，旧 nightly 调用与错误文档入口均实际存在；修复成本低且属于用户已确认范围。
保留现有安装、兼容、降级与测试入口，并扩展一个既有契约，能够完成修正而不引入新的业务策略。
未发现需要接受、反驳或转单的 Critical/High 问题。

## Validation Boundaries

- 本报告核验设计与现有实现事实；尚未执行后续红绿测试、单元/进程内 E2E/perf 矩阵。
- 静态 CI 契约能确认三个调用带有 flags，不能证明 self-hosted runner 上的真实 Ollama/HTTP 测试已通过；本批不要求重跑真实服务。
- 没有热路径执行代码、prompt 正文、shared_state 所有权或安全基线变更，不新增算法评测、FMEA、STRIDE 或防漂移门禁。
- 本地命令使用 no-sync 的说明必须保留显式安装所需 extras 的前提；不对任意未准备的环境承诺可运行。
- 保留审查时已存在的根 AGENTS.md §1.5、独立 review 修改与 integration probe 文件；回滚只反向应用本批片段。

## Out-of-scope Findings

无需要转 backlog 的已确认 findings；不虚构 issue ID。

## Implementation Review

2026-11-06：独立读取本批 workflow、根/测试规范、README、技能说明与 docstring、测试差异，
确认业务技能和 conftest 仅改说明；兼容消息路径、marker/skipif、脚本 CLI、降级和工具分支均保留。
nightly 的三个调用增加 frozen/no-sync，原安装 profile 与触发条件不变；既有 CI 契约新增一处
nightly 检查。删除内容限于无效属性探测、未使用 time import 和单个 `core/.DS_Store`。
根 `AGENTS.md` 原有 §1.5 仍在，历史实验未作批量替换；变更范围符合已审设计。

直接读取 `/tmp/rag-stale-cleanup-red.log` 与 `/tmp/rag-stale-cleanup-green.log`：红阶段
1 failed，命中 nightly 旧的裸 `uv run`；绿阶段 15 passed、2 deselected。未重复运行测试，
全矩阵仍由主 Agent 执行，其最终结果不由本次静态复核代替。

实现阶段 critic 的 F-01 指出 Generate README 对 `min_relevance_threshold` 的新说明过度简化。
独立核对 `agent/skills/generate/skill.py:1246-1255` 后接受修正：实际依据最大重排概率分流，
不可用时不分流，低于阈值时还结合意图选择通用回答或拒答。事实成立且正常配置路径可触发，
影响属于 Low 文档误导；修改一行成本低且在本批范围内，直接精确表述优于额外缓解。
此发现不涉及热路径执行变更，无需新增业务测试或门禁；最终文案复核另记于后续记录。

| Finding ID | Severity | Decision | Verification |
|---|---|---|---|
| F-01 | Low | accepted；已修正并复核 | `agent/skills/generate/README.md:23` 已改为最大重排概率与意图联合分流的精确表述，与 `skill.py:1246-1255` 一致 |

已读取 critic 的 Implementation Review 并核对修正文案，无剩余实现评审阻塞项。
随后核对 `GenerateSkillConfig` 的同源注释同步修正：`skill.py:47-48` 已描述真实分流策略，
`min_relevance_threshold=0.3` 保持不变，仍只有说明变更。
