# Implementation Critic — Engine Parallel Capacity

**Date**: 2026-11-06  
**Mode**: 独立冷路径工程复核；只读源码、协议和已有验证记录，未运行测试、模型或 GPU，未读取另一份实施评审。

## Decision

Critical 0 / High 0 / Medium 2 / Low 0；两项 Medium 已修复并有对应回归，当前未处置阻断 0。可冻结并执行既定 N1/N2/N2/N1 的 8 个真实 API；修复 commit 随冻结回填。此结论不代表实际两槽、收益或默认资格已经验证。

## Findings

### F-EPC-01 — 外层中止不能只终止控制器进程组

- **id**: F-EPC-01
- **severity**: Medium；critic §2 冷路径例外。本项是实验进程生命周期契约缺口，不改生产热路径或安全基线。
- **location**: `tests/integration/run_engine_parallel_service.py:34,122,158`；`tests/integration/run_mixed_load_probe.py:272`；既有 `scripts/run_acceptance.py:248,333`。
- **symptom**: 修复前外层超时仅对控制器组发 SIGTERM；实际 API 用 `start_new_session=True` 另建组，控制器默认终止会绕过 `finally`，API 可能残留。
- **impact**: 本场未完整回收，影响隔离实验资源与后续场景；不是用户问答质量回退。
- **root_cause**: 将控制器进程组误当作包含全部自有后代；runuser 包装还可能提前杀死正在清理的控制器。
- **recommendation**: 已采纳：以 `sys.executable` 和 Popen user/group/extra_groups 直接启动精确控制器；SIGTERM 转 task.cancel，进入原 `measure_scenario` 的 `finally/stop_owned`；应用宽限 45 秒覆盖原 30+10 秒回收，服务仍为 10 秒。仅管理自有进程。
- **verification**: 静态确认取消传播及既有 finally；`test_sigterm_cancels_controller_and_runs_owned_runtime_cleanup` 断言 SIGTERM 取消进入清理并移除处理器；已记录相关 10 passed, 1.79s。该 mock 回归没有冒充真实 GPU 进程回收实测。
- **status**: verified-by-test-test_sigterm_cancels_controller_and_runs_owned_runtime_cleanup；fix commit 待冻结。

### F-EPC-02 — 单场环境错误须传递到外层停止判断

- **id**: F-EPC-02
- **severity**: Medium；critic §2 冷路径错误传播契约，未触及生产热路径。
- **location**: `tests/integration/run_engine_parallel_service.py:44,148`；内层 `tests/integration/run_mixed_load_probe.py:206`。
- **symptom**: 修复前若容量确认成功后场景返回 `report.error`，内层置 environment_failure，但单场 execution 当前项未携带它；外层可见身份稳定和容量文件后继续下一场。
- **impact**: 环境失败停止规则未贯穿外层四场控制器，剩余槽可能继续执行。
- **root_cause**: 外层只看进程退出、后续 unexecuted 标记、身份和容量文件，遗漏 acceptance 中当前场景的 error。
- **recommendation**: 已采纳：继续下一场前调用 `require_valid_scene`，检查 `acceptance.scenarios[*].error` 与身份；普通预算 block 和有效正文 None 仍是应保留的观测。
- **verification**: 静态确认该检查处于下一场启动前，异常转 stopped 且后续预分配槽保留 result=None；`test_scene_failure_stops_next_engine_but_budget_notice_remains_an_observation` 覆盖错误拒绝及预算通知允许。实施方记录该新增回归先 ImportError 红、修后相关 11 passed, 1.80s；本审未重复执行。
- **status**: verified-by-test-test_scene_failure_stops_next_engine_but_budget_notice_remains_an_observation；fix commit 待冻结。

## Scope Confirmation

- **praise (non-blocking)**：新版同时要求相同权重、ps 每请求 context=4096、正驻留且 size_vram=size，以及同场 fresh 日志中真实 `-np`、`-c=4096×parallel`、完整 `offloaded X/X`；N2 不以每槽 2048 冒充 4096。旧协议仍保留 8649499264 字节边界。
- N1/N2 四场应用 concurrency 均为 2；Deep HTTP 发出后以绝对时刻安排 Fast +30 秒。common flags 后由 arm 覆盖，仅 CONTROL=true；batch=false/B1、完整 17 语料与两个原问题、原生成/NLI/预算入口不变。
- 外层 engine/app 环境显式构造，实际 API 仍走原隔离 runtime_environment 与 policy_environment；未混入旧 U5 因子、生产 env 或其他实验提示。服务只在调用者安排的隔离 namespace 内运行，不扫描或停止全机进程。
- 四场预分配，失败与未执行保留，禁止补题；预算通知/阻断的 effective body 为 None，transport 首 chunk 仍单列，不解释为精确队列等待。真实重试、公开答案和两槽竞争结果仍须由这 8 个 API 判断。
