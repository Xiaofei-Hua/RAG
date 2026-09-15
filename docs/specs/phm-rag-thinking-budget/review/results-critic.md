# Critic Report — RAG Temperature and Requested Budget Results

**Review object**: `docs/research/artifacts/phm-thinking-context-rag-budget.json`、主报告 RAG Temperature and Requested Budget Results、原九案及四个直接 HTTP 字段探针。  
**Review mode**: 冷路径结果与证据只读审查；不审定生产修复效果。  
**Review date**: 2026-09-15

## Summary

- Critical: 0；High: 0；Medium: 1（派生 SSE 字段补全已核验）；Low: 0。
- 最终 artifact SHA 为 `c0d8471a65aab5751caa38b47cbd2f653979aad95b408fc565b894894f108bdb`。其258份来源 SHA 全部独立匹配；9份原案例、38份 provider 原始请求/响应与四个字段探针均可回连。
- 可以接受为既有短问题的真实 RAG 探索和协议诊断。不能将 B8192 当成有效8192预算对照，不能将超时后日志200补算成功，也不能据此宣称完成整体 PHM 留出或确定9B能力上限。

## Denominator and Answers

三份 HTTP 请求与事前 registration 一致，每条件各执行一次；各服务原日志均只有这三次 `/api/chat` 调用。恢复登记明确排除已经执行的条件，先前案例 SHA 未变。九案全部保留，基线 high/T0/B4096 三案另列，未混入新的九案分母。

| Condition | Fast case 1 | Fast case 2 | Thinking case 3 | Original HTTP outcomes |
|---|---|---|---|---|
| T1 / requested4096 | 200 / 26.02s | 200 / 6.37s | timeout / 180.09s | 2 responses + 1 timeout |
| T0 / requested8192 | 502 / 41.91s | 200 / 31.48s | 200 / 61.37s | 2 answers + 1 error |
| T1 / requested8192 | 200 / 32.11s | 200 / 25.56s | timeout / 180.10s | 2 responses + 1 timeout |

独立解析六个可见 answer，并核对预登记事实与来源：各自的17或11/SYN-INSPECT-BALANCE均出现；来源编号命中分别为2、0、1，完整来源文件名命中分别为1、2、1。六份答案均至少具有其中一种来源表达，但这两个诊断维度没有合并为新的严格分数。原报告明确只核对目标字段，并保留 T1/B4096 第二案将设备编号写成“设备型号”的额外错误，表述准确。第二、第三题是同问题的两条应用路径，不能把重复事实当独立题目。

两个超时的 status、body可用性和答案/事实/来源诊断仍为 null；T0/B8192 第一案实际 HTTP502、原 body为“模型未返回可展示内容”，其答案可用性为False、事实/来源不可判定。该案例的 provider虽HTTP200，却4096 tokens、length、空content；没有把基础设施/展示失败换成质量0分。主报告的旧基线41.83/31.79/54.70秒也与旧原始案例一致。

## Provider, Deadline and Resource Evidence

原响应共36份非流式 JSON及2份完整 SSE，38份record均completed。全部实发请求为 `max_completion_tokens`、reasoning_effort=high；T1/B4096为16次T1，T0/B8192为6次T0，T1/B8192为15次T1加最后一次T0事实核查。最后的 `103727028d7048c1ad7b977ceaa2ffe5` 不得因条件名字而改写成T1，当前artifact和正文已正确单列。未把未显式发送的 top_p/top_k 或历史惩罚参数推断为已生效。

两份SSE无usage，input/output tokens保持null；原流均有stop、非空content及`[DONE]`，这些独立可观测属性不应随usage缺失而丢失，见F-02。其余36份usage与原响应一致，已知输入范围44–3975 tokens。该范围不构成长上下文或64K容量证明。

截止/最终请求集合分别为14→16、6→6、15→16，与所有原provider目录及case内ID集合一致。T1/B4096截止后新增两次请求，T1/B8192截止后新增一次；这些仍归本案，不是新独立样本。两份晚到日志分别为199051.6ms、221535.5ms，最后一组的16份终态record SHA和30085字节日志前缀均匹配；两份原timeout case SHA未变。没有取得客户端晚到body，不能用已捕获的某个中间provider答案或handler200推定最终应用答案成功。

九案1089份GPU采样无缺测，逐案计数/峰值与artifact一致，合并峰值14436MiB、最小余量1867MiB。采样时间单调且均位于各自原HTTP/180秒窗口，两个超时之后的后台活动没有这些持续样本；当前正文已限定这一点，不应称为覆盖199/221秒全程的性能观测。

provider的session_id均null。归属证据是每条件独立recorder目录、固定模型/上游、原请求与串行HTTP日志区间和新增文件集合；不是供应端session header直接绑定。

## Ownership and Cleanup

首条件的手动清理边界沿用已独立核验的 `resumption-critic.md`，原cleanup-pending及控制器错误保留。新增两组shared前后均为同一登记进程（T0 PID86002/start953898；T1 PID88910/start985080）、GPU BGE配置及实际loaded CPU reranker；模型前后观察均为冻结digest与65536窗口。停止前保存的完整owner/进程组包含实际子进程，停止后members为空，原服务日志有对应 Finished server process。

T0明确卸载后立即查询仍见过渡驻留，原错误记录未被删除；05:21:13后续空态、端口关闭与原案例不变证明早于05:22:44下一组登记。T1最后provider于05:27:45完成，晚到handler200及终态记录保存后才在05:28:31–32停止自有服务，随后明确卸载并观察空态。探针owner05:29:26引用该清理SHA，初始驻留为空，四次探针因此没有与原图生成并行。系统Ollama保留；这些证据不回填成首条件曾成功发出显式卸载。

## Direct Field Controls and Interpretation

四份实发请求逐项等于事前冻结payload，8个request/response SHA和结果字段一致。`max_tokens=8/32`分别以length且8/32 tokens结束；`max_completion_tokens=8/32`均292 tokens并stop，内容相同但各自完整响应原字节分别保存。单次GPU观察、模型digest、0.24版本、卸载回执及最终空态均归本次探针。

该对照直接支持当前0.24兼容接口的字段差异，与锁定LangChain改名及已检官方源码相符。它不是原九案的重跑，不计质量/留出成绩，也不验证0.34实际调用、双键优先级或high/8192的RAG效果。主报告把本次预算标为Requested并提出先修复协议再做有效预算对照，符合证据。

`praise (non-blocking)`：固定九案、历史基线、超时原null与截止后诊断被分别保留；报告没有把六个HTTP200当成完整PHM通过，也没有把这批请求字段未生效的8192结果用于否定增加有效输出预算。

## Findings

### F-02 — SSE已知终态与内容不应因usage缺失而一并标null

`suggestion (non-blocking)`；此项为派生结果字段补全，修订已核验。

- **id**: F-02（接本spec恢复审查F-01，未复用编号）。
- **severity**: Medium；按critic §2接口字段语义欠定义。仅影响冷路径artifact的证据表达，不改热路径或案例分数，不构成High。
- **location**: `docs/research/artifacts/phm-thinking-context-rag-budget.json` 的 `provider_events`，ID `aa0fbbfede75496a95ba25ea767d2ec6` 与 `8d13989f2e794e76ace66c457ff1dcb7`；涉及unknown含义与证据完整性。
- **symptom**: 首次读取时两条事件的finish_reason及final_content_nonempty为null；逐条解析原SSE可读到stop、492/772字符content以及`[DONE]`，仅usage确实缺失。
- **impact**: 读者可能误认为这两次供应端终态或内容也未捕获；HTTP结果及未知tokens分母未被改变。
- **root_cause**: 派生摘要没有为SSE提取这两个可观测字段。
- **recommendation**: 只从已有SSE补finish_reason=stop、final_content_nonempty=true及完成标记；usage_available=false和tokens=null保持不变，不动原始数据及评分。
- **verification**: 已对两份原流逐data帧解析、核对`[DONE]`，再读最终artifact；两字段及stream_done_observed均修正，全部258来源SHA与九案分数/分母未变。无需运行模型或新增测试。
- **status**: open（派生修订已独立核验，待defender/commit/tracking归档；无剩余C/H阻断）。

本轮只读取已存源码/JSON/原流/日志并作轻量解析与SHA核验；未启动服务、推理、测试、构建或下载，未修改任何原始证据或业务代码。
