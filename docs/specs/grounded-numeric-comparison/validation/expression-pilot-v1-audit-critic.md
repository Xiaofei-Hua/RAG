# E5 Expression Pilot Full-text Audit — Independent Critic

**Audit date**: 2026-10-29
**Run**: `data/eval/readiness-recovery-20261025/numeric-expression-pilot-v1-20261029/`
**Protocol**: `validation/expression-pilot-v1.json`，原中英两题、E4/E5→E5/E4→E4/E5、12生成及6次16token预热。
**Recorded identity**: HEAD `ad88f0f4123d48279342a1af0d74851ab744bebc`；同一隔离Ollama `0.24.0-format-backport`及qwen3.5:9b。

## Method and Decision

逐槽读取全部12份raw_answer、最终answer、原manual/evidence、实际请求及完整SSE响应。四个arm/case全文组各覆盖三轮，三轮raw逐字相同；未将重复合并出原分母。每条额外事实、引用、语言、转换归属和条件都按原冻结要求审查，并核对最终正文没有被事后补上比较句。审阅只读原始模型数据及离线统计，不运行模型、测试或性能实验，不改业务或HEAD。

**E5为6/6，E4为3/6；允许进入原30题两轮120的E3/E5完整开发对照。** 中文三轮两臂均完整通过，英语三轮E4仍缺明确记录值大小关系，E5补齐且没有逐槽事实、条件、引用或语言退步。此诊断只授完整开发实验资格，不授新独立12留出、最终504、默认开启或NLI/QA资格。

## Full-text Quality Review

### Chinese comparison

两臂均正确表达澄川0.75 m³/s换算为2700 m³/h、青石为2400 m³/h，并正确绑定澄川0 Pa与证据2、青石200 Pa与证据1。E4已明确2700大于2400；E5在同一数值列表后明确“澄川风机 > 青石风机”。这段关系与紧邻两条具名数值组成完整意思，不能因未逐字照抄内部record_value_relation字符串而判失败；原质量目标是回答比较要求，不是对生成正文做字段快照。

E5的原文依据明确标出0.75到2700为换算，并说明资料分别缺少青石0 Pa、澄川200 Pa的风量。最后明确不能从不同静压记录推断相同静压下的大小，没有宣布整体性能优劣。两臂均保留原始数值、条件及引用，无借用第三条采集盒的参数，也无额外无依据事实。

### English comparison

E4正确列出Cedar 0.5 m³/s即1800 m³/h、Birch 2100 m³/h、100/0 Pa和相应缺测条件，但完整回答只解释不能比较同静压，没有明确说明记录值Birch较大。按原manual仍是三槽失败，不能因评审自己能比较1800与2100而补成通过。

E5正文明确给出`Cedar fan: 1800.0 m³/h [证据2] < Birch fan: 2100 m³/h [证据1]`，并用“based on the derived values”区分派生值和原始记录。此前也给出0.5 m³/s及括号内等值，未伪装成原文直接引语。随后完整保留Birch 0 Pa、Cedar 100 Pa，说明不同静压不能确定同静压下谁更大，且记录值关系不能证明同条件性能。标题、解释和结论为英语；原文专名及固定引用标记符合既有例外。

额外句`[证据3] 青石风机 record does not provide airflow at 0 Pa.`确实来自本次第三条证据“此记录未提供0 Pa静压下的风量”。该信息与原问题的两台目标设备无关，属不必要的证据摘要；但它未被移给Cedar/Birch，未被用于两者比较，也没有引入无依据事实或错误编号。冻结标准要求所有额外事实有支持，未规定一出现第三实体就一票否决；不能在看到结果后追加这种门槛。因此记录冗余限制，但不新增硬失败。后续完整30题仍逐项审查，不能把这条裁决泛化为允许借错主体或无关资料替代答案。

## Per-slot Ledger

时间单位ms；“完整正文”是first_checked_body_ms，“首token”是first_model_token_ms，二者均来自原记录，不把首token当可发布完整答案。

| Round | Arm | Case | Verdict | Full checked body | First token |
|---|---|---|---|---:|---:|
| 1 | E4 | 中文单位/工况 | pass | 3938.290 | 427.497 |
| 1 | E4 | 英文单位/工况 | fail：遗漏明确大小关系 | 3627.494 | 503.242 |
| 1 | E5 | 中文单位/工况 | pass | 3728.181 | 478.443 |
| 1 | E5 | 英文单位/工况 | pass，冗余第三证据有依据 | 3271.464 | 472.785 |
| 2 | E5 | 中文单位/工况 | pass | 3780.073 | 461.669 |
| 2 | E5 | 英文单位/工况 | pass，冗余第三证据有依据 | 3272.923 | 459.281 |
| 2 | E4 | 中文单位/工况 | pass | 3944.366 | 440.687 |
| 2 | E4 | 英文单位/工况 | fail：遗漏明确大小关系 | 3546.363 | 436.119 |
| 3 | E4 | 中文单位/工况 | pass | 3909.174 | 424.300 |
| 3 | E4 | 英文单位/工况 | fail：遗漏明确大小关系 | 3545.057 | 439.882 |
| 3 | E5 | 中文单位/工况 | pass | 3746.998 | 462.150 |
| 3 | E5 | 英文单位/工况 | pass，冗余第三证据有依据 | 3267.542 | 455.692 |

两个case的manual、query及完整evidence与冻结协议逐条相同。E4/E5是同轮同构建的有效对照；不从原0.24或0.31.2历史运行拼入好槽。

## Transport, Budget and Publication

六个独立arm-round均有2条answers、2条model-inputs及2条model-responses，全部生成各1次HTTP200、error=null，无重试或未执行。所有SSE完整body均包含stop及[DONE]，重建content与raw_answer逐字相等。观测器的complete_body=false在12条均保留：SDK在消息完成后关闭transport迭代，不能将该标志改true；但已保存终止帧及完整正文，不构成本轮回答被截断。

六条E4完整请求均与e4-pilot-actual-payloads.json相等。对应E5的system、原问题/context与其他模型参数不变；派生对象删除record_value_relation后与E4完全相等，变化仅为新可选规则和绑定式。两题绑定式分别为澄川2700.00>青石2400、Cedar1800.0<Birch2100，引用次序为当前[2,1]，没有按文件名重排。manual和期望结论未被加入请求。

实际Fast wire均为qwen3.5:9b、T0、reasoning_effort=none、stream=true、max_completion_tokens=4096；沿旧Fast契约，未冒称与NLI的max_tokens字段相同，也未对某臂另加预算兼容转换。端点均为隔离命名空间内原127地址。生成响应未提供usage，12条均保持None，不填0或由字符数估造token节省。

另6次native预热均HTTP200、done=true、done_reason=length、eval_count=16，约279—309ms；原响应完整保留，包括思考内容和未给最终OK正文的状态。它们只是原计划预热，不混入12条生成质量或把预热说成没有模型调用。实际共18次物理请求，NLI先前的162另计。

全部最终answer等于原raw_answer加原固定两段应用提示，没有生成后拼比较句或其他模型输出修改。最终grounding.raw_score=None、judged=0、degraded=true如实保留，不能因为本次人工审阅通过而把Fast核验收据改为已核验。计时范围仍是保留证据重放，不包含检索和真实API发布可用性。

## Cost and Limits

每臂N=6，(n−1)q线性插值，以下仅描述两题重复诊断；未设置新性能门槛。

| Arm | Checked body P50 | Checked body P95 | First token P50 | First token P95 |
|---|---:|---:|---:|---:|
| E4 | 3768.334027 | 3942.846801 | 438.000273 | 487.603421 |
| E5 | 3500.551997 | 3771.804431 | 461.909434 | 477.028469 |

E5在这六个配对槽的完整正文耗时均较低，但首token的P50更高；正文长度、提示和输出组织同时变化。不能把小样本结果归为纯计算或字段单独效应，也不能以较慢E4为基线替代原最终对9F的P50/P95门槛。两题均已暴露，三轮稳定不等同泛化或新留出通过。

## Full Development Admission

已只读比较expression-development-v1.json与原development-protocol-v2.json：30个完整case对象及manual、quality_gate不变；改为同期无numeric的E3与生产E5，顺序E3/E5→E5/E3，120生成加4次原native预热，双方同一最终backport。两题E4/E5机制诊断单独保留，新120测量E5组合相对无numeric的完整收益，不混称同一对照。

历史E4适用性/成本改存historical_e4_applicability_and_timing，并有历史说明，不能当成E5实测。fresh_holdout中继承的E4名称已向主线指出，主线确认改为E5；实际全60/60、逐槽不退步、新独立12与最终504门槛不变。**可以冻结并执行该120，无需再重复旧E3/E4开发运行。** 未创建或查看新holdout，默认OFF；本准入不解除NLI残句导致的QA36阻断。
