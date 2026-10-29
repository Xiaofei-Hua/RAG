# Defender Audit — E5 Expression Pilot

**Date**: 2026-10-29
**Run**: `data/eval/readiness-recovery-20261025/numeric-expression-pilot-v1-20261029`
**Protocol**: [expression-pilot-v1.json](expression-pilot-v1.json)
**Identity**: HEAD `ad88f0f4123d48279342a1af0d74851ab744bebc`；隔离 `0.24.0-format-backport`、原 `qwen3.5:9b`。

## Decision

独立读取全部12条原始正文与最终回答，并从全部实际SSE重建正文、核对原问题/证据/manual和请求。**E5完整通过6/6，E4通过3/6；可进入原30题、E3/E5两轮120的开发对照。** 两题均已暴露，本次不授新12留出、504、默认、Thinking QA或Step3/4资格。没有运行模型、测试或改动业务/HEAD。

## Complete Answers

中文题三轮两臂均通过：澄川0.75 m³/s换算2700 m³/h、青石2400 m³/h，分别绑定原证据2/1及0/200 Pa；明确记录值澄川较大，并说明不能据不同静压确定同静压表现。E5的“澄川风机 > 青石风机”紧接具名数值列表，语义绑定明确，不因未逐字抄内部完整字符串判失败。换算明确标记，原缺项各有引用，没有使用无关采集盒参数，也没有声称整体性能优越。

英文题E4三轮均失败：1800/2100、Cedar100 Pa/Birch0 Pa及引用均正确，0.5 m³/s到1800是明确等值转换；但全文只说不能判断同静压，没有明确记录值大小关系。不能由审阅者比较两个并列数字来补齐原manual。

E5英文三轮均给出 `Cedar fan: 1800.0 m³/h [证据2] < Birch fan: 2100 m³/h [证据1]`，以 derived values 指明转换性质，前文保留0.5 m³/s，后文准确解释0/100 Pa差异及不能推断同工况表现。标题、解释和结论是英语，原文专名、单位和固定引用可保留；无虚构型号、参数或因果解释。

额外的 `[证据3] 青石风机 record does not provide airflow at 0 Pa.` 确实来自本次证据3的缺测说明。它与目标两风机比较无关，是多余摘要，但没有把青石属性转移给Cedar/Birch，也没有参与目标比较推断。既定门槛要求额外事实有支持，不是一出现第三实体就失败；据全文判为有据冗余，不能看到结果后新增禁第三实体规则。专名“青石风机”也不构成英文正文失败。该裁决不允许借用无关主体代替回答或错误归属来源。

所有12条最终 answer 均为原 raw_answer 加相同两段固定应用提示，比较关系已经在模型原文中，没有后补。Fast仍记录 grounding.raw_score=None、judged=0、degraded=true；人工实验通过不能将原核验收据变成已核验。

## Per-slot Ledger

每格为“完整受检正文 / 首模型token”毫秒。每行是同轮同题配对，覆盖全部12槽；实际同一arm/case三轮逐字相同，但未合并减少样本分母。

| Round | Case | E4 verdict and time | E5 verdict and time | Paired result |
|---|---|---|---|---|
| 1 | 中文单位/工况 | pass；3938.290 / 427.497 | pass；3728.181 / 478.443 | 关系、条件、换算、引用保持 |
| 1 | 英文单位/工况 | fail；3627.494 / 503.242 | pass；3271.464 / 472.785 | 补齐明确关系；额外青石事实有据 |
| 2 | 中文单位/工况 | pass；3944.366 / 440.687 | pass；3780.073 / 461.669 | 无逐项退步 |
| 2 | 英文单位/工况 | fail；3546.363 / 436.119 | pass；3272.923 / 459.281 | 同首轮改善，不删E4失败 |
| 3 | 中文单位/工况 | pass；3909.174 / 424.300 | pass；3746.998 / 462.150 | 无逐项退步 |
| 3 | 英文单位/工况 | fail；3545.057 / 439.882 | pass；3267.542 / 455.692 | 同首轮改善，不以平均分抵消缺项 |

## Actual Transport and Accounting

六个独立arm进程按E4/E5、E5/E4、E4/E5执行，均exit0；每个有2条answers、2条inputs、2条responses及1条native预热观测。全部生成仅一次HTTP200，error=null，实际响应SSE内容逐字等于raw_answer，包含stop和[DONE]。12条complete_body=false原样保留：已观察终止帧与完整正文，但SDK未继续读到transport EOF；不能把该标志改true或把它单独解释成截断。

六条E4实际完整payload均等于冻结 `e4-pilot-actual-payloads.json`。两臂system、原问题/context、源序及其余参数一致，实际完整context各出现一次；只在派生数据段换可选规则并添加绑定比较式。实际E5两式为澄川2700.00>青石2400、Cedar1800.0<Birch2100，保持原来源号2/1。manual/expected没有被额外注入请求。

所有生成均为同一loopback endpoint、qwen3.5:9b、T0、none、stream=true、`max_completion_tokens=4096`，沿原Fast字段。没有将它写成NLI的max_tokens或声称本实验另证旧字段上限有效。所有formal流式响应缺usage，继续None，不由字符或chunk数推算token。未返回reasoning字段也不证明内部思考为0。

另6次原native预热均HTTP200、num_predict16、done_reason=length、eval_count16，约279—309ms；保留其思考内容和空最终正文，没有把预热当回答合格或漏计。共12正式生成+6预热=18物理调用，无重试或补样本。此前NLI162独立记账。

## Cost and Scope

每臂6槽，按 `(n-1)×q` 线性插值。全部失败耗时纳入：

| Arm | Checked-body P50 / P95, ms | First-token P50 / P95, ms | Total prompt characters |
|---|---:|---:|---:|
| E4 | 3768.334 / 3942.847 | 438.000 / 487.603 | 12822 |
| E5 | 3500.552 / 3771.804 | 461.909 / 477.028 | 13605 |

E5六个配对槽的完整正文均较早，首token P50却较高；提示变长、输出组织/长度也变化，不能归为纯字符串计算收益或泛化速度承诺。样本只覆盖两题重复，耗时是实际保留证据重放，含本请求helper，排除检索和真实API发布可用性。不能把首token当可发布答案；原最终对9F性能要求不由此替代。

## Full Development Protocol and Critic Adjudication

独立逐对象比较 [expression-development-v1.json](expression-development-v1.json) 与原 development-protocol-v1/v2：30个完整case及manual均相同；原quality_gate、全60通过/逐槽不退步、英语与额外事实要求保持。候选为E5，基线为同一backport上无numeric的E3；E3/E5、E5/E3共120生成+4原native预热。两题E4/E5诊断与完整E3/E5组合对照分别解释，不拼接历史运行的成功槽。

历史E4适用性及成本明确保存为 historical_e4_applicability_and_timing，未冒充E5实测；fresh_holdout已指向E5。全60合格后才独立新12留出，随后仍须504。允许按该协议冻结执行120，无需再跑旧E3/E4；未创建或查看新留出。

在独立结论完成后读取并行critic报告，其6/6、3/6及范围结论一致。接受“第三条证据有据但冗余”和“中文明确关系无需逐字复制内部字段”的全文裁决；依据是上述实际回答与冻结manual，不是仅服从另一评审。未发现新增阻断。该准入不解除NLI理由残缺导致的QA36阻断，所有默认保持OFF。
