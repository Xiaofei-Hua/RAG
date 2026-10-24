# Defender 报告 — FlagEmbedding Deployment Hardening

**评审对象**: `review/critic.md` F-01～F-08
**评审日期**: 2026-08-25
**独立基础**: defender 先在未读取 critic 的情况下完成 `defender-preliminary.md`，随后才逐条裁决。

## 裁决表

| 发现 ID | 严重性 | 决策 | 理由 | design.md 修订条目 |
|---|---|---|---|---|
| F-01 | Critical | accepted | bare-metal 原地 sync 事实成立；收窄虚假的旧 release 原子承诺 | v2 §1.1、§3.3、§5、§10 |
| F-02 | Critical | accepted | offline 只有事前 backup + 人工恢复，不是自动保留 target | v2 §3.3、§5、§10 |
| F-03 | Critical | accepted | 1.4.0 参数实证为 `devices`；需 lock/version/signature gate | v2 §3.1～§3.2、§9 |
| F-04 | High | accepted | cached WSL release 确实绕过 staged deploy smoke | v2 §3.3、§9 |
| F-05 | High | accepted | direct BGE singleton 是可达构造口 | v2 §3.4、§5、§9 |
| F-06 | High | accepted | metadata/files/path/version 异常映射未闭合 | v2 §3.1、§5、§9 |
| F-07 | High | accepted | 主 venv smoke 不能证明 bundle cache venv 可导入 | v2 §3.3、§9 |
| F-08 | High | accepted | representation degraded 未传播到 execution/workflow | v2 §3.5、§5、§9 |

## 逐条论证

### F-01

- **步骤 1 核验**: `deploy.sh:143-161` 在当前 project venv 原地 sync，事实为真。
- **步骤 2 触发**: sync 后 runtime import 失败即可触发，旧 venv 不再具有事务保证。
- **步骤 3 成本**: 完整 bare-metal release manager 超出本依赖修复且成本高；纠正虚假承诺成本低。
- **步骤 4 范围**: smoke 顺序在范围内；通用裸机原子发布不在用户确认的“自动安装/验证”范围。
- **步骤 5 替代**: v2 明确只保证 smoke 早于模型下载/服务写操作，失败以同一 frozen sync 重建；
  不再声称保留旧 release。
- **决策**: accepted。
- **design.md 修订**: v2 §1.1/§3.3/§5/§10。

### F-02

- **步骤 1 核验**: `install_offline.sh:66-111` 先 backup、后覆盖/sync，没有自动 restore trap。
- **步骤 2 触发**: target runtime smoke 失败时可达。
- **步骤 3 成本**: transactional directory/data/venv 切换是独立高风险项目；诚实 backup 契约成本低。
- **步骤 4 范围**: verifier 和成功/失败文案在范围内；重构整个 offline upgrader 不在范围内。
- **步骤 5 替代**: v2 要求 backup 在 mutation 前已校验、失败不输出成功、明确人工恢复路径；
  删除“自动保留 target”承诺。
- **决策**: accepted。
- **design.md 修订**: v2 §3.3/§5/§10。

### F-03

- **步骤 1 核验**: 冻结环境 `M3Embedder.__init__` 参数为 `devices`；当前 `device=` 被 `**kwargs`
  接受但不参与 `get_target_devices(devices)`，事实成立。
- **步骤 2 触发**: GPU 可见且配置 CPU/单卡，或 `--skip-sync` 使用版本漂移环境时可达。
- **步骤 3 成本**: lock parser、signature check、参数改单数为复数均为低成本；影响可达 OOM/首请求失败。
- **步骤 4 范围**: 与 FlagEmbedding 安装兼容性直接相关。
- **步骤 5 替代**: 无更低成本等价方案。
- **决策**: accepted。
- **design.md 修订**: v2 §3.1/§3.2/§9。

### F-04

- **步骤 1 核验**: `deploy_wsl.sh:327-329` cached branch 直接返回。
- **步骤 2 触发**: release 创建后 site-packages 被删除/损坏时可达。
- **步骤 3 成本**: 每次 pre-activation 运行约 7 秒 cold smoke，成本低于激活坏 release。
- **步骤 4 范围**: REQ-FDH-005 直接覆盖。
- **步骤 5 替代**: release 返回后统一 verifier，比只修改 cache predicate 更不易漂移。
- **决策**: accepted。
- **design.md 修订**: v2 §3.3/§9。

### F-05

- **步骤 1 核验**: `get_bge_m3_embeddings()` 被低层 sparse 路径直接调用，事实成立。
- **步骤 2 触发**: query reuse 关闭/无外层 singleton 时可达。
- **步骤 3 成本**: 共用轻量 helper + `_ensure_flag_model` 防线成本低。
- **步骤 4 范围**: 直接关系到“首请求才失败”和热路径降级。
- **步骤 5 替代**: 不把 probe 塞进 constructor，保留 fake adapter 单元测试；两个 factory 显式调用。
- **决策**: accepted。
- **design.md 修订**: v2 §3.4/§5/§9。

### F-06

- **步骤 1 核验**: v1 未定义 `files=None`、version/path 解码/IO 异常。
- **步骤 2 触发**: 不完整 venv、RECORD/METADATA 损坏时可达。
- **步骤 3 成本**: 分阶段 try/稳定 reason 成本低，且避免泄露绝对路径/原始文本。
- **步骤 4 范围**: REQ-FDH-004/007 明确要求结构化 degraded。
- **步骤 5 替代**: 无需打印异常正文，保留 exception class 足够排障。
- **决策**: accepted。
- **design.md 修订**: v2 §3.1/§5/§9。

### F-07

- **步骤 1 核验**: bundle cache 在临时 venv sync 后直接删除，v1 未明确在该 venv smoke。
- **步骤 2 触发**: 主 venv 完整、隔离 cache artifact 不完整时可达。
- **步骤 3 成本**: 在已有 cache venv 删除前执行同一脚本成本约 7 秒，无需新 wheelhouse。
- **步骤 4 范围**: offline closure 直接在范围内。
- **步骤 5 替代**: export/hash + fake-uv call-log 测试证明 ordering；真实全 GPU stack 冷缓存验证作为
  发布证据而非 PR 单元 fixture，避免测试联网。
- **决策**: accepted。
- **design.md 修订**: v2 §3.3/§9。

### F-08

- **步骤 1 核验**: `_publish_execution()` 未读取 representation.degraded；workflow 未折叠
  execution.degraded。
- **步骤 2 触发**: Flag probe/encode 失败但 BM25 返回文档时可达。
- **步骤 3 成本**: 两处布尔传播 + sync/async 回归测试成本低，影响是错误健康诊断。
- **步骤 4 范围**: REQ-FDH-007 和 core 强制降级矩阵直接覆盖。
- **步骤 5 替代**: 保留存活 BM25 的真实 document score，只传播 degraded；缺失相关性继续为 None。
- **决策**: accepted。
- **design.md 修订**: v2 §3.5/§5/§9。

## 范围外问题清单

无 `acknowledged-out-of-scope` finding。F-01/F-02 通过修正本 feature 的虚假承诺闭合；通用
bare-metal/offline 事务发布不是本报告新建的 backlog 项。

## 诚实承认的有限边界

- runtime import/signature smoke 不实例化模型，不证明权重、训练 heads 或 GPU kernel；继续依赖既有资产/CUDA gate。
- local 新环境仍必须取得锁定 FlagEmbedding 及其闭包；本修复消除人工补装和延迟失败，不消除必要下载体积。
- offline upgrade 仍是 backup + 人工恢复语义，不冒充原子 directory switch。
