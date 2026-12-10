# Critic Review — Batched Grounding

**Review date**: 2026-10-24
**Review scope**: `agent/eval/judge.py`、`agent/guardrails/grounding_guardrail.py`、批量 protocol/control fixtures、对应单元/JSON/SSE E2E、`scripts/run_grounding_ab.py`、`scripts/ollama_profile.py`
**Review mode**: 完整 critic；核验算法、质量实验、调用预算和取消语义

## Summary

初版发现 Critical 0、High 1、Medium 1。两项均在真实控制实验开始前按最小边界修复；已复读当前实现与归档回归日志，**剩余实施 Critical / High 为 0，可进行已批准的真实实验**。默认仍须保持 `GROUNDING_BATCH_SIZE=1`，本报告不把单元测试通过当作批量模型质量或性能收益通过。

只编辑本评审文档，未启动真实模型、未修改实现或索引、未访问正在运行的 benchmark 目录。

## Findings

### F-TP-B01 — 控制声明的固定真假位置允许无上下文判定器满分

- **id**: F-TP-B01
- **severity**: High。依据 critic §2 的必要算法回归不足；其验证对象为在线 grounding 的判定能力。可用确定性伪 judge 直接证实缺口，不依赖猜测模型行为。
- **label**: issue (blocking, must-fix)
- **location**: 初版 `tests/fixtures/grounding_public_controls.json` 的全部八组声明；初版 `scripts/run_grounding_ab.py:58-78`；`agent/eval/judge.py:602-604`；REQ-005/006。
- **symptom**: 每组四条 gold 均为 `[true, false, true, false]`，B=2 的每个批次均为 `[true, false]`；batch prompt 示例恰好展示 `id=0,true` 与 `id=1,false`。runner 只交换配置先后、不交换声明，因此完全不读取 context 的固定交替判定器也能对全部 32 条满分。
- **impact**: 启用条件无法排除模型按位置或输出示例作答，质量通过不能证明保留了核验能力。
- **root_cause**: 控制数据只平衡真假总量，没有平衡标签位置和 batch 内的真假组合。
- **recommendation**: 在模型实验前固定并记录声明置换，所有配置使用同一 case 的同一排列；保证各位置均有真假，B=2 包含 TT/TF/FT/FF；不改标签、不增语料或模型实验规模。增加固定交替伪 judge 必须失败的回归。
- **verification**: 当前 `ordered_controls` 固定四种排列、每个位置 4 真 4 假；`test_public_controls_defeat_position_only_judge` 断言固定交替预测产生 8 false support 和 8 false reject，B=2 包含四种标签组合。`batch-controls-red-replay.log` 为 1 failed，最终 `batch-controls-green-v2.log` 为 2 passed；真实实验尚待执行。
- **status**: verified-by-test-test_public_controls_defeat_position_only_judge（修复提交待归档）

### F-TP-B02 — 三配置 A/B 顺序让 B=4 永远处于中间位置

- **id**: F-TP-B02
- **severity**: Medium。依据 critic §2 的实验口径/策略定义问题；仅影响离线测量，不改变热路径。
- **label**: suggestion (blocking)
- **location**: 初版 `scripts/run_grounding_ab.py:60`；REQ-004/005。
- **symptom**: 默认配置 `[1,4,2]` 与反序 `[2,4,1]` 交替，B=4 永远第二；报告已明确 provider cache 共享，配置位置不能仅靠反序就称作三配置均衡。
- **impact**: 首次上下文读取与后续复用成本可能偏向固定位置，削弱批处理因果对照。
- **root_cause**: 把两方案 AB/BA 的顺序策略直接用于三个方案。
- **recommendation**: 在现有测量数量内轮换三配置的循环排列及反序，记录实际 `measurement_order`；无需新增请求或干预共享 Ollama 的缓存。
- **verification**: 当前 `batch_order` 使用六种排列并按 case/iteration 排程；`test_all_batch_sizes_rotate_through_measurement_positions` 验证三配置均出现于全部位置且出现次数差不超过 1。`batch-controls-green.log` 实际记录中间版本 1 failed / 1 passed，不能因文件名计绿；最终 `batch-controls-green-v2.log` 为 2 passed。
- **status**: verified-by-test-test_all_batch_sizes_rotate_through_measurement_positions（修复提交待归档）

## Accepted Algorithm and Runtime Contracts

- praise (non-blocking): 批内 ID 使用严格整数，判定使用严格 bool；乱序按 ID 归位，重复/缺失/无效项返回 None，固定长度结果避免把后一个声明的判定错配给前一个。
- praise (non-blocking): 所有声明保留在结果分母，只选择最多 16 条执行；每批最多 4 条，异步最多 2 个在途批次。原始预算继续由 `_ask/_aask` 统一计数，缓存命中不冒充模型调用，耗尽后未知。
- praise (non-blocking): 未对未知项自动补单条属于 REQ-006 明确允许的选择，避免用额外计算掩盖批格式质量。是否可启用仍由真实 unknown 非劣门槛决定。
- praise (non-blocking): 外部取消经 gather 传播并清理在途请求；批量异常只使该批未知。sync/async 采用同一解析语义，默认和无效配置均保持 B=1。
- praise (non-blocking): 当前 `batch-green.log` 为 33 passed；`batch-e2e-green.log` 为 4 passed，覆盖完整/部分判定经 JSON、SSE 与历史发布，部分核验仍记录完整 total/judged/unknown/degraded。以上证据是协议正确性证据，不是模型准确率。
- praise (non-blocking): 32 条 control 为 16 支持、8 矛盾、8 未提及，均从公开开发数据构造并声明 Agent-curated、非人工业务标注；相关原文足以核对标签，未借用留出题调整答案。

## Native Replay and Interpretation

`ollama_profile.py` 在文本、工具调用、输出格式与采样选项上参照 [Ollama v0.24.0 的官方转换实现](https://github.com/ollama/ollama/blob/v0.24.0/openai/openai.go)，纳秒转换为毫秒正确；缺失 timing/cache 字段保留 None，residual 与 client overhead 分开。`native-profile-green.log` 为 2 passed。代表性重放只取每种 operation 的首个输入，适合检查开销构成，不代表请求关键路径或稳定在线分位数。

本地 LangChain 发送字段与 provider 实际接受字段应以该版本真实转换为准；不能为了重放补一个生产路径未生效的 token 限制而声称同条件。本轮不借此混改模型适配器。

## Remaining Experimental Gate

真实控制集需按既定判据报告 false support / false reject / unknown、调用量和耗时；32 个不同声明的重复判定数量不能写成更多独立样本。B=1 仍使用原逐条 prompt 和 rationale，批量使用列表协议且不输出 rationale，因此所得增益应描述为“批量核验协议整体收益”，不能未经额外消融就全部归因于 prefill 或网络往返减少。

只有声明级质量、开发集和锁定后的留出集验收均满足预设条件，才能考虑改变默认值。上述两个修复发生在控制实验之前，未改标签或扩大实验规模；若真实结果不支持假设，保留默认 1 并记录结论即可。
