# Post-fix RAG Controls

## Purpose and Fixed Inputs

本组落实REQ-004/005，使用已修复实现f78fead与已暴露的三道HTTP问题，验证真实预算、Thinking及温度对交付的影响。不是新的4K/8K/16K留出，也不与旧代码结果混算为单因素实验。旧九案和全部失败原件保持不变。

原问题/事实/来源从rag-budget-v1/registration.json逐字复制。顺序固定为fast维护周期、fast当前手册、thinking图当前手册；每条件三案各一次，不重跑被评分输出。模型继续用系统Ollama 0.24.0中已存在的phm-qwen3-5-9b-p2:ctx65536，digest306e7440a637ce9b63c75fbe7ef013c2a619138fe01bfd9584883d1457890b0f，65536窗口、原权重/别名默认与top_p/top_k不变，不下载权重。

## Registered Conditions

| Order | ID | Model reasoning | Temperature | Factory output budget |
| --- | --- | --- | ---: | ---: |
| 1 | none-t0-b4096 | none | 0 | 4096 |
| 2 | high-t0-b4096 | high | 0 | 4096 |
| 3 | high-t1-b4096 | high | 1 | 4096 |
| 4 | high-t1-b8192 | high | 1 | 8192 |
| 5 | high-t0-b8192 | high | 0 | 8192 |
| 6 | none-t0-b8192 | none | 0 | 8192 |

共18个已登记案。T0下分别比较Thinking开关与预算；开启Thinking时另比较T0/T1。没有none/T1条件，不推断该组合或完整三因素交互。固定顺序、题目重复、缓存/检索及随机采样差异限制因果和显著性解释。预算指LLM_MAX_TOKENS工厂路径，不声称所有内部调用共享该值：同步Generate另有6144上限、judge可能覆盖温度/推理，每份实发必须逐条报告。

## Execution and Stop Rules

每条件在任何预热/加载前必须重新读取/api/ps并确认models严格为空列表，保存原响应，才能由本控制器发起本组加载并取得load ownership。初始非空（即使同alias/digest）或结构未知时停止，不自动接管、不预先卸载。结束卸载须同时满足已取得本组ownership和当前驻留身份仍匹配。

每条件独立启动自有RAG与记录器，显式LLM_API_DIALECT=ollama，禁止修改原冻结bundle。仅设置新的进程环境；复用原Milvus集合、BGE-M3 GPU和reranker CPU。正式请求前验证实际RAG Python进程boot/PID/start/cwd/argv、设备环境、health中reranker已加载且未降级及Milvus兼容；预热与真实模型ps证明单模型/digest/65536窗口。启动签名必须为general的e09be439d61b。

每案从POST派发到完整响应采用monotonic外层180秒deadline，包含内部调用和重试；不以单次read timeout代替整案期限。记录原HTTP body/status/error、请求trace ID、完整provider请求/响应、GPU样本和前后身份。HTTP200不自动记事实成功；来源编号/来源文件名分开，原空body/未知usage保持null。

超时后立即停止后续正式派发，原超时不改判。可以继续只读观察同一个handler，最长900秒，必须同时取得对应trace的POST/api/chat终态日志及其全部provider目录终态才允许清理并继续未执行案；晚到body未捕获则仍null。观察耗尽或provider含取消/不完整/超时等未知后端终态时停止控制器，保留服务和owner供核查，禁止凭GPU空闲、health成功或等待到期判定完成/重启。此900秒仅是终态核查界限，不延长评分期限。

确认所有请求已终态后，按当前boot及完整进程身份验证自有进程组成员，停止RAG与记录器，确认组已退出/端口关闭。随后只卸载本次同一模型，轮询/api/ps实际为空并保存过渡；不终止或重启系统Ollama。任何身份漂移、模型/服务异常、资源证据缺失均停止后续派发并保留原18案分母，未执行不填0。无下载、构建或其他正式推理并行。

## Acceptance Boundary

新provider的max_tokens字段及实际生成量用于核验预算，超过4096且不超过8192是有效扩展的直接证据；短回答不能证明上限无效。原Grade已要求binary_score，但只有真实输出及图路由才能证明本次行为。模型Thinking以实际reasoning内容和请求共同核对。完成后根据事实/来源、错误、期限、生成消耗及共享显存选择候选，再执行已冻结门槛的原生45案和PHM九案留出；本18案不替代最终验收。
