# Critic Report — Thinking Acceptance Implementation

**Review target**: `scripts/phm_system_eval/acceptance.py` 新增的thinking_native_acceptance/thinking_live_acceptance，以及 `tests/unit/test_phm_optimization_acceptance.py`；对照主设计F-01和冻结门槛。
**Review mode**: 独立冷路径轻量实现审查。
**Review date**: 2026-09-14。
**Method**: 只读当前源码、git diff、永久测试和持久红绿日志。没有运行测试、GPU、服务、模型、构建或下载，没有修改代码/数据，仅写本报告。

## Summary

- 新增Critical/High: **0**。
- F-01的门槛实现与当前设计一致，允许后续以这些独立helper计算冻结留出的派生判定；实际留出和commit/tracking仍待完成，不提前标closed。

## Threshold Verification

**praise (non-blocking)**: 新原生门槛是联合条件，不能靠QA成功抵消工具失败。expected_ids必须有45项，工具子集必须恰为18个唯一且属于总计划的ID；旧strict_acceptance还会拒绝总计划重复。总体至少41个严格成功，工具18个全部严格成功且各自tool_protocol_correct=True，两者同时成立才passed。

原始计划完整性并未通过筛除unknown来缩小分母：总数、唯一身份和计划集合必须完全匹配，全部score为数值0/1且safe_to_continue=True。score=None、缺案、重复案、外来ID或不安全结果均不能通过。41/45且一条工具失败的负控用额外QA成功保持总体分数，仍被工具门槛拒绝。

新真实PHM门槛固定9案，至少8份报告、全部9条full_system_verified=True、末轮27个已知布尔事实且至少25个正确。代码只统计恰好三轮中的末轮，要求三个既定事实键完整匹配；None或非布尔值不会被当作False计入“已观测”，而是使observed_facts不足27并拒绝验收。missing/null/duplicate/unsafe等总计划失败同样不能通过。

| Entry | Cases | Required successes | Full chains | Final facts |
| --- | ---: | --- | ---: | --- |
| thinking_native_acceptance | 45 | ≥41 strict，且18/18工具严格成功与协议正确 | 不代表真实PHM | 不适用 |
| thinking_live_acceptance | 9 | ≥8 reports | 9 | 已知27，正确≥25 |
| live_acceptance，旧入口 | 12 | ≥11 reports | 12 | 已知36，正确≥33 |

git diff确认旧12案入口只将原常量提取为私有helper的参数，原11/12、12/12、33/36判断没有更改；不会把已有12案报告套上新9案分母。严格JSON不是该PHM联合helper的事实判据，仍须在结果报告独立列出。

## Permanent Evidence

持久 `data/phm_system_eval/thinking-context-v1/acceptance-red.log` 为15 failed、9 passed、3.27秒；新增15项当时因两个helper尚不存在而失败，不能称在旧模型上观察到15项质量失败。修后 `acceptance-green.log` 为24 passed、1.61秒。

新增测试包括原生工具分数/协议、总体阈值、缺案/null/重复/unsafe，以及PHM报告/链/事实阈值和unknown/完整性。PHM正控明确以25/27而非全对通过；边界再少一个正确事实即失败。旧12案回归同批保留。本reviewer只读核验，没有重跑这些测试。

## Interpretation Boundary

helper接收的是调用方提供的冻结expected_ids和已核验result行，不自行重验raw SHA、留出未暴露、实际工具回执或资源归属。因此派生汇总必须从事前计划取得全部45/18或9个ID，而不能从幸存result反推；工具子集也应来自冻结题型清单。`strict_passed`、`observed_facts`等是收到的行的诊断计数，必须与complete/passed一起使用，不能在重复/未知输入导致complete=False时冒称通过率。

当前只完成计算契约和负控，尚未证明任何新候选达到41/45或真实PHM门槛。F-01可记录为“实现经永久测试验证，实际验收和commit待补”；现有探索结果、旧后端和旧PHM成绩均不能据此转成新留出通过。
