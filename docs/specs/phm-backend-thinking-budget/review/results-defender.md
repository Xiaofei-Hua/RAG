# Defender Report — P13 Results

**Review date**: 2026-09-15  
**Review object**: `phm-thinking-context-backend-budget.json`、主报告 `New Backend Output Budget Results`、新 `backend-budget-v1/execution-v1/native-p13` 与基线 `execution-host-buffer-v2/native-p7`。  
**Method**: 独立轻量文件/SHA/JSON/NDJSON核对及冻结纯函数重算；没有运行测试、模型、服务、构建或下载，只写本报告。

## Decision

新增 Critical / High 为 **0 / 0**。原始证据支持增加输出预算的局部收益，同时保留成本和失败；不支持已解决问答、通过留出或新后端真实 PHM 验收。

本次 artifact SHA：`285e16c168a30fe133a14bf88525ca03fe5793bd3adebd428a82ba36376ccda1`。**483 项来源 SHA 全部匹配**；未重复散列大型模型文件，同权重与二进制身份依据冻结登记和本次加载证明。

## Independent Read-back

- P13 的 15 个唯一 case 与事前 schedule、completion 一致，未执行为零。case 字节/顺序与 P7 相同；15 对实际初始请求逐字段仅 `options.num_predict` 为 4096/8192。有效 policy、Thinking、seed1101、采样、模型、64K窗口及输入门禁不变，运行源副本与 `722e964` 登记匹配。
- 新旧 **54 条原始流**重组后的 content/thinking/tool_calls、唯一终帧和 usage 均与 response 相同；**30 份答案**用冻结 grader 重算，全部诊断及主分一致。**24 个模拟工具事件及24个续轮请求**与原参数、返回、跨步依赖和消息追加一致，未出现对应 oracle canary。
- **8 行**分长度/总体汇总逐项一致。30 案均有已知成绩和 safe=true，整案耗时小于 180 秒；output_limit 保留模型 0 分，没有将未知测量混成失败或删除。

## Quality and Cost

| Metric | P7 / 4096 | P13 / 8192 |
| --- | ---: | ---: |
| Strict | 7/15 | 9/15 |
| Tools | 6/6 | 6/6 |
| QA strict | 1/9 | 3/9 |
| QA knowledge diagnostic | 1/9 | 6/9 |
| QA output limit | 8/9 | 3/9 |
| Empty content at output limit | 8/9 | 2/9 |
| Generations | 27 | 27 |
| Generated tokens, including thinking | 39604 | 62037 |
| Sum of case elapsed seconds | 431.5522 | 663.0943 |

两案严格救回是 8K `version_conflict` 和 16K `multi_hop`，退化零案。三案仍实际生成8192并以length结束：4K/16K版本冲突为空content；8K多跳已输出JSON，但截断于来源编号中间。后者不是完整答案，也不应修补JSON后计分。

三个 `missing_evidence` 答案均为可解析JSON，`status=insufficient_evidence`、`days=null`正确，却将题目要求的单个 `source` 写成两个DOC的数组。类型及来源契约均未满足，三案保持严格0分正确。P13沿用旧policy是隔离预算的需要；该提示有单复数混淆，但本轮没有单独操纵提示，不能据此确认具体失败根因或全部归因权重。

累计耗时约增加54%，输出也增加，不能解释为同质量吞吐改善。P13所有轮次实际输入 **2169–15892 tokens**；4K/8K/16K是body target，不是实测满64K。单个已暴露种子、共享模板及固定顺序只支持探索；同seed未证明GPU位级确定。

## Load and Cleanup

独立核对 **54 份逐生成前后 loadcheck**，以及warmup和cleanup各一份：所有日志切片SHA、唯一启动argv及冻结解析结果相同，均为34/34层、65536单序列、f16。全程绑定本次 llama-server **PID72823 / start_ticks723299**、同boot与daemon owner；CUDA_Host model缓冲及 `physical_gpu_fraction=null` 保留，没有借用旧加载回执。

**1207 个正式GPU样本**完整，重算峰值 **10838 MiB**、最低余量 **5465 MiB**。此处RAG未驻留，工具为模拟，不能据此声称共享RAG/PHM资源已验证。

初始驻留为空；模型卸载前同digest/同load，返回done/unload且after为空。daemon最终空驻留，清理记录匹配 **PID72549 / start_ticks722709** 的原boot/argv/cwd，stopped=true、exit0。现有1661 passed/9 skipped/3 warnings属于先前已审工程日志，本轮未重跑；本次模型结果与工程验证分开。

独立核验后已读正式 `results-critic.md`，无新增finding。按五步核验：事实与原流一致；截断和来源契约失败实际可达且保留0分；无需改代码或评分；解释属于本次结果范围；现有分项呈现已是合适缓解。接受其有界结果结论。主报告也已改为“模型与旧提示的组合中发生、未单独操纵提示、无法确认具体根因”，未把提示混杂直接称为已证根因。

无范围外转单。原失败、三案耗尽、所有原分与原数据均保留；真实RAG温度/预算九案和后续45/9案留出须另凭新证据裁决，不由本结果提前通过。
