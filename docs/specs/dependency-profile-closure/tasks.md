# Dependency Profile Closure — Tasks

> 每项回指 `requirements.md`；编码必须在 spec + critic/defender 门禁闭合后开始。

## Stage 0 — Spec Gate

- [x] 完成本地依赖 export、runtime import、部署入口与上游 primary metadata 调研 `[REQ-DPC-001]` `[REQ-DPC-005]`
- [x] 编写 EARS `requirements.md`，区分 Python extra、系统依赖与模型资产 `[REQ-DPC-001]` `[REQ-DPC-012]`
- [x] 编写 `design.md` 与本 tasks，覆盖状态、降级、性能、安全、测试、回滚 `[REQ-DPC-007]` `[REQ-DPC-011]`
- [ ] 并行运行独立 critic/defender，归档 `review/{critic,defender,tracking}.md` `[REQ-DPC-011]`
- [ ] 解决/接受全部 Critical/High 并形成 design v2 `[REQ-DPC-011]`

## Stage 1 — Red Tests

- [ ] 新增 production `--no-dev`、单一 dev source、frozen developer tools export 红灯 `[REQ-DPC-001]` `[REQ-DPC-003]`
- [ ] 新增 OCR/ColPali lock/export/source isolation 红灯 `[REQ-DPC-004]` `[REQ-DPC-005]`
- [ ] 新增 optional verifier success/failure/sanitization 红灯 `[REQ-DPC-007]` `[REQ-DPC-008]`
- [ ] 新增 deploy/WSL/offline `--with-colpali` 与双 venv smoke 红灯 `[REQ-DPC-006]` `[REQ-DPC-010]`
- [ ] 新增 Office/OCR/ColPali/reranker actionable-safe-error 红灯 `[REQ-DPC-008]` `[REQ-DPC-009]`
- [ ] 扩展 API-only optional-stack import guard `[REQ-DPC-005]` `[REQ-DPC-011]`
- [ ] 归档红灯命令、退出码与失败断言 `[REQ-DPC-011]`

## Stage 2 — Implementation

- [ ] 用 uv 删除重复 dependency group dev，增加 dev/ocr/colpali 依赖并更新 lock/source `[REQ-DPC-001]` `[REQ-DPC-005]`
- [ ] production/offline sync 全部显式 `--no-dev` `[REQ-DPC-002]`
- [ ] 实现 `scripts/verify_optional_dependencies.py` `[REQ-DPC-007]` `[REQ-DPC-008]`
- [ ] 接入 deploy/WSL/offline `--with-colpali`、metadata 与 optional smoke `[REQ-DPC-006]` `[REQ-DPC-010]`
- [ ] 修复 Office/OCR/ColPali frozen uv 指引与 Tesseract 系统错误分类 `[REQ-DPC-004]` `[REQ-DPC-008]`
- [ ] 修复 reranker/BGE adapter 原始异常传播，保持安全降级和非 0 语义 `[REQ-DPC-008]` `[REQ-DPC-009]`

## Stage 3 — Documentation

- [ ] 更新 README、`.env.example`、development/bare-metal/WSL/offline/deployment index `[REQ-DPC-012]`
- [ ] 更新 `.pre-commit-config.yaml` frozen uv 指引与 CHANGELOG `[REQ-DPC-003]` `[REQ-DPC-012]`
- [ ] 审计业务/部署文档无可执行 pip 安装路径，API-only 无 optional stack 泄漏 `[REQ-DPC-003]` `[REQ-DPC-005]`

## Stage 4 — Verification and GitHub

- [ ] 定向测试同命令红→绿并记录结果 `[REQ-DPC-011]`
- [ ] 运行 dependency export、Shell syntax、Ruff check/format 与快速 import `[REQ-DPC-002]` `[REQ-DPC-011]`
- [ ] 运行完整 unit + in-process E2E 矩阵 `[REQ-DPC-011]`
- [ ] 填写 tracking 修复/验证/回归列，关闭 Critical/High `[REQ-DPC-011]`
- [ ] 创建 Conventional Commit 并推送 `origin/fix/deployment-dependency-closure` `[REQ-DPC-012]`
- [ ] 记录真实 cold-cache/offline/Tesseract binary/ColPali GPU forward 未执行项 `[REQ-DPC-012]`
