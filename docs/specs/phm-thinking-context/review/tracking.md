# Tracking

## Design Review

| ID | Severity | Requirements | Decision | Design revision | Commit | Verification | Permanent regression | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | Medium | REQ-005 | accepted | v1 原生41/45且工具18/18；PHM独立9案/27事实 | 00e64ec | 新入口24项回归通过；独立critic/defender补审通过；实际留出待执行 | test_native_thinking_holdout_requires_joint_45_and_18；test_thinking_phm_holdout_keeps_nine_cases_and_27_facts | open |
| F-02 | Low | REQ-001 | accepted | v1 同 case.seed，未证 GPU 位级确定 | 0560d02 | Phase A的45对初始实发请求仅think不同，种子逐对一致；原文及826文件SHA已归档，报告保留非位级确定性限制 | test_p7_changes_only_thinking_from_p5；Phase A实际请求核验 | closed |
| F-03 | High | REQ-003, REQ-006 | accepted | backend-design §Frozen Protocol 4 增当前加载实证门禁 | e62dbcc / a99b30b | 门禁及未知版本/daemon与load替换清理修复完成，135项组合回归通过；实际0.34 Qwen加载待执行 | test_phm_backend_load_gate.py；test_backend_load_failure_cannot_be_scored_as_model_failure；test_restarted_backend_same_model_must_not_be_unloaded | open |

两位独立评审确认剩余 Critical/High 设计阻断为0。此处不预先关闭实现或模型验收项。

背景和后端设计补审分别归档为 `padding-{critic,defender}.md`、`backend-{critic,defender}.md`。实现审查见 `ablation-implementation-{critic,defender}.md`、`backend-implementation-{critic,defender}.md`。F-03实现审查剩余C/H为0，修复已提交，但实际新加载证明尚未完成，保持open；不以密封验证替代真实准入。

## Phase A Engineering Evidence

- Red: `uv run --frozen --no-sync pytest tests/unit/test_phm_optimization_profiles.py -q`，2 failed /23 passed；两个失败都因 P7 尚不存在。
- Green: 使用禁dotenv、loopback无服务端口与离线模型环境，运行上述 unit 文件及 `tests/e2e/test_qwen35_focused_defender_e2e.py`，34 passed。
- Ruff 0.16.4 check/format-check：本次三个修改Python文件均通过。
- 原文日志：`data/phm_system_eval/thinking-context-v1/p7-{red,green}.log`。配对冻结证明：`phase-a-registration.json`，两组45份case文件SHA完全相同，仅generation.thinking不同。
- Phase A模型90案与后续完整测试矩阵已完成；工程通过不代表模型质量通过。

## Phase B Engineering and Registration

- P8–P12及背景转换已实现，独立评审核验75份提示语料和72份背景语料的冻结字节/真实tokenizer计数。合法但无法校准的负控已经固化，失败不留下输出目录。
- 转换源码精确副本及全部变体manifest登记于 `phase-b-code-snapshot/` 与 `phase-b-registration.json`；首次正式推理前已校验transform SHA。新后端公开下载因速度较慢被显式停止，已核实控制器exit130及自有daemon停止，保留分片；不是将观察超时当终止。
- 门禁红绿日志：`backend-gate-red.log`、`backend-gate-e2e-red.log`、`backend-gate-review-red.log`、`backend-cleanup-load-red.log`；最终组合 `backend-gate-review-green-final.log` 为135 passed。未知版本与同daemon下替换load的清理缺口先复现再修复。
- 新留出联合门槛：`acceptance-red.log` 15 failed /9 passed → `acceptance-green.log` 24 passed；旧12案入口保留。评审见 `acceptance-implementation-critic.md` 和 `acceptance-defender.md`。
- 完整矩阵：`uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q`，1655 passed /9 skipped /3 warnings，124.03秒，exit0。采用禁dotenv、离线模型、loopback无服务API的密封环境。日志 `full-matrix.log`；警告来自jieba/pkg_resources和SWIG，未将其隐瞒为零警告。
- Ruff0.16.4对本阶段10个Python文件检查通过；矩阵之后仅将一处测试函数签名按formatter换行，不改变测试行为。没有前端/业务热路径改动，不新增UI测试。
- 当前Phase B仅在旧0.24后端正式执行；新0.34加载、模型质量门槛、真实PHM与最终清理仍按原计划分别验证。

## Phase B Results and Next Registration

- 九条件147案全部完成，unknown与未执行均0。独立 `phase-b-{critic,defender}.md` 审查新增C/H为0；2025项SHA、317次真实生成、170个工具事件与原始评分逐项一致。质量失败完整保留，不将status=completed当作严格通过。
- P11→P12仅扩大输出预算，QA严格2/9→3/9；P5背景替换9/18→18/18，九恢复中八对供应端usage相同。P5/P7各有三对供应端差1 token，报告已同时说明；不改冻结语料或结果。
- 后端30案事前登记于 `backend-registration.json`，代码快照和旧后端同题SHA已核对。12份真实PHM语料及15次计划执行（6次对照、9次留出）登记于 `live-corpus-registration.json`，尚未模型运行或入库；候选选择必须先于留出执行。
- 评测实施按 e62dbcc、a99b30b、0560d02、80f96b9、00e64ec 分阶段提交，工作区代码字节与已通过矩阵的版本一致（除已记录的格式换行）；没有修改业务热路径或外部组件。
