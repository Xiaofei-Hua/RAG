# Implementation Defender — Mixed Load Diagnosis

**Date:** 2026-11-06  
**Decision:** 当前实现无未解决阻断；允许冻结固定 8 API 诊断。  
**Scope:** 独立只读核对新 runner/tests、已审设计及其复用入口；未运行模型或测试，未读取另一实现评审。

## Findings and Resolution

| ID | Severity | Decision | Evidence / verification |
|---|---|---|---|
| MD-01 | Medium | 修复已核实 | 初版 /api/version 探测在保护范围外，连接失败会遗漏四槽收据。当前 run_mixed_load_probe.py:183–197 将异常类型写入 version.json，沿既有环境失败分支记录四个 runner_exit=None，finally 恢复替换；test_mixed_load_probe.py:150 覆盖监听不可用及恢复。 |
| MD-02 | Medium | 修复已核实 | 当前 run_mixed_load_probe.py:60–61 以 deep sender 进入点 +30s 为绝对计划时间，等待剩余时间；test_mixed_load_probe.py:46 用已过3秒的受控时钟核验只再等27秒。未把事件消费时刻重新当作到达起点。 |

两处最小修正保持原范围，不要求新设计轮或扩充实验。上表记录本次已解决的实际行为问题，不遗留新增准入项。

## Contract Check

- **配置与语料：** wrapper 先应用 common_flags，run_acceptance.measure_scenario 再应用由 common+C3 生成的 policy_environment，故 CONTROL=true 正确覆盖初始 false；批量核验固定 false/B1。协议完整 17 篇 corpus 经原导入入口，两题 manual 未送入模型；本地 embedding/reranker 路径解析后与冻结路径相同。原 60s/1 次重试、180s 工作预算及 judge 并发2未改。
- **模式与到达：** ScenarioDispatch 按 case.mode 发送 thinking/fast，未沿用外层全局 thinking。isolated 等 deep 结束后才释放 Fast；mixed 使用独立到达计时及并发2。scheduled/released/http_start/ended 分列；http_start 是取得 semaphore 后进入 HTTP sender 的本地时间，不能冒充引擎执行开始。Fast 服务计时不包含它尚未到达前的 isolated 等待。
- **有效正文：** run_mixed_load_probe.py:24–36、168–172 分别保留传输 TTFT 和有效正文 TTFT。预算停止、block、明确不可发布、degradation 或传输失败返回 None；单独 answer_validation.degraded 不被误当不可用。准备失败先经原 normalize_unmeasured 保留原收据并将未观测字段置 None。
- **失败与收束：** 启动版本异常、预热后非全GPU及身份变化走环境停止分支；质量失败导致的旧 runner_exit=1 本身不终止其余固定场景，不要求旧 U5 先全部正确。四槽固定且无实验级题目重放，SDK 自身尝试仍由原观察器记录；只结束自有进程。
- **解释边界：** 代码未产生精确队列指标，也未将传输通知称为受检答案。旧 summaries 的口径在结果中明确提示；实际结果应使用 effective_first_body_ms 与完整正文，而非自动质量汇总作为人工裁决。

## Validation Record

执行结果由主线程提供，本审阅未重复运行：首次新测试因模块不存在为红，初版新单元5项绿；相关筛选16 passed / 20 deselected（1.68s）。本次两条实际回归先为2 failed，最小修正后定向17 passed / 20 deselected（1.69s），ruff 通过；源码及回归断言与该修正一致。

早先误跑全部历史 probe 的 28 passed / 6 failed 保留：六项属于 E3/E5 冻结旧提示与现行提示差异，不在新 wrapper 的 C3 调用路径中。本次没有修改那些历史脚本，也不把该轮称为全绿或扩为本诊断重新调提示的门槛。

仅准入已冻结范围的观测执行；没有授予调度有效、质量改善、精确排队比例或生产默认资格。
