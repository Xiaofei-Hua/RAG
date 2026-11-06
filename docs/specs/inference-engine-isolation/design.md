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
