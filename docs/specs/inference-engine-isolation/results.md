# Same-Weight Runtime Comparison Results

## Decision
2026-11-06完成冻结16次生成：4个真实完整输入 × 2运行时 × 2轮，A/B、B/A。独立critic和defender一致：**本次0.24.0-format-backport→0.31.2替换不足以修复目标故障，不据此切换默认或自动扩大矩阵。** 两者完整质量均2/8（仅正常控制两轮通过），此为特意选取故障输入的诊断计数，不是模型通用准确率。

## Observed Outcomes

| Input | A: native 0.24 backport, both rounds | B: 0.31.2 llama-server, both rounds |
|---|---|---|
| 校准周期/起算正常控制 | 正确、引用完整，正常stop | 正确、引用完整，正常stop |
| 固件限制英文问答 | 版本/条件正确，正文错误地用中文 | 同样事实正确，仍中文 |
| 0毫秒与0秒 | 错判不相同，且误称无法确定是否已测量 | 仍错判不相同；“零值是已测量结果”子问恢复正确 |
| 同对象多条功耗记录 | 60秒取消，部分正文后反复自语，没有正常终态 | 约30.3秒length截断，正文停在结论标题，未完成明确比较 |

16次有实际记录：12正常stop、2length、2timeout；没有隐藏补跑。12次stop中只有4次满足完整用户义务，不能把终态成功当答案正确。B局部改善保留，但三道故障输入均未两轮完整恢复。

## What This Says About the Engine
推理引擎确实改变性能、长度边界与生成轨迹。B的长回答不是更快完成：404输入token + 3692输出token恰好达到4096，其日志明确不支持KV cache shifting并截断。A则持续生成到60秒墙钟取消。当前应用需要正确处理这类实际停止差异，而不是将其变成有效TTFT。

相同完整messages、思考模式、显式中性采样、同一Q4_K_M模型digest和GGUF blob；四题实际渲染文本跨四场逐字相同。A日志33/33 GPU与原生ollama-engine，B为34/34 GPU与llama-server，每场4096且size==size_vram；不是CPU回退造成的结果。运行时版本、数值实现及停止处理仍不同，因此不是单kernel因果证明。

持续存在的零值比较和语言错误说明：**只换这条已安装引擎路径不能消除这些故障。** 本实验没有单独隔离权重量化、提示建模或模型推理能力，不能断言所有引擎均无问题，也不能直接宣告“模型本身不行”。历史qwen3.5:9b相对其它模型的测试结论不由这一运行时诊断推翻。

## Timing and Cost
正常控制A两轮总时长2.355/2.341秒、首正文.391/.362秒；B为20.995/2.018秒、首正文18.619/.383秒。B首次prompt处理18.453秒必须保留，未以暖机假设删去。只有一个正常控制，不能推导总体加速比例。

错误回答的更短时长不算质量相当的收益；A两次timeout的usage/done_reason保持None，真实已观测首正文37.106/37.108秒仍保留。B length不能冒称正常完成。这里是原生提供方时间，不是RAG核验后首正文或180秒应用预算对照。

## Next Action
关闭“本次引擎替换即可修复”的路径，不上线B、不追溯修改旧FAIL/None。不启动另一套提示/采样大矩阵。保留已实现比较问题范围修复；独立CONTROL控制调用优化按其已有36次配对和新题控制证据完成仅两条legacy预算边界确认，不被整组生成故障无限捆绑。

新版运行时并发能力可另影响第3步可行性；本实验没有测并发，不能据旧单执行位宣判所有新版无收益。第4步既有整答核验前提的有限收益结论独立保留。

## Evidence
- 冻结协议/工具：validation/protocol.json、runner-v1.tar.gz；冻结commit7e46858。
- 全部原始请求/响应/思考、逐行时间、渲染、runtime和日志：validation/raw-v1.tar.gz。
- 全部实际时延：validation/all-attempts.json；逐项全文审查：validation/results-critic.json、results-defender.json。
- 独立质量报告：review/results-critic.md、results-defender.md；设计/实现各有两方独立review。
- 工具测试6 passed；本诊断不改产品代码，匹配此前scopefix全后端2696 passed/6 skipped。B实验服务已停止，主服务和默认开关未改变。
