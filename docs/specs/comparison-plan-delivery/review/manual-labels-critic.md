# Manual-only Evaluation Adapter — Independent Critic

## Decision

可按现有最小设计实施。新增 findings：0（Critical / High / Medium / Low 均为 0）；无未决阻断。此次仅审查 `comparison-plan-delivery` 的 REQ-006 与新增设计、任务，不改变已完成 36 槽控制因子实验的结论。

## Evidence

- `scripts/run_acceptance.py:70–106`：失败、降级与 `unanswerable` 已先行处理；普通成功样本在第 97 行直接读取 `case["keywords"]`，缺键可触发 `KeyError`。在上述既有分支之后增加缺键返回 `None`，足以覆盖当前复现；带标签路径继续保留原判定。
- `scripts/run_acceptance.py:281–329`：诊断计算先于原始样本写入报告；异常分支会用未测占位替代尚未归档的样本。缺键返回 `None` 让正常报告路径继续保存实际回答、耗时与其他样本字段，不会凭空制造质量通过。
- `scripts/acceptance_support.py:26–53`：`None` 已计入 `unknown`，不计入 `quality_evaluable` 或 `quality_pass`；没有可评估项时相应通过率为 `None`。该适配无需修改汇总规则。
- `scripts/run_acceptance.py:436–445`：`runner_exit` 仍可能为 1，表示自动诊断未全通过；不得将其改成成功以替代完整手工裁决。缺标签不影响原始测量有效性，后续冻结协议应按既定设计区分诊断与最终裁决。

## Verification Scope

按已写入设计的范围执行即可：合成 manual-only 成功样本先复现缺键异常，再验证返回 `None`、实际回答与耗时保留、未知不冒充通过；保留既有带标签、拒答及失败/降级分支回归，运行相关进程内 JSON/SSE E2E 与 Ruff。此次评审未运行测试或模型，未读取封存留出题、语料或协议；不要求扩展其他标签类型或 `sources` 字段处理。


## Implementation Review — 2026-11-06

独立复核当前 diff，新增 findings：0。`scripts/run_acceptance.py:94` 仅增加缺少 `keywords` 时返回 `None` 的两行，位置在既有失败、降级和拒答题分支之后，与获审设计一致；带标签判定、样本归档、汇总及退出逻辑均未修改。

`tests/unit/test_acceptance_contracts.py:127` 的合成回归覆盖未知诊断、成功样本计数、原始回答和实际耗时保留，未使用封存题。已读取 `manual-labels-validation/red.log`，确认旧实现确实在关键词访问处抛出 `KeyError`。本次实现复核未自行运行测试或模型；定向单元、JSON/SSE E2E 与 Ruff 的最终结果由执行方另行归档，本节不提前声明其通过。
