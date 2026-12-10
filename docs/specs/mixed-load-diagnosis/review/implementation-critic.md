# Implementation Critic — Mixed Load Diagnosis

**对象**：`tests/integration/run_mixed_load_probe.py`、`test_mixed_load_probe.py` 与冻结设计。  
**模式/日期**：独立冷路径 critic / 2026-11-06。未运行模型或测试，未改实现，未读本轮其他实现评审。

## Summary

Critical 0；High 0；Medium 2（均已最小修复并有针对性红绿）；Low 0。**当前未处置阻断 0，可冻结执行既定 8 API。** 两项先记 verified-by-test，修复 commit 待冻结后补；不要求新矩阵或新增质量门槛。

## Findings

### F-MLD-01 — Initial listener failure loses the four planned scene records

- **id**：F-MLD-01；issue (blocking, must-fix)
- **severity**：Medium。仅冷工具环境失败记录，不改变生产降级；按 critic §2 冷路径例外评为中等，不提升为热路径 High。
- **location**：`tests/integration/run_mixed_load_probe.py:183–187`；设计 REQ-005 的环境失效/未执行 None 收束。
- **symptom**（修复前）：初始 `/api/version` 出现 ConnectError/读取超时，调用位于下方 try/finally 之前，直接抛出；尚无 `execution.json`，四场 None 占位循环不会执行。
- **impact**：协议明确包含监听不可用的停止分支，但该分支丢失计划槽及失败原因，且未进入替换函数的还原路径。不会误发 QA，但不能完整交付固定计划的不可用记录。
- **root_cause**：只将返回了 JSON 的版本不匹配转为 environment_failure，没有捕获初始探测的传输失败。
- **recommendation**：将这个探测纳入既有保护/还原范围；捕获其可观测异常并记录原因，置 environment_failure，继续已有四场未执行占位，不重试或补跑。
- **verification**：一条 MockTransport ConnectError 回归：零 QA 场景执行，execution 四项均为 unexecuted_environment_failure、runner_exit=None，并保留探测错误。
- **status**：verified-by-test — `test_controller_records_all_unexecuted_slots_when_initial_listener_is_down`；修复 commit 待冻结后补。

### F-MLD-02 — Fast arrival delay restarts after the waiting task wakes

- **id**：F-MLD-02；suggestion (blocking)
- **severity**：Medium。仅固定实验到达契约偏移，不改变生产请求；按 critic §2 冷路径例外，不按热路径 High。
- **location**：`tests/integration/run_mixed_load_probe.py:59–61`；设计 REQ-001 和 deep HTTP 启动后固定 30 秒到达。
- **symptom**（修复前）：若 Fast 任务在 deep_started 后已过 3 秒才恢复，scheduled 仍写 deep_started+30，但随后又 wait(30)，实际到达至少为 +33 秒。现有测试仅验证传给 wait 的常数 30，没有验证剩余时间。
- **impact**：计划时点与实际工作负载产生可避免的漂移；记录实际时刻虽能揭示它，却没有实现已冻结的定时规则。
- **root_cause**：相对等待从 Fast 唤醒时起算，而非相对已保存的绝对计划时点。
- **recommendation**：等待 `max(0, scheduled_monotonic - time.monotonic())`；保持独立 released/http_start 记录，不增加等待或补发请求。
- **verification**：受控时钟让 Fast 恢复时已过 3 秒，断言等待剩余 27 秒；计划时点已过时等待 0 即可，不用真实 sleep。
- **status**：verified-by-test — `test_mixed_arrival_is_fixed_while_deep_request_remains_active`；修复 commit 待冻结后补。

## Confirmed Boundaries

- **praise (non-blocking)**：runtime_environment 先写完整 common_flags，run_acceptance 随后应用 C3 的 policy_environment，使 CONTROL=true；batch contract=false、batch_size=1 明确固定，control_call_experiment 保留原 T0/观察器及其余关闭项。完整 protocol 路径传入，17 corpus 未退回内置集。
- **praise (non-blocking)**：每题强制 case.mode；isolated Fast 等 deep_done 才发布自身 arrival，mixed 不等待 deep_done。released/http_start 分列，run_one 计时从 semaphore 获得后开始，不把隔离场景未提交时间塞入 Fast 用户等待。
- **praise (non-blocking)**：原始 ttft 留作 transport_first_body_ms；预算停止、block、资料发布不可用与失败派生 effective=None；单纯 answer_validation.degraded 不自动剔除已发布正文。未把旧 U5 全面通过或自动 quality_pass 当本轮准入。
- 物理请求捕获在子进程沿用既有 observer，SDK 自身重试不被工具补跑替代。工具不执行 E3/E5 冻结 prompt 分支；无依据为历史六项提示对照失败扩大本次修改。
- 初版五个测试实例覆盖模式、隔离/混合分派、有效正文 None、配置/语料和已返回 identity_stable=false 的四场收束；两条缺口已加入针对性断言并静态确认，见下。其他关联测试结果沿用主线程提供的记录，本 reviewer 未复跑。

## Fix Verification

- 已独立静态核对 F-MLD-01：版本读取在外层 try/finally 内，异常类型落入 version.error，再走四场 None 占位及函数还原。新增 ConnectError 回归断言四项状态/None 及 post/environment 还原。
- 已独立静态核对 F-MLD-02：等待改成绝对计划时点的剩余时长。受控时钟在 deep 启动后推进 3 秒，断言等 27 秒；未增加实验请求或重试。
- 主线程报告两条针对性断言先红 2 failed，再绿 17 passed / 20 deselected（1.69 秒），Ruff 通过；本 reviewer 阅读了修复与断言，未自行运行。validation/local-validation.md 当时仍为初版 16 passed 记录，以上补充明确区分修后回执，不抹去历史六项冻结提示失败。
