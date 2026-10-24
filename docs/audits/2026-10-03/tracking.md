# Audit Finding Tracking

> Remediation update (2026-10-03): 用户已授权并完成 25 项代码修复及新增复核边界，1371 后端 / 25 浏览器测试通过。最新状态、覆盖率限制和未提交说明见 [修复验证](../../specs/audit-remediation-20261003/validation.md) 与 [修复追踪](../../specs/audit-remediation-20261003/review/tracking.md)。下文保留修复前的审计证据与当时状态。

## Status Contract

本表是全项目审计的追踪入口，关联 [综合报告](report.md)、[Critic](critic.md)、[Defender](defender.md) 与 [验证摘要](verification.json)。它依据 `docs/specs/prompts/tracking.md` 保存发现 → 裁决 → 修复 → 验证/回归的关系，但不冒充尚未获得批准的功能 spec。

截至 2026-10-03，25 项去重后的问题均为 `accepted / open`：1 Critical、18 High、6 Medium。Defender 的 DEF-21 和 DEF-22 合并为 AUD-08，保留两个子场景的追溯。High 的定义遵循仓库对热路径和不可用语义的标准；可选路径仍须保留启用前提。

所有项目的 REQ、design 修订、修复 commit 与永久回归测试均为 `pending`，待用户确认分批修复后填入对应 `docs/specs/<feature>/`。表中“Verification”仅表示定位证据，不能拿它替代修复后的测试。“Accepted”表示发现成立，不表示已接受该风险上线。没有项目被标为 `closed` 或 `defended-with-alternative`。

## Traceability Matrix

| ID | Severity | Review reference | REQ / Design | Fix commit | Verification | Permanent regression | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AUD-01 | Critical | CRI-03 / DEF-07 | pending | pending | 真实 HTTP 状态机 + fake socket：请求先发送，关闭连接后未校验 peer 即返回标记 | pending | accepted / open |
| AUD-02 | High | DEF-03 | pending | pending | Milvus 删除抛错，真实 API 仍 success，内存 registry 被删除 | pending | accepted / open |
| AUD-03 | High | DEF-02 | pending | pending | Redis 删除失败，clear_session=True，恢复读取仍有 2 条消息 | pending | accepted / open |
| AUD-04 | High | DEF-05 | pending | pending | 实际 TS store + Promise reader：旧 done 把新会话回答覆盖为旧文本 | pending | accepted / open |
| AUD-05 | High | CRI-01 / DEF-08 | pending | pending | 真实 retrieve → generate：命中 1 条，父段 2334 tokens，保留 0 条且无模型调用 | pending | accepted / open |
| AUD-06 | High | CRI-02 / DEF-09 | pending | pending | 真实默认 graph：calculator_calls=0，计算问题进入 retrieval | pending | accepted / open |
| AUD-07 | High | DEF-20 / root probe | pending | pending | 2 chunks → 1 context，原始 ID 不匹配，包含 generation 已丢弃证据 | pending | accepted / open |
| AUD-08 | High | DEF-21/22 / root probes | pending | pending | error 增加、judge 指标消失均 PASS；无 baseline 且全失败时 CLI exit=0 | pending | accepted / open |
| AUD-09 | High | CRI-05 / DEF-11 | pending | pending | 第二次 warm hit 被修改，第三次仍读到 MUTATED | pending | accepted / open |
| AUD-10 | High | CRI-04 / DEF-10 | pending | pending | 同进程 A/B collection 实例查询相同文本，B 返回 A 结果 | pending | accepted / open |
| AUD-11 | High | CRI-06 / DEF-12 | pending | pending | async workflow 返回 accept，但 channel_status={}、identity=None | pending | accepted / open |
| AUD-12 | High | CRI-10 / DEF-18 | pending | pending | weak retry 的同步 transform 运行在活动事件循环；真实延迟未测 | pending | accepted / open |
| AUD-13 | High | DEF-01 | pending | pending | Redis 保存 True、history_count=2，list_sessions=([],0) | pending | accepted / open |
| AUD-14 | High | CRI-08 / DEF-16 | pending | pending | sync/async：2 claims 只判 1 条，faithfulness=1.0、degraded=False | pending | accepted / open |
| AUD-15 | High | CRI-07 / DEF-17 | pending | pending | mock connect 捕获两构造器仍用旧默认路径；没有连接真实数据库 | pending | accepted / open |
| AUD-16 | High | CRI-09 / DEF-14 | pending | pending | RAPTOR_ENABLED=false 下纠正重试仍调用 store getter | pending | accepted / open |
| AUD-17 | High | CRI-12 / DEF-13 | pending | pending | 相同 plan 的 graph sync/async use_ppr=[False,True] | pending | accepted / open |
| AUD-18 | High | CRI-11 / DEF-15 | pending | pending | Event 控制首次加载：第二请求误判失败，首请求随后成功 | pending | accepted / open |
| AUD-19 | Medium | DEF-04 | pending | pending | stale processing 改 failed 后，同一文档仍被 duplicate check 拒绝 | pending | accepted / open |
| AUD-20 | Medium | DEF-06 | pending | pending | 管理 POST 无凭据，fake 401 后 UI 仍更改模式 | pending | accepted / open |
| AUD-21 | Medium | CRI-13 / DEF-26 | pending | pending | 显式 model_name 被配置默认值覆盖 | pending | accepted / open |
| AUD-22 | High | CRI-14 / DEF-19 | pending | pending | MCP round-trip relevance≈0.9933 → None，chunk_id 丢失 | pending | accepted / open |
| AUD-23 | Medium | DEF-23 | pending | pending | 静态核验 workflow 的 runner、模型准备和 baseline；未执行远端 CI | pending | accepted / open |
| AUD-24 | Medium | DEF-24 / root probe | pending | pending | 读取项目配置调用 pytest 过滤器，ResourceWarning 仅记录而不抛错 | pending | accepted / open |
| AUD-25 | Medium | DEF-25 / root audit | pending | pending | 当前锁文件的 npm audit exit=1，1 high + 1 moderate；应用利用未证明 | pending | accepted / open |

## Proposed Regression Contracts

以下是待批准并固化的验证目标，不是已存在或已通过的测试。测试文件应放在 `tests/`，按对应阶段补齐单元、进程内 E2E，前端变更加 Playwright。

| Stage | Findings | Required regression behavior |
| --- | --- | --- |
| A | AUD-01 | 外部工具默认关闭；所有 peer 校验在请求发送前完成，DNS 变化/关闭连接/未知 peer 均拒绝，响应读取受限 |
| A | AUD-02/03/13/19 | 删除失败可见且保留恢复定位；服务恢复后内容不复活；正常 Redis 会话列表完整；失败上传允许安全幂等重试 |
| A | AUD-04/20 | 切换会话后拒绝旧 token/done/error/finally；管理请求鉴权失败不能改变成功状态，保留后端安全边界 |
| B | AUD-05/06 | 预算内保留有效 child 和一致引用；普通工具、检索工具、多 tool calls 各有正确的执行与结果 ID |
| B | AUD-07/08/14 | 检索与生成分别消费正确证据集；缺失分保持 None；执行成功率、judge 覆盖率下降可被门禁识别，缺基线显式处理 |
| B | AUD-15/24/25 | 默认 getter 只连接测试临时路径；ResourceWarning 规则实测生效；兼容更新后 dependency audit 与渲染回归通过 |
| C | AUD-09/10/11/12 | warm hit 深层修改不污染后续请求；collection 身份隔离；多 task 诊断不串扰；变换等待不阻塞其他请求 |
| C | AUD-16/17/18 | 关闭开关约束纠正重试；显式 PPR plan 在 sync/async 一致；并发首次加载等待同一结果并安全降级 |
| C | AUD-21/22/23 | 显式模型参数优先级稳定；MCP 证据往返保持身份与分数语义；真实评测具备 readiness 和可信 baseline |

## Closure Gate

用户确认后先写对应 requirements/design/tasks，再做独立设计评审和失败测试。修复之后填入真实 commit、实际执行命令/结果及永久回归位置；Critical 必须 closed，High 必须 closed 或有已落地且经验证的等价替代，才能满足仓库相应合并门禁。不能仅凭本轮 1210 个选中用例的通过证据关闭这些测试尚未覆盖的缺陷。
