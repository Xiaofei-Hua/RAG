# Review Tracking

## Design Gate

2026-09-13，critic 与 defender 独立并行审查。以下发现已在 design v2 中接受并给出具体实现与负控，允许按已授权范围进入红绿实现。没有 Critical。设计接受不等于实现关闭；合并前仍需补齐 commit、验证与永久回归。

| ID | Severity | Requirement | Decision | Design | Commit | Verification | Regression | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | High | REQ-006/007 | 接受；冻结 phase/selection 与未暴露 seed，固定 45/12/36 分母 | Measurement Integrity | pending | 待实现 | 留出生命周期负控 | accepted-for-implementation |
| F-02 | Medium | REQ-002/006 | 接受；单因素 raw→说明→compact，标注工作流辅助 | Stages B | pending | 待实验 | 报告范围复核 | accepted-for-implementation |
| D01 | High | REQ-003/004 | 接受；读取私有 raw SHA、身份/context/input proof | Implementation 4 | pending | 待红绿 | 缺 raw/改 raw/伪造 public 来源 | accepted-for-implementation |
| D02 | High | REQ-004 | 接受；资源/usage/截断不明则 null 并停止 | Measurement Integrity | pending | 待红绿 | GPU 缺测/空样本/usage 未知 | accepted-for-implementation |
| D03 | Medium | REQ-002 | 接受；4K 显式选择，保留旧默认矩阵 | Stages B | pending | 待红绿 | 旧 GRADIENT 不变 | accepted-for-implementation |

## Evidence

独立结论见 critic.md 与 defender.md；后续实现审查与实验结果另行追加，不抹除初版发现。模型未达到门槛与基础设施缺测分别归档，不以缩小分母宣称通过。
