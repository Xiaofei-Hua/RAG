# Implementation Critic — Grounding Contract Only

**对象**：`tests/integration/run_contract_only_probe.py`、`test_contract_only_probe.py`，及既有 group_result/LLMJudge 调用边界。  
**模式/日期**：独立冷路径 critic / 2026-11-06。

## Summary

Critical 0；High 0；Medium 0；Low 0。**无新增实施阻断，可冻结执行既定 16 逻辑槽。** 未运行模型或测试，未改实现、协议或产品默认，未读本轮其他实施评审。

## Findings

无。

## Verification

- **praise (non-blocking)**：experiment_environment 使用原隔离环境、common_policy、T0，只按 scene 切换 single_contract。worker 明确核对仅 K1 single 开启、no-think/batch/compat 关闭、4096 请求字段、timeout60/retry1；没有调用旧 all-on worker 或旧 P1 提示覆盖。
- 两个新参数化测试通过实际 LLMJudge 和 MockTransport 观察序列化请求：K0 的引导句 payload 逐字段等于本轮原实际收据；两臂均无 reasoning_effort/max_tokens，保留 max_completion_tokens=4096，只有 K1 加 response_format。代码继续使用现行 profile，不新增提示措辞；这不表示 4096 已成为服务端有效输出上限。
- 四组按冻结原序串行调用既有 group_result(...,1)，保留完整 claim/context。生产 aentail_many 的单项分支委托 aentail；每组仅一个逻辑调用及原 180 秒预算。标签/origin 不传入模型；None 保持未知，SDK 自身重试沿原配置并被物理观察器记录，启动器没有实验级补跑或修复调用。
- 主控制器在启动任何 worker 前落盘四场 × 四组的 16 个 None；worker 再预建本场四个 None。版本/预载/全 GPU 校验异常保留这些槽，记录 runtime.error、返回非零，主循环保存已有结果并停止后续场景；各场独立进程与 cache 不跨臂复用判定。
- 每场只做一次无 prompt 的原生 /api/generate 预载，保留4096上下文、模型 digest 与 size=size_vram 检查；没有题目预热。清理路径卸载自有模型、关闭 judge 并记前后 HEAD；不启动其他引擎或更改生产服务。
- 已阅读 validation/local-validation.md：红为缺模块收集失败，绿为 5 passed（3.91s），Ruff 通过。新测试覆盖两臂真实 wire；另三例验证既有 helper 的完整输入、标签不入请求和不可用/超上限 None。本 reviewer 静态核对测试断言及实现，未复跑，亦不把 MockTransport 通过当真实模型质量证据。

## Result Boundary

引导句没有强制真假标签，仍须查看完整理由和是否恢复有效返回；三个硬事实及旧来源映射限制按已冻结设计裁决。K0 空答/超时不丢分母，16 个逻辑槽不等于最多16个物理 HTTP。新实验可以成功或失败，当前实现审核不预授因果结论、默认资格或整体 QA 合格。
