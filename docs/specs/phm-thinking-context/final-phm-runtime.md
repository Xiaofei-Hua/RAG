# Final PHM Runtime Protocol

## Scope and Frozen Inputs

本协议落实REQ-004/005，仅执行`final-holdout.md`已冻结的真实PHM九案。候选保持不变：OpenCode使用P4等价配置（Qwen3.5 9B Q4_K_M、65536窗口、high Thinking、temperature=1、top_p=0.95、输出8192）；RAG使用同一权重、reasoning=none、temperature=0、输出4096和ollama方言。BGE-M3驻留GPU，reranker在CPU。不得因原生30/45失败改题、改候选、改阈值或下载另一份模型。

语料固定为`data/phm_system_eval/thinking-context-v1/live-corpus`中的seed 41/52/63与4096/8192/16384三档，共九案；算法来源登记为`source-git:92cf4bbc56d40d7ea394c45c4ac7fc634784f438`。真实PHM门槛保持report至少8/9、真实链9/9、末轮事实至少25/27、最小共享显存余量768MiB。未执行、资源未知或证据不可核验保持null且停止后续派发。

## Reboot Recovery and Ownership

本机重启后，旧boot/PID不作为当前证明。只恢复既有`rag.phm.owner=live-v1`三容器，并逐一核对容器ID、镜像、标签、网络和端口；DM通过不回显密钥的SQL探针，IoTDB和Java通过实际接口检查。密钥只从mode 600文件读入环境，不写日志或聊天。

网关使用新运行目录和只含`phm-java-api`、`phm-process-manager`两条静态规则的新规则文件，禁止载入旧动态端口。算法manager从已冻结源码生成本轮隔离运行副本，排除旧`instances/logs/datas`和`__pycache__`后逐文件核SHA，启动后必须证明实例为空且网关仍只有两条静态规则；子算法`PATH`显式包含本仓库冻结虚拟环境，避免把入口不可执行误归为模型失败。记录boot、PID、start ticks、cwd、argv和源码SHA。网关、manager及以后启动的服务都必须绑定literal loopback；端口冲突或已有未知进程直接停止。

为`syn-analysis-0041`、`syn-analysis-0052`、`syn-analysis-0063`创建本轮专用模板和实例。每个模板只复制原`analysis_stat_afd`与`framework`有效文件，动态规则名和prefix必须等于实例ID。实例就绪后记录实际子进程身份、监听端口、`base.py`/`server.py`哈希、manager响应和gateway匹配结果；每次算法调用前后继续使用`verify_owned_instance`核对。禁止复用seed 1/2/3或holdout 11/22/33的旧实例。

## Seeding and Service Startup

临时控制器先只读验证公共`SYN-TURBO`模型与冻结描述一致，并证明seed 41/52/63的aircraft、flight、table等业务键尚不存在；不直接调用会无条件重复POST公共模型的`live_prepare.py seed` CLI。随后按41、52、63顺序各调用`seed_case`一次，把每个256行CSV的输入哈希、数据库读回哈希、aircraft/flight/sortie/item/table绑定保存到新的运行目录。任一键冲突或部分失败立即停止并保留已成功项，不重跑整个入库流程，也不静默覆盖。一次成功入库后不得重入库。

通过`configure_phm_component.py`渲染新的冷启动bundle，不修改其他PHM仓库。固定使用当前Ollama 0.24二进制和同一`qwen3.5:9b`本地权重；核对binary/version、当前boot、daemon PID/start/cwd/argv、`show`模板及权重层哈希。P4 alias在启动时必须不存在，且系统daemon必须空驻留；只允许由已有本地base创建本轮alias，记录create原流和前后模型清单，不执行pull或互联网下载。若alias已存在或存在其他驻留模型，直接拒绝，不能把外部加载冒充本轮所有权。

bundle登记必须明确写入`BGE_M3_DEVICE=cuda`、`RERANKER_DEVICE=cpu`、RAG `reasoning=none`/temperature 0/max_tokens 4096及ollama方言；不能只从P4名称推断。OpenCode保持P4的high Thinking和8192输出。通过`render_tools(..., enhanced=True)`生成四个增强工具定义并冻结其SHA；live bridge固定`--view compact`。provider recorder固定上游`http://127.0.0.1:11434`、自身端口11436、目标alias、tokenizer和输出`<run-root>/provider`，OpenCode实际baseURL改为recorder而非直接连接daemon。

依次启动RAG、Web、OpenCode、provider recorder、live bridge和必要的entity服务，记录各自完整进程身份与配置哈希。RAG文档只上传六份冻结current/superseded手册，等待真实索引完成并保存文档哈希；不得导入旧seed 1文档来满足本轮readiness。正式派发前执行一次共享预热，同时要求Ollama唯一runner的PID/start/cwd/argv、alias digest、65536实际驻留窗口与daemon身份匹配，并要求RAG进程作为独立GPU compute PID持续可见且实际检索返回本轮来源；整卡显存采样本身不能替代BGE-M3的GPU驻留证明。每案前后重核daemon、runner、RAG GPU PID及模型驻留，只有本轮从空态创建并加载的alias才允许最终卸载/删除，系统daemon不由本轮停止。

正式RAG必须从`<run-root>/rag-runtime`专用cwd启动，所有相对持久化因此落在本轮目录；Milvus、embedding registry、Graph/RAPTOR/visual索引、session等支持环境变量的路径还必须写成该目录下的绝对路径并登记。启动后、上传前，`GET /api/documents`必须严格为空；上传后必须严格等于seed 41/52/63各current/superseded六份冻结哈希，全部`indexed`且chunks大于0，未知或旧文档一律阻断正式派发。不得以仓库cwd中的`documents.db`、`milvus_data.db`或embedding registry作为本轮输入，也不得因已有同哈希文档而跳过上传。

正式派发前必须通过九案清单/语料SHA、数据库绑定、三实例所有权、RAG正检索、OpenCode provider记录、共享GPU/RAM余量及实际模型配置门禁。冷控制器另启独立资源采样器，记录单调时间戳、采样异常、线程存活和相邻样本最大间隔；案内采样必须覆盖首尾、无None/异常、正常停止且最大间隔不超过预设阈值。既有runner中“线程已退出”不能单独证明采样完整。任何门禁失败均不生成模型质量分数。

## Dispatch and Terminal Rules

冷控制器逐案直接调用既有`run_case`，固定顺序为4096、8192、16384，每档seed 41、52、63；不直接使用仅按`safe_to_continue`决定是否继续的`runner.main`循环。每案工作区和会话独立。每轮probe与随后business共享180秒deadline，三轮理论上限540秒，不能表述为原生实验那种整案180秒。工具允许集保持既有PHM协议，真实链必须包含RAG、Java/DM时序读回、entity任务及本轮算法新执行。记录OpenCode全部原始消息、工具续轮、provider请求/响应、RAG HTTP、实际输入输出token、Thinking、时延和GPU采样。

每案只有`status=completed`、三轮probe/business均有明确完成终态、`safe_to_continue=true`、资源采样完整、历史未截断、真实工具证据全部可核验时才允许下一案。控制器在案前记录provider目录全集，案后要求本session的动态request目录、record、request/response原流一一对应，所有请求都有完成终态，并再次查询OpenCode session为idle且无在途provider/业务请求；`abort_verified=true`只说明终止请求已确认，不能作为生成完成终态。既有`provider_evidence`对已发现record子集的汇总不能替代该全集门禁。异常、超时、缺流、身份变化或显存门槛失败时保存已完成与未执行清单，保持相关自有服务用于审计；不得重派发暴露案例或用清理成功替代质量结果。

九案全部到达明确终态后，先生成固定分母汇总，再按逆序停止本轮OpenCode/RAG/Web/recorder/bridge/entity、三个算法实例、manager和gateway；每一步核对当前身份仍与owner一致。最后确认模型空驻留、本轮loopback端口关闭，并停止本轮恢复的三个精确容器。若终态未知则不执行自动清理。

## Evidence and Review

运行控制器只能放在`tests/integration/`，在正式派发前冻结SHA并完成独立critic/defender审查；执行归档后删除临时控制器。原始数据保存在新的`data/phm_system_eval/thinking-context-v1/final-holdout-v1/phm-*`目录，派生结构化结果进入`docs/research/artifacts/`。结果审查独立复算九案评分、真实链、27个末轮事实、provider终态、资源和清理，不把原生模拟工具18/18转写成真实PHM通过。

## Setup Failure Amendments

setup失败不得计入九案质量分母。只有`attempt-ledger`的`attempted`与`completed`均为空时，才允许在精确恢复本轮alias、数据库夹具、实例、模板和进程后重新setup；失败目录、控制器日志与恢复记录必须原样归档并重新接受独立评审。

P4 alias身份必须包含`num_ctx=65536`、`num_predict=8192`、`presence_penalty=1.5`、`temperature=1`、`top_k=20`、`top_p=0.95`。manager创建实例后，owner记录必须等待模板中的动态`rewrite_host`已替换为实际监听端口，不能保存端口占位值；清理时`/templates`的非空字符串ID（兼容一次`.json`后缀）与`/instances`的非空字典ID都必须进入集合，空值或未知元素直接停止。以上仅修正setup与清理证明，不改变模型、九案、提示、参数、顺序、时限、评分或阈值。

Web启动固定使用现有本地Node `v24.16.0`与npm `11.13.0`，将Node目录显式置于子进程`PATH`首位，并把npm入口改为冻结绝对路径；Node二进制、npm符号链接解析目标及CLI内容全部进入准入SHA。不得因非交互shell缺少npm而下载运行时，也不得仅继承调用者的不确定`PATH`。其他组件的渲染环境与最小宿主环境合并后启动，环境值不写入日志。

第4次setup在九案ledger仍为空时发现RAG复用了仓库本地旧文档库：新上传记录因旧Milvus集合的embedding指纹不兼容而失败。恢复必须只删除该次新增且`chunks=0`的失败记录，并证明其余旧document registry清单逐项不变；随后按owner身份回收本轮服务、alias、数据库夹具和算法实例，保留基础三容器。补查还必须覆盖Milvus写入前已经产生的parent store副作用：先保留原数据库和完整行，再仅按本轮唯一`parent_id + source`删除，并验证相关行为空，不能由document registry清单推断其他存储无残留。该故障属于部署隔离缺陷，不计入模型质量分母；上述专用cwd、绝对路径和前后精确清单门禁是再次setup的必要条件。

第5次setup的隔离库为空，但集成checkout中渲染的`models/local_models`路径不存在，embedding加载退回Hub标识并打开外连，首文档在120秒内保持`processing`，九案ledger仍为空。恢复必须整体归档隔离RAG目录，并证明共享document registry与parent store未变；RAG若因在途Hub请求不能在30秒内优雅退出，可在完整owner进程组核验后升级为`SIGKILL`并如实记录。再次setup固定复用本机现有`/home/outsiderzz/Projects/RAG/models/local_models/{bge-m3,reranker/bge-reranker-v2-m3}`，不得复制或下载；两模型实际加载所需文件逐个进入外部准入SHA，RAG显式启用Transformers/Hugging Face离线模式。六文档索引与共享预热全过程必须由独立采样器持续检查RAG owner进程树的inet远端，保存单调时间、进程集合和连接清单；只允许loopback，采样异常、线程未停或相邻间隔超过2秒均拒绝。路径缺失、文件SHA变化、出现外连、embedding未成为唯一已归属GPU子进程时停止，不能延长时限掩盖错误模型来源。

第6次setup成功完成六文档本地索引、92次无外联采样、真实检索与共享模型预热，但Ollama runner门禁从`/proc/<daemon>/task/<daemon>/children`只读取主线程的children；Linux把子进程登记在实际创建它的线程下，故该路径为空，而PPID与全线程视图均显示唯一正确runner，九案ledger仍为空。恢复按全线程直接子进程身份确认后精确卸载alias、删除19/20/21数据库夹具和三实例，并保留三基础容器。再次setup的子进程枚举必须合并`/proc/<daemon>/task/*/children`并去重；仍要求唯一runner、固定权重argv、实际65536驻留和后续身份不变，不得把任意后代或外部GPU进程纳入。

第7次setup在九案ledger仍为空时发现WSL/Blackwell的`nvidia-smi --query-compute-apps`能返回唯一RAG PID和GPU UUID，但`used_memory`为`[N/A]`；旧解析器强制转整数而停止。不得把未知值改写为0或伪造进程显存。再次setup保留原字符串并将该字段记为null，以compute-app PID属于已登记RAG进程树、该进程持有`/dev/dxg`句柄、Ollama固定runner持有`/dev/dxg`句柄、`/api/ps`的同一alias/权重/65536窗口与正`size_vram`、整卡采样及768MiB余量共同证明共享驻留。缺任一证据、出现多个RAG compute PID或字段形状未知仍停止；不能仅凭整卡显存或设备句柄认领任意进程。

第8次setup在九案ledger仍为空时发现系统Ollama runner由`ollama`账户持有，非特权控制器受procfs策略限制而无法列举其`/proc/<pid>/fd`；RAG进程同用户的`/dev/dxg`句柄可核验。不得以提权、忽略PermissionError或伪造runner句柄继续。再次setup只对RAG要求唯一compute-app PID属于owner树且持有`/dev/dxg`；Ollama侧改由已冻结daemon的唯一直接runner完整身份、固定权重argv，以及`/api/ps`同alias/digest/65536窗口和正`size_vram`证明GPU驻留。整卡采样与768MiB余量保持，RAG或Ollama任一侧证据缺失仍停止。
