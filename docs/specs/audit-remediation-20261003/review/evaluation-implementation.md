# Evaluation Implementation Review

## Scope and Verdict

独立复核日期：2026-10-03。评审者未参与本组评测与 grounding 实现；当前工作树对照 design v2、原 REQ-007/008/014/015/023/024，以及 Critic 报告中的实现记录。评审只读业务代码，没有修改评分阈值、门禁或实现者测试。

本次范围内未发现残留 Critical/High 或需要新增修复的确定缺陷。原 DCR-02 的跨模块覆盖缺口已在实现与独立探针中闭合：部分判断的 raw score 保留，effective score 为 None，置信度降级；完整 assessment 贯穿 Generate、shared_state、Manager 和 OutputGuardrail，复用时不再次调用 judge。此结论是限定环境的 implemented / independently verified，不代表提交、合并或真实模型验收。

## Review Evidence

| Requirement | Code Evidence | Independent Decision |
| --- | --- | --- |
| REQ-007 | `agent/eval/runner.py:72`、`:96`、`:195`、`:239`、`:291`；`agent/eval/scorer.py:138` | 检索证据 source/chunk identity 与生成 kept-set 分开消费。结构化键存在时包括显式 [] 都优先；非法结构使 case 失败，不能静默读回拼接 ToolMessage。sync/async kept-set 永久回归独立通过 |
| REQ-008 | `agent/eval/history.py:129`、`:281`、`:325`；`agent/eval/runner.py:340`；`scripts/run_eval.py:83`、`:131`、`:165` | 独立构造的执行失败、缺 faithfulness、judge 模式变化、case 集变化和旧不完整基线全部拒绝比较；完整对照通过。普通执行失败与初始化失败 exit 1，无基线门禁 exit 2，显式成功初始化 exit 0 |
| REQ-014 | `agent/guardrails/grounding_guardrail.py:46`、`:172`、`:254`；`agent/skills/generate/skill.py:326`、`:670`；`agent/guardrails/manager.py:132`；`agent/guardrails/output_guardrails.py:134`、`:198`、`:343` | 实际 Generate sync/async → Manager after-hook 的独立探针各只 entail 两次。raw=1、unknown=1 时 effective=None、confidence_degraded=True，最终附未完成核验提示并遮蔽邮箱；assessment metadata 不丢失。六种 golden × sync/async 独立通过 |
| REQ-015 | `agent/memory/store.py:19`、`agent/feedback/escalation.py:18` | 默认参数为 None，构造时解析模块属性；独立重跑默认构造器与实际 escalation API 测试，数据库落在测试临时目录 |
| REQ-023 | `.github/workflows/eval-regression.yml:43`、`:84`、`:100`、`:118`；`.github/workflows/benchmark-regression.yml:35`、`:65`、`:72`；`scripts/run_eval.py:194` | runner/readiness/baseline 输入明确；提取实际 GitHub script 并用 fake API 执行七个身份场景，只有成功的默认分支、本评测 workflow、workflow_dispatch run 被接受。模型缺失与 reranker 降级的永久回归独立通过 |
| REQ-024 | `pyproject.toml:113`；`tests/unit/test_audit_evaluation_repairs.py:276` | 具体 ResourceWarning error 规则位于 generic default 后；实际 pytest 下 warnings.warn(ResourceWarning) 抛出，永久回归独立通过 |

### Regression Gate Probe

探针使用真实 EvalRunner._build_report、_report_to_summary、compare_runs 与 CLI main，只替换实际 harness 执行和持久化；临时 summary 输出使用 TemporaryDirectory。完整 baseline 为两条 .95 成功 case；当前一条执行错误时平均值仍 .95，但门禁准确拒绝，证明没有靠给错误记 0 分取得红灯。

| Scenario | Observed Result |
| --- | --- |
| One case errors, mean unchanged | comparison passed=False；报告 failed cases 和覆盖变化 |
| One faithfulness is None | comparison passed=False；judge coverage incomplete |
| Judge mode changes | comparison passed=False |
| Case identity changes | comparison passed=False |
| Legacy baseline lacks case IDs / coverage | comparison passed=False，要求新基线 |
| Complete comparable control | comparison passed=True |
| Ordinary CLI failure | exit 1 |
| Successful current run without baseline in gate mode | exit 2 |
| Explicit baseline initialization with failed run | exit 1 |
| Explicit baseline initialization with successful run | exit 0 |

日志：`/tmp/rag-fix-eval-defender-gate-probe.log`。另独立重跑 baseline 与 export 同路径的永久回归，确认在执行与写入前拒绝覆盖，不会把真实回归改成“自己对比自己”。

### Grounding Consumer Probe

用实际 GenerateSkill.execute / aexecute 处理一条结构化 evidence，fake 生成模型返回两个硬声明和一个邮箱，真实 GroundingGuardrail 对两条硬声明依次得到 True、None。不是只给 helper 手工注入一个预制结果；证据准备、生成返回、评分、state_updates 以及 after-hook 均实际运行。

sync 与 async 均返回 success；`grounding_assessment={raw_score:1.0,total:2,judged:1,unknown:1,coverage:0.5,degraded:true}`，`grounding_faithfulness=None`，`confidence_degraded=True`。Manager after-hook 后 judge 调用数仍是 2，最终消息包含未完成依据核验提示，邮箱已脱敏，metadata 与 assessment 一致。日志：`/tmp/rag-fix-eval-defender-grounding-probe.log`。

永久 golden 的全支持、部分 None、部分异常、已判不支持加未知、全部未知、无硬声明六种场景独立重跑；未把 raw=0 的真实“不支持”与 None 的“不可用”混为一谈。全部未知按现有弱策略处理并保留 degraded metadata，不把它声称为完整 grounding。

### Trusted Baseline Probe

从实际 workflow YAML 提取 `Verify trusted baseline run` 的 JavaScript，用 Node AsyncFunction 和内存 fake GitHub API 执行。成功 workflow_dispatch/default branch/正确 workflow path 被接受；失败结论、pull_request 事件、其他分支、其他 workflow path 均拒绝；缺失或非数字 run ID 在调用 API 前拒绝。七项断言通过，日志：`/tmp/rag-fix-eval-defender-workflow-probe.log`。

这证明本地条件分支，不代表已验证 GitHub 远端权限或 artifact 传输。下载使用已验证 run ID 和同名 eval artifact；失败 run 虽保留排查 artifact，但不能成为可信基线。benchmark 使用版本库 baseline，后续 `scripts/run_benchmark.py:1022`、`:1110` 还验证 schema、数据与模型配置和有限指标；此已有校验未误归属本轮新增修复。

## Five-Step Decision for DCR-02

1. 原事实成立：v1 的 float-only 缓存会丢失未知覆盖信息；本轮源码已引入独立 primitive assessment。
2. 原触发路径在本轮已被切断：实际 Generate → after-hook 的 sync/async 探针都保留未知覆盖，未二次 judge。
3. 修复成本与影响匹配：沿已有 shared_state 和 Action 契约传递状态，没有额外服务或改变 None 语义。
4. 属于 REQ-014 与已批准 design v2 的范围，不扩展到新的判断算法。
5. 当前实现已落地等价缓解；裁决 accepted / implemented / independently verified。缺修复 commit，因此不伪造四列齐全的 closed。

## Targeted Verification

测试运行于 `/tmp/rag-fix-20261003-xjiustm7`。核对本次核心业务文件与工作树 SHA-256 一致；使用 `uv run --frozen --no-sync` 和离线/API embedding 环境，无真实模型、网络或生产数据库调用。

```bash
uv run --frozen --no-sync python -m pytest \
  tests/unit/test_audit_evaluation_repairs.py tests/e2e/test_audit_evaluation_api.py -q \
  -k 'grounding_to_output_golden or judge_receives_only_generation_kept_set or explicit_successful_baseline or export_cannot_overwrite or readiness or default_database or warning_filter or admin_history or escalation_api'
```

独立结果：27 passed / 18 deselected，2.19 秒；日志 `/tmp/rag-fix-eval-defender-targeted.log`。这与实现者的 140 / 70 条记录分开，不引用其自证作为独立结果。独立探针另覆盖 10 个 gate/CLI 场景、2 条完整 Generate 消费链与 7 个 workflow 基线身份分支。

## Limits

没有启动真实模型、访问生产 Milvus/Redis、执行远端 GitHub workflow，或验证 self-hosted runner 实际注册及 artifact 权限。在线 grounding 探针验证最终生成结果和 after-hook，不外推为流式字节在后置校验前已全部脱敏。评测 case 身份按当前设计使用 case IDs，未宣称仅凭这些字段可证明任意外部 summary 的真实性；CI 来源约束与本地调用者显式选定文件共同构成现有边界。

全矩阵、覆盖率、依赖审计及提交状态由主 Agent 汇总。此次没有新增评测范围的阻塞项；A 组独立复评提出的 ParentStore 删除候选另行处理，不属于本报告的接受结论。
