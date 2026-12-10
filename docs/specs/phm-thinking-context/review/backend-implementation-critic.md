# Critic Report — Backend Load Gate Implementation

**Review target**: `scripts/model_capacity/focused_backend.py`、`focused_eval.py` 的LoadGate接入、`tests/unit/test_phm_backend_load_gate.py` 及两份focused进程内E2E；对照 `backend-design.md` 与既有F-03。
**Review mode**: 独立冷路径实现审查，保留完整finding schema；不涉及生产热路径或新的业务诊断算法。
**Review date**: 2026-09-14。
**Method**: 静态读源码和持久测试日志；经主Agent授权，在临时目录对两个具体疑点运行一次实际run/LoadGate的全mock轻量反例。HTTP、GPU、tokenizer与/proc均由受控对象替代，真实HTTP/GPU调用为0，耗时0.073秒。没有运行pytest、模型、服务、构建或下载，没有修改实现、测试或原始结果；只写本报告。

## Summary

- 新增Critical: **0**；当前剩余High实现阻断: **0**。
- 原F-03的加载证据方案已实现。本轮独立发现其版本分派和失败清理的两项边界仍不完整，主Agent已补永久红→绿并修复，见下文。
- **Admission**: 当前实现可进入所选新后端的独立准备与正式预热核验。135 passed是密封工程证据，不证明本机0.34已经装载成功、提升质量或满足共享PHM资源预算。F-03仍须保留实际加载证明和commit/tracking收尾，不提前标closed。

## Finding Follow-up

### F-03 — Unknown version and replaced ownership must not bypass the load gate

**issue (blocking, must-fix); fixed implementation verified in this review**

- **id**: F-03，沿用 `backend-critic.md` 的原始High；以下为同一加载证明/归属门禁的实施边界，不另起重复编号。
- **severity**: High；按critic模板§2(a)，正常路径正确，但未知版本与进程替换后的清理路径会绕过已设计的有效测量/资源归属约束。影响限于评测冷路径，未修改生产热路径，不按生产Critical升级。
- **location**: 修前 `focused_backend.py:14–16`、`focused_eval.py:519–522,601–609`；修后对应 `focused_backend.py:14–20,118–136`、`focused_eval.py:598–612`。涉及AGENTS§0.3的unknown语义、§7回归纪律及backend-design的当前所有权要求。
- **symptom**: 第一反例让实际run收到 `/api/version={}`，旧classifier返回False，仍发出1次warmup。第二反例在已绑定daemon的warmup后将同PID的start_ticks从11变99、API仍返回相同model/digest；实际LoadGate报 `backend_owner_changed`，旧finally仍发送 `{"model":"fixture","keep_alive":0}` 并标unload_confirmed=true。两者均用实际函数全mock复现，未启动HTTP或GPU。后续永久负控还覆盖daemon不变但llama子进程被替换的同类清理反例。
- **impact**: 未知后端可能进入只凭旧API比例的测量路径；门禁虽然将失败清为空分并停止，清理仍可能卸载另一个已替换owner的同名同digest驻留。模型digest相同不能证明该进程/加载属于本次运行。
- **root_cause**: 版本classifier把无法识别当作旧后端；finally沿用标签/digest级清理，未使用新门禁已经获得的daemon和子进程身份。
- **recommendation**: 版本必须先验证合法形状，缺失/未知在ownership和warmup前拒绝；旧0.24.0保留原路径。cleanup先核验绑定daemon，发送卸载前再核验完整当前load；任何不匹配记录清理未确认且不发送请求。该最小修订已实施，load_gate也已在try之前初始化为None。
- **verification**: 永久 `test_unknown_backend_version_cannot_select_legacy_path` 覆盖空值、controlled、None、残缺版本与v前缀；`test_restarted_backend_same_model_must_not_be_unloaded` 参数化daemon/load替换，断言unloads为空、unload_confirmed=False并留错误类型。持久 `backend-gate-review-red.log` 为6 failed；`backend-cleanup-load-red.log` 为1 failed、1 passed；修后组合 `backend-gate-review-green-final.log` 为135 passed、2.68秒。本reviewer独立读回修复与这些日志，没有重跑pytest。
- **status**: verified-by-test-test_unknown_backend_version_cannot_select_legacy_path / test_restarted_backend_same_model_must_not_be_unloaded；原F-03的commit、实际新后端准备证明及tracking仍pending，不标closed。

## Evidence and Ownership Controls

**praise (non-blocking)**: `parse_load`未使用/api/ps作为加载证明。它要求唯一正数N/N模型层offload、唯一65536总/每序列context、单序列、flash attention enabled、正数CUDA model/KV/compute buffer、CPU model及CUDA_Host compute记录，并拒绝非GPU正数KV与非f16 K/V。返回值保留CPU辅助分配，`physical_gpu_fraction=None`，没有将“全部模型层offload”伪称为所有物理分配100%在GPU。

LoadGate构造时核owner版本与指定endpoint、boot/PID/start_ticks/cwd/argv和二进制SHA；校验自有权重实际字节SHA，并记录后续stat身份。已有llama-server子进程不被接管。日志记录设备/inode、起始长度及原前缀SHA，check只接受起点之后的唯一加载起始命令，要求它与当前daemon下唯一llama-server的argv逐字一致，再校验实际权重路径、context、并行数与KV参数。初次通过后固定子进程及解析指标，PID/start_ticks改变、重复加载、轮转、截短、旧前缀改变或命令不符均拒绝。

这些控制适用于本次专用进程和本地原始日志，不是抵御拥有同等本地文件权限者主动伪造证据的安全边界。重量级模型字节只在门禁构造时计算SHA，后续使用既定文件stat；冻结权重、归档来源及不在测量中修改文件仍是实验前提。

## Dispatch, Unknown and Legacy Path

run在已知空驻留后检查版本。新后端未给proof不会取得模型ownership或开始warmup；给proof时先构造gate，随后保存配置、owner及配置SHA，代码快照包含focused_backend。预热仍使用既定profile、32输出与Thinking=false，先核模型/digest/exact64K及GPU采样，再核当前load并复制原始预热日志，之后才进入计分案。

execute_case在最多六次生成中的每次调用前、响应保存后执行load_check，因此工具续轮也受约束；证明失败保留response/raw文件，score=None、status=unavailable、safe_to_continue=False。run立即停止后续案并保存not_executed，不把证据失效当作模型0分。原GPU采样768MiB余量、实际usage、截断检查、全案180秒及grader未被这一增量改写。

旧0.24.0不用LoadGate，其请求policy/options、工具协议、采样、评分和原有digest清理契约保持。旧测试中无实际版本语义的controlled fixture已改成0.24.0以继续验证原目标；这不是把无法确定版本的实际响应视作合法旧后端。新版本所需门禁也不能被省略proof参数静默关闭。

修后的cleanup先验证daemon，在确实需要卸载时再验证完整load；daemon或子进程替换都会停止清理。若证据损坏导致无法确认拥有对象，保留未确认状态，后续编排应按既定规则停止并重新人工/外层核验，不自动清理外来资源。

## Read-only Test Evidence

| Persisted log | Read-back result |
| --- | --- |
| `backend-gate-red.log` | 1 collection error，0.06秒；当时focused_backend尚未存在，仅代表初始缺实现，不能称已复现物理驻留误报。 |
| `backend-gate-green.log` | 19 passed，3.46秒；当前加载格式、缺buffer、错误context/KV/层数、旧身份/日志及命令。 |
| `backend-gate-e2e-red.log` | 3 failed、14 deselected，2.21秒；每次生成门禁尚未接入的红。 |
| `backend-gate-green-integrated.log` | 47 passed，2.32秒。 |
| `backend-gate-green-final.log` | 104 passed，4.68秒；包含profile/padding既有验证，不能与其他组合数相加为独立测试数。 |
| `backend-gate-review-red.log` | 6 failed、31 deselected，3.84秒；本轮未知版本/替换owner。 |
| `backend-cleanup-load-red.log` | 1 failed、1 passed、12 deselected，3.89秒；只核daemon仍会误清理被替换子load。 |
| `backend-gate-review-green-final.log` | 135 passed，2.68秒；上述修订后的组合证据。 |

路径均在 `data/phm_system_eval/thinking-context-v1/`。密封进程内E2E使用client fixture确认应用正常启动，并由受控backend/proof测试执行与清理；它们没有证明真实llama-server已通过。除了前述两个有界全mock复现，本reviewer没有执行测试命令。

## Remaining Real-run Boundary

正式新后端案前仍须验证下载到自有目录的固定权重SHA/大小、所用二进制/owner/端口、与本次预热绑定的实际llama日志和GPU采样。当前测试使用真实格式的受控日志；实际日志字段若不满足门禁，应按unknown停组，不为通过而忽略缺项或沿用旧日志。原始server日志及每轮证明须一同保留，配置SHA不是原始日志的替代。

新后端的30案仍只与旧同seed1101的对应30案配对，不与旧完整45案率直接相除。API显存比例只作辅证；实际全部层offload不代表CPU辅助buffer为0，也不保证延迟改进。后端栈、默认值和解析器同时可能改变，不能把改善或退化单归因于presence参数；旧PHM和共享证据不自动转移。

**Final position**: F-03当前实现的两个独立复现失效边界均已有最小修复和永久回归，剩余C/H实现阻断为0；允许进入已冻结的新后端准备与实际加载核验。实际装载、模型质量、独立留出、真实PHM和commit闭环继续各自验收。
