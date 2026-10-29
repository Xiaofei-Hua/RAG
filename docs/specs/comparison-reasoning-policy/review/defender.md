# Defender Review — Comparison Reasoning Policy

**Review date**: 2026-10-25
**Review target**: requirements/design/tasks、pilot-protocol-v1、critic 正式报告与既有实际输入/probe。按 defender 五步模板及 core/tests 规范独立核对；未运行模型、pytest 或修改生产代码。

## Verdict

准入两题、三轮、12 计划调用的临时模式诊断。无新增 Critical/High；critic F-01/F-02 两项 Medium 的必要澄清已经写入 design:29–33 和协议，已独立核实。此准入只允许临时 probe/mock 验证和按冻结协议执行，不能启用生产比较路由、默认开关或新留出。

当前 G052 已正确给出 Cedar 0.5→1800 与 Birch 2100、各自100/0 Pa及同静压不可推断，缺失的是独立记录值大小结论。优先试验同一次生成的推理模式，符合已复现问题；此时直接增加数值提取/计算器并没有更小的已证根因范围。

## Independent Scope and Evidence

- 两个 pilot case 的 query、manual_required、完整 evidence、formatted_context 及原溯源数据逐字段等于 `rag-evidence-led-answer/validation/development-inputs-v3.json`。中文成功同类题作为退步正控、英文失败题作为修复目标，均为已暴露开发数据。
- 已独立核对 [PoT 论文](https://arxiv.org/abs/2211.12588) 与其 [单样本实现](https://github.com/TIGER-AI-Lab/Program-of-Thoughts/blob/main/run_gsm8k_zs.py)：模型先生成程序，再执行计算。这只能说明计算分担思路，不能证明本项目的实体/字段提取或遗漏子问可被现成计算器解决；没有迁移论文收益。
- [固定版本 Qwen3.5 模型卡](https://huggingface.co/Qwen/Qwen3.5-9B/blob/ef3d031a90d340a92d71f83ec17d054e100ce713/README.md)描述两类模式且不正式支持旧软开关；[Ollama 接口文档](https://docs.ollama.com/api/openai-compatibility)列出 reasoning_effort。保留原 `/no_think` 文本、只改变 provider 参数，并观察本机原始 reasoning 是合理的单因素诊断。不能把省略参数本身当作已经开启或提高推理质量的证据。
- 保留当前 T0、旧4096字段、60秒 provider timeout、原SDK retry1及190秒外层限制，避免同时改变预算。这里4096是请求值，旧字段可能被忽略；不声称已有有效输出上限。12 是逻辑调用，重试必须另计物理 HTTP。
- 单次最终正文仍需原输出检查；reasoning 仅观察，不能拿隐藏推理中出现的大小关系填补正文失败。模式、JSON/SSE传输、受检正文均须分别辨认。

## Adjudication Table

| Finding | Severity | Decision | Evidence and repair | Status |
|---------|----------|----------|---------------------|--------|
| F-01 | Medium | accepted | cases.original_payload 实为 CR4 来源记录。新增 actual_e3_payloads 与实际 r1-E3 第16/22行完整载荷一致；design:31 明确二者角色。 | design-defined / runtime verification pending |
| F-02 | Medium | accepted | 留存 None 不等于完整中位对照。design:33 与 protocol.performance_gate 要求每题两臂各3有效受检正文，否则成本不可判。 | design-defined / mock and actual verification pending |

### F-01 Five-step Review

1. **事实**：逐字段匹配原30题输入，确实保留了 CR4 的 original_payload；其中没有最终 E3 的证据先行、比较和语言规则。critic:22–33 成立。
2. **触发**：若临时工具把 original_payload 当待重放的 E3 消息，只有模式改变的自我检查也会通过，但比较的是错误提示基线。现有 probe 的 E3 专属 arm 集合也未包含待加的 E3T，机械添加名称会令 reread/evidence 选项不同。
3. **成本/影响**：复制两份已经保存的实际 E3 wire 并作直接字段比较即可避免归因错误，成本很小。
4. **范围**：design:23 已要求消息一致，仅补准确目标，不新增哈希工程或产品改动。
5. **落实**：已读 protocol.actual_e3_payloads，两项分别逐字等于 `data/eval/readiness-recovery-20261025/evidence-development-v3-r1-E3/model-inputs.jsonl` 第16/22行 payload。protocol.original_payload_role 保留历史角色，design:31 仅允许 E3T 移除 reasoning_effort。接受此修订；临时工具仍须用实际 mock 证明所有其他 wire 字段和提示不变，E3T复用完整E3分支。

### F-02 Five-step Review

1. **事实**：初版保存失败/None并拒绝候选无正文，但未定义同期 E3 基线少一次时的成本可判性，critic:35–46 成立。
2. **触发**：E3某题为两次有效正文加一个None，若只取成功子集，会生成一个看似合法的中位与2倍通过结论。保留失败行本身不阻止此统计错误。
3. **成本/影响**：在现有聚合中检查该题每臂完整3个受检正文即可，无需增加样本或新生产逻辑。
4. **范围**：这是当前诊断继续/拒绝判据，不是新增性能要求。候选任何质量失败仍独立拒绝。
5. **落实**：design:33 和 protocol.performance_gate 已明确不足则不可判、不剔除None、不借旧值补齐。接受；mock需覆盖 `[有效,None,有效]`，且实际失败 elapsed 原样保留。仅完整的每题3对样本才可比较各臂中位，严格超过2倍即拒绝继续此Fast路线。

## Execution and Readiness Limits

临时 probe 尚须适配新 arm、零 native warmup 和全原始响应观察，当前旧脚本不能直接当作本协议已实现。正式模型运行与其他模型/pytest串行；协议既定的失败、取消、未执行全部留槽，未测为None，不能挑最佳尝试。首模型正文与首受检完整正文分开，reasoning不算正文到达。

即使两题6个候选槽全部通过且中位成本不超过2倍，只能支持下一轮请求级路由设计。2倍是拒绝明显昂贵路线的预算，绝不是性能合格线；原60/60、全新12题、504正式、相对同期9F的P50/P95及混合负载/分段独立核验要求均不变。未观测到reasoning则模式原因未知，不能因臂名外推思考收益。

本次仅写本报告。没有修改生产代码、协议、标签、默认或HEAD，也没有运行模型/测试。

## Temporary Probe Verification

随后只读核对主 Agent 的临时实现：E3T 已加入 E3 同一 reread/evidence 分支，仅关闭 FAST_LLM_NO_THINK_ENABLED；协议 warmup_calls=0 跳过 native 请求。新增 mock 实际截获两题两臂 wire，逐字段等于已存 actual_e3_payloads，仅 E3T 删除 reasoning_effort；断言恰两次HTTP、每题1次且无warmup文件。不是只比较 helper 文本。

已读 `paired_mode_cost` 及新增回归：任一臂不是3项或含None，ratio=None/indeterminate；基线中位非正亦不可判；完整数据恰2倍通过诊断预算，2.01倍reject。该函数不授语义资格。

保存日志 `comparison-mode-mock.log` 初版2 failed/11 passed；`comparison-mode-mock-green.log` 13 passed/2.06s；补成本缺失边界后 `comparison-mode-mock-green-final.log` 14 passed/2.05s。F-01/F-02 的本地验证已补齐，允许冻结12槽诊断；此处仍没有任何真实模式收益判断。本人只读取代码和既有日志，没有执行测试/模型或修改临时工具。
