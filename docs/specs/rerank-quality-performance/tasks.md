# Tasks

- [x] [REQ-RQP-001..006] 检查历史基准、当前代码与最新一手研究，完成三段式设计。
- [x] [REQ-RQP-001..006] 并行独立 critic / defender 评审设计并收敛阻塞项。
- [x] [REQ-RQP-001/002] Stage A：真实分数偏差复现、失败回归、显式 raw-logit 契约与无效批次降级。
- [x] [REQ-RQP-003..005] Stage B：失败回归、有限精确评分缓存、批内去重、代际/并发/异常边界。
- [x] [REQ-RQP-006] Stage C：真实 CPU 对照实验、排序/质量/工作量/耗时与适用边界记录。
- [x] [REQ-RQP-001..006] 实现独立复评、完整后端矩阵、文档/兼容说明、验证记录。

60 项永久回归，完整矩阵 1503 passed / 6 deselected / 3 warnings。CPU 组件门槛通过，
样本仍不足以推广默认缓存，保持 0。结果见 `validation.md/json`；未创建 commit/PR，
review tracking 的正式关闭与合并门禁仍须后续提交证据，不能据勾选任务宣称已合并。
