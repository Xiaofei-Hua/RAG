# Tracking

## Design Review

| ID | Severity | Requirements | Decision | Design revision | Commit | Verification | Permanent regression | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | Medium | REQ-005 | accepted | v1 原生41/45且工具18/18；PHM独立9案/27事实 | 00e64ec / 2ec0837 / 067a85b | 原生30/45且工具18/18；PHM报告9/9、链9/9、事实24/27；两项联合门槛均按冻结规则失败，结果双审C/H为0 | test_native_thinking_holdout_requires_joint_45_and_18；test_thinking_phm_holdout_keeps_nine_cases_and_27_facts | closed |
| F-02 | Low | REQ-001 | accepted | v1 同 case.seed，未证 GPU 位级确定 | 0560d02 | Phase A的45对初始实发请求仅think不同，种子逐对一致；原文及826文件SHA已归档，报告保留非位级确定性限制 | test_p7_changes_only_thinking_from_p5；Phase A实际请求核验 | closed |
| F-03 | High | REQ-003, REQ-006 | accepted | backend-design §Frozen Protocol 4 增当前加载实证门禁 | e62dbcc / a99b30b / 0dee41f | 真实新加载及30案已完成，100次调用前后检查；永久门禁回归、1657项完整矩阵通过；backend-results双独立审查C/H为0 | test_phm_backend_load_gate.py；test_backend_load_failure_cannot_be_scored_as_model_failure；test_restarted_backend_same_model_must_not_be_unloaded；test_real_cuda_host_model_is_host_memory | closed |
| F-14 | Medium | REQ-004, REQ-006 | accepted | IoTDB旁路、历史事实probe和原生/RAG因果路径分开表述；补明合成数据与工作流辅助范围 | 067a85b | final-phm-results critic/defender独立核9案、27事实、106请求、36私有回执、两套GPU与清理；remaining C/H=0 | 派生artifact七来源SHA、九result SHA与固定分母纯数据复算 | closed |

两位独立评审确认剩余 Critical/High 设计阻断为0；该设计阶段当时不预先关闭实现或模型验收项，最终状态见后续闭环章节。

背景和后端设计补审分别归档为 `padding-{critic,defender}.md`、`backend-{critic,defender}.md`。实现审查见 `ablation-implementation-{critic,defender}.md`、`backend-implementation-{critic,defender}.md`。F-03实现审查剩余C/H为0，修复与当前新加载证明均已完成；真实30案及双独立结果审查见后文，F-03 closed。不以密封验证替代真实准入。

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
- 后端30案事前登记于 `backend-registration.json`，代码快照和旧后端同题SHA已核对。12份真实PHM语料及15次计划执行（6次对照、9次留出）登记于 `live-corpus-registration.json`；六次控制已于2026-09-15完成，新9案仍未入库或执行，候选选择必须先于留出执行。
- 评测实施按 e62dbcc、a99b30b、0560d02、80f96b9、00e64ec 分阶段提交，工作区代码字节与已通过矩阵的版本一致（除已记录的格式换行）；没有修改业务热路径或外部组件。

## Live Control Transfer

- 重启后以新boot/PID/start_ticks恢复自有服务，实际SQL、256行读回、新算法POST、RAG共享驻留均重新核验。P0/P2六案实际链均通过；严格报告2/3与3/3，全程事实18/18与16/18，严格probe答案契约6/9与7/9。P2的JSON语法本身9/9，两个null错误属于事实失败。仅一个控制种子，不替代留出。
- 首个P0/4K的运行目录错配导致原null；保留该结果，按同次12份原始流派生校正，未重跑或改评分。`live-provider-recovery-{critic,defender}.md`独立评审均新增C/H为0，41项来源SHA及纯函数重算一致；该案只计一次。
- `phm-thinking-context-live-controls.json`归档六案、71份供应端请求及554项SHA。P2的21个工具调用首次后续请求全部逐字节保留原推理；活动服务日志另做冻结副本，后续日志增长不破坏证据SHA。
- 六案评审查出采样描述与实际请求不符：71条请求的temperature=1、top_p=0.95、max_tokens=4096相同，两别名采样参数也相同，reasoning_effort为none/high。已更正报告和派生artifact，保留原登记及勘误；不改原始证据或评分。独立会话、真实工具回包、固定顺序仍限制因果比较。
- `live-controls-{critic,defender}.md`独立结果审查均新增C/H为0；F-04 Medium采样描述已接受勘误并复核，原分及全部554项SHA保持一致。严格问答指标同时要求裸JSON和正确字段/类型/值。
- 该阶段交付时新0.34加载、45案原生及9案PHM留出、RAG生成HTTP检查和最终清理未完成；不关闭F-01/F-03或声明最终模型验收。六案结果与F-04勘误已提交2243e0c。

## RAG HTTP and Cache Reuse

- 新九案真实RAG HTTP完成，18实发请求/响应、155项SHA、509个GPU样本由`rag-http-{critic,defender}.md`独立核验，新增C/H为0。none三个最终答案/五个重复事实出现项，high/default各两个/四项；两个4096 length空content导致RAG502，不掩盖为成功。三条流式usage缺失保持null。
- 通过正常copy/push到literal loopback临时registry，27.18秒复用原模型；完整四层SHA和原manifest通过，权重互联网下载0字节，首次registry工具镜像下载单列。临时alias删除且原模型digest不变，registry停止，不修改原目录权限或系统daemon。
- 首个新后端预热READY，但parse_load误拒CUDA_Host model545.62MiB，正式0案；原null/cleanup失败保留，独立重新核验daemon/load身份后清理。修复三段式为`docs/specs/phm-load-gate-host-buffer/`，须红绿/补充冻结后重开正式30案，F-03仍open。
- 45案原生与9案PHM新留出、RAG温度/预算优化及最终审计仍未完成。

## Backend Comparison Closure

- 独立0.34执行目录`backend-v034/execution-host-buffer-v2`已完成P5/P7各15案；原先误拒CUDA_Host的零案尝试保留。30对初始请求和case字节相同，60答案重评分一致；P5/P7新旧均严格7/15，P7均8/9问答耗尽。
- 当前加载取得34/34层、65536单序列、f16；100次调用前后证明、876完整GPU样本、两次profile卸载与daemon空驻留后停止已核验。物理GPU比例保持null，不把CUDA_Host模型字节说成全在GPU。
- F-03的修复commit、永久正负回归、完整矩阵和真实加载证据链已齐；双独立审查见`backend-results-critic.md`与`backend-results-defender.md`，新增C/H为0。关闭仅指测量准入，不代表模型达到质量门槛。
- 原补充登记引用的25份源码/规范/测试/日志已在`backend-v034/host-buffer-amendment-snapshot/`按原SHA归档；后续P13改动不篡改旧登记或旧源码快照。新P13协议独立于原30案。
- 新45案原生与9案PHM留出、RAG温度/预算优化及最终审计仍待完成。

## Final Native Holdout Results

- 冻结P12原生45案全部执行且无未执行/null：4K、8K、16K分别严格10/15，合计30/45，未达冻结的41/45联合门槛；工具案分别6/6，合计18/18，仅工具单项通过。失败原文及固定分母完整保留。
- 13案在服务端明确`done_reason=length`、`eval_count=8192`且最终content为空；另两案分别是事实与来源同时错误、单一source字段拼接两个编号。JSON语法32/45、schema 31/45、非来源事实31/45、严格30/45分别登记，不回写评分。
- 三档同分不表示等效：4K到8K有2升2降，8K到16K有1升1降。15个配对基础场景、单次顺序实验不足以给出统计等效结论；实际最大输入15987 token，也不能外推到填满64K。
- 81份原始生成流、36个工具事件、162份逐生成身份和3764个GPU样本由独立critic/defender纯数据复算一致，新增C/H为0。峰值显存12322MiB、最小余量3981MiB；旧boot的自有daemon已卸载、空驻留并停止。
- 结构化结果归档为`docs/research/artifacts/phm-thinking-context-final-native.json`。模拟工具18/18不替代真实RAG、Java、数据库和算法链；该阶段F-01保持open，随后由下节真实PHM九案及最终联合审计关闭。

## Final Full PHM Holdout Closure

- 冻结seed41/52/63×4K/8K/16K九案全部获得终态，unknown与未执行均0；严格报告9/9、实际PHM链9/9、末轮事实24/27。报告及链门槛达到，事实低于25/27，联合验收按原门槛失败；F-01关闭表示评测任务与证据闭环完成，不表示模型质量通过。
- 分档末轮事实为4K 8/9、8K 9/9、16K 7/9；全部probe事实为15/18、15/18、13/18，严格probe轮次为5/9、2/9、2/9。每档三seed不足以证明显著差异、8K最优或长度等效；本轮最高实际输入29143，未测满65536。
- 106份provider记录均有终态和匹配的request/response SHA；36份选定业务私有raw回执、九次本轮直接算法执行及报告文件由双独立结果评审复算。IoTDB只作为旁路部署/健康证据，DM承担本轮CSV业务数据。
- runner 1121份GPU样本峰值14113MiB、最低余量2190MiB；独立controller 1131份样本峰值14088MiB、最低余量2215MiB。两套样本不混算，均无缺测且通过768MiB门槛。
- 完成后八个自有服务端口关闭、三算法实例/模板删除、三基础容器停止、临时P4 alias删除且模型空驻留；系统Ollama daemon与原模型缓存保留。临时控制器按`final-phm-runtime.md`在执行归档后删除。
- 原始完成记录SHA为`5944b5e225625b0156edfbe9d4160244fa5b68fdd66f24cf344c3f1525d74dbf`，固定分母`b9db9a3bb442b0a82c48fc8b63416fb251effc705c97a1f66822918cc7e9af30`，attempt ledger `123aafaa12103414d54a7f84525f4d040ac965028507fc2040b63138944236dc`，准入清单`00e9c4bf25ac04b8a7fe86bbac1d7d39a84ef01a202158cad9eea612c8a965c8`，正式日志`4f39dc5e253cb57c7486547c2229f0ce87b035eff255142493d6834d438420cb`。派生artifact及主报告提交`067a85b`；`final-phm-results-{critic,defender}.md`剩余Critical/High均为0，F-14文案边界已修正并关闭。
- 最终验证：控制器Ruff check/format-check通过，自检通过；固定分母与probe边界定向回归32 passed；离线完整矩阵`1728 passed, 9 skipped, 3 warnings`，116.16秒，exit0，日志SHA `4bf6fe80ae36604408194c1d801fd9a37f5bd8d10b3f01e4fbcb1dab79febdd8`。警告为既有jieba/pkg_resources和SWIG弃用信息，未记成零警告。
