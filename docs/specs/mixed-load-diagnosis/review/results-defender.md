# Results Defender — Mixed Load Diagnosis

**Date:** 2026-11-06  
**Decision:** 两轮均证实本负载下 Fast 交付受到明显干扰；支持 Step3 机制设计，尚未证明隔离/并行/调度候选有效。没有观察到负载新增的公开语义错误；Deep 共有不可用保持失败，默认不变。  
**Scope:** 独立读取全部 8 个公开正文、原请求、四场 arrival/acceptance 与 46 条物理 HTTP 收据；未读取另一评审、未运行模型或修改产品。

## Per-scene Results

原始根目录：`data/eval/readiness-integration-20261106/mixed-load-diagnosis-v1/observed`。以下 I/M 分别为 isolated/mixed；结果位于对应 `rN-C3-c1/thinking-c1/result.json` 或 `rN-C3-c2/thinking-c2/result.json`。

| Scene | Fast 实际到达（相对 Deep 发送） | Fast 有效发布正文 TTFT | Deep 公开结果 / 有效 TTFT | 模型 HTTP（Deep / Fast） |
|---|---:|---:|---|---:|
| r1 I | 180.017s，Deep 已终止后 | 21,772.185ms | 180s 限额通知、block / None | 11 / 1 |
| r1 M | 30.025s | 81,761.598ms | 180s 限额通知、block / None | 10 / 2 |
| r2 M | 30.006s | 80,407.411ms | 180s 限额通知、block / None | 10 / 1 |
| r2 I | 180.015s，Deep 已终止后 | 21,066.159ms | 180s 限额通知、block / None | 10 / 1 |

Fast 同题增加 **59,989.413ms / 59,341.252ms**，为各轮 isolated 的 **3.755 / 3.817 倍**；这是完整交付等待变化，不是精确引擎排队时长。两场 mixed 的到达误差分别约25ms/6ms，且 Fast 到达发生于 Deep 生成末端或核验阶段。isolated 的计时从 Fast 自己发送开始，没有把尚未提交的等待计入服务时间。

## Quality and Publication

四个 Fast 公开正文逐字相同，均保留正常连续使用、建议每120个日历日、首次投入使用确认起算、更换探头后先校准且从此次校准完成日起算、不能用出厂/收货/入库替代，并用中文引用对应澄晖资料。三项原 manual 均满足；实际 sources 的正文与来源相同，仅独立入库 ID 等运行字段不同。引用显示中的空格及“尚未完成依据核验”提示也是共同输出，不是混合负载新增问题。

Fast 的有效时间指经过现有发布检查后交付的资料回答，**不表示 NLI 已完成或所有事实已被模型核验**：元数据明确为 sanitize、degraded、grounding=None/fast_mode。提示必须原样保留，不能为描述速度删除质量限制。

Deep 四次公开输出只有“未能在服务限额内完成”的通知，无事实答案与来源；全部有效 TTFT=None。原始 request_cost.first_checked_body_ms 虽在约180s有数值，也只对应通知，不能挪作合格答案时间。四次内部生成正文相同，已有9h与600min=10h、芦序记录更长及8W/5W不可外推同负载的正确比较，但它们没有发布，不能用内部答案补记公开成功。不存在本次“修复 Deep 质量成功”的证据。

原始定位：四场 result.json:50 为 Deep 通知；r1 I:253、其余三场:247 为 Fast 全文；对应 effective_first_body_ms 位于 r1 I:406、其余三场:400。

## Physical Attempts and Attribution

- r1 M Fast 的第一 HTTP 在 Deep 发送后30.220s发出，60.001s 后 ReadTimeout、无响应；第二次在90.601s发出，耗21.179s并完成。该轮确有一次 SDK 重试。
- r2 M Fast **只有一次 HTTP**：30.167s发出，headers/首chunk等待59.597s，总耗80.240s；随后正常生成完成，不能把这轮也写成重试。两轮 isolated 首chunk约0.225/0.224s。
- 46 条 HTTP 分布为12/12/11/11，其中 judge 为7/6/6/6，共25。37 次逻辑模型操作对应9次额外尝试：judge 8次、Fast 1次。25次 judge 中2次获得完整响应、15次 ReadTimeout、8次随请求预算取消；额外成本不能只按逻辑调用数隐藏。
- 所有5份 Fast wire payload（含重试）完全一致；Deep intent/agent/grade/generate payload 跨四场也完全一致。judge 使用同一原契约，但预算内推进到的声明数不同：r1 I 5个，其余4个；重试不是换提示。未将“控制输入相同”误写成所有后续尝试数量也相同。
- 混合 Fast 发送时，Deep 已有长调用在途，随后出现显著无响应等待，与既有 Parallel:1 相符，支持共享执行资源干扰机制。但 HTTP 起点/首chunk并非引擎执行开始；预填充、思考、网络及未观测执行状态仍在其中。不能把59–60s差值或占比直接定名为精确 queue，也不能据此证明仅有单一原因。

物理定位：r1 M/model-http-responses.jsonl:7–8 为 Fast 两次尝试；r2 M 同文件:7 为单次长等待；四文件均位于各场 thinking-cN 子目录。

## Shared NLI Evidence and Step3 Decision

r1 I/model-http-responses.jsonl:5 的原 NLI 同时含 `entailed`、未替换占位符及后置 `supported/rationale` 要求。模型在 reasoning 中反复纠结两种格式，输出5918 completion tokens、finish=stop，却 content 为空；这仍是不可用 judge 响应。该事实解释了长调用自身也有成本问题，但不是负载引入的新提示，也不是本诊断修好了旧 NLI。

**支持设计下一步，优先检验真实并行能力或资源隔离的可行性。** Fast 输入与公开质量稳定而等待重复增加，已足够构成独立性能问题，无需先要求旧 U5 全面正确。资源容量、实际执行位和公平性尚未验证，不能把新进程/并发参数本身当成获得并行；本报告不预授执行方案或默认。

单纯不抢占的优先队列不能收回已经占用执行位的长 NLI。本次两轮 Fast 抵达时该情况已发生，因此不能保证仅调应用队列即可消除约一分钟等待；它最多对后续排队和重试有待验证的作用。任何候选均应保持输入、工作预算、取消及发布边界，记录 Fast 改善与 Deep 成本，不能用饿死/截断 Deep 冒充收益。

四场记录的语料/两题与冻结协议一致，完整模型4096上下文及全GPU状态一致，acceptance 前后身份稳定；当前 HEAD 为 a51214ab42aca7641c73898d7182479f3639352d。固定8 API 已结束；此结论不新增样本、不宣称调度收益或默认资格。
