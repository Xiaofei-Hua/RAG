# Tasks

- [x] [REQ-001/002] 核查 Docker daemon、官方镜像可下载性与上游原版接口。
- [x] [REQ-001–006] 完成三段式设计。
- [x] [REQ-001–006] 并行独立 critic/defender 复核设计并关闭设计阻断项；实施闭环见 review/tracking.md。
- [x] [REQ-001/002] 验证 DM 许可/启动、Java 构建与专用数据库读写；实际传输/网络/日志失败留档。
- [x] [REQ-003/004] 三个 seed 各 256 行实际绑定与回读；原版新推理通过。
- [x] [REQ-003–005] live 冷路径适配、单元/进程内 E2E 红绿；独立 live 矩阵 82 passed，本地加 runner 回归 84 passed。
- [x] [REQ-005] 9B 8K baseline pilot：报告正确、末轮事实 3/3、full gate=true；独立于 canonical。
- [ ] [REQ-005] 最小 live 案和固定长历史梯度。
- [ ] [REQ-006] 原始证据、部署命令、独立评审闭环与自有资源停止。
