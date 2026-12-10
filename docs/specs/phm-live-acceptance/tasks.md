# Tasks

- [x] [REQ-001/002] 核查 Docker daemon、官方镜像可下载性与上游原版接口。
- [x] [REQ-001–006] 完成三段式设计。
- [x] [REQ-001–006] 并行独立 critic/defender 复核设计并关闭设计阻断项；实施闭环见 review/tracking.md。
- [x] [REQ-001/002] 验证 DM 许可/启动、Java 构建与专用数据库读写；实际传输/网络/日志失败留档。
- [x] [REQ-003/004] 三个 seed 各 256 行实际绑定与回读；原版新推理通过。
- [x] [REQ-003–005] live 冷路径适配、单元/进程内 E2E 红绿；独立 live 矩阵 82 passed，本地加 runner 回归 84 passed。
- [x] [REQ-005] 9B 8K baseline pilot：报告正确、末轮事实 3/3、full gate=true；独立于 canonical。
- [x] [REQ-005] 独立 pilot 与三个固定配置的 51 案完整梯度；旧 4B 中断系列单列，失败/null 不删。
- [x] [REQ-006] 4502 个文件的六个归档、逐文件 SHA、部署命令与独立评审闭环；自有资源已停止。
