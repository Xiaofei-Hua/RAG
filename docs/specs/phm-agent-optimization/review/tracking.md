# Review Tracking

## Design Gate

2026-09-13，critic 与 defender 独立并行审查设计，并分阶段只读复核实现、原始结果和执行日志。没有 Critical；下表以实际提交、验证和永久回归关闭已修复项。两名 reviewer 没有重新执行模型或工程测试，不能将其阅读日志称为独立重跑。

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Regression | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | High | REQ-006/007 | 冻结 phase/selection 与未暴露 seed，固定 45/12/36 分母 | Measurement Integrity | 1adef64、cb8493f | 原生45案17通过28失败、unknown0，live12案完成；验收结果未缩分母；全量1561P9S | test_phm_optimization_profiles.py 留出复用/选择变更负控；test_phm_optimization_acceptance.py 缺项/null/重复/unsafe/事实阈值 | closed |
| F-02 | Medium | REQ-002/006 | 单因素 raw→说明→compact；报告明确“工作流辅助完成率” | Stages B | a146eab、b7fcdad | 同seed独立状态的8案探索、真实调用与报告边界逐项核对 | test_phm_optimization_tools.py 不含case答案；独立报告范围复核 | closed |
| D-01 | High | REQ-003/004 | 读取私有 raw SHA、身份/context/input proof | Implementation 4 | a146eab | optimization红38F45P→绿83P；证据修订红13F33P→绿52P；全量通过 | test_phm_live_gate.py、test_phm_live_critic_gate.py 缺raw/改raw/身份与来源伪造 | closed |
| D-02 | High | REQ-004 | 资源/usage/截断不明则null并停止；逐轮再检查 | Measurement Integrity | cb8493f | GPU缺测E2E未创建模型会话；未知证据不保留主分；全量通过 | test_phm_optimization_gates.py、test_phm_optimization_resources.py GPU/usage/窗口/采样及派发负控 | closed |
| D-03 | Medium | REQ-002 | 4K显式选择，保留旧默认矩阵 | Stages B | a146eab | 默认GRADIENT与既有语料契约回归通过 | test_phm_optimization_tools.py::test_explicit_4k_keeps_the_original_default_gradient_and_private_business_truth | closed |
| F-03 | Medium | REQ-001/002 | run拒绝prepare-only参数，读取冻结manifest | Implementation 1 | 1adef64 | CLI负控和历史默认回归通过 | test_phm_optimization_profiles.py::test_run_rejects_profile_override_instead_of_silently_ignoring_it | closed |
| F-04 | High | REQ-004 | 私有证据失效清空主分、full=false、停止后续派发 | Measurement Integrity | cb8493f | evidence-score红13F33P→绿52P；已测真实链不能掩盖坏证明 | test_phm_optimization_gates.py::test_corrupt_private_evidence_cannot_keep_a_perfect_public_score；真实漏工具仍为质量失败负控 | closed |
| F-05 | Medium | REQ-003/004 | 根据私有raw重算并严格核对public投影 | Implementation 4 | a146eab | 篡改摘要值/上下文的负控通过；保留完整256行真实输入与全部算法输出 | test_phm_live_gate.py、test_phm_compact_view.py 数值投影与篡改负控 | closed |
| F-06 | High | REQ-004 | RAM接受有限int/float，拒绝bool/NaN/Inf | Measurement Integrity | cb8493f | policy-ram红4F62P→绿66P；真实live起始RAM通过门禁 | test_phm_optimization_gates.py::test_real_system_snapshot_fractional_mib_is_a_known_measurement 及 unknown_ram 参数负控 | closed |
| F-07 / D-04 | High | REQ-011 | 接受等价缩限：只提供独立Thinking配置，不实现或承诺自动耗尽恢复 | Implementation 6 | 9f1df88 | 两种工厂、直接SDK及真实HTTP配置贯通；默认/none/high九次HTTP均保留；独立critic/defender接受 | test_llm_reasoning_config.py 默认/非法/降级契约；test_rag_reasoning_config.py 真实HTTP和SDK序列化 | defended-with-alternative |

## Evidence

独立结论见 [critic](critic.md) 与 [defender](defender.md)，初版发现和中间修订保持原文。执行日志位于 `data/phm_system_eval/optimization-v2/`，报告和派生原始路径/SHA见 [optimization report](../../../research/phm-model-optimization.md)。本表的test文件均位于 `tests/unit/` 或 `tests/e2e/`。

原生17/45未达到预定门槛是模型与提示契约的质量结论，不是F-01实现未关闭；live12/12是固定统计业务链的工作流辅助结果，不能覆盖原生工具选择/依赖执行失败，更不能代替未测的总目标自主规划。Gemma已完成40原生＋2真实PHM案，未取得默认替换证据。所有实际模型运行均保留当时git SHA和源码快照；本轮提交不回写旧manifest。

Gemma增量前的`full-matrix-sealed.log`为1561P9S，保持历史版本；含g2/g3的新最终`full-matrix-final.log`为1570 passed、9 skipped、3第三方弃用警告、84.53秒，退出阶段另有swigvarlink警告。前两轮中止日志保留且不计通过。浏览器11路由/POST/SSE通过，使用真实Vite/浏览器和测试替身上游；184个上游受跟踪文件不变。Ruff原26文件与最终四个增量Python文件的检查/格式校验分别通过。

独立最终增量审查已覆盖Gemma的631份原始SHA和容量的116份SHA；无新增C/H。P5/P6旧指导的单复数歧义已在报告说明，g2/g3新增golden且保留旧字节；指导仍未稳定修复质量，未作为生产profile放出。容量48K与56K各一案：后者的3/3探针在压缩前完成，压缩后只验证已有标识/摘要保留和业务完成，没有新事实复问。准备时错误的Entity健康路径及派发后补查如实留档；实际分数仍要求runner自身事前门禁和本次真实链证据。

自有20个组件/实例进程已核对身份后停止，Java/IoTDB/DM容器停止且保留数据；系统Ollama PID/start/argv不变、无模型驻留。DM stop后exit137、OOMKilled=false，不称全部优雅退出。见`optimization-v2/final-cleanup/`。
