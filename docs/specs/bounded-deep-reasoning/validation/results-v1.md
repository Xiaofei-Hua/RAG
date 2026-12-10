# Classifier Feasibility Results v1

## Decision
NO-GO：不进入本候选的业务adapter或默认启用。一次冻结校准、53项开发及24项新留出均已执行三轮；不更改旧标签、不调留出、不追加9B核验。批量判别在速度上可行，但通用NLI不能承担本项目完整核验语义。下一方向应分解引用身份、数值单位、语义与证据缺失的职责，复用已有程序逻辑；不是为失败再调提示或更宽阈值。

## Frozen Run
协议提交58b1376；仅格式化的探针归档a153794。mDeBERTa固定revision、FP32/CUDA、batch16、完整pair无截断，torch2.12.1+cu132/transformers5.5.4，实际278,811,651参数。开发41–240tokens、留出35–89tokens。两进程各1次固定预热；开发12次+留出6次分类forward，共20次（含2预热），生成式LLM调用0。无请求重试，无超长，无运行失败。
开发原41硬标签（27正14负）+12manual-only保留；三轮重复只是稳定性测量。留出24个硬标签（12正12负），没有重写标签或追加题。

## Quality
| Set | Hard labels | Correct supported | Correct unsupported | False accept | False reject | Unknown |
| --- | --- | --- | --- | --- | --- | --- |
| Development | 41 | 14/27 | 12/14 | 1 | 5 | 9 |
| Holdout | 24 | 9/12 | 11/12 | 0 | 2 | 2 |
三轮判定完全一致；表中只算一份独立输入。开发六个预定阈值均不合格；依协议锁定0.90诊断阈值和NO-GO后执行留出，不用留出翻案。0.80阈值开发仍1误放、5误拒、6未知，故不只是阈值过严。
开发negative_wrong_number把暮云泵2.4MPa指向错误的证据2，entailment概率0.99546仍误放。correct_zero关系被判不支持；outline的正确10小时>9小时、不同负载的限制均错判或未知。留出75分钟=1.25小时被以contradiction概率0.99127拒绝；0毫秒=0秒被拒；反向容量比较及同负载不能推断各有未知。这些为真实语义/算术缺口，非输出JSON或运行时超时。
manual-only12条raw输出另存；不当成通过/失败，不用其输出修复断片标签。来源缺少元数据与实际映射错误仍分别保留原输入边界。

## Latency and Memory
12个完整16项批次（开发每轮3个，留出每轮1个）含tokenization、CUDA同步、forward与后处理：P50=60.34ms、P95=255.88ms（线性插值），最大342.12ms；小样本只描述本次设备，不作为生产SLA。尾批开发5项、留出8项不混入16项指标；原始每批墙钟均保留。
开发冷加载1.645s、进程内阶段7.482s；留出冷加载1.547s。开发GPU峰值allocated=1582.92MiB，reserved=1800MiB；留出1228.35/1286MiB。启动前GPU整机已有约3.3–3.5GiB其他占用；运行末GPU5710/5042MiB分别为两个进程现场值，不等于峰值。9B此时未加载，**没有验证小模型与9B、embedding/reranker同时驻留的16GB峰值**。
旧9B123–128秒为历史API核验样例，本次不是同轮9B配对。可以认定判别计算很快，不能报告完整RAG已缩短到某秒数。

## Loading Note and Tests
加载唯一UNEXPECTED键为deberta.embeddings.position_ids，来自旧checkpoint的非学习位置索引buffer；当前类register_buffer(...persistent=False)，config position_biased_input=false，未发现缺失学习参数。这不是借环境原因豁免质量失败；原warning完整保留。
冷工具红→绿证据见review/tracking.md；6测试通过、ruff check/format通过。临时源与测试归档probe-source-v1.tar.gz，不新增业务接口、无API/前端变更；当前阶段产品E2E/Playwright N/A。未改任何生产开关或模型配置。
原始报告、校准、日志、模型准备元数据打包raw-results-v1.tar.gz；模型权重不入仓库。
