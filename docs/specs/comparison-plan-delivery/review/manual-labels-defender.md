# Defender Review — Manual-only Evaluation Adapter

日期：2026-11-06。评审对象：`docs/specs/comparison-plan-delivery/requirements.md` REQ-006、`design.md:66–74`、`tasks.md:13–17`。

## Decision

可进入所述最小实现与定向验证；独立审查没有 Critical/High 或其他阻断发现。缺少可选 keywords 的普通样本返回 None，不改变在线 RAG，也不将缺标签当质量通过。不扩展其他字段处理，不重写评测器。

## Source Evidence

`quality()` 在成功、未降级、非 unanswerable 的普通样本上直接访问 `case["keywords"]`（`scripts/run_acceptance.py:70–105`）。缺键会触发 KeyError。其调用发生在实际 API samples 已收集、但 pass 尚未落盘之间（273–307 行），异常会进入整场未测占位处理（315–327 行）；这是已复现的记录保存缺陷。

在原失败/降级/unanswerable 分支之后、原普通关键词检查之前增加键存在性判断并返回 None，即可切断该路径。带标签及原拒答诊断保持，不能给留出题补 `keywords=[]` 来利用 `all([])` 获得自动通过。

现有 `summarize_samples`（`scripts/acceptance_support.py:26–52`）接受 None，保留实际成功和时延，unknown 增加，质量可判定分母不增加。原始回答仍由 `asdict(sample)` 写入报告。旧 `quality_pass`/runner_exit 继续只是自动诊断，不能取代完整 manual 判断。

## Verification Boundary

合成普通成功样本应先复现 KeyError，修复后断言 quality=None，并核对 unknown、保留的回答/时延；既有带标签真/假、失败/降级及 unanswerable 回归继续通过。复用相关进程内 JSON/SSE E2E 与 Ruff 即可，不重复完整 2587 矩阵，不新增模型调用。

本审查未编码、未跑测试或模型、未读独立封存题；实现验证尚待实施。此准备工作与已完成控制实验分开归档，不改变其源码、协议或结果。后续工具版本和完整留出协议仍须在揭题前另冻。

## Critic Adjudication

已读取 `manual-labels-critic.md`：正式 findings 为 0，与独立源码核验一致，没有待逐条裁决的发现或未决阻断。可以按已写明的最小范围实施；实现后的验证结果另行归档。

## Implementation Review

已独立核对实际 diff：`scripts/run_acceptance.py` 仅在原失败/降级/unanswerable 分支之后新增两行缺 keywords 返回 None，与设计一致，原带标签路径未改。`tests/unit/test_acceptance_contracts.py` 的合成回归核对 None、unknown、未计自动通过及实际回答/时延保留；`manual-labels-validation/red.log` 明确记录原 `case["keywords"]` 的 KeyError。新增 findings 为 0。

本复核未运行测试或模型、未读取封存题。定向单元、进程内 JSON/SSE E2E 与 Ruff 的最终执行结果由实施任务另行归档；不以静态复核冒称这些检查已通过。
