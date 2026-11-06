# Code Critic — Supported Selection

**Date**: 2026-11-06  
**Scope**: `comparison_selection.py`、共享 workflow 四处接入、对应单元/12 个已暴露题选择 golden、Fast JSON/SSE E2E；独立只读评审，未运行模型、测试或业务函数。

## Decision

新增 Critical/High/Medium/Low **均为 0**，未发现阻断本实现的实质问题。实现与已修订生产设计一致，可进入既定最终矩阵及新冻结真实 API 验证；尚不取得默认资格。

F-CSS-01 的代码修复和直接回归已确认，状态可更新为 `verified-by-test-test_original_metadata_conflict_is_preserved`。修复 commit 尚待执行方填写，不能提前记为 closed。

## Evidence

- `core/retrieval/comparison_selection.py:70–81`：开关缺省 false 时直接返回；要求原题 typed 解析与当前 plan 一致，并通过整题受限语法；原集合的 `structured_version_conflict` 在任何筛选之前执行。无名称但同 family/适用范围/authority 的 active 不同 revision 不会被裁掉。
- `comparison_selection.py:19–65,82–112`：英文所有逗号尾句逐项完整匹配，中文整题匹配；额外义务及无法表示的单位字段回原集合。相关性未知/非有限、缺完整属性支持、明确跨源依赖或异常均回原，None 不填 0。覆盖后保留全部含目标字面名称的输入文档，包括低但已知分数的部分字段/冲突/缺测记录；顺序、原 Document 和 metadata 不改写。保留的是实际传入集合，不宣称恢复此前未召回资料。
- `core/retrieval/workflow.py:232,248,324,339`：同步/异步的初轮与纠正轮均在 authority 后、evaluate 前使用同一 helper；纠正轮传当前 retry plan。未新增模型、检索、API、持久化或 shared_state 写入，也未改变原调用预算。
- `tests/unit/test_comparison_supported_selection.py:75–90` 直接断言 F-CSS-01 的完整证据集合、conflict 和禁止生成；其余测试覆盖同步/异步两轮、关闭/未知/异常、额外义务、来源依赖、部分字段及缺测。12 题 golden 对额外西语/保修义务保持原集合，保留 cp09 三份冲突资料和 cp11 明确缺测；仅为已暴露选择行为回归。
- `tests/e2e/test_fast_record_answer.py` 的 `multi`/`multi_selected` 经真实进程内 JSON/SSE 入口，核对实际生成 messages、来源数、两次检索和一次生成；grounding raw_score 仍为 None，没有把未执行核验当成成功。

`praise (non-blocking)`：选择以覆盖为前提，随后保留同对象的全部实际记录，避免把优化退化为“每对象取首条”；结构化版本冲突保护复用已有契约，没有新增通用对账层。

## Validation Receipts

只读核对 `data/eval/readiness-integration-20261106/supported-selection-code/`：

| Receipt | Observed result |
|---|---|
| `red.log` | 2 failed / 3 passed；开启选择时的同步、异步输出尚未裁掉补位 |
| `e2e-red.log` | 2 failed；JSON/SSE 实际生成输入仍含第三源 |
| `green-first.log` | 15 passed / 1 warning |
| `green-expanded.log` | 88 passed / 1 warning |

warning 为现有 jieba/pkg_resources 依赖提示。F-CSS-01 回归在旧基线本来通过，不把前述两条功能红测试误称为它的红证据；当前源码 guard 与绿色直接回归共同确认修复。最终完整矩阵和 commit 闭环由执行方继续。

S 的 3/3 只保留为资源竞争下的语义开发线索，不据此宣称完整协议通过或干净性能收益；H/H2 的未产出正文结果不支持恢复 Thinking 默认。真实组合质量、适用率及端到端收益仍由既定新冻结运行裁决。

## Runner Flag and Development Protocol Followup

独立只读复核追加：`scripts/control_call_options.py` 仅新增 `supported_comparison_selection` 到独立环境开关的映射；既有 CLI 注册、`options_for_entry` 与环境组装均遍历该映射，能将协议配置传到实际应用进程。默认仍 false，未联动其他开关。对应单元用例明确断言仅目标开关为 true；已读 `flag-red.log` 的缺键 1 failed 和 `flag-green.log` 的 5 passed。本轮未重跑测试或 Ruff；执行方另报告 6 文件 Ruff 通过。

已核两份 `validation/api-development-{fast,thinking}-v1.json`：与 U3 的有效配置相比，仅增加 selection 开关；两模式配置只在 mode 不同。25 份语料和 12 题完整 case/manual 与已暴露开发协议一致，每模式一轮、串行 12 次，共 24 次实际 QA；各一次独立短原生预热另计。全部原题义务保留，不把旧 ID 中的 unseen 字样当盲测。普通质量失败不压掉另一模式，准备无效才保留缺测 None 并停止该模式；无逐题自动补跑。两模式期间冻结源码/协议，不以历史非配对耗时声称收益或默认资格。新增发现 **0**，可执行既定两模式开发复验。
