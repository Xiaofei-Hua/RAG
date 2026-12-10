# Implementation Critic — deep-generation-no-think

**Date**: 2026-10-29  
**Scope**: 新 `validation/protocol-v1.json`、临时 `run_decoding_root_probe.py` 的候选参数分支、新四个实际 HTTP 回归及原探针完整行为。  
**Mode**: 冷路径实验实施审查；未执行测试、模型或业务 helper，未修改生产及 HEAD。

## Verdict

- 新增 Critical: 0；High: 0；Medium: 0；Low: 0。
- **可冻结并执行设计内的 12 槽诊断和 6 次原预热。** 当前只授实验资格，不授质量、生产策略、默认或第 3/4 步资格。生产 ComparisonPlan 的矩阵状态与此独立诊断分开；计时仍不得与其它模型或测试并行。

## Findings

无新增 finding。

## Protocol and Implementation Evidence

`praise (non-blocking)`：临时 adapter 仅在 `arm == N` 时将冻结 `candidate_overrides` 写入原 payload 的深拷贝；旧 A 不变，旧 S 仍只改温度。没有动提示、采样温度、预算映射、重试或模型调用层。

独立静态逐对象比较确认：两题 `actual_payload`、完整 `original_case`（含人工判据）和 provenance 与旧 24 协议的前两题相等；两份 override 均恰为 `reasoning_effort=none`。原温度为 0 且不存在高优先级 `reasoning` 对象，因此本地 adapter 的 `none → Think=false` 路径生效。原 16 token 预热、运行时、namespace、endpoint、60 秒和单次尝试保持相同。新 JSON 无重复键，schedule 为 A/N、N/A、A/N，每场仅这两个 ID，共 12 槽和 6 预热。

完整复读 probe：实际请求仍由 `asyncio.wait_for` 包住整个 HTTP 生命周期，UTF-8 增量解码保留分片正文，隐藏推理与首正文分开；只有 HTTP 200、DONE、唯一 stop 且非空正文才标正常完成。超时保留部分观测而不重试，未执行/无正文继续 `None`。每场预热失败保留该场全部计划槽，controller 串行启动六个新进程；未增加请求。

冻结门槛符合设计：N 全部 6 槽完整质量与逐题不退步是前置。A 有缺测时不从成功子集计算全组分位；同题 N 三次全质完成对 A 至少一次未完成，只授有限完成率收益。双方全 6 首正文可用时，线性 P50/P95 比值仍为 0.8/1.05。raw 首正文不冒充受检应用正文，新增无据事实或特殊 token 不能通过人工全篇审计。

## Local Validation

证据目录：`data/eval/readiness-recovery-20261025/deep-generation-probe-local/`。

- `red.log` 的四失败由测试 SSE 换行转义错误造成，不能用作候选机制红证据；原日志已保留。
- `red-valid.log`：修正测试自身后，旧实现 A 两项通过、N 两项因缺少实际请求字段失败（2 failed / 2 passed）。这是有效的单因素红证据。
- `green.log`：47 passed / 1 warning，4.21 秒，包含新四项、旧温度及观察器回归。
- 新四项通过 MockTransport 读取真正 `request.content`，比较完整 payload，核对 frozen 输入未变及仅两个 ID 的 12 槽 schedule。
- `ruff.log`：两临时文件 check/format 通过。

无需为这两行冷路径扩展重复生产全矩阵或增加真实预检。执行后仍须完整保留 12 槽原始响应，并独立审核全部事实、额外表述、完成状态和时延，不能由本地通过推断关闭思考会改善真实结果。
