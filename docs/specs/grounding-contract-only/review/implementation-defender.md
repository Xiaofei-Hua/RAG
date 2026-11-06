# Implementation Defender — Grounding Contract Only

**Date:** 2026-11-06  
**Decision:** 无未解决阻断，允许冻结并执行既定16逻辑槽。  
**Scope:** 独立只读核对新 runner/tests、冻结设计及所复用的 group_result；未读取另一实施评审，未运行模型或测试。

## Contract Check

| Point | Evidence and verdict |
|---|---|
| Only-single 因子 | run_contract_only_probe.py:17–29 使用同一隔离环境与 common_policy，仅按场景改变 JUDGE_SINGLE_CONTRACT_ENABLED。worker:54–59 校验原端点、thinking保留、batch关闭、兼容关闭、4096字段、60s及1次SDK重试。未调用旧P1提示覆盖或旧CLI绑定。 |
| 实际 wire | test_contract_only_probe.py:16–68 通过真实 LLMJudge 与 MockTransport 序列化单条请求；K0与原实际引导句 payload 逐字段相等，K1只启用现有契约并出现 schema。两臂均无 reasoning_effort 和 max_tokens，保留 max_completion_tokens=4096；完整claim/context仍在实际消息内。此处没有把字段值当有效生成封顶。 |
| 冷启动与预载 | worker:76–97 校验原版本、卸载、无prompt零输出预载，再核原模型digest/完整GPU/4096上下文；无题目预热。每场独立子进程、独立cache，场景顺序直接读取冻结K0/K1/K1/K0。 |
| 环境失败留槽 | main:134–145 在启动首进程前预写四场共16个 unexecuted/result=None；worker:40–43 先预写本场四组。版本/预载/放置失败使worker非零退出，main:164–173保留已有结果并停止后续场景，未执行位置保持None，不填0或假标签。 |
| 原预算与未知 | worker:98–104按固定顺序调用 group_result(judge, group, 1)。复用函数保留180s RequestBudget、每个声明的位置、完整context及异常；不可用值保持supported/rationale=None。单组语义未知不会被变成环境失败或自动重放，余下固定槽继续观察。 |
| 无实验补跑 | 新代码没有逐题修复、换种子、二次求解或实验重试循环。judge保留原SDK重试1，其物理尝试由既有HTTP观察器收集；16是逻辑调用数。结束卸载并记录HEAD前后状态，不修改生产代码、默认或判据。 |

## Validation Record

主线程提供的红绿证据：新模块尚不存在时收集失败；两个 actual LLMJudge + MockTransport 用例及既有 group_result 三项合计 **5 passed，3.91s**。本审查未重跑。

现有 group_result 测试明确验证完整声明/context转发、正常调用数量与未知位置保留；新测试验证实际序列化因子。预载失败后“四场16槽保留/非零即停”的路径由上述启动器控制流核实，不冒称该分支已经真实模型执行。无需为这段冷胶水扩充后端矩阵。

## Limits

本轮只有契约组合因子，不分别证明prompt或grammar贡献。有效cap兼容仍未修，baseline空正文/超时仍保留分母；引导句的人工null标签不要求运行时None。只有实际完成后逐bool、理由和成本审阅，才可按原方案决定后续新题/API验证。本报告不授予默认或发布资格。
