# Tracking

双独立设计critic/defender无Critical/High发现，允许限定16逻辑槽。模型方案是否有效由真实回包决定，设计/实现正确不等于默认资格。

| Requirement | Evidence | Status |
|---|---|---|
| REQ-001 | 对原实际K0 payload逐字段比对；K1只绑定现有single；无reasoning_effort/max_tokens新增 | 冷单测通过，双独立实现复核通过 |
| REQ-002 | 原4声明/context；group_result复用Unknown/16cap/无标签传输回归 | 冷单测通过 |
| REQ-003/004 | 16逻辑固定、物理重试保留、结果未执行None | 16逻辑/27物理全部观察；K1无可用裁决、保持关闭 |

冻结前标签修正经双独立复核认可：未映射来源的电池整句manual-only，已给事实仍true；不改模型输入或16槽，不追溯旧结果，不授默认资格。

真实结果16/16按固定顺序完成。K0可用2/8、K1可用0/8；失效成本保留、不作提速，候选精确因子拒绝晋级。双独立结果报告已归档闭环，不默认启用。
