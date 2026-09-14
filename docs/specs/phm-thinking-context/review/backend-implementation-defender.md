# Backend Implementation Defender Review

**Review date**: 2026-09-14  
**Scope**: `focused_backend.py`、`focused_eval.py` 的LoadGate接入、`test_phm_backend_load_gate.py`及两份focused E2E新增用例；依据 `backend-design.md` 和既有F-03独立核对。只读源码、归档源码和持久测试日志，仅写本报告；没有运行pytest、模型、GPU、服务或下载。先完成独立核验，之后与critic交换已复现边界。

## Verdict

最新有界实现剩余 Critical/High 阻断为0。F-03所需的当前加载证据、每次生成前后门禁和null停止路径已落实；初版未知版本绕过及清理时误认替换资源的问题已修，并有永久红绿回归。允许继续新后端的实际准备验证；这不代表Qwen在0.34上已经通过加载、质量、共享容量或PHM验收。F-03仍保留实际加载证明及commit/tracking待办，不标closed。

## F-03 Decision

| Finding | Severity | Decision | Evidence and remaining work |
|---------|----------|----------|-----------------------------|
| F-03 | High | accepted；实现与永久回归已核对 | 当前加载日志与进程身份替代ps比例的独立证明作用；最新组合135 passed。真实新后端预热/首案证明与提交追踪仍待归档。 |

1. **Fact**：归档0.34 `llm/llama_server.go:2646–2683` 的完整offload归一化和文件大小fallback确实能产生size==size_vram；原 `focused_eval.py:162–178` 的比例检查不能据此证明物理内存全部在GPU。新 `focused_backend.py:45–85` 要求N/N、GPU model/KV/compute、CPU model与CUDA_Host compute记录、实际单序列65536、flash及f16，并明确返回 `physical_gpu_fraction=None`，没有将N/N改写成物理100%。
2. **Reachability**：日志缺buffer、partial、旧PID/boot、错ctx/KV，以及同一工具案中runner重载，均属于实际实验边界。初版版本缺键/空串会选择旧路径；None会抛出原run未归档的TypeError。本reviewer独立静态确认并反馈；所读永久红日志另证明daemon或同daemon下load替换后，仅同名同digest仍可能触发错误卸载。
3. **Cost**：新增评测专用冷路径模块和可选回调即可补证，不需要改生产Ollama、旧grader或每次重新读取6.59GB权重。首轮hash后以文件身份/大小/mtime检查延续性，成本与实验误归因及资源误关的影响相称。
4. **Scope**：版本分派、warmup、每轮派发与拥有资源清理均属于此次隔离后端方案，不是独立生产服务改造。保留已知0.24默认路径符合最小范围。
5. **Alternative**：仅保留ps>=98%或只加整卡余量不是等价缓解。当前实际日志/身份门禁与原有整卡采样联合使用，满足已采纳的替代；无须再引入全局服务管理或改旧模型结果。

## Implementation Evidence

`focused_backend.py:91–116` 在warmup前固定版本/endpoint、daemon完整身份及boot、二进制与权重SHA、原日志inode/offset/prefix SHA，并拒绝已有llama-server子进程。`:118–166` 从拥有daemon的实际线程children读取子进程，核PID/start_ticks/argv/cwd，要求唯一新启动日志命令与当前argv完全一致；模型路径、65536、单序列及两项f16参数均精确核对。日志轮转、截断、旧前缀变化、重复加载或身份变化不能借用旧证明。

`:167–180` 固定解析后的加载指标，记录每次日志区间与SHA。正常CPU辅助buffer仍被保存，不因存在CPU_Mapped模型或host compute就称CPU offload；证明字段只声明完整模型层offload。原 `resident_verified` 和768MiB整卡余量继续作为附加条件。

`focused_eval.py:519–560` 在接管和warmup前要求新版本提供backend proof，warmup之后保存真实加载证明和日志副本。`execute_case:245–276` 对每一次生成执行前后检查，后置检查在原响应落盘后、工具执行和评分之前；`:350–360` 将失败设为score=null、safe_to_continue=false，run停止后续案并保存未执行分母。六次/180秒及原输出评分契约保持。

最新 `requires_load_gate:14–20` 拒绝未知/None版本；已知0.24.0仍不要求新门禁。`run` 预先初始化load_gate=None，准备失败不会让finally引用未赋值变量。`focused_eval.py:596–623` 清理前先检查daemon；若准备发卸载，再执行完整load_gate.check，重新核验同daemon下子runner和日志。任一失配保留unload_confirmed=false与错误类型，不发送卸载。没有自动接管或重启替换资源。

## Regression Evidence

下列均为主Agent持久日志的只读核对，非本reviewer重新执行，组合间有重叠，不相加计数。

| Log under `data/phm_system_eval/thinking-context-v1/` | Observed result | Meaning |
|----------------------------------------------------------------|----------------|---------|
| `backend-gate-red.log` → `backend-gate-green.log` | 1 collection error → 19 passed | 初始模块尚不存在；不能称19项断言均曾失败。 |
| `backend-gate-e2e-red.log` → `backend-gate-green-integrated.log` | 3 failed / 14 deselected → 47 passed | 回调尚不被接受时红；补接入后第一生成前、第一生成后、第二生成前失败均null停止。 |
| `backend-gate-green-final.log` | 104 passed | 此前组合，早于最后生命周期补强。 |
| `backend-gate-review-red.log` | 6 failed / 31 deselected | 五种未知版本与替换daemon误卸载。 |
| `backend-cleanup-load-red.log` | 1 failed / 1 passed / 12 deselected | 仅复核daemon仍会误卸载同daemon内替换的load。 |
| `backend-gate-review-green-final.log` | 135 passed in 2.68s | 最新版本、daemon/load两种替换及相关组合回归。 |

永久unit涵盖真实格式的正控、CPU辅助记录、ps估算但缺buffer、partial、错误ctx/KV/flash、旧boot/server/child、重复加载、轮转/截断和日志argv不匹配。E2E `test_backend_load_failure_cannot_be_scored_as_model_failure` 检查实际execute_case请求次数，不仅检查回调异常；`test_new_backend_cannot_warm_up_without_load_proof` 约束warmup之前拒绝；参数化 `test_restarted_backend_same_model_must_not_be_unloaded` 检查两类替换均没有卸载请求。旧fixture将虚构版本controlled改为真实旧版本0.24.0，保留原用途。

最终读回SHA：`focused_backend.py` 为 `6936cf0748070f9cc49690feb8cda53586c822f24e4d11a75e5f35bb96ea3e4a`；`focused_eval.py` 为 `872fae5089bcac567786f53c4246ec6164399b50e75f46686af1de7467861c4e`；135项日志为 `3998b23c3616acaaf0c128d2fec185af8161e8d2a134a5547e9de8cff5fc1f8f`。

## Remaining Boundaries

门禁面向固定Linux、Ollama0.34.0、单CUDA0与本次日志格式；其他格式或加载配置应unknown停止，不借用旧证明。证明配置和原始日志仍须在首案前绑定实际自有启动；本轮没有执行真实Qwen加载，也没有把既有Gemma日志或合成unit文本当本次Qwen准备通过。

这是一组检查点的拥有关系证明，不是操作系统原子资源锁，也不是二进制可重现构建证明。正式归档须保留完整实际日志及每次proof所引用的区间，区分模型层offload、CPU辅助内存、整卡峰值与API估算。新后端实际结果和新留出/真实PHM验收不能由本次135项密封回归替代。
