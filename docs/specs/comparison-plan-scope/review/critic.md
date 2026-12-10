# Critic Review — Comparison Plan Scope

**Review target**: `docs/specs/comparison-plan-scope/{requirements,design,tasks}.md`  
**Review mode**: 完整 critic（Retrieval planner 热路径；不改变安全基线或降级策略）  
**Review date**: 2026-11-06  
**Scope**: 独立设计评审；读取根规范、critic 模板、相关降级契约、现有资格 helper 和对应 golden/测试代码；未读取另一份 review，未编码、运行模型或执行测试。

## Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- 结论：可进入编码。此结论仅为设计准入，尚不代表实现正确或测试通过。

## Findings

无新增设计缺陷。本次目标是切断“局部比较解析结果覆盖完整问题”的已复现机制，不能把基线共同的保修条款漏召回、错误 facet 划分或生成零值错误转成本修复的必达目标。

## Evidence and Invariant Review

| Check | Evidence and assessment |
|-------|-------------------------|
| 目标机制闭合 | `design.md:7` 将完整问题检查放到写入 typed facets 之前，否定结果把 typed 置空并保留原 facets/query_type。对应现有 `core/retrieval/planner.py:151` 的无条件接管点，能够阻止 ih2_07 的保修义务被两条速度查询覆盖 |
| 回退与原计划等价 | `requirements.md:6`、`design.md:12` 明确未覆盖问题与 typed 关闭时原计划相同，涵盖 query_type、facets、预算；不裁尾句重新解析。该契约比只检查“还剩几个 facets”充分，也不要求原计划本来就能答对 |
| 已有正确行为保留 | `design.md:9` 限定三种纯表达尾句。它们分别来自 `tests/fixtures/typed_comparisons.json:3`、43、51；既有单位和同静压边界保留。扩充此有限列表用于维持已有 golden，不是新增题型支持 |
| 共享检查的作用点 | 现有 `core/retrieval/comparison_selection.py:75` 的完整问题检查只保护后续相关性/裁剪，不能恢复此前遗漏。设计将同一资格放到 planner 的覆盖动作，并让现有消费者继续复用，避免多个模块对是否完整各自作不同判断 |
| 预算与成本 | `design.md:15` 明确无新增模型调用或新预算；恢复原检索计划可能多于错误的两次检索，明确计为恢复义务的成本，未伪称提速 |
| None 与失败路径 | `requirements.md:8`、`design.md:12` 保留既有安全降级；`core/AGENTS.md:44` 要求 planner 异常返回 degraded 的 bounded safe plan。正常“不覆盖”与异常“检查不可用”是不同分支，设计均有去向；未将未知变成 0 |
| 状态与并发 | 无 shared_state/messages/persistence 新键；helper 为请求局部纯判断，不新增单例状态、缓存、线程或数据生命周期。无需为本设计引入新的并发或持久化工作项 |
| 测试与隔离 | `design.md:18`、`tasks.md:5` 要求真实中英文回归先红，保留原 golden、定向单元与进程内 API、None/降级验证；固定真实模型实验在另一工作树，本修复不篡改其源码资格或失败结论 |
| 安全与回滚 | `design.md:21` 保留既有发布检查、PII、取消及关闭开关回滚；无新的数据、权限或网络边界，不追加 STRIDE/FMEA 工作项 |

## Implementation Verification Notes

以下是已写入设计的验收含义，不是新增功能或门槛：

- **praise (non-blocking)**：设计以“与 typed 关闭时原计划等价”为拒绝接管的判据，正确地把本修复与旧召回是否成功分开。可以复用 `tests/unit/test_typed_comparison.py:41` 的完整 plan 等价断言；保持其它开关、final_k 和 channel_health 相同，同时检查原始问题未被截断。
- **praise (non-blocking)**：纯表达尾句有现存 fixture 依据，而额外事实问题不被当成表达要求。保留 `test_typed_comparison_golden_and_budget` 及已有比较证据边界回归；共享 helper 的原 selection/相关性复用测试也属于直接关联检查。
- API 用例必须经过实际调用共享 workflow/planner 的请求路径，观察原问题和发出的检索计划。`core/AGENTS.md:31` 已说明低层 `POST /api/retrieval` 直接调用 HybridRetriever；只调用该端点不能证明 planner 修复。无需以模型模拟“完整正确答案”替代计划断言。
- 按原设计分别确认正常“不覆盖”的原计划等价，以及资格检查异常的 degraded 安全计划；保留现有无评分/证据缺失的 None 与回退断言。最终执行结果和红绿证据由实现阶段归档，本评审不预先记为已通过。

## Scope Limits

修复后 ih2_07 仍可能与基线一样漏召回 QZ-14；这不证明目标机制未修复。反之，仅恢复两个以外的 facets 也不足以证明修复，必须满足完整原计划等价。该提交不能据此启用整组候选或重判 v2，生成配置的新增实质错误继续独立处理。
