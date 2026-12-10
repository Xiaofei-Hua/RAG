# Critic Review — Inference Engine Isolation

**Date**: 2026-11-06  
**Review target**: 本目录 requirements/design/tasks 与 `validation/protocol.json`。  
**Mode**: 独立实验设计 critic；未读取 defender，未运行模型或测试，未修改 RAG-scope-fix。  

## Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- 结论：无已证实阻断。可以实现临时原生 probe，完成既定 MockTransport 验证后执行冻结的 16 次诊断。结论限定为两套已安装运行时在共同控制条件下的整体表现，不是内核单因果或应用上线资格。

## Findings

无新增 findings；不增加实验臂、输入、重复轮次、提示变体或通用门禁。

## Evidence and Assessment

| Concern | Evidence | Assessment |
|---------|----------|------------|
| 相同实际输入 | `design.md:11`；protocol 保留 source_file/source_line/source_head/source_payload 及 native payload | 四份输入来自实际完整消息，保持资料与顺序，人工要求独立保存。所列首生成源行已核对为 U5 的 1/2/4 和 P0 的 6，不是挑选成功重试 |
| 思考模式 | 三份 U5 实际 payload 均为 reasoning_effort=none；P0 第 6 行没有该字段；protocol 固定 think=false/false/false/true | 按各输入原实际模式作跨运行时配对，不把“Fast 请求”标签误当成所有输入都关闭思考 |
| 同权重与实际后端 | `requirements.md:6`、`design.md:4`、protocol 的 model_digest 与 engines | 使用同一已有 GGUF，启动日志重新确认实际后端与 GPU 驻留。旧 33/34 层记录只是先前观察，不能直接冒充本轮结果 |
| 有效采样控制 | `design.md:8`；四份 native payload 的 options 相同 | T0、top_p=1、top_k=20、min_p=0、presence/frequency=0、repeat=1、seed=17、num_ctx=4096、num_predict=-1 均显式冻结。中性惩罚避免旧 runner 不消费罚项而新 runner 可能消费造成的额外因子；协议已明确它不是官方推荐采样包，也不是旧 API 载荷所有字段原样重放 |
| 有限运行计划 | `design.md:13–15`；protocol schedule=A/B/B/A、planned_calls=16、wall_seconds=60 | 4 个输入 × 2 运行时 × 2 轮，无自动重试；零输出预载、单 GPU 串行和完整槽位记录与小规模诊断目的相称 |
| 模板与停止语义 | `design.md:15`，既有 `engine-research/server-routes.go:2713`、2970 | 运行时可在生成前返回 rendered_template，已有具体观测途径，无需修改原消息来猜测模板。真实模板/助手前缀、停止原因与采样实际行为进入归因边界；不同渲染不妨碍报告运行时整体差异，但不能称同 token 的内核证明 |
| 质量判定与限时 | `design.md:15–18` | 先审完整事实、引用、条件、语言和正常结束；60 秒内未完整属于诊断失败，不能以截断变快冒充改善。正文、思考、到达时间及缺失 token 指标分别保留，None 不填 0 |
| 后续行动 | `requirements.md:9`、`design.md:18–21` | 重复恢复只支持进一步应用验证；单点格式/速度改善不足以证明质量改善。两臂同错也不能排除所有其它引擎，但不自动启动大矩阵；生产和默认开关保持原状 |

## Attribution Boundaries

**praise (non-blocking)**：方案显式统一的是有效中性控制，且主动区分“完整 messages 相同”与“最终模型 token 相同”。这解决了跨版本实验中容易把适配层、模板、默认惩罚或停止条件误叫成内核差异的问题。

已有 `grounding-entail-contract/design.md:50` 和 66 行分别记录新旧运行路径及不同质量结果，足以说明应做当前输入上的直接对照，却不能证明新版普遍更好。本次不读取旧 defender 结论作为裁决依据。

官方 0.31.2 发布说明同时涉及格式支持与推理引擎更新，因此版本对照具有多个运行时层面的变化；协议使用“运行时/适配整体”归因是正确的。[0.31.2 发布说明](https://github.com/ollama/ollama/releases/tag/v0.31.2)

0.40.15 另有循环模型并发能力变化，支持把“旧版本单执行位”限制在已观察版本；不构成本轮追加新版实验的理由。[0.40.15 发布说明](https://github.com/ollama/ollama/releases/tag/v0.40.15)

四个输入均为已暴露诊断材料，不是新独立留出。P0 ih2_08 原物理调用约 80.7 秒，本轮共同 60 秒上限是另一个明确的诊断窗口，不能与旧 180 秒应用预算混成延迟收益。按设计保存所有结果即可，不因个别失败继续增题或改提示。

## Execution Scope

既定 MockTransport 验证应落实完整 payload 与 manual 分离、思考模式、原生分片文本、done/timeout 和 None 语义。60 秒按墙钟总上限执行，不能误用为可无限续期的逐块读取超时；这是现有协议的含义，不是新门槛。

本报告仅准入临时 probe 与既定小实验。旧 v2 的停止记录、失败和缺终态保持原判；当前工作树修复后的源码不用于追溯改写 da198914 的被测结果，也不据本次直接切换应用运行时。
