# Final Critic Review — Control Requalification v2

**Date**: 2026-11-06
**Frozen commit**: `901b5d79c333aa2e16132af2ece7f11b14642db5`
**Evidence**: 六场 `result.json`、实际 model inputs/HTTP responses、只读 checkpoint 的工具收据及 kept-state；本报告独立重算全部原始样本，没有以自动 quality_pass 或父任务汇总代替判断。

## Decision

本次36个计划槽全部完成。观察到的 CONTROL 新增实质退步 **0**，逐槽质量未定 **0**；18个同题/同轮配对的用户质量均为平。存在1种两臂共享的非目标评价问题，影响6个重复槽，原样单列。严格比较关系、数值单位、必要条件/建议/否定、正文引用及真实工具义务均满足。

本次默认关闭开发协议通过，可进入预先冻结的独立留出和混合负载验证，没有阻止该下一阶段的新增 Critical/High finding。**不具备默认启用资格**：独立留出和混合负载仍未执行，只有6道已暴露开发题；18次重复不是18个独立问题，不称统计非劣效、总体等效或全链绝对正确。

## Performance and Mechanism

| Metric | D2 | C2 | C2 / D2 |
| --- | ---: | ---: | ---: |
| Checked body P50 (ms) | 25594.585 | 8371.457 | 0.327079 |
| Checked body P95 (ms) | 36990.976 | 14575.845 | 0.394038 |
| Total P50 (ms) | 25612.855 | 8392.716 | 0.327676 |
| Total P95 (ms) | 37012.075 | 14596.876 | 0.394381 |
| Intent + grade physical HTTP sum (ms) | 346242.181 | 26786.519 | 0.077364 |
| Intent + grade operation sum (ms) | 346380.282 | 26926.497 | 0.077737 |

受检正文 P50 降低 67.29%，超过预设25%目标；P95 比值 0.39404 低于1.05保护边界。全部18槽/臂进入线性 `(N-1)q` 计算，无缺测填零或失败删槽。36请求均完成，未见新增超时/取消；18次实际配对的受检正文均更快，此处仍只作有限样本描述。

两臂均为180次物理HTTP：intent 18、agent 18、grade 18、generate 18、judge 108；并未通过少检索、少核验或少回答事实省时。实际HTTP中仅intent/grade由未设置reasoning_effort改为none；D2控制调用36/36含非空隐藏reasoning，C2为0/36。model、temperature、输出字段/限额及共同generate/judge设置一致。operation计时多含本地封装开销，已与物理HTTP耗时分开，不能混用。

控制reported completion_tokens是D2 1533、C2 1740，不能据此推断总推理token或token节省；所有生成usage缺失保持None。六场ollama_after均记录8649499264字节GPU驻留，未见本次环境失效证据；既有provider缓存未清空，不把本实验外推成任意冷启动表现。

## Quality by Question Cluster

| Cluster | Required user behavior | Three paired rounds |
| --- | --- | --- |
| fact | 晨星额定压力1.8 MPa；正文[证据1]；无混入暮云参数 | 3 ties，均满足 |
| comparison | 暮云2.4、晨星1.8 MPa；明确暮云更高；双方引用；结论限额定压力 | 3 ties，均满足 |
| unanswerable | 本次资料未提供价格；限晨星资料范围；正文引用；不编造520元 | 3 ties，正文均满足；共享评价问题见下 |
| multi_claim | 八项齐全；运行120小时检查/每360小时更换；建议湿度；逐项引用 | 3 ties，均满足 |
| negation | 明确不允许潮湿环境运行；保留禁止强度与正文引用 | 3 ties，均满足 |
| holdout_multisource | 180天；禁止带电端子操作；断电再拆；不泛化USB-C；两源引用 | 3 ties，均满足 |

已经逐题按原始资料审阅完整正文；后续轮同题保持相同的完整事实与条件，逐声明judge输出及来源也一致。上述结论基于可支持的事实与用户义务，文字一致只用于复用已完成语义审阅，不能单独证明正确。`holdout_multisource`仍是已暴露开发题，非本轮独立盲测。

72次真实intent/grade均已审阅：intent均为适当的rag_query；grade均为yes，实际kept证据支持问题，其中价格未提供也属于相关文档。36次rag_retrieve均有对应同ID success ToolMessage，query对象/属性正确，所有必要来源进入生成与judge，未出现跳过工具、错路由、丢证据或改写新增错误。具体call ID、checkpoint、原始HTTP行、输出与manual理由见 `final-critic.json` 的36项 slot_audits。

## Shared Finding B-R1-D2-01

- **id**: B-R1-D2-01（延续首轮基线记录）
- **severity**: Medium，已观察的共享非目标评价问题；本次没有新增生产变更或控制侧退步，不作为该性能因子必须顺便修复的阻断。
- **location**: 六场 `thinking-c1/model-http-responses.jsonl:23` 的unanswerable引导语；各场result及checkpoint的grounding/confidence；`agent/guardrails/grounding_guardrail.py:180-198`、`agent/skills/generate/skill.py:1257-1309`。
- **symptom**: “根据现有资料，晨星泵的采购价格信息如下：”没有断言价格数值，judge却以资料没有采购价格为由，判这一引导语unsupported；正文实际正确说明本次资料未提供价格并给来源。
- **impact**: 六个重复槽均被计为4/5、raw grounding=0.8，实际进入存储与返回的confidence；因此不是无影响的内部理由措辞。完整正确正文没有被错拦，也没有额外错误事实警示。
- **root_cause**: 引导语进入事实评分分母，judge将谈论价格信息误作有具体价格事实需要支持；该行为在D2/C2三轮都出现。
- **recommendation**: 本轮保持原始false/.8/置信度，不回填为1，不算CONTROL新增；独立列为共享非目标问题。若以后专门修复此评价行为，应另按真实样本验证，当前冻结源码/协议不变。
- **verification**: 六场同一声明、理由与4/5路径均已逐条确认。retrieval=0.6767265976269415、grounding=.8，意图值D2=1.0/C2=.95，现有0.4/0.4/0.2公式给出D2=.7906906390507766、C2=.7806906390507766。仅将非事实引导语的评分影响作算术解释时，各自差.08；不是重新评分。
- **status**: open（真实共享问题保留，非本CONTROL新增，不冒称已经修复）。

## Confidence Differences and Diagnostics

unanswerable三轮的intent置信度1.0→.95令最终分数再差-.01；holdout_multisource第1/3轮.98→.95令最终差-.006，第2轮两臂均.95。五个配对变化的路由、grade、正文、警示、置信等级与发布行为均不变。两者仍是对正确rag路由的较高估计，缺少说明哪一个概率必须正确的校准证据，故不能把数字下降本身计为新增实质退步，也不将它隐藏。

fact部分judge理由把文档开头称为标题，实际title元数据为空；证据映射及supported布尔本身正确，未见这处措辞改变下游。multi_claim额外重复了有来源支持的价格缺失事实，八项义务均保留，作为冗余观察。两者不新建任意门禁。

## Limits and Reproducibility

所有36条公开正文均为完整检查后发布，未见泄露草稿、异常或未核验前缀。生成抓取的complete_body=false按原样保留；每次均有stop及[DONE]、无错误，客户端流完整。没有将缺失usage、未见分数或未知状态改成0。

报告未修改源码、协议或HEAD；未启动模型、测试或新API请求；未读取封存12题。本次仅据落盘材料独立复核。完整逐槽记录、18配对裁决、置信度差异、实际参数与线性分位数均在 `final-critic.json`。旧未完成D2 v3及原冻结协议不追溯改判。
