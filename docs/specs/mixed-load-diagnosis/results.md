# Results — Mixed Load Diagnosis

## Outcome
CONTROL-only固定8个真实API全部完成观测。两轮Fast均因混合负载多等约一分钟，公开正文与必要事实/条件/来源完全相同。Deep无论独立还是混合均180秒限额通知，四个有效正文TTFT为None。本轮已给第3步独立优化实验真实依据；未实施调度器/新版引擎，不能称优化已取得收益或已准许默认。

| Round | Fast isolated (s) | Fast mixed (s) | Difference (s) | Deep useful answer |
|---|---:|---:|---:|---|
| 1 | 21.772 | 81.762 | +59.989 | isolated/mixed均None |
| 2 | 21.066 | 80.407 | +59.341 | isolated/mixed均None |

Fast两轮中位数21.419→81.085s（3.786倍），只是一个Fast问题/一个Deep问题的描述性结果，不是业务P95或全局速度承诺。独立模式Fast在Deep结束后才到达，服务时间不含未提交的等待；mixed固定Deep发送30秒后Fast到达，实际时点保存。四场均同HEAD a51214ab42aca7641c73898d7182479f3639352d、全GPU4096，17语料及模式/配置固定，四个独立进程/存储、4次既有16token非题目预热。

## Mechanism and Actual Cost
- r1 mixed：Fast首个HTTP在60.001s ReadTimeout，第二次21.179s完成。r2 mixed：仅一次HTTP，总80.240s，59.597s才收到headers/首chunk，随后完成。不能把两轮都说成重试；先前进度口头误述已更正。
- isolated两次Fast首chunk约0.225/0.224s；全部5个Fast实际payload（含一次重试）相同。相同输入/公开正文/接收工作下等待增长，结合本native Parallel:1，支持长NLI与Fast在共享执行位竞争。headers与首chunk不是服务端sem取得时点，不将59秒差值冒充精确排队占比。
- 4场HTTP为12/12/11/11，共46；对应37次逻辑调用，额外9次物理尝试（judge8、Fast1）。25次judge尝试保留所有ReadTimeout/取消/空内容，不能拿成功子集计算效果。
- Deep的生成内容四场相同且包含9小时对600分钟=10小时的比较与8W/5W不等工况限制，但只存在内部草稿。最终四次action=block、公开正文是限额通知；不能将正确草稿计作成功交付。
- 共享旧核验契约另有直接证据：r1 isolated第5条HTTP，5918 completion tokens、约59.501s、content为空，reasoning反复纠结entailed/supported冲突；另一事实调用2414tokens、24.086s才正确返回。请求wire虽写max_completion_tokens4096，实际预算兼容开关关闭，不能称有效生成被4096封顶。这些是成本与下一单因素设计依据，不是本轮已修复。

## Decision and Limits
双独立结果审阅见review/results-{critic,defender}.md。未见负载新增正文事实错误；共享核验未知/提示、旧引用风格及Deep不可用保留。自动quality_pass因原题没有keywords而为None，不是这次人工全文失败判据。
第3步允许进入保留原输入、工作预算、取消、公平和检查后发布的隔离实验。应用不抢占队列不能取回已开始的长NLI占位，不先承诺解决全部一分钟；优先比较真实并行或资源隔离与公平准入的适用范围。[0.40.15官方发布](https://github.com/ollama/ollama/releases/tag/v0.40.15)已声明recurrent/vision GGUF多请求支持，[实际该版本调度源码](https://github.com/ollama/ollama/blob/v0.40.15/server/sched.go#L510)不再对qwen35强制单槽；这里只构成新候选依据，尚未本机测过，不改主服务。
另一独立方向是只开现有single契约、保留思考与原预算行为。过去P1共用none/compat，不能把关闭思考的数学错误和纯契约修复继续绑定裁决；下一诊断必须另冻结，不能追溯将旧组合改判PASS。
固定8API到此停止。当前生成/judge实验默认不变；模型已从本任务隔离服务卸载。第4步原整答检查下仅隐藏生成的有限no-go结论不变，不将本混合证据当作安全分段资格。

## Reproduction
validation/protocol-v1.json保留完整corpus/题目manual/时序，runner-v1.tar.gz保存临时工具与回归；raw-v1.tar.gz保存完整公开终态、模型实际输入/响应/时序/原日志及首尾身份，metrics-v1.json为紧凑观察表。数据库与原模型文件不重复打包；正式模型/所有标签均未由工具替换或补造。
