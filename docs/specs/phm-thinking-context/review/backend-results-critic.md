# Critic Report — Backend Comparison Results

**Review object**: `docs/research/artifacts/phm-thinking-context-backend-comparison.json`、主报告 `Backend Comparison Results`，新 `backend-v034/execution-host-buffer-v2` 与旧 `native-p5` / `native-p7` 中 seed1101 对应记录。  
**Review mode**: 独立冷路径结果审查；只读 JSON、原始 NDJSON、冻结源码和日志，使用标准库做 SHA / 数据派生及冻结纯函数重放。  
**Review date**: 2026-09-15

## Summary

- 新增 Critical: 0；High: 0；Medium: 0；Low: 0。
- 当前表格、配对结论、输出耗尽与资源解释均由原始记录支持，可接受为已暴露 seed 的原生后端探索。不能据此宣称总体能力达标、惩罚参数为失败根因或真实 PHM 已在新后端验收。
- F-03 所缺的真实新加载、每轮证明与归属清理已取得，可将本报告和 host-buffer 修复/回归加入 tracking 的实际验证列；该闭合仅针对加载证据门禁，不关闭模型质量或新留出验收。

## Evidence Reconstruction

本次读取的派生 artifact SHA 为 `035fe5b2268ec485d2f9294a3dc547148f0f0de7bf04ca92934424d2dbbfbceb`。其 **746** 个来源文件（包含后补旧 profile 身份材料及历史源码快照清单）均存在且 SHA 匹配，合计约 16 MB。没有再次读取或散列 6.59 GB 权重；同权重判断依据已归档的完整迁移校验、旧/新 show 的同一 FROM 层及本次 LoadGate 的绑定结果。

独立核对结果如下：

- 新 P5/P7 各 15 个唯一 result，与冻结 schedule 和 completion 一致，`not_executed=[]`；旧侧只选 seed1101 各 15 案。60 案均有已知成绩，没有过滤零分、输出耗尽或拿旧完整 45 案改变比较分母。
- **30 对初始请求 JSON 与 case 文件字节完全一致**。新侧全部 50 次请求的 policy、Thinking、options 与对应 manifest 相符，seed 为 1101；每次输出 4096、窗口 65536，T=.7 / top_p=.8 / top_k=20 / presence_penalty 请求值 1.5。请求值相同不保证后端执行路径或渲染 tokens 相同。
- 将新旧 **97 份原始流**重新拼接，content、thinking、tool_calls 与 response 一致，唯一终帧及实际 usage / done_reason 相符。用冻结 `grade_answer` 重算 **60 份答案**，全部诊断字段与原记录一致；严格评分和协议分重算一致。
- 由真实流中的调用重放 **37 条模拟工具事件**，参数、返回及跨轮顺序与原 result 一致；后续 messages 等于此前 messages、原 assistant message 与该阶段工具回包的追加，没有 oracle canary 或事后答案反馈。
- 重算全部 16 条分长度 / 总体 summary，严格数、工具与 QA 分母、事实诊断、耗尽数、生成数、tokens、累计及中位耗时均一致。

## Score and Attribution

| Profile | Backend | Strict | Tools | QA strict | QA knowledge | QA length + empty content |
|---|---|---:|---:|---:|---:|---:|
| P5 | 0.24.0 | 7/15 | 3/6 | 4/9 | 9/9 | 0/9 |
| P5 | 0.34.0 | 7/15 | 4/6 | 3/9 | 9/9 | 0/9 |
| P7 | 0.24.0 | 7/15 | 6/6 | 1/9 | 1/9 | 8/9 |
| P7 | 0.34.0 | 7/15 | 6/6 | 1/9 | 1/9 | 8/9 |

P5 的知识字段诊断正确没有使错误引用、类型或严格结构自动通过。P7 的八次 QA 失败在各后端均实际生成 4096 tokens，`done_reason=length`、thinking 非空而最终 content 为空；这是有完整测量的输出预算失败，保留 0 分正确，不能把推理里出现的值充当最终答案，也不能称作证据未知。

配对变化不是普遍改善：P5 救回 8K `tool_chain`，同时退化 8K `multi_hop`；P7 救回 4K `multi_hop`，同时退化 16K `multi_hop`。新 P5 两个 16K 工具案确实均未发工具调用。单种子、共享模板、固定顺序以及后端栈/默认值/解析差异限制因果推断；不能把成功位置变化归纳为长度单调能力。

累计耗时 P5 为 52.5197 → 41.3998 秒，P7 为 466.8200 → 431.5522 秒；新旧生成次数及输出总量并不相同，因此报告只称整案观察耗时是准确的。新侧实际输入范围为 2169–15892 tokens，4K/8K/16K 是正文目标，不是实际 provider 输入计数，更不能代表已测满 64K。

## Actual Load, Resources and Cleanup

100 份逐生成前后 loadcheck 分别对应 P5 的 23 次、P7 的 27 次生成。每份 `log_offset:log_end` 在原 server.log 的字节 SHA 均匹配；分段唯一启动命令与记录的 llama-server argv 相同，冻结 `parse_load` 的全部解析字段重放一致。P5 绑定 PID 60904 / start_ticks 500006，P7 为 61361 / 504745；各 profile 全部证明与自身 warmup、cleanup 的 load 身份相同，boot 与 daemon owner 一致。两次加载独立，未沿用首次失败预热的旧证明。

实证包含 34/34 层 offload、单序列 65536、f16 KV、CUDA0 model 4717.38 MiB、CUDA_Host model 545.62 MiB、CUDA0 KV 2048 MiB 及计算缓冲。保留 `physical_gpu_fraction=null` 正确；不能用 `/api/ps` 的归一比例宣称全部物理模型字节驻留 GPU。

正式 **876** 个 GPU 样本均完整；由完整样本重算峰值 **10836 MiB**、最小余量 **5467 MiB**。非阻断数据边界：P7 / 4K `missing_evidence` 的 response 标量 peak 为 10822 MiB，finally 收尾的最后一个样本为 10827 MiB；冻结 backend 在 return 计算 peak 后再等待采样线程结束可解释该差异。主报告使用完整 samples，整体峰值、余量和门禁结论不受影响；原标量和原样本都应保留，不回写。此场景 RAG 未驻留，不能外推共享 PHM 显存预算。

两 profile 的初始驻留均空，结束 `owned=true` / `unload_confirmed=true` / `after=[]`，卸载前 load 身份与正式轮次一致。daemon 最终空驻留记录与原 owner 对应，停止记录为 `stopped=true, exit_code=0`。原首次预热失败的 0 正式案、原未确认 cleanup 与后续独立手工清理证据仍保留，不混入 30 案质量分母。

`praise (non-blocking)`：报告将请求参数、后端实证、物理驻留、模型成绩与真实 PHM 覆盖分开陈述，没有用工程测试通过代替模型验收。上述是历史证据核验，本轮未查询当前服务、运行模型或重新执行测试；只写本报告及获授权的 P13 评审文件。
