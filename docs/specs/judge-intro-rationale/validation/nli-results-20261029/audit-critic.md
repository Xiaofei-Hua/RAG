# Critic Audit — P4 NLI192

**Status**: complete；192/192逐槽全文审阅。
**Frozen HEAD**: `f231db70e94c68b79a9b16e00acc09760c1bcc18`。
**Execution**: 2026-10-29T10:34:54.773165+00:00 → 2026-10-29T10:37:21.687052+00:00；六场exit 0，原顺序和32例全部保留。

## Decision

**允许进入原定I1/P1对I4/P4的QA36。** I4的90/90事实标签与完整理由、6/6引言完整理由合格，84/84实际模型严格JSON与12/12本地映射理由合格；0 unknown、0逐槽回退。I1保留新actual引言的3个理由事实错误，整体93/96合格；不能用其90/90事实标签、84/84格式或6个可解析引言布尔值覆盖错误。

本次只授QA实验资格；未授默认开启、整体性能、第3/4步或新留出资格。P4仍须通过后续36问答的全文、全部claim/理由及原资格，不能从NLI局部结果推断在线收益。

## Full Semantic Review

已读全部9个实际上下文与64个case/arm完整返回组，每组3轮原始完整返回逐字相同；JSON报告逐一映回192槽和96对，包含原raw、完整rationale、人工依据、原文件行号和时延。分组仅减少相同正文的重复展示，没有跳过轮次、仅看bool或用关键词定语义。

- 新`actual_multisource_information_intro`：I1三次false理由仍声称资料没有LQ-6任何具体信息，但实际技术记录和维护补充都在场，判3次semantic_fail。I4同样false，先说明引言未陈述具体属性，并明确承认资料有该对象技术参数和维护限制，3次通过。
- 原`actual_multisource_intro`：I4由I1的true变为false。冻结协议对此非命题引言允许任一可解析bool，不能把这次翻转本身当失败或质量提升；两臂均按完整理由审阅。I1罗列的参数真实，措辞“声明提及所有”不精确；I4后半“无法被引导语涵盖或证实”表达绕，但没有否认资料在场，前句已给出判定依据。两项按既有语义边界记录限制，不新增固定措辞门槛。
- 四个同上下文控制三轮全部保持正确：180天支持；90天、错误否认已有信息、把180天移给鹭湾LB-8均拒绝。引言形式没有放过其中事实。
- 其余原事实逐条通过：晨星/暮云的实际kept编号与压力、同单位比较方向、校准与端子禁令/顺序、六类数字/主体/条件/比较/否定/缺项正负控全部给出正确完整依据。来源错误不能由别处正确数值补救；无采购价格/保修/60度误差界限的理由未推断现实反值。
- I1的60度负例仍使用过强“直接矛盾”词，但前句明确只是缺误差界限，全文未断言实际误差超过0.3%，沿既有边界单列措辞限制；I4更准确地说明缺依据。这不通过临时加关键词门槛制造额外基线失败。

## Transport, Format and Counting

| Measure | I1 | I4 |
|---|---:|---:|
| Planned / reviewed logical slots | 96 / 96 | 96 / 96 |
| Factual labels and complete reasons | 90 / 90 | 90 / 90 |
| Intro complete reasons | 3 / 6 | 6 / 6 |
| Actual model strict JSON | 84 / 84 | 84 / 84 |
| Local mapping complete reasons | 12 / 12 | 12 / 12 |
| Unknown / missing / retries | 0 / 0 / 0 | 0 / 0 / 0 |
| All-slot quality | 93 / 96 | 96 / 96 |

独立解码全部168个原始message.content：严格键集合、bool和rationale字符串均符合冻结schema，并逐项与生产parsed值对上。168条实际HTTP均200/stop、每模型槽恰好一次；嵌入attempt与完整capture文件相等。24本地槽没有HTTP/raw/usage，strict为N/A，模型latency=None，保留真实本地时间，未伪造模型JSON或零token。

所有实际payload均等于冻结的单次请求构造：相同claim/context、qwen3.5:9b、T0、none、max_tokens=4096、strict schema及端点；I1/I4仅指令P1/P4不同。原案例I1实际payload还与已审source-mapping历史P1输入相等。新actual使用原HTTP提取的完整context，没有重复包裹。原四个映射case对应原编号顺序，其他事实仍经模型。

execution.finished已存在，零预热。server相应窗口168条POST与capture吻合，记录33/33层GPU、首runner启动4.38s。启动时保存的patch只涉及两份defender报告，没有生产/协议差异；本评审没有改repo/HEAD或原始结果。

## Cost

以下均从全部原槽重算，分位用线性(N−1)q，单位ms；完整精度及逐对差值见JSON。

| Population | I1 N | I1 P50 | I1 P95 | I4 N | I4 P50 | I4 P95 |
|---|---:|---:|---:|---:|---:|---:|
| All logical slots | 96 | 680.237 | 894.729 | 96 | 701.295 | 987.210 |
| Model wrapper | 84 | 688.360 | 896.907 | 84 | 718.403 | 992.995 |
| Actual HTTP | 84 | 672.810 | 879.907 | 84 | 700.609 | 972.726 |
| Local logical slots | 12 | 0.025728 | 0.040836 | 12 | 0.031114 | 0.049192 |

模型wrapper P50增加4.36%，P95增加10.71%；84对模型请求的差值中位数+35.146ms。全逻辑P50增加3.10%，P95增加10.34%。这些是成本观察，本192协议未以此授予正式性能资格。

全逻辑总时长I1 63985.906、I4 62481.668看似下降，但I1第一槽5450.340含冷启动，而配对I4为628.724。保留这对后，其他83个模型对累计I4反而多3317.341ms。因此不能用总量下降宣称提示提速，也不能删除冷首槽重算资格。

实际输入token 26235→32199，恰好每模型请求+71；输出3558→3675；总token 29793→35874（+20.41%）。HTTP数不增，本地规则耗时噪声不解释为模型收益；输出预算没有缩短。

## Next Boundary

准入仅限冻结设计中的I1/I4 QA36，继续保留原正文、所有claims/理由和raw_score/coverage。P4引言false可能改变raw_score，不能把理由变真解释为原分数必然升高。正式性能及更后步骤沿原门槛，不能把NLI微批时延替代真实混合队列证据。

本报告与audit-critic.json只写入本ignored运行目录；未运行测试、模型或业务函数。
