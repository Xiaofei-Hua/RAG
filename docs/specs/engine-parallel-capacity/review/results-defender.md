# Results Defender — Engine Parallel Capacity v2

**Date:** 2026-11-06  
**Decision:** **DIAGNOSTIC_PASS_NEXT_VALIDATION**。同版N2达到冻结的Fast收益条件，未发现公开答案新增实质退步；足以进入独立新题/孤立资格验证，不能直接启用默认。  
**Scope:** 独立审阅四场8份公开终态、完整生成输入/正文、46条物理HTTP记录及容量/到达收据；未读取另一结果评审，未运行模型、GPU或测试。

## Frozen Result

| Scene | Fast effective body (s) | Fast manual quality | Deep public outcome |
|---|---:|---|---|
| r1 N1 | 43.309891 | 三项义务均满足，逐项文件名引用 | 180.037s预算通知，effective=None |
| r1 N2 | 24.064907 | 三项义务均满足，末尾统一来源 | 180.107s预算通知，effective=None |
| r2 N2 | 23.910475 | 三项义务均满足，证据1可追溯 | 180.035s预算通知，effective=None |
| r2 N1 | 38.418378 | 三项义务均满足，逐项文件名引用 | 180.082s预算通知，effective=None |

两轮配对Fast降幅分别为**44.44% / 37.76%**，方向一致；N1/N2中位数为**40.864135s / 23.987691s，下降41.30%**，满足design.md:18的20%门槛。分母只包含本次同0.40.15的N1，不混入旧0.24结果；这是有限样本的有效正文到达收益，不是精确排队耗时或业务P95。

四场Deep公开内容均只有“本次请求未能在服务限额内完成……”且action=block，不能当有效答案。四份内部生成草稿均有9小时、600分钟=10小时、8W/5W差异及不可外推相同负载的正确比较，但未交付，不能补成成功。N2没有出现同版N1交付而自己失去交付的新增可用性退步；Deep共同缺陷仍未解决。

## Facts and Citation Traceability

四份Fast全文均保留：正常连续使用、建议每120个日历日；首次从完成投入使用确认日而非出厂/收货/入库日；换探头先校准，新周期从校准完成日起算。均为中文，没有扩大适用条件或把建议改为强制要求。

- r1-N2把三个均由同一资料支持的条目统一列为“依据来源：[证据1] (澄晖水质计_Q2维护建议.txt)”。来源范围明确，未引用另一材料；统一列来源不等于证据丢失。
- r2-N2三处为“[来源=证据1]”，正文不重复filename。实际Fast输入明确编号1对应澄晖Q2；公开sources第1项保留文件名、完整正文和原件信息。SSE done.sources直接存入消息（web/src/stores/chat.ts:341）；来源面板按该顺序显示编号、文件名及可展开全文（web/src/views/ChatView.vue:260、266、274）。因此用户可由“证据1”查到唯一对应材料，符合冻结manual的引用义务。
- 正文使用普通Markdown渲染（ChatView.vue:365），没有专用inline引用跳转；不把上述写成已验证自动链接。旧regex在没有来源章节时直接放行（agent/guardrails/output_guardrails.py:243），也不能据此宣称核验完成。四份Fast同样保留未核验提示、grounding=None、sanitize/degraded；本次人工核对通过不改写该运行状态。

结论：引用样式有变化，未发现本题事实可追溯性实质损失；不额外要求逐条重复同一filename，也不忽略真实来源错配。

## Execution, Costs and Boundaries

- 四场均observed，外层process_exit=0、无场景环境error；内部runner_exit=1保留Deep失败，不能解释为全质量通过。每场代码身份前后均58df42dd93298f1b497f。原v1准备失败独立保留，不算这8题的性能观测。
- 实际Fast HTTP开始在Deep开始后30.028 / 30.022 / 30.023 / 30.022秒；应用并发2不变。四份Fast生成payload完全相同，四份Deep生成payload也相同；intent/agent/grade各自输入同样未变。后续judge声明随生成措辞/处理进度变化，不伪称所有judge输入都一一配对。
- 8个应用API共**42次逻辑模型操作、46次物理HTTP**（各场逻辑9/13/10/10，物理11/13/11/11）；额外4次均为既有SDK judge重试，Fast各一次HTTP。26次judge HTTP中6次ReadTimeout、8次在请求预算处取消；失败及未知均保留。
- 两臂各场QA总墙钟仍约180秒。N2逻辑/物理调用合计23/24，N1为19/22；N2可在同预算内推进更多核验，但没有交付Deep答案，不能把这些调用当免费收益或完整核验成功。截断length、空正文和未完成JSON均不得补判。8份生成流都观察到finish_reason=stop；其收据complete_body=false及无usage原样保留，不据此虚构完整token成本。
- 另有固定4次非题目、16token原生预热；首场预热52.837秒，之后约3.6–4.1秒，均在QA计时前且不混入Fast收益。它们是装载准备，不是合格问答输出。
- 四场实际版本均0.40.15、模型digest相同、size=size_vram>0；各server.log:226为34/34层全GPU。N1实际-c4096/-np1；N2为-c8192/-np2，日志:237及slot初始化均确认每槽4096。没有用扩大的总context冒充每请求扩容。
- N1/N2驻留size为5,506,859,006 / 5,807,034,858字节，增加约286.27MiB；GPU KV由128到256MiB。环境设置只改变OLLAMA_NUM_PARALLEL，服务据此还自动把-b/-ub从512改为1024。归因是**同版并行配置整体**，不能声称纯kernel或只改变一个内部执行参数；显存快照不是完整峰值测量。
- N1 Fast HTTP headers约等待17.386/14.350秒，N2约0.173/0.169秒，与等待减轻一致；其中仍含传输、调度、预填充等，不把首chunk/headers差值直接当精确queue。

## Disposition

按事前边界，允许后续独立新题与孤立验证该N2候选；默认保持不变。当前结论仅是这两题、此到达顺序、同版1/2槽下的可重复Fast收益与未见公开质量退步，不宣称Deep修复、全负载公平或所有指标全面更优，也不因此追加3/4/8槽搜索。

原始定位：data/eval/readiness-integration-20261106/engine-parallel-capacity-v2/observed下各scene的observed/r*/acceptance.json、thinking-c2/model-http-responses.jsonl（生成均为第4/5行）、arrival-events.jsonl、actual-capacity.json及server.log。
