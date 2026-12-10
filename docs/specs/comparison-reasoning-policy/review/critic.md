# Critic Review — comparison-reasoning-policy

**Review target**: `requirements.md` / `design.md` / `tasks.md` / `validation/pilot-protocol-v1.json`, initial pilot
**Review mode**: 实验设计完整核对；当前仅临时测量工具，不修改生产热路径。按 critic §2 对纯冷路径协议欠定义使用 Medium。
**Review date**: 2026-10-25
**Review scope**: 独立只读设计、原输入/结果和现有 probe 复核；未运行模型、pytest 或修改产品代码。

## Decision

- Critical: 0
- High: 0
- Medium: 2
- Low: 0
- 结论：诊断方向准入，可准备临时 probe 和 mock 回归；F-01/F-02 在首真实调用前补齐。两题实验无论结果如何，均不授生产路由、默认启用、新留出或第 3/4 步资格。

`praise (non-blocking)`：G052 的两个数值、0.5→1800 换算、100/0 Pa、来源和同压不可推断均已正确，遗漏的是独立记录值关系。因此先以同输入单调用比较解码模式，是与实际缺陷相称的诊断。保留中文同类题作为已有成功正控，能观察思考是否破坏原正确回答，不只对失败英文题追求补句。

`praise (non-blocking)`：设计没有把 2 倍阈值当新质量门槛或默认性能标准。它只用于提前拒绝不适合 Fast 的昂贵路线，正式相对同轮 9F 的分位数门槛及 60/60、后续新留出/504 请求保持。

## Findings

### F-01 — 冻结案例中的 original_payload 仍是 CR4，需指定实际 E3 消息基线

- **id**: F-01
- **severity**: Medium；依据 critic §2 Medium(a) 接口/实验契约欠定义。只影响尚未执行的诊断工具，不改应用热路径，故适用冷路径例外。
- **label**: suggestion (blocking)
- **location**: `validation/pilot-protocol-v1.json` 两个 `cases[].original_payload`；`design.md:13,23`；原 `tests/integration/run_answer_contract_probe.py:23–29,47–57,114–115`。
- **symptom**: 两案例确实逐字段等于冻结 development-inputs-v3，但其中 original_payload 来自 `fast-formal-v1-r1-CR4`，human 没有 E3 的 evidence-led、比较和语言规则。若临时 probe 将该字段当作“冻结 E3 消息”并做一致性检查，就会以另一版提示运行模式对照而仍自称通过。当前设计要求 E3 消息一致，却没有在 pilot 中指出准确目标载荷。
- **impact**: 模式效应与提示效应混淆；无法将试验结果归因于当前失败的 E3。仅诊断结果受影响，未发现当前业务实现发生此问题。
- **root_cause**: 上下文溯源 payload 与实际 E3 生成 payload 的角色未在新协议中分开定义。
- **recommendation**: 保留 original_payload 作为历史溯源，新增明确的 E3 冻结 wire 参考或直接复制其有效 payload。已保存的 `data/eval/readiness-recovery-20261025/evidence-development-v3-r1-E3/model-inputs.jsonl` 第 16/22 行分别对应中/英文题，均含实际 E3 基底和比较指令。首调用前用这两份作为 message/wire 基线；E3T 仅省略 reasoning_effort，禁止因新 arm 名未加入 E/R 分支而关闭其他提示。
- **verification**: mock 捕获两臂完整序列化请求；messages、model、temperature、stream、旧 budget 字段逐项等于该真实 E3 参考，仅 E3 的 reasoning_effort=none 与 E3T 无此字段不同。把 CR4 original_payload 误作目标、或使 E3T 漏 E/R 的负控应失败。该检查是当前模式归因所必需，不新增哈希门槛。
- **status**: verified-by-test-test_comparison_mode_probe_preserves_actual_e3_wire；协议已补实际 E3 完整载荷并经 mock 验证，详见末尾。

### F-02 — 同期基线缺正文时，成本中位比值的可判性尚未明确

- **id**: F-02
- **severity**: Medium；依据 critic §2 Medium(a/b) 冷路径验收定义缺失。当前仅决定是否继续诊断，不直接改变生产性能门槛。
- **label**: suggestion (blocking)
- **location**: `design.md:15–17`；`requirements.md:9–10`；`validation/pilot-protocol-v1.json`。
- **symptom**: 设计明确 E3T 任一质量/正文失败拒绝，也要求保留 None；但没有规定 E3 基线某题的 3 次中有超时、空正文或未执行时，是否可剔除 None 用剩余成功值计算中位，并以不超过 2 倍推动后续路由。如果这样做，留了失败行仍会把不完整基线当成有效成本对照。
- **impact**: 成本结论可能只基于成功子集，遗漏长尾失败或缺失轮次；不能据此判断思考路线可接受。未测值不得当 0，也不能以旧 E3 值补本轮分母。
- **root_cause**: 原始留槽政策已定义，但继续路线所需的基线有效样本数未定义。
- **recommendation**: 首调用前明确：每题两臂各有 3 个完整可用的受检正文时才可计算该题正式中位比值；不足则成本不可判、不据此推进。E3T 任一质量/覆盖/正文失败仍独立拒绝，所有已发生失败 elapsed 原样保留，仅已观测成功分位数可单列诊断，不能充当 2 倍门槛结果。
- **verification**: 用本地 mock 槽位构造 E3 的 `[有效,None,有效]` 与 E3T 三个有效值，断言比值/门槛结果为不可判而非 pass；None 不转 0、不跨旧运行补值。完整三对样本则按同题各臂中位数比较，严格 `>2` 拒绝，与文档一致。
- **status**: verified-by-test-test_mode_cost_requires_complete_same_run_observations；完整分母及严格 >2 边界已落盘并经 mock 验证，详见末尾。

## Mode, Cost and Failure Review

[Qwen3.5-9B 官方模型卡](https://huggingface.co/Qwen/Qwen3.5-9B/blob/ef3d031a90d340a92d71f83ec17d054e100ce713/README.md)支持两种模式，并说明旧软开关不受正式支持；[Ollama 兼容文档](https://docs.ollama.com/api/openai-compatibility)列出 reasoning_effort 对 thinking 的控制。它们不替代当前本机 wire 与原始响应观测。设计保留原 `/no_think` 文本、只比较 provider 参数，并要求观察 reasoning 是合理的；未见 reasoning 时不能因 arm 名 E3T 宣称已验证思考机制。不得把 reasoning 内容用于弥补正文遗漏或发布给用户。

三轮 AB/BA/AB、每臂两题、共 12 计划生成与 0 额外预热成立。两案例的 query/manual/evidence/formatted_context 与冻结 v3 输入逐字段一致，均为已暴露数据，不是新留出。SDK retry=1 是原策略；一次逻辑生成不等于永远一次物理 HTTP，所有实际重试必须另计，不能择优取回答或改写尝试数。

已检查现有 probe：当前仍无 E3T arm，并始终执行 native warmup。新设计明确要求只改临时工具，故实施必须显式覆盖 arm 选择、关闭本阶段 warmup、错误/未执行分离和完整原响应采集；不能把当前脚本未经适配当已满足本协议。此前响应观察器不修改原字节的边界继续适用，不增加 token 请求或 stream_options。首模型正文与首受检完整正文须分别记录，思考字段不计正文到达。

190 秒逻辑限制、60 秒 provider timeout、原旧 4096 字段及已知被忽略的限制均显式保留，避免同时改变预算和推理模式。其成本结论只覆盖本次两题的实际观测；没有证据时不外推吞吐、混合负载或全部比较题收益。

## Readiness Boundary

两个问题全部恢复且成本可判、未超诊断预算，最多支持进一步设计请求级模式选择。生产缓存、三个 Fast 入口、未知/异常回退、非比较逐字不变均须另补设计及独立评审后实现。当前新规格不授权隐式启用路由，也不授权在正文后补关系或执行模型生成的计算代码。


## Pre-call Clarification and Probe Verification

已复读 design:31/33 及冻结协议新增 `actual_e3_payloads`、`original_payload_role`、`performance_gate`：两个实际 E3 payload 均与保存的 v3 r1-E3 第16/22条请求逐字段相同；CR4 original_payload 明确仅供上下文溯源。只有同题两臂各3个有效受检正文才可判成本，不能删除 None 或补入旧运行。

只读核对临时 `run_answer_contract_probe.py`：E3T 保留 E/R 分支，只关闭 FAST_LLM_NO_THINK_ENABLED；warmup_calls=0 跳过 native 请求。`test_comparison_mode_probe_preserves_actual_e3_wire` 通过完整 mock HTTP 请求比较冻结载荷，仅 E3T 省略 reasoning_effort，且两条生成/无 warmup。`paired_mode_cost` 与永久前的临时验证覆盖 None→不可判、比值2不拒绝、2.01拒绝。

保存的初次 `comparison-mode-mock.log` 为2 failed/11 passed（实际消息不一致被检查捕获），最终 `comparison-mode-mock-green-final.log` 为14 passed/2.05s，两个结果均保留；未把首次失败抹去，critic 未自行执行测试。F-01/F-02 均已落实，无剩余设计阻断。运行中的12槽仍须完整结束后独立审质量、模式与成本，不依据首题或部分结果提前裁决，不改冻结代码/HEAD。
