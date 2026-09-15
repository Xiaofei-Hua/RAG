# Defender Report — Backend Comparison Results

**Review date**: 2026-09-15  
**Review object**: `docs/research/artifacts/phm-thinking-context-backend-comparison.json`、主报告 `Backend Comparison Results`、新 `backend-v034/execution-host-buffer-v2` 与旧 `native-p5` / `native-p7` 的 seed1101。  
**Method**: 独立标准库文件/SHA/JSON/NDJSON核对，抽取冻结纯函数重算评分与加载解析；完成独立核验后读回 `backend-results-critic.md`。未运行测试、模型、服务、下载或构建。

## Decision

新增 Critical / High 为 **0 / 0**。报告可作为同权重、同初始请求的有界后端栈探索；**两后端的 P5 与 P7 均为严格 7/15，没有总体净改善**。F-03 所缺的真实当前加载与身份清理证据已经补齐，可连同既有修复提交、永久回归在 tracking 闭合加载门禁；此结论不关闭模型质量、新留出或新后端真实 PHM 验收。

本次 artifact SHA 为 `035fe5b2268ec485d2f9294a3dc547148f0f0de7bf04ca92934424d2dbbfbceb`；**746 个来源 SHA 全部匹配**。本 reviewer 没有重新散列 6.59 GB 权重，同权重判断沿用已归档的完整迁移校验、内容寻址层与本次 LoadGate 绑定，而非仅凭模型别名。

## Denominator and Raw Reconstruction

- 新 P5/P7 各 15 个唯一 case 与预登记 schedule、原 case 文件 SHA、completion 顺序一致，均 `not_executed=[]`。旧侧仅取同 seed1101 的各 15 案；不拿旧各 45 案作不同分母比较。
- 30 对 case 逐字节相同，初始请求 JSON 逐字段相同。全部请求的 policy、Thinking、options、seed 与各自 manifest 一致；新执行的 12 份代码副本与 host-buffer 补充登记 SHA 相符。
- 重组新旧 **97 条原始响应流**，全部 content、thinking、tool_calls、唯一终帧及 usage 与 response 一致；冻结 `grade_answer` 的 **60 次重算**与全部原字段相同，协议与主分重算一致。新 50 次、旧配对侧 47 次生成均保留。
- 按原流重放 **37 个模拟工具事件**，参数、返回、跨生成依赖及记录相同；37 个后续请求逐项等于前序 messages、原 assistant message 和该阶段工具回包的追加。请求中未发现对应 oracle canary。该事实证明评测工具协议，不等于执行原版 Java/算法或真实 RAG。
- 重算 **16 行**分长度/总体 summary，严格、工具、QA、事实诊断、耗尽、tokens、生成次数、累计/中位耗时均一致。60 案均为已知 0/1、safe=true、整案少于 180 秒；没有将不可用 null 作为 0，也没有删掉模型失败。

## Result Interpretation

| Profile | Backend | Strict | Tools | QA strict | QA knowledge | QA length and empty content |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| P5 | 0.24.0 | 7/15 | 3/6 | 4/9 | 9/9 | 0/9 |
| P5 | 0.34.0 | 7/15 | 4/6 | 3/9 | 9/9 | 0/9 |
| P7 | 0.24.0 | 7/15 | 6/6 | 1/9 | 1/9 | 8/9 |
| P7 | 0.34.0 | 7/15 | 6/6 | 1/9 | 1/9 | 8/9 |

P5 8K `tool_chain` 被救回，同时 8K `multi_hop` 退化；P7 4K `multi_hop` 被救回，同时 16K `multi_hop` 退化。新 P5 两个 16K 工具案均确实零调用。成功位置的变化不支持长度单调能力或普遍改善。

P7 两侧各八个 QA 失败均有非空 thinking、实际输出 4096、`done_reason=length`、最终 content 为空；测量完整，保留模型 0 分正确。不能把推理文本出现正确值当最终成功，也不能只称事实遗忘或缺失测量。P5 的事实诊断 9/9 不覆盖引用、类型及严格输出契约。

4K/8K/16K 是 body target；新侧所有轮次实际输入 **2169–15892 tokens**，没有测满 64K。初始 JSON 虽相同，只有 12/30 对初始 provider token 数相同；后端模板/渲染/缓存、解析、默认值及执行实现都可能不同。报告使用“后端栈比较”和请求 presence_penalty 值，未把参数发送等同于跨版本生效，更不能把全部变化归因于 penalty。

累计耗时 P5 **52.5197→41.3998 秒**，P7 **466.8200→431.5522 秒**，是包含不同输出数量与生成次数的整案观察，不是同工作量内核速度结论。只有一个已暴露 seed、重复模板、固定顺序；相同 seed 未证明 GPU 位级确定，不能宣称显著、留出通过或系统候选获胜。

## F-03 Adjudication and Runtime Proof

| ID | Severity | Decision | Evidence / closure boundary |
| --- | --- | --- | --- |
| F-03 | High | accepted；已实现且取得实际验证 | 原 API 比例不能独立证明物理驻留。实际加载解析与身份门禁现有永久回归及提交，加本次 100 份正式证明、预热和清理证明，支持 tracking 完成该 finding 的运行验证列。 |

1. **Fact**：原 critic 对 `MemorySize` 估算的事实成立；本次 `size_vram==size` 仍不代表全部物理字节在 GPU。
2. **Reachability**：缺加载日志而仅凭比例准入的路径原本可达。本次所有请求由当前 load 证明覆盖，逐份原始日志切片 SHA 和启动 argv 核对排除了沿用首次失败加载记录。
3. **Cost / impact**：已有评测冷路径门禁、永久反例与最小 `CUDA_Host` 标签修复，成本与加载证据风险相称。
4. **Scope**：限新后端测量归属及资源准入，不修改生产服务，不将运行证明扩张为模型质量验收。
5. **Alternative**：接受既定“实际 N/N、buffer、context、KV、进程身份 + 整卡采样”的替代证明；保留 `physical_gpu_fraction=null`，不虚构物理 98% 数值。

100 份正式 before/after loadcheck 对应 P5 的 23 次和 P7 的 27 次生成；另独立核对两个 warmup 和两个 cleanup load proof。所有 `server.log[log_offset:log_end]` SHA、分段唯一启动命令及冻结 `parse_load` 字段相同。P5 绑定 PID **60904 / start_ticks 500006**，P7 绑定 **61361 / 504745**；每组的全部正式、预热、清理身份相同，boot 与 daemon **60656 / 499399** 的 owner 一致。

实际记录为 **34/34 层、单序列 65536、f16 KV**，CUDA0 model **4717.38 MiB**、CUDA_Host model **545.62 MiB**、CUDA0 KV **2048 MiB**及计算缓冲。全部层 offload 与 host model buffer 可以同时成立，报告保留原标签和物理比例未知的表述正确。

全部 **876 个正式 GPU 样本**均完整，重算全局峰值 **10836 MiB**、最低余量 **5467 MiB**。P7/4K `missing_evidence` 的 response 聚合值 10822 与 finally 最后样本 10827 有 5 MiB 差异；读回原文件与 critic 的观察一致。报告采用完整 samples，全局峰值/门禁结论不变，原聚合值与原样本都保留。本次 RAG 未驻留，不能外推共享 PHM 显存。

两个 profile 初始驻留均空，卸载前仍为自身 digest 与同一 load，卸载返回 `done_reason=unload` 且 `after=[]`；daemon 最终空驻留后，按同 boot/PID/start_ticks/argv/cwd 的 owner 停止，`stopped=true, exit_code=0`。原失败预热的零正式案、未确认自动清理及后续身份核验手动清理保持分开，不能改写为一次成功测量。

## Remaining Boundary

本次结果与 critic 独立结果结论一致，无新增 finding 或范围外转单。host-buffer 红绿及 1657 passed / 9 skipped / 3 warnings 完整矩阵属于已归档工程验证，本轮未重跑；闭合 F-03 时应引用原修复提交、永久回归和本报告，保留原冻结登记。新后端共享 RAG、真实 PHM、45 案原生及 9 案 PHM 新留出仍需各自证据。本报告不审正在进行的 P13 模型结果。
