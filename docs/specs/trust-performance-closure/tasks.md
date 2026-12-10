# Tasks

## Plan and Review

- [x] [REQ-011] 用户确认全部修复范围并建立持续目标。
- [x] [REQ-011] 保存工作区基线并撰写 requirements/design/tasks。
- [x] [REQ-011] 独立 critic/defender 并行评审并归档 tracking；后续逐阶段复评。

## Stage 1

- [x] [REQ-001] 布尔判定红测试、修复、sync/async/相关性回归。
- [x] [REQ-002] 声明覆盖 golden 与零核验未知语义；输出发布 E2E。
- [x] [REQ-003] AP 与未知覆盖红绿测试；评测语义版本记录。

## Stage 2

- [x] [REQ-004] 逐方面支持红绿测试与最终 kept-set 充分性。
- [x] [REQ-004] Fast/Thinking/MCP 边界验证；请求重置组合回归随 Stage 3。

## Stage 3

- [x] [REQ-005] 明确终态短路、请求预算/核验上限和观测设计复评。
- [x] [REQ-005] 单元/E2E、请求隔离、超时/取消回归；全矩阵复跑仍归 Stage 6。

## Stage 4

- [x] [REQ-006] 异步 hook 响应性与记忆向量身份复用红绿测试。
- [x] [REQ-006] 更新/删除/模型变化/空库降级验证；阶段 150 passed，最终矩阵另计。

## Stage 5

- [x] [REQ-007] 主索引部分失败、补偿与幂等恢复。
- [x] [REQ-008] 原件保存/重建/鉴权访问/删除设计复评与回归。
- [x] [REQ-009] HTTP/SSE/UI 引用定位、构建与 Playwright 截图。

## Stage 6

- [x] [REQ-001] 真实评分错键复现后的 JSON prompt、未知评分语义、签名与永久回归。
- [x] [REQ-010] 固定语料与隔离基线工具，记录代码/模型/语料身份。
- [x] [REQ-010] 真机分层成本与质量验收，明确人工业务盲测边界。
- [x] [REQ-011] 适用全量测试矩阵、静态检查、最终独立评审。
- [x] [REQ-011] CHANGELOG/API/工程契约更新，逐项归档验证结果与遗留限制。

## Validation Log

Stage 1：红 44 failed / 92 passed；复审红 4 failed / 51 passed；绿 229 passed。命令、golden 差异和边界见 `stage-1-validation.md`。此完成标记指实现及阶段测试；最终矩阵、评审闭环和分离提交另计。

最终验收：后端 1842 passed / 6 skipped / 3 warnings；前端构建及 Playwright 32 passed / 1 skipped；真机 48/48 受控规则通过、unknown=0，记忆六样本通过。最终代码/模型身份一致，配对暖查询 P50 约降低 15%（当前配置对照），详见 `stage-6-validation.md` 及 `validation/` 成品。critic/defender 对全部限定实现与验证接受；尚未创建 commit/PR，tracking 不伪标 commit-backed closed。Thinking 四并发首轮 P95 约 100 秒及缺少真实业务人工盲测仍是明确限制，不属于已实现行业领先的证明。
