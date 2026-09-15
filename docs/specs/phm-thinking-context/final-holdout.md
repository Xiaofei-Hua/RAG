# Frozen Final Holdout

## Selection

落实REQ-005/006。选择原件为data/phm_system_eval/thinking-context-v1/final-holdout-v1/selection.json，在生成原生新题与执行两类留出之前冻结；SHA为e7fe2d247e62018e5a79502aedadc39a4abf95fbe593aeae404db6ae730a2325。原生选择P12：原0.24.0后端、现有同一Q4_K_M权重、65536总窗口、f16 KV、Thinking开启、温度0.7/top_p0.8/top_k20、请求presence_penalty1.5（旧后端未执行，不假称生效）、每次输出8192。

依据已暴露探索，P12严格9/15、工具6/6、QA3/9，较P11减少预算耗尽；与同总分P13相比，保留已明确的单复数引用与通用工具阶段规则，避免带回已知提示歧义。该选择不是预判能够达标；探索成绩已低于通用代理阈值，留出允许得出明确失败边界。不新增题目提示、输出修复、路由或模型训练。

PHM候选独立登记：OpenCode使用原P2采样温度1/top_p0.95、high Thinking、输出预算8192；RAG模型reasoning=none、温度0、输出4096、显式ollama方言。服务间分别配置，不增加自动路由，不注入P12评测提示。模型共享65536窗口，BGE-M3 GPU、reranker CPU。它是由已测配置组合推导的候选，还未整体验证；不能将原生P12结果作为该服务组合的直接验收证明。

## Native Execution

先原生45案：seeds4101/4202/4303 × 4096/8192/16384 × 五既有题型。沿用prepare的轮转调度、真实tokenizer和相同评分；选择及代码哈希在prepare前冻结，CLI phase=holdout及selection校验必须生效。每案六次生成最多180秒，总输入预算57344；输出8192是每次生成上限，不增加整案deadline。严格≥41/45且工具18/18，资源不可用/未执行null不填0，保留原分母。

使用原/usr/local/bin/ollama 0.24.0在独立loopback端口11435启动自有daemon，复用已迁移的本地模型缓存，不下载、不修改系统daemon。启动前系统ps必须空，11435/8000/11436必须未监听；记录二进制、配置、boot/PID/start/cwd/完整argv。隔离模型场景期间不启动RAG，不并发下载/构建/其他推理。记录实际version、alias/weight哈希、预热、完整请求/响应/工具事件、采样、每案终态；既有focused_eval.execute_case执行器不改评分逻辑。其run入口finally会在未知终态后仍尝试卸载，因此本轮不调用该入口；显式控制器负责原生语料/selection/代码哈希门禁、预热与调度，通过已有load_check接口逐生成校验自有daemon/runner身份。控制器在首次加载前必须验证45唯一schedule恰为4101/4202/4303×4096/8192/16384×五题型（含18工具案），而非仅接受任意未暴露seed；逐项校验backend/model/profile/options/thinking/policy/tools/tokenizer、每case SHA、源代码SHA与selection SHA，selection_evidence辅助函数不能代替完整门禁。任何unsafe返回立即写剩余案清单并保留服务，所有流原件done明确后才允许清理。

控制器只管理本次daemon和评测子进程；子进程存活以实际handle及/proc为准，等待超时不等于任务结束。仅在评测终态、全部流式调用有终态、ps空时停止核验身份一致的自有daemon。若执行中断或响应缺终态，保留服务与证据，不重新派发、重启、取消不明任务或覆盖已评分案。若既有执行器发生清理动作，原记录独立保留并核查，不把清理成功冒充任务成功。没有新模型/生产功能代码，控制器若需要临时脚本只能在tests/integration，归档原件后移除。

## PHM Execution

原生完成及清理后，再以新seed41/52/63×三历史目标执行真实PHM九案。沿用原版外部组件、已有合成资产语料、真实数据库绑定和新算法执行、OpenCode工具续轮原始推理、指导工作流、共享RAG实际驻留。独立状态与证据目录，不重新入库seed1或覆盖旧数据。实际请求可能大于历史正文目标，必须逐调用报告；不称自主无指导能力。

阈值仍为report≥8/9、真实链9/9、末轮事实≥25/27，严格JSON另列，最小共享显存余量768MiB。完整HTTP与provider记录核对服务实际Thinking/预算；源文件/来源编号和模型最终报告各自检查。PHM具体启动/入库/终态操作在该阶段登记，先核对尚存组件身份和必要接口，不复用旧boot/PID为当前证明。

## Review and Delivery

独立critic/defender审查本选择与原生执行边界，C/H解决后再执行；不因原生低分改候选后仍称同一留出。新问题一经执行即视为暴露，失败与未执行记录不可删。最终分别报告原生与PHM各长度工具/QA/格式/耗尽/超时/不可用、实际输入输出、时延、显存及固定模板小样本限制。两组任一未完成或未满足门槛就明确报告，不更换通过定义。仅文档/实验执行，无新生产变更，不重复已通过的全量矩阵；最终审计仍检查既有必需测试证据是否覆盖最后代码。
