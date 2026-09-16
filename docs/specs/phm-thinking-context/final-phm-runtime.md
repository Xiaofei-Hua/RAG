# Final PHM Runtime Protocol

## Scope and Frozen Inputs

本协议落实REQ-004/005，仅执行`final-holdout.md`已冻结的真实PHM九案。候选保持不变：OpenCode使用P4等价配置（Qwen3.5 9B Q4_K_M、65536窗口、high Thinking、temperature=1、top_p=0.95、输出8192）；RAG使用同一权重、reasoning=none、temperature=0、输出4096和ollama方言。BGE-M3驻留GPU，reranker在CPU。不得因原生30/45失败改题、改候选、改阈值或下载另一份模型。

语料固定为`data/phm_system_eval/thinking-context-v1/live-corpus`中的seed 41/52/63与4096/8192/16384三档，共九案；算法来源登记为`source-git:92cf4bbc56d40d7ea394c45c4ac7fc634784f438`。真实PHM门槛保持report至少8/9、真实链9/9、末轮事实至少25/27、最小共享显存余量768MiB。未执行、资源未知或证据不可核验保持null且停止后续派发。

## Reboot Recovery and Ownership

本机重启后，旧boot/PID不作为当前证明。只恢复既有`rag.phm.owner=live-v1`三容器，并逐一核对容器ID、镜像、标签、网络和端口；DM通过不回显密钥的SQL探针，IoTDB和Java通过实际接口检查。密钥只从mode 600文件读入环境，不写日志或聊天。

网关使用新运行目录和只含`phm-java-api`、`phm-process-manager`两条静态规则的新规则文件，禁止载入旧动态端口。算法manager从已冻结源码目录启动，记录boot、PID、start ticks、cwd、argv和源码SHA。网关、manager及以后启动的服务都必须绑定literal loopback；端口冲突或已有未知进程直接停止。

为`syn-analysis-0041`、`syn-analysis-0052`、`syn-analysis-0063`创建本轮专用模板和实例。每个模板只复制原`analysis_stat_afd`与`framework`有效文件，动态规则名和prefix必须等于实例ID。实例就绪后记录实际子进程身份、监听端口、`base.py`/`server.py`哈希、manager响应和gateway匹配结果；每次算法调用前后继续使用`verify_owned_instance`核对。禁止复用seed 1/2/3或holdout 11/22/33的旧实例。

## Seeding and Service Startup

临时控制器先只读验证公共`SYN-TURBO`模型与冻结描述一致，并证明seed 41/52/63的aircraft、flight、table等业务键尚不存在；不直接调用会无条件重复POST公共模型的`live_prepare.py seed` CLI。随后按41、52、63顺序各调用`seed_case`一次，把每个256行CSV的输入哈希、数据库读回哈希、aircraft/flight/sortie/item/table绑定保存到新的运行目录。任一键冲突或部分失败立即停止并保留已成功项，不重跑整个入库流程，也不静默覆盖。一次成功入库后不得重入库。

通过`configure_phm_component.py`渲染新的冷启动bundle，不修改其他PHM仓库。固定使用当前Ollama 0.24二进制和同一`qwen3.5:9b`本地权重；核对binary/version、当前boot、daemon PID/start/cwd/argv、`show`模板及权重层哈希。P4 alias在启动时必须不存在，且系统daemon必须空驻留；只允许由已有本地base创建本轮alias，记录create原流和前后模型清单，不执行pull或互联网下载。若alias已存在或存在其他驻留模型，直接拒绝，不能把外部加载冒充本轮所有权。

bundle登记必须明确写入`BGE_M3_DEVICE=cuda`、`RERANKER_DEVICE=cpu`、RAG `reasoning=none`/temperature 0/max_tokens 4096及ollama方言；不能只从P4名称推断。OpenCode保持P4的high Thinking和8192输出。通过`render_tools(..., enhanced=True)`生成四个增强工具定义并冻结其SHA；live bridge固定`--view compact`。provider recorder固定上游`http://127.0.0.1:11434`、自身端口11436、目标alias、tokenizer和输出`<run-root>/provider`，OpenCode实际baseURL改为recorder而非直接连接daemon。

依次启动RAG、Web、OpenCode、provider recorder、live bridge和必要的entity服务，记录各自完整进程身份与配置哈希。RAG文档只上传六份冻结current/superseded手册，等待真实索引完成并保存文档哈希；不得导入旧seed 1文档来满足本轮readiness。正式派发前执行一次共享预热，同时要求Ollama唯一runner的PID/start/cwd/argv、alias digest、65536实际驻留窗口与daemon身份匹配，并要求RAG进程作为独立GPU compute PID持续可见且实际检索返回本轮来源；整卡显存采样本身不能替代BGE-M3的GPU驻留证明。每案前后重核daemon、runner、RAG GPU PID及模型驻留，只有本轮从空态创建并加载的alias才允许最终卸载/删除，系统daemon不由本轮停止。

正式派发前必须通过九案清单/语料SHA、数据库绑定、三实例所有权、RAG正检索、OpenCode provider记录、共享GPU/RAM余量及实际模型配置门禁。冷控制器另启独立资源采样器，记录单调时间戳、采样异常、线程存活和相邻样本最大间隔；案内采样必须覆盖首尾、无None/异常、正常停止且最大间隔不超过预设阈值。既有runner中“线程已退出”不能单独证明采样完整。任何门禁失败均不生成模型质量分数。

## Dispatch and Terminal Rules

冷控制器逐案直接调用既有`run_case`，固定顺序为4096、8192、16384，每档seed 41、52、63；不直接使用仅按`safe_to_continue`决定是否继续的`runner.main`循环。每案工作区和会话独立。每轮probe与随后business共享180秒deadline，三轮理论上限540秒，不能表述为原生实验那种整案180秒。工具允许集保持既有PHM协议，真实链必须包含RAG、Java/DM时序读回、entity任务及本轮算法新执行。记录OpenCode全部原始消息、工具续轮、provider请求/响应、RAG HTTP、实际输入输出token、Thinking、时延和GPU采样。

每案只有`status=completed`、三轮probe/business均有明确完成终态、`safe_to_continue=true`、资源采样完整、历史未截断、真实工具证据全部可核验时才允许下一案。控制器在案前记录provider目录全集，案后要求本session的动态request目录、record、request/response原流一一对应，所有请求都有完成终态，并再次查询OpenCode session为idle且无在途provider/业务请求；`abort_verified=true`只说明终止请求已确认，不能作为生成完成终态。既有`provider_evidence`对已发现record子集的汇总不能替代该全集门禁。异常、超时、缺流、身份变化或显存门槛失败时保存已完成与未执行清单，保持相关自有服务用于审计；不得重派发暴露案例或用清理成功替代质量结果。

九案全部到达明确终态后，先生成固定分母汇总，再按逆序停止本轮OpenCode/RAG/Web/recorder/bridge/entity、三个算法实例、manager和gateway；每一步核对当前身份仍与owner一致。最后确认模型空驻留、本轮loopback端口关闭，并停止本轮恢复的三个精确容器。若终态未知则不执行自动清理。

## Evidence and Review

运行控制器只能放在`tests/integration/`，在正式派发前冻结SHA并完成独立critic/defender审查；执行归档后删除临时控制器。原始数据保存在新的`data/phm_system_eval/thinking-context-v1/final-holdout-v1/phm-*`目录，派生结构化结果进入`docs/research/artifacts/`。结果审查独立复算九案评分、真实链、27个末轮事实、provider终态、资源和清理，不把原生模拟工具18/18转写成真实PHM通过。
