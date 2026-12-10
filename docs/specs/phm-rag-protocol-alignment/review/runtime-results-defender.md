# Defender Report — Post-fix RAG Runtime Results

**Review date**: 2026-09-15
**Scope**: 本轮registration/reporting-plan、18案原始HTTP/provider记录、身份/资源/清理证据、汇总artifact及主报告新增节。仅只读分析与SHA核对，未运行测试、模型或服务；仅写此报告。

## Decision

新增 **Critical 0 / High 0**。现有证据支持“修复后实际发送正确预算、这六次Grade符合契约、短题图流程可完成”，并支持一对增加输出预算后取得答案的直接观测。它不支持普适质量提升、长上下文能力或整体PHM最终选型；原生45案与真实PHM九案留出仍待执行。

## Denominator and Answers

六条件各三案，完整18案保留；17次200、1次502，没有客户端超时。全部原case的请求/模式、trace、状态、时长、答案及来源与汇总逐项一致，对应POST终态日志各唯一匹配。502的事实与来源值保持null，没有改为0或移出分母。

| Condition | HTTP 200 / 502 | Three case times (s) | Answer boundary |
|---|---|---|---|
| none / T0 / 4096 | 3 / 0 | 2.98 / 4.47 / 5.51 | 三份答案包含目标事实 |
| high / T0 / 4096 | 2 / 1 | 41.70 / 31.60 / 50.73 | 第一题无可展示答案 |
| high / T1 / 4096 | 3 / 0 | 42.27 / 22.89 / 42.50 | 第一题来源字段中途截断 |
| high / T1 / 8192 | 3 / 0 | 31.64 / 18.95 / 61.90 | 三份答案包含目标事实 |
| high / T0 / 8192 | 3 / 0 | 50.86 / 31.48 / 50.53 | 三份答案包含目标事实 |
| none / T0 / 8192 | 3 / 0 | 2.71 / 4.39 / 5.35 | 三份答案包含目标事实 |

17个可见答案均出现预登记目标事实；独立读原文未发现把旧999天或SYN-IGNORE当作当前规则的回答。来源编号、文件名、检索返回来源继续分别统计，不能从来源附件中出现编号推断答案已引用它。high/T1/4096第一题早先正文出现完整WARMUP-OPT-V2，末尾却止于“WARMUP-OPT”，原provider为length；因此字面事实/ID命中不等于完整答复。没有新增复合通过率。

## Actual Budget and Grade

36个provider的request/response SHA及terminal引用的record SHA全部匹配；每个汇总provider的预算、温度、reasoning、stream、usage、finish和字符数均与原件一致。六条件分别实发六次对应参数，均为 `max_tokens`，未出现 `max_completion_tokens`。

high/T0第一题配对除max_tokens外请求完全一致，供应端输入均699。4096时completion_tokens=4096、length且content空；8192时completion_tokens=5031、stop，输出17天及正确编号。前者12485字符reasoning确为后者14954字符reasoning的完整前缀。该对证据支持预算扩展已生效，不能据此推断长文或所有Thinking失败都会恢复。T1/8192第一题只报告3037输出tokens，不能把该题变化单独归因于8192上限。

六个图案均恰有四次provider调用，时间顺序为**意图分类→工具选择→Grade→流式生成**。工具调用均以tool_calls结束；Grade的真实json_object请求明确binary_score，响应均为yes，日志均为relevant=True、next=generate，未见本轮重复Grade→rewrite。它验证的是这些问题的真实RAG路径，不是整套PHM自主工具任务，也不能把旧组到新组的变化全部归因于两处修复中的某一处。

六份生成SSE均能从原文观察到stop与DONE，usage仍为null。已知186–1714是供应端报告的输入范围；某些结构化Grade的completion_tokens很小却含长reasoning文本，不能把这些字段充作完整推理token开销分解。该限制已进入主报告及artifact。

## Resources and Ownership

六组共1189份GPU样本，逐组最大相邻间隔约0.576–0.594秒，GPU/system顶级记录均非null；整卡峰14519MiB、最小余量1784MiB，与汇总一致。各组加载前模型为空，加载后的daemon/runner绑定与三案前后及显式卸载前一致；共享RAG进程、GPU embedding/CPU reranker配置及Milvus兼容证据相符。两类自有组stop-before的owner与成员、组退出/端口关闭及最终模型空列表均核对通过。

这些是本轮实际资源证据，不表示每个检索分支均无降级。high/T0/4096等预热日志出现Sparse M3降级为空（list无keys），实际返回证据仍可核验；主报告已加入此限制，本轮不扩展修复该分支。

## Wording Adjudication and Provenance

按事实→可触发误读→影响成本→范围→等价替代核对两处文字边界：①初稿把900秒观察概括为已有模拟验证，但v3模拟覆盖的是HTTP截止/晚归；②健康摘要不能证明稀疏分支无降级。均可通过准确限定文字解决，无需改原件或本轮分数。已读回修订：本轮无客户端超时，900秒观察分支未实机触发；正常trace/provider终态由18案验证，截止/晚归由密封模拟验证。第一项对应critic正式 **F-05 Medium**，裁决为 `accepted-by-defender`，提交/tracking待回填；稀疏分支提醒不另造finding。两项修订接受，未形成新的C/H阻断。

独立核对artifact的475项来源SHA，全部一致；读取版本的artifact SHA256为 `f38b42ae8f3a749c13b8c6ade23f49c14736ca0f541ef3f24d2b3ec58e1f2e62`。固定顺序、重复已暴露短题、缓存/检索状态及T1随机性限制因果解释；none约3–6秒、high约19–62秒只能用于本轮分路候选探索，尚不是最终选型或留出验收。
