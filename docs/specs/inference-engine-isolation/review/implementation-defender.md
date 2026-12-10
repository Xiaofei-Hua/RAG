# Implementation Defender — inference-engine-isolation

**Date:** 2026-11-06  
**Frozen protocol/tool:** `7e46858`  
**Scope:** `run_engine_isolation_probe.py`、`test_engine_isolation_probe.py` 与 `validation/protocol.json`；独立只读复核，未读取另一个实现 review。

## Decision

**未修复的实质阻断为 0，可执行本次冻结 16 槽诊断。** 原生 debug 字段与全 GPU 检查的小修已经实际进入工具。没有发现需要扩大输入、增加调用或改生产的具体问题。本人未运行测试、模型或服务，未改工具/协议，也未修改 RAG-scope-fix。

## Direct Checks

| Boundary | Verified implementation |
|---|---|
| 四份输入/16 槽 | 协议保存原物理载荷及准确来源行 1/2/4、6，4 inputs × A/B/B/A；`native_payload` 深拷贝完整 messages，仅执行设计规定的共同 native 转换。人工要求不进入 payload。 |
| 思考与采样 | 三个 U5 请求明确 think=false，P0 长回答请求 think=true；T0/P1/K20/minP0、presence0/frequency0/repeat1、seed17、4096 context 与 num_predict=-1 固定。没有把 max_completion_tokens 转成4096硬输出截断，也没有插入新提示。 |
| 模板查看不误生成 | `run...py:149–152` 使用 `_debug_render_only` 和 `_debug_info`。本地 0.24 `api/types.go:185,898` 的 JSON 字段与之对应；`server/routes.go:2440–2449` 在调用 Completion 前直接返回模板。旧无下划线字段已移除。每题模板独立保存，实际不同须按已评审设计限制归因。 |
| 预载不另答题 | `/api/generate` 只有 model/keep_alive/options，无 prompt；0.24 `routes.go:429–436` 明确返回 done_reason=load，不进入生成。预载和卸载记录在 runtime.json，不列问答成功。 |
| 全 GPU/模型身份 | `:124–143` 核版本、唯一 loaded model/digest、context4096，并在生成前要求 size>0 且 size_vram==size。缺值或partial不能通过，未执行槽已预写为 result=None。各引擎33/34层的实际 backend 身份仍按启动日志记录，版本号本身不冒充后端证明。 |
| 60 秒取消 | `measure:50–86` 把整个真实 stream coroutine 包在 wait_for 内；超时取消流并退出 async context，关闭响应，不启动重试或修复请求。0.24 Completion 使用请求 context（routes.go:2503–2505），因此断连有现成取消通路。该检查不是硬件停转时刻实测，不声称deadline后的GPU释放零开销。 |
| 不可用/不完整 | 首正文/首思考、usage 初值为 None。只有200、收到done、done_reason=stop、无异常且非空正文才 complete；length、无done、超时、空正文不计成功。部分正文和到达时间仍保留，不用60秒或0补造TTFT。 |
| 原始收据与调用数 | 每条原生响应行及elapsed被保留到 response.json 的events；解析/API错误也保留已收事件。每题一次measure，没有HTTP自动重试、答案修复或择优。每场4个生成之外的4个模板调用明确是render-only；完整跨场16调用按冻结schedule由启动流程执行。 |

## Pre-review Corrections

- **Debug 字段**：主线程已发现并修复。原错误字段会被服务忽略，存在误生成风险；当前下划线字段与服务端实现相符。整场 MockTransport 用不同响应分开 render 与 generation，断言 generated 恰为四个冻结 payload、debug 调用恰为四次，能发现该字段回退造成的额外生成。
- **GPU 驻留**：本人初审指出旧工具只核digest/context便开始生成。现已加入正size与size_vram相等检查，直接补齐本协议已有full-GPU条件；未再提出通用资源门禁。代码静态确认修复，不将尚未真实加载的 B 臂先记为准备通过。

## Validation and Limits

已逐段审阅六个 mock 用例：冻结完整输入/顺序、分片Unicode JSONL、stop/length/缺done、无正文wall timeout、完整scene的4生成/4render。主线程报告 **6 passed（anyio asyncio）**；本人没有重跑，也没有把mock当真实后端质量证据。冻结commit由主线程提供，最终运行记录仍须保留actual backend/驻留/模板及全部失败，这是协议自身要求。

工具的complete只是完整传输终态，不是语义PASS。后续仍须对四个完整答案独立审事实、关系、条件、语言和引用；原错误正文更早返回不能算修复。60秒诊断与原180秒应用预算分开，native时延与受检发布时延分开。跨版本即使同权重、同消息，也只能按实际模板/采样/停止差异判断运行时整体，不据本工具宣称纯kernel单因果、生产资格或并发收益。
