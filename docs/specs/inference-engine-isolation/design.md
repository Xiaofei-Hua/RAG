# Design

## Research and Existing Evidence
复用已有本地运行时0.24.0-format-backport及0.31.2，避免下载新模型或构建新引擎。原核验实验记录0.24为原生ollama-engine/33GPU层、0.31.2为另一推理路径/34GPU层；本轮须重新由实际启动日志确认。原记录见 `grounding-entail-contract/design.md` 与 `rag-decoding-root-cause/validation/core-bottleneck-defender.md`，不因新版结果局部改善推断全部更好。

[Qwen官方模型卡](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices)要求区分模式、采样支持和历史思考内容。[Ollama格式修复15901](https://github.com/ollama/ollama/pull/15901)解释已有局部回移；[0.31.2发布](https://github.com/ollama/ollama/releases/tag/v0.31.2)是此次已有候选版本。[最新0.40.15发布说明](https://github.com/ollama/ollama/releases/tag/v0.40.15)说明循环架构并发能力已有变化，因此旧版本单执行位结论不能外推所有新引擎。当前先以已安装的两条后端作最小对照，不把升级主服务或并发调度混入诊断。

原生0.24的presence/frequency/repeat惩罚未被runner消费，而0.31.2可能消费。为匹配实际采样，将两臂原生 `/api/chat` options 显式固定：temperature0、top_p1、top_k20、min_p0、presence_penalty0、frequency_penalty0、repeat_penalty1、seed17、num_ctx4096、num_predict=-1。这是**共同中性控制**，不是复现官方推荐采样包，也不把新结果冒称此前完整API载荷原样重放。T0下两臂均采用greedy且不施加历史惩罚；任何实际不匹配须报告并限制归因。

## Frozen Inputs and Schedule
从独立v2物理生成捕获中按完整原问题精确选4个输入：Fast r1-U5的ih2_01（正常事实/引用控制）、ih2_02（版本条件/错误语言）、ih2_05（零值/单位错误），以及Fast r1-P0的ih2_08（失控长回答）。保留完整messages及顺序，非用简化问句替代；前三个think=false，最后一个沿原实际缺省think=true。只取各题首次实际generate，不选成功重试。人工要求仅供离线复核。

两轮A/B、B/A，每场固定上述4输入，共16次实际生成，无自动重试。每场只做零输出4096模型预载，记录加载和全GPU驻留；不加与问题相关预热。独立namespace、loopback11434、同GPU串行，不与其它推理或测试争用。复用原模型blob，模型配置只读；只启动/停止本实验所有的服务。主Ollama与应用不改。

统一每调用60秒墙钟诊断上限，传入原生num_predict=-1（不是4096输出截断），保留真实done_reason。它是生成诊断，不是此前180秒应用预算对照；到限不完整即失败，不算速度收益。记录完整原生JSONL和到达时间、正文/思考、input/output tokens（有则记录，缺失None）。对两个运行时分别确认消息模板/助手前缀；如果渲染不同，结论只能归于运行时/适配整体，不能称同token的内核因果证明。

## Decision
逐完整答案审事实、明确比较、引用、条件、语言、是否正常结束。候选两轮在同一失败输入恢复且正常控制无新增实质错误，才支持进入应用验证；仅速度或格式改善不够。若两臂同错，不能据此证明所有引擎都无问题，但该具体旧/新运行时替换不足以解决；保留有限结论，不自动开启下一套大矩阵。若新版恢复正确而旧版稳定错误，可优先推进运行时适配，暂停继续用问题专属正则补生成。

## Harness, Safety and Rollback
临时原生JSONL工具仅放tests/integration，复用已有实际输入捕获；先用MockTransport验证payload完整、思考模式、分片文本、done/timeout与None，不依赖外部模型。运行协议与runner在首调用前冻结。无产品代码、持久化、shared_state、安全边界或发布策略变化；结束实验卸载其模型并停止自有进程即可回原隔离服务。

## Supported Sampling: One Bounded Followup
旧24次T-only只改变温度，native0.24不消费presence/repeat；刚完成16次运行时对照显式presence=0、repeat=1且T0。两轮都不曾测试“重复惩罚实际生效的官方general配置”，不能把两个否定结论扩展到该未测试机制。

本轮再次核[Qwen官方模型卡](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices)：general非思考T=.7/p=.8/k20/minp0/presence1.5/repetition1，general思考T=1/p=.95/其余相同；文档指出惩罚可抑制重复，也可能导致语言混杂或能力下降。当前卡片的非思考reasoning分支前后数值不同，本实验不用该分支，按模式固定general preset，不为某题另选参数。官方推荐不是本地效果证明。

[固定0.31.2实现](https://github.com/ollama/ollama/blob/v0.31.2/llm/llama_server.go)的Completion参数结构和构造明确将Options.PresencePenalty/FrequencyPenalty/RepeatPenalty传给llama-server；本地研究快照llama_server_v0312.go的1358–1361、1523–1526行。此前native0.24 runner未消费罚项，与此路径有实质机制区别。该依据允许一个最小采样包实验，不需要修改产品或构建新引擎。

复用已暴露的四个原完整输入及manual：01正常控制、02英文版本限制、05零值比较、08长思考。只运行B0.31.2一臂；seed17四题后seed29四题，共8次、一次预载、无题目预热或补跑，60秒墙钟/4096/num_predict=-1保持。模型和消息模板应与已归档B相同；同一B中性两轮仅作历史诊断参照，不能据新旧异时序计算正式应用速度比。固定两个不同seed用于检查明显采样不稳定性，不宣称独立大样本。

每题完整输入记录中加sampling_overrides，仅允许改变temperature/top_p/top_k/min_p/presence_penalty/frequency_penalty/repeat_penalty/seed；模型、messages、think、num_ctx和num_predict不在覆盖范围。既有临时原生probe扩展这一显式字段，旧无该字段协议原样；MockTransport验证实际发送所有采样参数、不能改证据/模式/预算，8生成/8零生成render次数、None/终态规则继续复用。先独立设计评审再改工具，工具与输入首调用前归档冻结。

逐整答核事实、完整关系、条件、引用、语言和正常结束。只有正常控制无新增实质错误，且至少一个原故障输入在两seed均完整恢复，才支持继续调查该组合相应收益；完整候选资格仍须原目标多轮/独立留出/真实应用，不能缩为该子集。若各故障均未重复恢复，收束该具体机制，不自动开第三套采样搜索。保留其他题退步与随机差异，尤其惩罚不能用破坏来源/语言换停机。

仅管理隔离B服务，主服务和已启用CONTROL不改。单GPU串行，首调用前确认同digest、全GPU及4096；预载/准备无效保留unknown，不算模型失败。停止/卸载本实验B即可回滚，本地默认不变。无产品/shared_state/持久化/API/前端变更。
