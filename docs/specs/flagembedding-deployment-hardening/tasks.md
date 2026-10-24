# FlagEmbedding Deployment Hardening — Tasks

> 每项回指 `requirements.md`；编码必须在 spec + critic/defender 门禁闭合后开始。

## Stage 0 — Spec Gate

- [x] 编写 EARS `requirements.md`，区分表面问题与本质依赖/部署闭包 `[REQ-FDH-001]` `[REQ-FDH-012]`
- [x] 编写 `design.md`，覆盖依赖流、状态、降级、性能、安全、测试和回滚 `[REQ-FDH-002]` `[REQ-FDH-011]`
- [x] 编写本 `tasks.md` 并建立 REQ 回指 `[REQ-FDH-011]`
- [x] 并行运行独立 critic/defender 并归档 `review/{critic,defender}.md` `[REQ-FDH-007]` `[REQ-FDH-011]`
- [x] 接受全部 Critical/High 并修订 design v2；建立 `review/tracking.md` 跟踪实现闭环 `[REQ-FDH-007]` `[REQ-FDH-011]`

## Stage 1 — Red Tests

- [x] 新增 FlagEmbedding metadata/payload/runtime probe 单元红灯 `[REQ-FDH-004]` `[REQ-FDH-005]`
- [x] 新增 BGE factory 缺包早期诊断与非 BGE 隔离红灯 `[REQ-FDH-007]` `[REQ-FDH-010]`
- [x] 新增 requirements 删除、三类 local 入口 smoke 顺序和 API-only 排除红灯 `[REQ-FDH-001]` `[REQ-FDH-003]` `[REQ-FDH-006]`
- [x] 新增 offline `--offline --no-sync` verifier 契约红灯 `[REQ-FDH-008]`
- [x] 新增 WSL `--skip-downloads` 真实语义文案红灯 `[REQ-FDH-009]`
- [x] 新增 API-only import guard 进程内 E2E（既有隔离契约保持绿灯） `[REQ-FDH-002]` `[REQ-FDH-011]`
- [x] 把红灯命令、失败断言与退出码归档到 `review/verification.md` `[REQ-FDH-011]`

## Stage 2 — Implementation

- [x] 新增 `models/flagembedding_dependency.py` 三态 status/probe/require API `[REQ-FDH-004]` `[REQ-FDH-007]`
- [x] 新增持久化 `scripts/verify_flagembedding.py`，支持 lightweight 与 `--runtime-import` `[REQ-FDH-004]` `[REQ-FDH-005]`
- [x] 接入 `deploy.sh`、local `run.sh`、`scripts/install_offline.sh`，保持 API-only 不导入 `[REQ-FDH-003]` `[REQ-FDH-005]` `[REQ-FDH-006]` `[REQ-FDH-008]`
- [x] 在 BGE-M3 outer/direct factory 与 lazy-load 防线加入依赖诊断，并修正 `devices=` `[REQ-FDH-007]` `[REQ-FDH-010]`
- [x] 删除根 `requirements.txt`，不得新增替代 pip 文件 `[REQ-FDH-001]`
- [x] 澄清 `deploy_wsl.sh --skip-downloads` help/guide 的模型资产边界 `[REQ-FDH-009]`

## Stage 3 — Documentation and Migration

- [x] 同步 README、`.env.example`、development/bare-metal/WSL/offline/deployment index `[REQ-FDH-003]` `[REQ-FDH-008]` `[REQ-FDH-012]`
- [x] 更新 CHANGELOG `[Unreleased]`，标记 requirements 删除与 uv 迁移命令 `[REQ-FDH-001]` `[REQ-FDH-012]`
- [x] 审计仓库无 `pip install -r requirements.txt`、无重复 FlagEmbedding dependency 事实源 `[REQ-FDH-001]` `[REQ-FDH-002]`

## Stage 4 — Verification and Closure

- [x] 定向 probe/factory/deployment/WSL 测试转绿，记录红→绿证据 `[REQ-FDH-004]` `[REQ-FDH-011]`
- [x] 运行进程内 API-only E2E，使用 fake Milvus/retriever，不访问 Ollama/registry `[REQ-FDH-011]`
- [x] 运行 local/API-only profile 与 lock placement 回归（16 passed） `[REQ-FDH-002]` `[REQ-FDH-008]`
- [x] 运行 Shell syntax、快速导入检查；记录 frozen 环境缺少 ruff executable `[REQ-FDH-003]` `[REQ-FDH-011]`
- [x] 运行 unit + e2e 完整矩阵并复验唯一 Windows mount 环境失败；性能以实际 probe smoke 验证 `[REQ-FDH-011]`
- [x] 填写 `review/tracking.md` 的修复/验证/回归列，关闭全部 Critical/High `[REQ-FDH-011]`
- [x] 更新本 tasks 勾选状态；真实 cold-cache 构建与 GPU `sm_120` model forward 留作发布环境验证 `[REQ-FDH-005]` `[REQ-FDH-011]`
