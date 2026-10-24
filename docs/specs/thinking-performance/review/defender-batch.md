# Defender Implementation Review — Batched Grounding

**Date:** 2026-10-24
**Scope:** `agent/eval/judge.py`、`agent/guardrails/grounding_guardrail.py`、批量单元/进程内 E2E、32 条控制声明、`scripts/run_grounding_ab.py` 与 `scripts/ollama_profile.py`。只读业务源码、测试和已有日志；没有运行测试、模型、服务或索引操作。

## Decision

批量热路径的实现可以作为默认关闭的实验继续推进。完整声明分母、16 条核验上限、最多两路并发、现有模型预算和取消传播均得到保留。真实效果尚未完成，不能据当前单元绿灯启用 B=4。

独立读完控制文本和实验程序后，与 critic 交叉确认两项最小测量修订：F-TP-B01 必须在声明级真实实验前打破固定真假位置；F-TP-B02 应均衡现有三个配置的执行位置。两项均可复用现有 32 条声明和请求数量，不扩实验范围。

## Decision Table

| Finding | Severity | Decision | Evidence and Scope |
|---|---|---|---|
| F-TP-B01 | High | accepted | `tests/fixtures/grounding_public_controls.json:9` 起八组均为 true/false/true/false；`scripts/run_grounding_ab.py:61` 保留其顺序，`agent/eval/judge.py:604` 示例又给出 id0=true/id1=false。无需读取上下文的交替判定就能通过当前全部真值门槛。应冻结并记录同一组声明的置换，各 B 使用同序，平衡真假位置，并固化交替伪 judge 不能过关的回归。 |
| F-TP-B02 | Medium | accepted | `scripts/run_grounding_ab.py:60` 仅正反转 `[1,4,2]`（默认值在 `:133`），所以 B4 永远第二。报告同时承认 provider cache 共享（`:54`）；这种三配置顺序不能消除位置与配置的混杂。轮换现有配置即可改善，不增模型请求。 |

### F-TP-B01: Five-step Decision

1. **Fact:** 独立读取八段上下文及 32 条声明，标签分布为 16 supported、8 contradicted、8 not_mentioned；每组位置完全相同。文本与冻结 bundle 对应来源一致，八组均来自 development，没有占用留出集。
2. **Reachability:** B2 每个小批的正确答案恰好是示例的 true/false，B4 为 true/false/true/false。固定交替输出即可得到零 false support、零 false reject、零 unknown；此反例直接命中真实质量门槛，不是假设性线上攻击。
3. **Cost versus impact:** 无须增加模型或语料，冻结置换和一个伪 judge 回归即可避免错误启用依据，成本低。
4. **Scope:** 属于本轮批量算法效果验证；符合 AGENTS §0.1 性能收益与质量共同验证的主线。
5. **Alternative:** 只报告“与 B1 相同”或覆盖率 100% 都不能替代真值验证。保留现有真值、改变位置即可等价保留实验目的；未要求扩大人工业务盲测。

### F-TP-B02: Five-step Decision

事实由固定正反次序直接成立；B4 恒处中间可达。已有 provider 缓存/预热限制意味着位置可能影响耗时，但尚无证据宣称已产生多少毫秒偏差。轮换/平衡现有配置是低成本、范围内改进。若不修，结论必须限定为该固定执行顺序，不能用它独立证明满足 15% 延迟门槛；优先接受最小轮换方案。

## Supported Implementation Choices

- **Calls and coverage:** `grounding_guardrail.py:99` 先截取最多 16 条再分批；`:142`–`:161` 始终用完整候选数作 total，未核验项成为 unknown。B=4 的正常模型调用数从 N 降至 ceil(N/4)，不是通过删除候选换速度。19 条回归保留 total=19、judged=16、unknown=3（`tests/unit/test_batched_grounding.py:68`）。
- **ID and unknown:** `judge.py:608`–`:627` 预分配等长结果，按整数 ID 放回；乱序、缺失、重复、非法类型不会挤占相邻声明。重复 ID 最终保持 None。未逐条重试是 REQ-006 允许的有界取舍：可以减少异常额外调用，但真实 unknown 不增加的门槛仍必须满足。
- **Budget and cancellation:** 新入口仍走 `_ask/_aask`（`judge.py:629`–`:646`），底层沿用 `work.run/await_run("judge")`（`:412`、`:446`）。一次批调用计一次实际模型操作，命中缓存不冒充一次模型调用。并发 semaphore 仍最多 2（`grounding_guardrail.py:193`）；CancelledError 不会被 except Exception 变成未知，gather 外层会传播取消。永久回归覆盖 budget=1、缓存、拒绝启动及两路在途取消（`test_batched_grounding.py:45`、`:91`）。
- **Compatibility and rollback:** `grounding_guardrail.py:94`–`:97` 默认 1，只接受 1/2/4；单条批次走原 entail，批量 prompt 与逐条 cache key 分离。默认值没有提前改成 4。开关在 guardrail 构造时读取，回滚属于启动配置，不应宣称运行中动态刷新。
- **Published receipt:** `tests/e2e/test_answer_publication_api.py:543` 覆盖 JSON/SSE 的完整与缺失 ID 回执，检查 total/judged/unknown/degraded、一次 judge 调用及保存的最终历史。此处假模型证明协议与发布契约，不证明真实 NLI 正确率。
- **Control content:** 32 条声明均能从引用文本人工直接核对，包含中英文、数值矛盾和未提及事实；这是小型算法控制集，不是人为构造“真实业务标注”。需报告 32 个唯一声明及重复测量数，不把两轮重复当作 64 个独立真值样本。

## Measurement Interpretation

`run_grounding_ab.py:77`–`:96` 将预测与显式 truth 比较，并保留 false support、false reject、unknown、完整 assessment、预算和操作墙钟；这些指标能支持预先声明的条件判断，不能由调用数下降单独替代质量门槛。全部 unknown 的快速返回即使延迟很低也不得通过。

每次测量创建新 judge cache、关闭应用模型缓存（`:66`–`:67`），但 provider prompt cache 仍共享，不能把这些行称为完全冷缓存。B1 原 prompt 要 rationale（`judge.py:538`），批量只要逐 ID 布尔值（`:602`–`:604`）；实测速度应称“批量判定协议整体收益”，不能把全部收益定量归因于少 prefill/少往返，除非另有直接分项证据。本轮无需为归因再扩大实验。

原生 replay 是有价值的局部定位工具。`ollama_profile.py:99`–`:109` 明确只取各操作类型首个输入、不是线上完整请求；`:67`–`:89` 对缺失 timing/cache 保持 None，residual 没有包装为精确队列等待。所覆盖的文本、工具和参数转换与 [Ollama v0.24.0 的官方转换实现](https://github.com/ollama/ollama/blob/v0.24.0/openai/openai.go#L443)相符；这不是多模态或未来版本的通用兼容承诺。生产请求的瓶颈比例仍应以原请求 spans 与端到端时间为依据，代表性 replay 只辅助解释。

## Evidence Status

已读取 `validation/batch-red.log`（8 failed；尾部含未关闭 SQLite 的早期夹具警告）、`batch-green.log`（33 passed）、`batch-e2e-green.log`（4 passed / 50 deselected）、`native-profile-green.log`（2 passed）。`native-profile-red.log` 是缺模块导致的 collection error，不冒称为行为断言红测试。

本轮未运行以上测试。正式批量 A/B、开发集端到端、策略锁定后的留出集效果仍 pending。F-TP-B01/B02 修订与验证前不接受实验启用；完成后也只能进入真实测量，不能预告算法质量或延迟收益。无新增范围外事项。

## Limited Re-review — B01/B02 Implemented

2026-10-24：独立复读当前源码、永久回归和 critic 正式报告 `review/critic-batch.md:15`–`:39`，接受两项修复。此前“修订待完成”的结论由本节替代；没有剩余已知实施 Critical/High 阻断，可以进入已批准的真实测量，不能提前改变默认值。

`scripts/run_grounding_ab.py:17`–`:21` 冻结四种声明排列，原文与标签均未改变；全部 B 对同一 case 使用同序，并在 `:109` 保存 claim_order。8 组的每个位置均为 4 真/4 假，B2 既有混合标签也有 TT/FF。永久回归 `tests/unit/test_grounding_ab_controls.py:8` 使固定交替输出产生 8 false support 和 8 false reject，切断 F-TP-B01 的具体假通过路径。

`run_grounding_ab.py:32`–`:35` 使用三种轮换及反序，并将实际顺序存于 `:110`；8 case × 2 轮下每种 B 出现在各位置 5 或 6 次。`test_grounding_ab_controls.py:29` 检查全部位置和计数差，修复 F-TP-B02，无新增模型请求。

已读取 `validation/batch-controls-red-replay.log` 的 1 failed、`batch-controls-green.log` 的中间版 1 failed/1 passed，以及最终 `batch-controls-green-v2.log` 的 2 passed。没有自行重跑。两项为 implementation/verification accepted，提交归档仍由主代理处理；32 条真值样本的真实预测、开发/留出效果与启用门槛继续 pending。
