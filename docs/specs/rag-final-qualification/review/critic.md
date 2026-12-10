# Final Qualification Design — Independent Critic

## Decision

评审对象：`docs/specs/rag-final-qualification/{requirements,design,tasks}.md` 与不含题目的 `validation/protocol-template.json`，包括冻结前已补正的分臂预算字段说明。

当前版本 findings：Critical 0 / High 0 / Medium 0 / Low 0。无未处置阻断，可冻结后执行本轮资格评测；这不是默认启用批准。此次是既有组合的验收设计与冷路径执行适配复核，未修改生产算法。

## Key Review

- **praise**：将 P0 明确定义为当前仓库默认模型与默认策略，而非声称它等于未知线上服务配置；U1 对两种模式使用同一完整组合，能覆盖共享 typed retrieval 对 Thinking 的影响。相对默认配置评价产品收益有明确目的；在揭题前改立未来决策协议、保留旧 9F/504 等原 FAIL/None，且不以历史异题分位数认证本轮，不构成按本轮结果挑基线。旧较快实验臂仍应按设计报告成本取舍，不能宣称 U1 全面支配它们。
- `scripts/control_call_options.py` 的全部 19 项均在模板 common 中明确，U1 的全部启用项均有实际映射。其余 5 项由 `scripts/acceptance_runtime.py` 和 `scripts/run_acceptance.py:214` 的实验环境块按模板值设置。`core/retrieval/planner.py:143` 的 typed comparison 是共享行为，当前两模式完整 U1 正在验证这项组合差异；agent/rewrite 的思考未被 CONTROL 开关覆盖。
- `tests/integration/run_thinking_qa_probe.py:41` 使用合并后的 common/arm 策略；P0/U1 不命中旧实验的冻结提示替换。按设计组装两份协议时，分别提供 `configuration.mode` 与六项 `schedule.sequence`，使用各自输出根，现有 controller 即可执行。模板本身是设计稿，不是直接可运行的含题协议。runner 仅取问题文本发送 API，不发送 manual；缺关键词保留 `None`，不会因 `runner_exit=1` 跳过后续场次。
- 已核实冻结前的预算说明修订：`agent/eval/judge.py:363` 与 `models/llm_models.py:118` 表明 P0 judge 保留 `max_completion_tokens`，U1 judge 才映射 `max_tokens=4096`；其他用途不启用全局兼容。最新模板与设计已准确披露，不将名义相同预算误写成 HTTP 字段完全相同，也不作单因素提速归因。
- 每模式 36 槽/臂、总 144 请求及 12 次预热一致。原始全槽线性分位数、失败保留、缺测阻止完整资格均明确；现有 nearest-rank summary 仅诊断。Fast P50≤0.80、Thinking≤0.75、各自 P95≤1.05 已提前固定，实际调用、总延迟、生成子集及零生成适用率必须同时披露，未报告 usage 继续为 `None`。
- 原 manual 的事实、明确比较、条件/建议/否定与正文引用未放宽；候选实质退步或目标失败阻止对应范围推广。共享非目标问题仍记实际发布、警示与置信度影响，不能混作全链正确。12 题是同一联合面板，重复和跨模式运行不增加独立问题数。留出后另冻混合并发 4、至少三轮，并检查部署运行时与精确组合回滚；共享开关不能机械按模式拆分启用。

## Scope

仅静态读取设计、无题模板与相关执行源码；未运行测试或模型，未读取封存 case/corpus/heldout protocol 或任何组装后的含题协议，未修改源码、协议或 HEAD。本报告不重新裁决旧实验，也不提前宣称本轮质量、性能或默认资格已通过。
