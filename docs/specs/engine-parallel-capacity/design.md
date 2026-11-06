# Design

## Evidence and Research
同旧native引擎的真实API混合负载已显示Fast从约21s升到80s，两轮正文完全相同；长NLI与Parallel:1争抢执行位。Deep孤立也180s无有效答案，因此并行只处理额外争抢，不能冒充已修复核验本身。
[官方0.40.15发布](https://github.com/ollama/ollama/releases/tag/v0.40.15)明确recurrent/vision GGUF多请求支持；[该版调度源码](https://github.com/ollama/ollama/blob/v0.40.15/server/sched.go)不再qwen35强制1，[llm/server.go](https://github.com/ollama/ollama/blob/v0.40.15/llm/server.go)统一走llama-server，因此新旧引擎差异不只是并发开关。[官方FAQ](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests)说明并行上下文增加内存需求。此前0.31.2的语言/数值诊断失败不能外推所有后续版本。
核心假设：同新引擎2槽可部分消除1槽长任务阻塞，并维持现有公开答案质量。已知反例：Deep原核验并发2可能同时占满2槽，因此不保证Fast立即获得服务；本诊断测真实收益，不把配置数字等同并发效果。

## Frozen Comparison
N1/N2仅官方服务OLLAMA_NUM_PARALLEL=1/2不同；两臂相同release、模型manifest/blob、每请求num_ctx4096、原CONTROL-only策略、完整17语料、原ih2_06/ih2_01及人工依据。原生成/核验/预算等实验开关全部false，B1且核验并发2不改。客户端60s/SDK重试1、请求预算180s、场景客户端240s不改。保留引擎本身解析/预算的变化，不声称新旧有效预算完全相同；同新引擎两臂的wire相同。
两轮AB/BA固定N1/N2/N2/N1，每场Deep在t0发出，Fast在t0+30s发出，两臂应用concurrency均2。每场新API进程/存储、原16token非题目预热，4场共8API/4预热；没有题目重放、补题、额外种子或生成修复。旧0.24结果只作现场背景。
仅开启本任务独立网络namespace服务（loopback11434），使用现有只读权重挂载、独立可写模型索引、Userollama和隔离HOME；不变更主systemd服务或用户env。切槽时先完成/取消所有本场任务、退出API进程、卸载/关闭自有引擎，再启动下一场；不并行运行其他GPU实验。

## Resource and Observation Contract
复用run_mixed_load_probe的API入口与绝对到达计时。最小冷路径调整将版本和GPU驻留断言改为协议字段：同模型digest、size>0、size_vram=size、context_length4096；新版KV/runner内存不同，不强绑旧8649499264字节。服务日志记录实际-np/slot数、context/每slot容量、完整offload与错误。实际命令N2须为-c8192/-np2，而api/ps的context_length仍为4096；ps内存相等不能单独证明全GPU，须同场日志offloaded X/X layers共同确认（新版无内存日志时可能以文件大小回填total/vram）。若无法确认实际1/2容量、部分CPU或OOM，保留当场及未执行槽为None并停止，不缩context或改量化补跑。
保存全部公开终态与实际HTTP请求/响应/思考/首chunk/成本、GPU装载记录与启动参数；有效首段排除预算通知/阻断，与已有effective_body_ms契约一致。模型摘要/内部正确草稿不是交付；所有失败留分母。每场开始/结束记录代码身份，观察期间不改代码。

## Decision and Limits
主目标为Fast有效首段；两轮方向一致且中位数至少下降20%才认为值得独立资格验证。公开事实/必要条件/引用/语言不得新增实质错误；两臂共有的Deep预算阻断诚实保留None，不能算0或声称Deep提速；若同新版N1成功交付而N2变block/不可用，则是候选新增退步，不能借旧A长期block豁免。两场任一新增明确误答则拒绝默认；时间/输出小波动不要求逐token或所有内部指标全面优越。报告场景总耗时、各逻辑/物理调用与资源成本作为取舍，不用8API估业务P95。
通过仅打开独立新题/孤立验证，失败则关闭本精确N2候选，不自动搜索3/4/8槽。若2槽均被核验占满，结果可指导后续有界公平准入方案，但本阶段不加新调度器。默认启用须真实留出与必要接口行为资格；目前默认不变。

## Engineering, Tests and Rollback
无业务源码/shared_state/公共接口/PII/安全基线变更。沿用已测试ScenarioDispatch/effective_body_ms；新冷路径参数和实际容量判断先定向红绿（新版接受、旧协议兼容、部分GPU/错版本/错容量拒绝且未知保留）；不重复生产全矩阵。并行独立critic/defender先审设计，再审实现与结果。结束关闭自有隔离服务、卸载模型即可回滚；保留主服务与原模型权重。

## Implementation Review Follow-up
外层定时中止可能绕过独立API进程组的回收（F-EPC-01）已最小修正：外层uv启动后用Popen用户参数直接启动精确控制器，不经会提前杀子进程的runuser包装；冷CLI SIGTERM转task.cancel，使原measure_scenario的finally/stop_owned执行。应用45秒宽限覆盖原30+10秒回收，模型服务10秒，仍只管理自有进程。协作取消回归与容量/旧观察器共10 passed。

单场warmup后出现的scenarios.error也向外层传播停止（F-EPC-02），所有已观测/未执行槽保留；正常QA预算block不是scenarios.error，不因此停止或删失败。

## Runtime Preparation Correction
首次执行仅环境准备失败、0个QA：新版索引迁移需要创建manifests-v2。保留原只读blob，独立复制原qwen3.5:9b manifest供新版写入索引，设置NOPRUNE；主registry不变。仅修准备、两臂一致，按validation/preparation-failure-v1.md另冻v2重启原8槽，旧记录保留。
