# Review Tracking

## Pre-implementation Gate

critic与defender分别独立审阅设计；v2接受F-01/F-02，补充真实兼容与原始响应观察计划。设计问题的修订不冒充真实测试已通过，以下验证项在交付前保持门禁。无Critical。

| Finding | Severity | Requirement | Decision | Design | Commit | Validation | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001/005/008 | accepted | v2 Stage 1 | pending | 新9B control A + Thinking检索工具闭环，待执行 | tests/unit/test_model_config.py、test_control_call_policy.py；tests/e2e/test_control_policy_e2e.py，待扩展 | accepted-by-defender; validation pending |
| F-02 | Medium | REQ-005 | accepted | v2 Stage 1 / Validation | pending | 同题A/F原始响应、物理尝试数与执行状态分开，待执行 | 复用capture_hooks及现有请求捕获回归；冷路径观测不改变在线逻辑 | accepted-by-defender; validation pending |

## Scope

新模型迁移与Fast候选是两个独立因素。主试验216次，无论开发门槛通过与否均完成留出诊断；失败不推广，所有优化默认false。第3/4步本轮只定义继续条件。

## v3 Review

critic/defender在留出调用之前独立同意改为14A/9F的部署组合对照，补14F开发六题，保留9A有效失败，跳过C/R/CR。两位评审均人工复核9F六题完整且引用支持。完整裁决在计时结束后归档。

新增交付边界：9F通过不能批准9A默认运行态；当前请求4096不能冒称有效cap4096。主试验通过后才可进行精确默认配置启用的独立设计/回归，否则不部署已知失败组合。F-01/F-02的真实验证仍pending。

## v4 Setup Boundary

原主试验准备失败已保留，0实际模型问答；36条unmeasured占位不算模型0分。critic发现indexed发布早于finally close，因此串行状态轮询需加隔离runtime完整调用锁及最后identity屏障。defender认可准备调整与原记录分开，不改变题目/提示/问答并发。正式红绿与模型重启待执行。

## Final Gate — 2026-10-25

上文pending保留为编码前时点记录，以本节为最终状态。critic与defender独立完成设计和实施终审，并分别逐条审核84条比较、132条其他答卷。最终结果：性能门槛通过、质量门槛未通过；模型名称迁移已实现，优化默认关闭，9A未获运行验收。没有Critical。

| Finding | Severity | Requirement | Final disposition | Implementation / evidence commit | Verification | Permanent regression / fixture | Status |
|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001/005/008 | 实际补齐control与Thinking工具闭环；兼容仅部分成功，保留安全降级，不批准9A部署。 | c743cd5默认迁移；7748489空content回归；不是把模型缺陷标为已修复。 | control intent7/8、grade6/6；Thinking真实tool_call及回执、最终1.8MPa、160.289秒、7HTTP、judged1/unknown1；两评审核验原件。 | test_empty_content_with_reasoning_keeps_intent_unknown sync/async；原None/force_rag/partial grounding回归；thinking-compatibility.json；62/100定向及2094全矩阵通过。 | defended-with-alternative |
| F-02 | Medium | REQ-005 | 请求意图与原始响应观测分开；不推断隐藏计算为零。 | c005ec9既有HTTP捕获/开关契约；本轮只读重放证据raw-thinking-comparison.json。 | 同题A/F各1HTTP；200/stop；A有5024字符reasoning、F无该字段且均有正确正文。 | 原HTTP参数/400兼容回退/物理计数回归继续通过；仅冷路径观察，无新增在线模型调用。 | closed（有界观测项） |
| F-03 | High | REQ-002/005/006 | 冻结质量门槛失败：英文缺明确关系，F9新增来源范围不准确；优化不推广，失败全部保留，后续修改需要新独立留出。 | c743cd5未开启优化；a0698aa保留有效9A失败及部署组合边界；本轮无prompt修复commit，不宣称缺陷已关闭。 | 216条独立语义审计：A14 64/108、F9 78/108；英文两臂各0/6，F9来源范围退步6次；见quality-summary及两报告。 | holdout-comparisons.json、paired-corpus.json冻结案例永久保留；逐样本裁决随evidence-20261025.tar.gz归档。它们是评测回归，不冒充可让随机模型永远通过的单元断言。 | defended-with-alternative（仅接受不推广处置，缺陷仍未解决） |

## Reproduced Setup Issue

v4发现indexed发布早于finally清理，且下一次upload重复检查位于后台锁外。d967708先补设计并独立评审，7748489实施逐文档上传→indexed/原件→同锁identity→下一上传，锁包含完整同步处理和finally。旧准备失败0正式问答/36 unmeasured与后续216次分开保存。

验证：test_fixture_ingestion_waits_for_index_and_cleanup_before_next_upload与test_setup_lock_includes_cleanup_and_identity_barrier，红4失败→绿100通过；Event控制清理、异常释放，不用sleep猜时序。正式12场景准备成功，问答c1/c4不变。关闭的是隔离评测准备缺陷；生产Milvus连接所有权未在此处修复或扩大实现。

## Final Verification and Delivery

- 全后端：2094 passed、6 skipped、3 warnings / 302.94s，exit0；此后只整理stdlib import及文档/产物。
- Ruff对11个变动Python文件check及format --check通过；全部日志随证据包归档。
- 无新增prompt候选，无golden内容修改；已有golden/JSON/SSE/PII/None回归在矩阵内通过；无前端改动。
- critic.md与defender.md最终章节分别由独立子Agent撰写；完整样本审查和配置/预算边界已合并到validation/results.md。
- REQ-002仍不达标，不能用测试矩阵通过替代算法质量通过。其余本轮实施/验证交付完成；第3/4步只给进入条件，未授权或实施。
- 本地模型名配置已更新，8000端口无后端监听；没有启动/重启服务、push或PR，未暂存用户AGENTS.md变更。
