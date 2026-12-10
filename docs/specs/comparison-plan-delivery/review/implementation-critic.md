# Implementation Critic — Comparison Plan Delivery

**Date**: 2026-10-29  
**Mode**: 完整 critic，生成热路径、不变量及测试证据审查。  
**Scope**: `core/retrieval/comparison_plan.py`、`core/fast_mode.py` 三入口接入、控制开关、单元/E2E/golden，以及现有 numeric/evidence/预算/发布契约。只读业务文件；未运行模型、测试或业务 helper，未改 HEAD。

## Verdict

- 新增 Critical: 0；High: 0；Medium: 0；Low: 0。
- 现有 F-01/F-02 的设计替代均已落实，定向证据支持其实现；提交与最终验证四列补齐前不冒称 `closed`。
- **没有发现新的实现阻断。** 全矩阵尚未完成，已读到中途失败标记，不能以定向通过替代提交/真实计时前的矩阵要求。主线完成诊断、必要修复及最终矩阵后，才可冻结原 36 槽实验；真实质量、性能和默认启用资格仍未授予。

## Findings

无新增 finding。

## Implementation Assessment

`praise (non-blocking)`：新分支真正持有并渲染完整答案，成功路径在 `get_llm` 之前返回。数值、换算来源和关系不再依赖模型服从提示，也没有另附可能矛盾的自由模型解释。

| Boundary | Independent assessment |
|---|---|
| Whole question | 中英文语法使用 `fullmatch`，单位必须恰好在一个位置提供，属性局限于已批准风量词组。额外属性、保修、否定请求、输出语言或未支持单位不由计划接管；复用 numeric 的结果还须与完整语法捕获的两个主体一致。没有按测试实体或文件名分支。 |
| Whole relevant record | 所有含请求主体的保留正文必须整文匹配，且两个主体各一份。重复、同文多主体、额外条件/版本/否定、第三相关记录均不能选取有利片段继续。没有主体的资料不提供计划事实，原 workflow/coverage 仍先执行。 |
| Numbers and sources | 新记录逐项绑定 numeric 的原值、原单位及原序号，转换和关系复用原 Decimal 实现；保留完整原始正文。零、负值、相等和反向转换正常处理，不精确转换返回无计划。反序证据只改变实际引用编号，不改变实体归属。 |
| Conditions and unknowns | 同静压追问必须双方都有压力；记录声称本压力缺测时拒绝计划。不同静压只交付记录数值关系并明确不能判断同压大小；相同静压也不扩大为其它工况相同或整体性能。缺测原句随对应来源保留，未提供值不变为零。 |
| Delivery and calls | 三函数同用 `_planned_result`，成功后不获取模型、不进入生成计数；失败/不适用返回 `None`，直接继续既有单次生成链。JSON/SSE 走同一受检正文，stream 不先发未经检查的计划草稿。`generation_time_ms` 是本地构造与检查时间，不能当模型延迟。 |
| Cancellation and checks | 开始与原 finalize 检查预算；`BudgetExceeded` 使用原安全正文而非继续 LLM，`CancelledError` 不被 `Exception` 吞掉。仍调用原 finalize/PII，检查异常安全降级；grounding 保留 `raw_score=None`、`judged=0`、`degraded=True`。没有新增共享计划缓存或状态键。 |
| Default and rollback | 新 flag 缺省/示例均为 false；旧 helper、旧 prompt 和旧生成链未改。关闭 flag 即跳过新分支。 |

## Prior High Findings

| ID | Implementation evidence | Verification and status |
|---|---|---|
| F-01 | `_planned_result` 仅检查 `general`、空 `section_template` 和完整内置 prompts 相等，未再比较整份 profile，也不读取 active 文件自比。原拒答/路由终态与最终免责声明检查保持。 | `test_loaded_general_and_custom_profile` 实际加载仓库 general 后可计划，修改生成 prompt 后无计划；定向绿。实现符合替代，提交及闭环记录待主线补齐。 |
| F-02 | 准备前原 documents 与 kept 数量及逐项完整 `page_content` 必须相等，之后事实仍只从 kept 建立。正文变化/丢块/重排不能利用被裁掉信息授权计划；未改变通用 evidence 模块。 | `test_preparation_cannot_hide_condition_tail` 真实经过 prepare，将版本限定置于 4000 字符之后；确认限定被裁掉而新分支无计划，并覆盖丢块和反序资格。纯 builder 另拒绝带未消费限定的完整原文。实现符合替代，提交及闭环记录待主线补齐。 |

## Validation Evidence

证据目录：`data/eval/readiness-recovery-20261025/comparison-plan-local/`。

- `red.log`：24 failed / 5 passed；含五实际入口新 flag 开启时原实现仍访问模型的失败，关闭分支正控通过。
- `green-first.log`：29 passed；`green.log`：相关 197 passed / 1 warning，5.23 秒。
- `ruff.log`：5 文件 check/format 均通过。
- 已完整审读新增 unit、E2E 与中英 golden。五入口使用真实 ChatOpenAI adapter 加 MockTransport，分别核对开启时 0 次模型获取/HTTP、关闭时 1 次；还核对引用、转换性质、关系、受检正文与持久化、缺测收据。单元覆盖预算/检查异常、PII、取消及两个交错请求无计划串扰。
- `full-matrix.log` 本次读取仍运行中，约 19% 处出现失败标记；本报告不推断失败原因或最终状态，不重复执行矩阵。

独立 defender 的初步交叉结论同为无新增 finding。当前允许继续完成原验证与冻结准备；不以 mock 的确定性结果替代 36 槽全题质量和全 18 槽受检正文成本门槛。

## Final Local Validation Follow-up

2026-10-29 只读核对已完成的两份日志，补充此前运行中状态：

- `full-matrix.log` 原始结果为 **7 failed / 2511 passed / 6 skipped / 3 warnings，346.25 秒**。七个失败全在 `tests/unit/test_ci_dependency_routing.py`；每个 traceback 均为子进程启动 `uv` 时的 `FileNotFoundError: [Errno 2] No such file or directory: 'uv'`，不是 ComparisonPlan 断言失败。
- 主线仅恢复子进程可见的规范 PATH，未修改业务或测试；`dependency-path-recheck.log` 记录受影响整个测试文件 **16 passed，7.32 秒**，覆盖原七项失败。
- 该证据组合关闭此次本地验证缺口；保留原矩阵与定向复查的不同运行，不将其改写为“单次全矩阵全绿”，也不把重复通过的九项再次计入独立覆盖数。

**更新裁决**：无剩余实现或本地验证阻断，可提交当前源代码/永久回归、补齐 F-01/F-02 的提交与验证四列后，冻结执行原 36 槽真实对照。当前仍只授实验资格；候选全 18 槽完整质量、不退步和全部受检正文成本门槛继续适用。未由本 reviewer 重跑任何测试或模型。
