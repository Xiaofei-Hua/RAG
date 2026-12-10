# Review Tracking

## Research Design
独立critic与defender并行完成，正式报告见critic.md和defender.md。双方无当前Critical/High或其他实质阻断；只准入有界冷探针的准备，不是运行协议冻结或生产adapter准入。

| Finding | Severity | Status | Fix commit | Verification | Regression |
| --- | --- | --- | --- | --- | --- |
| None | — | No open research findings | 本次研究文档提交 | 原官方文档、论文、模型卡与53项材料边界已由两方核对 | 研究无业务代码，无新产品测试 |

Defender建议把dtype、label映射、完整pair长度与neutral/运行Unknown区别写进原定协议；design已显式补dtype/label/pair长度，原有类别区别保留。无新增实验矩阵；精确revision、输入/人工标签和阈值仍按tasks在首次推断前冻结。

已确认的只是公开机制与本地瓶颈的迁移依据。10→4再最多2次是阶段目标，P95<=3秒待测；来源指向不代表事实支持，MiniCheck英文结果不代表中文质量，重复测量不等于新独立样本。当前没有新增模型调用、下载权重、产品代码或默认变化。

## Exact Cold Protocol v1
protocol-critic.md 与 protocol-defender.md 独立并行完成，均0 findings。原27/20/6边界及24留出人工真值通过，只准入一次冷探针，不准产品替换。下载与tokenizer准备完成；真实forward尚未运行。开发完整pair41–240tokens，留出35–89，无超长。
冷工具先红：test_bounded_nli_probe.py collection FileNotFoundError（实现尚不存在）；实现后6 passed in 2.08s，覆盖原输入/人工标签守恒、None不等于0、灰区与一次校准、超长不截断、批量映射、forward失败Unknown。冷路径无产品改动，API/前端测试N/A。源工具归档probe-source-v1.tar.gz。

## Cold Result Review
results-critic.md 与 results-defender.md 独立复算全部三轮、原始概率、六阈值和批次分位数；均0新增审计findings，确认本候选NO-GO。开发与留出的误放/误拒是真实问题，不把速度、更多Unknown或旧buffer加载提示作为质量豁免。该候选停止推广，不做新参数/留出循环；未来新机制另设范围。来源与显存限制见validation/results-v1.md和hardware-policy-16gb.md。

| Finding | Severity | Status | Fix commit | Verification | Regression |
| --- | --- | --- | --- | --- | --- |
| None | — | No open protocol/result findings | 58b1376/a153794及本结果归档 | 双方独立复算raw-results-v1与冻结输入 | 冷探针6测试归档；未改产品路径 |
