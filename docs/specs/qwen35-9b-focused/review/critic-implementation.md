# Critic Implementation Review — qwen35-9b-focused

**Review date**: 2026-09-13
**Scope**: `scripts/model_capacity/{focused_eval,focused_cases,backend}.py`，既有本功能单元/E2E 与本轮新增永久负控。仅修改本报告及 `tests/{unit,e2e}/test_qwen35_focused_critic*.py`；日志进入本功能 validation。未使用真实 GPU/模型/HTTP 服务，进程内 E2E 使用仓库 `client` 密封 fixture。
**Protocol**: 沿用设计 F-01/F-02/F-03 编号；以下是既有 finding 的实施缺口，不制造另一组平台任务。

## Current Verdict

**本范围剩余 Critical/High 实现阻断为 0。** 原传输/未知模型清单/冻结协议/180 秒的负控已修复并由 critic 独立复跑转绿。模型卸载后，最后一条“案中失联后主分必须清空”的永久回归也独立转绿。F-01/F-02 达到实现验证阶段；修复 commit、tracking 完整列和最终工程矩阵由主 Agent 收尾，不把本报告当作这些事项已经完成。

75 案实测使用冻结版本；最终补丁在矩阵结束后才加入 result 落盘前的共享检查，未重跑或回写旧成绩。critic 独立复算 `shared-boundary-audit.json` 的全部 75 个相邻边界，核对原始进程/config/health、顺序与 score，未发现缺失或不一致。本次系列有完整的结束正控，不需要因该后置代码缺口把任何案改成资源 unknown。实测版本和最终实现的确切差异见末节。

## Initial Implementation Verdict

Critical: 0；High: 2 个既有 finding 尚未通过实现验证。首轮代码中原始 body 已在解析前落盘，None 采样也已保留；但未知结构仍可逃逸，未知驻留清单仍被当作空，且全案 180 秒预算尚未覆盖派发前本地工作与最终成功判定。**修复并将下列负控转绿前，不宜启动新 GPU 矩阵。**

本轮确定性红证据：

| Log | Command | Result |
|---|---|---|
| `data/model_capacity/qwen35-9b-focused-v1/validation/critic-boundaries-red.log` | `uv run --frozen --no-sync python -m pytest tests/unit/test_qwen35_focused_critic.py tests/e2e/test_qwen35_focused_critic_e2e.py -q` | 5 failed, 2 passed in 3.88s |
| `data/model_capacity/qwen35-9b-focused-v1/validation/critic-owner-unknown-red.log` | `uv run --frozen --no-sync python -m pytest tests/e2e/test_qwen35_focused_critic_e2e.py -q -k unknown_model_inventory` | 2 failed, 5 deselected in 3.74s |
| `data/model_capacity/qwen35-9b-focused-v1/validation/critic-freeze-red.log` | `uv run --frozen --no-sync python -m pytest tests/e2e/test_qwen35_focused_critic_e2e.py -q -k frozen_request_protocol` | 3 failed, 7 deselected in 3.80s |

## Findings

### F-01 — Unknown response and resident shapes are not a safe terminal result

`issue (blocking, must-fix)`

- **id**: F-01
- **severity**: High。依据 critic §2 High(a)，REQ-004 的失败与 owner 边界在有效 HTTP、未知 JSON 结构时仍未闭合；此为评测冷路径，不上升为线上诊断 Critical。
- **location**: 首版 `backend.py:120–130`；`focused_eval.py:166–167,282–307,343–363`。关联设计 Resource and Failure Ownership、REQ-001/004、不可用不伪装为已验证的约束。
- **symptom**: MockTransport 返回 `null\n` 或 `{"message":[],"done":true}\n`，backend 抛 TypeError/AttributeError，而非可归档的受控 ValueError；executor 收到 `message=[]` 时直接 AttributeError 逃逸，没有 `result.json` 的 null 终态。另两个完整 run 反例让 `/api/ps` 返回 `models=None` 或 `{}`，初始及第二次空驻留检查均因 truthiness 放行，执行 warmup 并设置 owned；收尾同样以 `not residents` 声称清空。
- **impact**: 未知响应缺少可核查终态；未知模型归属允许新推理，并将“未证实驻留状态”当作“已卸载”。这会破坏压力停止、失败分母及自有资源边界。
- **root_cause**: 对 JSON 结构直接 `.get`，以及把 falsey 与合法空模型列表等同。
- **recommendation**: backend 显式验证 chunk/message/content/thinking/tool_calls 结构，保留原始流后以受控异常退出；executor 自身仍应验证边界返回并归档 null。对 ps/tags 响应使用明确的 dict/list/成员身份验证；只有合法 `models=[]` 才证明空，None/对象/未知成员不得转换为 []。相同校验覆盖初始、加载前、每轮和 cleanup；未知时不加载、不卸载、不确认已清空。
- **verification**: 本轮两个 `test_unknown_stream_shape_retains_raw_and_raises_a_controlled_error` 参数、`test_unknown_message_shape_is_archived_as_unavailable`、两个 `test_unknown_model_inventory_is_not_an_empty_owned_model_list` 参数已红。修复后保留字节相等、score None、安全停止及所有权断言。既有 `test_raw_body_survives_partial_timeout_and_errors` 必须仍绿；已知/None/已知的混合采样也不得恢复为完整资源证明。
- **status**: verified-by-test-test_unknown_stream_shape_retains_raw_and_raises_a_controlled_error。原始流/模型清单/归属反例均已独立转绿，参见后文验证日志；commit/tracking 待主 Agent 填写。

### F-02 — Dispatch does not fully enforce time and frozen protocol

`issue (blocking, must-fix)`

- **id**: F-02
- **severity**: High。依据 critic §2 High(a)，固定总时长和冻结输入协议的边界缺口会让超时被记成功，或使用改变后的协议运行已冻结语料。
- **location**: 首版 `focused_eval.py:108–127,166–191,251–275`；关联设计 Protocol 的全案 180 秒、冻结全部提示/工具/参数、REQ-001/002/003/004。
- **symptom**: 使用可控 perf_counter，预算函数完成后将时间推进到 181 秒，首版仍调用 chat；另让唯一正常回答到达时全案已是 181 秒，首版返回 score=1、safe_to_continue=True。另三个完整 run 反例在冻结后仅改 OPTIONS.temperature、TOOLS 首个描述或 POLICY，仍派发 warmup。测试不等待真实时间，不依赖模型速度。
- **impact**: 长案可能获得额外时间，超时被记入通过且继续下一案；冻结 manifest 的 options/tool schema 与实际全局变量不再一致，不能当成同一冻结协议执行。
- **root_cause**: remaining 只在 token 计数前计算一次；run 只核对 tokenizer/个案文件 hash，没有验证已冻结的 options/schema，POLICY 本身也未入冻结清单。
- **recommendation**: 每次 chat 紧前在本地预算及请求留存后重算 remaining，过期不派发；响应证据保存后、评分/成功判定前再次校验全案时间，到期主分 null 并停止。prepare 增加 policy SHA；run 在任何 warmup 前比对当前 options、thinking、tools SHA、policy SHA 与冻结清单，缺失/不匹配均拒绝。新代码冻结前重新 prepare 新目录，旧证据不改写。
- **verification**: `test_budget_work_cannot_dispatch_after_case_deadline`、`test_overall_deadline_cannot_return_success` 及三个 `test_frozen_request_protocol_cannot_change_before_warmup` 参数已红。修复后保持原有工具结果导致输入增长的预派发拒绝、实际窗口 131072 拒绝、socket/半行 wall deadline 回归为绿。
- **status**: verified-by-test-test_frozen_request_protocol_cannot_change_before_warmup。冻结协议及两项 deadline 反例均已独立转绿，commit/tracking 待主 Agent 填写。

## Verified Boundaries and Remaining Evidence

`praise (non-blocking)`：两个完整 run 所有权负控在首轮就通过——初始同 alias 驻留不接管，实际 digest 被替换后不卸载。正文/工具 schema/tool_calls/返回均进入每轮预算；当前窗口判定是精确 65536。新评分器对预期 null 显式要求 key 存在；三段依赖同批预测及先错后改不会消除协议失败。上述事实不抵消 F-01/F-02 的失败。

首轮时新 run 尚未关联自有 RAG/BGE GPU 与 CPU reranker 的实测 preflight；后续已通过共享证明绑定并完成本文所列独立核对。仅观察 GPU 总用量仍不能单独证明这些组件在场。这是现有 REQ-001 的证据条件，不要求另建部署平台。

`uv run --frozen --no-sync ruff check` 在本环境未能启动，因为 ruff 可执行文件不存在；本轮未安装依赖，也不将其报作 lint 通过。

## Revised Implementation Verification

| Evidence | Result | Independent scope |
|---|---|---|
| `validation/critic-green-review-v1.log` | 16 passed in 2.28s | 原 critic 单元/E2E + 原始流、socket/半行 deadline；原 10 条红均转绿，原两个合法 owner 控制保持通过 |
| `validation/critic-nested-tool-shape-red.log` | 2 failed, 2 passed in 1.62s | 工具列表中 null 元素或 function=null 的追加负控 |
| `validation/critic-nested-shape-green.log` | 5 passed in 1.75s | 顶层/message/嵌套工具 shape 均受控退出，原文保留；known/None/known 不因已知样本而通过 |
| `validation/green-admission.log` | 77 passed in 2.45s | 主 Agent 的定向矩阵日志，本报告读取核对，没有将其标作 critic 独立执行 |

上述 validation 路径均相对 `data/model_capacity/qwen35-9b-focused-v1/`。

当前源码明确验证 chunk/message/call/function 类型；`model_inventory` 不再把 None/对象当作空清单。每次派发前重算剩余时间，响应落盘后及最终 result 成功判定均检查 180 秒，到期清除 score/safe 标记；冻结 options/thinking/tools/policy 在任何预热前核对。warmup 后也核验精确窗口/身份与采样完整性。F-02 的实现已通过上述永久回归，仍等待修复 commit/tracking。

新增共享证明已做只读核对：`shared-rag/proof.json` 引用的 8 个证据 SHA 和 3 个源码 SHA 全部匹配；预热检索 total=3，三个结果的 `rerank_applied=true` 且有真实分值；health 中 reranker loaded=true/device=cpu/degraded=false，Milvus connected/embedding_compatible=true。设备配置为 BGE CUDA，预热整卡 3418 MiB。这里引用落盘正控与明确配置，不把整卡显存说成 BGE 单进程的精确占用，也没有重新访问实机服务。

## F-01 Shared Postcondition Follow-up

`issue (blocking, must-fix)`，沿用 F-01 的资源 unknown 边界。

- **id**: F-01（实施后续，不复用为另一 finding）
- **severity**: High，critic §2 High(a)：共享资源在案中失联的失败终态仍可能留下已验证分数。
- **location**: 新版 `focused_eval.py` 的 case 循环：先 `execute_case` 落盘 result，再于下一案前或整组结束 `verify_shared`。关联 REQ-001/004。
- **symptom**: 全 mock 预热与 case 前共享验证成功；模型完成唯一正确回答后共享验证抛 `ValueError`。run 保存 fatal，但已有 case 的 result 仍是 score=1、safe_to_continue=True。永久测试 `test_shared_process_loss_during_case_cannot_leave_a_verified_score` 已复现，`validation/critic-shared-postcondition-red.log` 为 1 failed, 10 deselected in 2.19s。
- **impact**: 若仅汇总 case/result，会把共享进程失联期间产生的暂存分数当作共享资源条件成立的成绩；顶层 fatal 本身不自动改变该分数的语义。
- **root_cause**: after-case 共享核验未进入最终 result 的写入边界。
- **recommendation**: 当前冻结矩阵不热换代码、不重写原始结果；逐案将下一次同身份正控/最终正控作为结束证明，失联涉及的案必须在派生结果中明确 unknown/null。矩阵结束后给执行器增加可选共享校验回调，在 result 首次落盘前完成后置核验，失败主分 null、停止；保留本轮实测代码快照。
- **verification**: 上述一条永久全 mock 反例已经独立转绿，且 75 案起止正控已独立核对完成，详见末节。无结束证明的案不能计作已验证；本轮没有此类缺口。本报告只确认这些资源边界，不代替模型答案正确性审计。
- **status**: verified-by-test-test_shared_process_loss_during_case_cannot_leave_a_verified_score。实现与本次系列的资源边界均已验证，待修复 commit/tracking。

## Validation Timing Limit

主 Agent 在本轮末段已启动矩阵。两个密封测试进程与其存在时间重叠：按日志文件创建/末次写入时间，`critic-shared-postcondition-red.log` 为 2026-09-13 15:49:18.103–15:49:21.068 +0800，`critic-nested-shape-green.log` 为 15:49:54.196–15:49:56.647 +0800（分别 07:49:18–21、07:49:54–56 UTC）。这些测试没有 GPU 推理或真实服务请求，但有 CPU 活动，不能宣称对应窗口完全没有其他负载。已通知主 Agent 在性能限制中标注；此后停止测试，等待模型卸载通知再验证收尾补丁。

## Final Postcondition and Measured Version Audit

收到模型卸载及自有 RAG 停止通知后，只定向执行：

`uv run --frozen --no-sync python -m pytest tests/e2e/test_qwen35_focused_critic_e2e.py -q -k shared_process_loss`

独立结果为 **1 passed, 10 deselected in 2.08s**，持久日志 `data/model_capacity/qwen35-9b-focused-v1/validation/critic-shared-postcondition-green.log`。主 Agent 另有 `green-postcondition.log` 的 79 passed in 2.55s；critic 没有重复该矩阵或最终工程全矩阵。

只读核对显示：completion 为 75 个唯一已执行案、0 未执行，顺序与冻结 manifest 一致；75 条 audit 的 before/after 文件分别是 `shared-i.json`、下一条 `shared-(i+1).json`，最后一条使用 `shared-after.json`。逐份重读，process/config 均等于冻结 proof，reranker loaded/device/degraded 与 Milvus connected/embedding_compatible 均满足门槛；audit.score 与原始 result.score 全部相等。没有只信任派生 `same_process_and_ready=true` 字段。

实测快照 `run/code-snapshot/focused_eval.py` 的 SHA256 是 `7503fa5cdf9b16861bc5758d129a49f57115944d5b3c5e62dd7a21b496822422`；当前收尾实现为 `a86794d4d73f593484f2586d8be1e736311f3953f8808ffd1204ed4530c9d118`。独立 diff 只有这组行为变化：给 `execute_case` 增加可选 `shared_check`；在 result 首次落盘前调用并保存 `shared_after`；受控失败显式设置 score=None/safe_to_continue=False；run 传入该回调。新的后置 HTTP 检查属于新实现的全案时间，不能把旧实测 elapsed 宣称为包含这次检查的测量。

另外四个冻结文件 `backend.py`、`focused_cases.py`、`contracts.py`、`focused_shared.py` 的 SHA 与当前文件逐个相同。语料、工具协议和评分函数没有因收尾补丁改变；保留旧快照才能复现这 75 案的实际执行版本。模型结论和有限样本外推仍由单独结果审计负责。

本报告写入完成后停止工作树修改，供主 Agent 冻结工作树并重跑最终工程矩阵；不以已有定向绿替代该收尾门禁。
