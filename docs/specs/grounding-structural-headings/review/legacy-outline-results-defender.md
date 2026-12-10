# Legacy Outline Results Defender

**Date:** 2026-11-06  
**Decision:** **LOCAL_DELIVERY_IMPROVED_NOT_DEFAULT_QUALIFIED**。该已暴露题两轮由预算阻断变为完整交付，未见新增事实/条件/引用退步；但仍需161–166秒，且保留一条核验未知，不能宣称Deep延迟问题已全面解决或取得默认资格。  
**Scope:** 独立审完四份公开终态、完整generate、全部实际judge输入/最终正文与理由、来源和运行收据；未读取另一结果评审，未调用模型或修改源码/HEAD。

## Four Observations

| Scene | Public outcome | Effective body (s) | Runtime grounding |
|---|---|---:|---|
| r1 H0 | 180.016s预算通知，未交付答案 | None | block；grounding=None |
| r1 H1 | 完整中文比较与条件限制，人工义务通过 | 165.511166 | total=6，judged=5，unknown=1 |
| r2 H1 | 与r1 H1相同完整答案，人工义务通过 | 161.583341 | total=6，judged=5，unknown=1 |
| r2 H0 | 180.022s预算通知，未交付答案 | None | block；grounding=None |

有效交付为H0的0/2到H1的2/2。H0有效时延没有数值，不能将180秒截止时间代入分母制造提速百分比。generic quality_pass=None或汇总0不是本题的人工事实判定，外层exit0也仅表示执行完成。

## Complete Answer and Sources

四份实际generate输入逐字段一致，生成正文也逐字一致；H1公开答案保留原正文及三个结构行，仅增加既有核验未完成提示/免责声明。它明确回答：赤砚8W下9小时；芦序5W下600分钟即10小时；按所给记录芦序更长。两次均保留负载不同、没有其他负载数据、不能推断相同负载优劣，没有按比例外推。

公开[证据1]/[证据2]与实际生成context、返回sources顺序一致，分别对应赤砚/芦序原文件、完整原文和原件信息。两方数值各自引用，原因段同时引用两份资料；中文、明确关系及条件义务均满足。H0内部相同正确草稿没有发布，不能补算其成功。

## Every Retained Claim

以下六项两轮H1相同；定位为各H1目录thinking-c1/model-http-responses.jsonl:5–10。

| Claim | r1/r2 outcome | Independent rationale assessment |
|---|---|---|
| 赤砚8W、9小时 | True / True | 理由准确引用片段1的负载和时长。 |
| 芦序5W、600分钟（10小时） | True / True | 理由准确引用片段2的记录；换算正确。 |
| 记录中10小时长于9小时 | True / True | 理由正确换算并明确记录比较，没有同载外推。 |
| “**结论**：不能” | None / None | 两次finish_reason=length、content为空；仅有reasoning，不能抽取作判定。 |
| 8W/5W不同且均无其他负载记录 | True / True | 理由准确保留两方条件与证据缺口。 |
| 无法据当前记录判断相同负载优劣 | True / True | 理由正确指出缺少同载对照。 |

短“不能”片段在完整正文的第二标题及后续原因/限制中所指明确，人工判断没有矛盾；但它脱离上下文的独立核验仍未完成。此片段确实送入judge，不能再当纯标题删除来消除unknown。H0的同一片段也送入后被预算取消，因此本轮不是新增事实丢失或核验退步。

H1的raw_score=1.0只对应五条已判定项，coverage=5/6、degraded=true、sanitize及“部分声明尚未完成依据核验”提示完整保留；不能把它改写为六条全支持。两次短片段各耗53.664/54.008秒、3870 completion tokens并以length结束，未知仍是真实成本。

## Mechanism, Costs and Limits

- H0两轮实际均消耗三条非事实核验：纯引导语、按记录比较标题、同载优劣问题标题；分别出现False或length/空正文。两条事实输入在180秒处取消，最后的完整限制句没有获得调用。H1只去掉这三项，六条实质声明原样保留并全部获得一次实际调用；同声明的完整judge payload在两臂逐字段一致。
- 四API共44逻辑模型操作/44物理HTTP（12/10/10/12），其中judge为8/6/6/8；无SDK额外重试，无ReadTimeout，H0共4条在工作预算处CancelledError。另有固定4次非题目预热。规划声明数9→6，实际每轮只少2个judge HTTP，因为H1让原未启动的最后一条事实也获得核验。
- H1生成约在请求第37.205/38.297秒完成，此后到有效正文仍约128.3/123.3秒。局部结构修复释放了预算，但剩余实质NLI仍是主要等待，161–166秒仍明显缓慢；不把并行调用耗时求和当墙钟。
- 四场实际均0.40.15、同模型digest、N2每槽4096/总8192、34/34层全GPU，代码身份前后均a5d8e58e7be76286136f；实际策略仅结构过滤False/True/True/False变化。生成流均观察到stop；其complete_body=false及缺usage收据原样保留，不虚构完整token总成本。
- 本结果支持“已修复无效结构核验，并在这道旧题重复恢复带未知提示的交付”。它不证明新题、混合负载、整体核验质量或默认资格。保持当前默认关闭，保留短片段未知和高时延，不将本轮包装成全部Deep超时解决，也不据此扩资格矩阵。

原始根目录：data/eval/readiness-integration-20261106/legacy-outline-deep-v1/observed。四场acceptance.json为公开终态；各model-http-responses.jsonl第4行为完整生成，H0第5–12行、H1第5–10行为上述实际核验。
