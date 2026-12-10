# Critic Report — P13 Results

**Review object**: `phm-thinking-context-backend-budget.json`、主报告 `New Backend Output Budget Results`，P13 `backend-budget-v1/execution-v1/native-p13` 与同后端 P7 原始记录。  
**Review mode**: 独立冷路径结果审查；只读 SHA、JSON/NDJSON、冻结纯函数重放与日志核对。  
**Review date**: 2026-09-15

## Summary

- 新增 Critical: 0；High: 0；Medium: 0；Low: 0。
- 结论：分母、配对、评分及当前报告解释可接受。8192 在本次探索中救回两案，同时增加输出和耗时；不能据此宣称问答问题已解决或新后端通过真实 PHM 验收。

## Independent Reconstruction

审阅 artifact SHA：`285e16c168a30fe133a14bf88525ca03fe5793bd3adebd428a82ba36376ccda1`。全部 **483** 个来源 SHA 匹配，合计约 17 MB。事前登记时间 04:38:14 UTC，P13 manifest 开始时间 04:39:04 UTC，均绑定提交 `722e9649046c13387fa7b67167a904004da1bacb`，基线事前指定为新 0.34 的 P7。

独立重算确认：

- **15 对 case 字节相同，初始请求仅 `options.num_predict` 从 4096 变为 8192**。P13 全部 27 个实际请求的 policy、Thinking、采样及 seed 与冻结 manifest 相符；执行顺序与 completion 一致，15 案全部有终态，无 unknown 或未执行。
- **30 份答案**按冻结 grader 重放全部字段一致；**54 份原始流**拼接后的 content、thinking、tool_calls、终帧及 usage 与 response/result 相符。严格分和工具协议重算一致。
- **24 条模拟工具事件**与实际模型调用相符；工具返回、阶段依赖及后续 messages 完整回连，没有 oracle canary 或事后真值反馈。两侧各 27 次生成，均未超过六次生成或单案 180 秒。
- 重算全部八条分长度/总体 summary，分母、严格/事实/格式诊断、输出耗尽、tokens 与耗时一致，没有只保留改善案。

## Scores and Failure Types

| Metric | P7 / 4096 | P13 / 8192 |
|---|---:|---:|
| Strict | 7/15 | 9/15 |
| Tools strict | 6/6 | 6/6 |
| QA strict | 1/9 | 3/9 |
| QA knowledge diagnostic | 1/9 | 6/9 |
| QA output limit | 8/9 | 3/9 |
| Empty content at output limit | 8 | 2 |
| Nonempty truncated content at output limit | 0 | 1 |

严格救回为 8K `version_conflict`（6495 输出 tokens、68.226 秒）和 16K `multi_hop`（4412、50.246 秒）；严格退化为零。

P13 的 4K/16K `version_conflict` 均在 8192 输出后没有最终 content。8K `multi_hop` 同样耗尽 8192，但已输出部分 JSON，原文在第一个来源编号 `DOC-2430e5` 中途结束；不能把它称为空答案、纯事实遗忘或修补后计成功。三个已知输出预算失败均保留严格 0 分。

三档 `missing_evidence` 都正常 stop、返回相同可解析 JSON：`status=insufficient_evidence`、`days=null` 正确，`source` 却为含两个 DOC 的数组，其中一个是额外来源；预期为单个指定 DOC 字符串。它们分别使用 7060/7085/5573 输出 tokens，事实诊断通过而严格 0 分正确。P7 旧来源提示的歧义被有意保留以隔离预算，因此不能把剩余错误全部归因于模型权重，也没有证据证明修改提示一定解决。

## Resources and Ownership

P13 的 **54 份**逐调用前后加载证明，其原 server.log 分段 SHA、唯一启动 argv 与冻结解析结果均一致。全部绑定本次 llama-server PID 72823 / start_ticks 723299，和 warmup、卸载前 load 身份一致；daemon boot 归属也一致。证据包含 34/34 层 offload、单序列 65536、f16 KV 以及 CUDA0 / CUDA_Host 缓冲，`physical_gpu_fraction` 保持 null。

**1207** 个正式 GPU 样本均完整，重算整卡峰 **10838 MiB**、最低余量 **5465 MiB**。实际 provider 输入范围为 **2169–15892 tokens**，正文目标长度与 64K 配置窗口没有被当作实际满窗口测试。初始模型驻留为空，结束 `owned=true`、`unload_confirmed=true`、`after=[]`；独立 daemon 空驻留回执及匹配 owner 的停止记录为成功，原始记录保留。

两组累计输出为 **39604 → 62037 tokens**，整案累计耗时 **431.552 → 663.094 秒**（约 +54%）。报告没有把包含更多输出的时间直接当作同质量吞吐结论。单个已暴露 seed、五个基础场景跨三长度、固定顺序只支持探索；工具仍为模拟、RAG 未驻留，不能转用为共享资源或完整 PHM 验收证据。

`praise (non-blocking)`：当前报告分别保留预算耗尽、可解析但来源错误、事实诊断与严格通过，没有从推理文本补答案或改变原评分。本轮未运行模型、测试、服务、构建或下载，也未修改原始数据、实现或主报告。
