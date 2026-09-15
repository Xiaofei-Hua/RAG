# Design

## Frozen Comparison

基线为`thinking-context-v1/rag-http-v1`中high/T0/4096三案（及none、default作背景参考）。依次运行T1-B4096、T0-B8192、T1-B8192；reasoning_effort均high，模型`phm-qwen3-5-9b-p2:ctx65536`，旧Ollama0.24.0及同一模型digest；top_p/top_k/其他默认保持，真实请求捕获后逐字段核验，不从名称假定采样生效。T1-B4096只改温度，T0-B8192只改输出，联合条件与两单因素分别配对；固定顺序/独立会话/随机生成使比较只具探索解释，不能作统计显著或纯确定性因果声明。

三个HTTP payload原字节/语义取原登记：WARMUP-OPT-V2 fast；PHM-SYN-0001当前手册fast；同题thinking图。新session由RAG生成，不复用旧history、不向模型提供expected。事实17；11/SYN-INSPECT-BALANCE及来源分别判定；来源编号与实际当前手册文件名分别记录，基线与新条件同口径，不合并成放宽的严格验收分。第二三题重复，不称五个独立事实。引用片段/图路径若变化保留原记录，不能视为相同实际prompt单因素。

## Runtime and Evidence

先确认P13正式推理和独立0.34已结束、11434空驻留、RAG/recorder端口可用；不得与模型下载、构建、重测试或其他正式推理并行。既有配置env设置LLM_TEMPERATURE、LLM_MAX_TOKENS、LLM_REASONING_EFFORT、LLM_TIMEOUT=180。选用旧RAG runtime和现有语料库，不重新上传或改变文档。每条件启动独立记录目录与新RAG/recorder；预热模型和检索不计成绩，不重试正式失败案。

记录模型版本/digest、配置允许列表（不打印key）、当前RAG实际python子进程boot/PID/start/cwd/argv、管理员健康与实际embedding/reranker、每案前后shared证明和/api/ps、HTTP原body/status/elapsed、供应端请求响应/流及usage、全卡GPU/系统采样；即使HTTP超时，仍保留已发起请求，不补打一份。后台worker若仍在生成，不推进下一案，先确认其请求结束/组件归属后收尾；无法证明完成则停止后续并保留未执行分母。记录器使用独立条件目录，以供应端新文件集合与请求时间区间关联，缺session_id不冒充直接session绑定。缺usage保持null，非流式响应延迟不叫token TTFT。

实际max_completion_tokens或max_tokens字段以捕获为准；最大输出含Thinking。LLM_TIMEOUT和recorder deadline都是逐调用限制，外层控制器必须从POST派发起用单调时钟约束完整HTTP响应/SSE为180秒；既有SDK/技能重试计入同案，不视为新案或事后补跑。超时保留timeout/null及全部已发请求并停止正式派发，只有关联RAG请求与全部provider终态/当前进程退出证据可支持收尾；health200、HTTP结束、/api/ps驻留和GPU利用率0均不能单独证明后台生成完成。缺终态则停止余下固定分母，不凭等待时长推断已结束。输入只有检索片段，是生成HTTP诊断，不宣称4K/8K/16K长文或PHM整体留出。核心事实、来源、可展示答案、推理耗尽、整体耗时和资源分别比较。

## Invariants, Validation and Cleanup

复用既有业务代码/生成器/recorders，无新生产接口、schema、shared_state、密钥路径或降级改动，故无需为配置组合新增镜像实现的单元测试。现有1661通过完整矩阵是最近代码验证，仅证明评测基础设施；本次九案须实际运行才能证明模型结果。若复现基础设施代码缺陷，另建最小spec/红绿，不在此静默修复或改评分。

仅在当前身份完全相同时停止自有RAG/recorders；模型卸载须绑定本轮取得的模型身份与空初始驻留，保持系统Ollama进程和原模型缓存。原始失败与所有新材料落RAG data目录，报告/协议/评审在docs。方案回滚为不采用实验env，不改变生产默认配置。最终候选及原生45/PHM9案留出门槛保持不变。
