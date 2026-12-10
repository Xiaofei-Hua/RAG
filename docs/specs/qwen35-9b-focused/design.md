# Design

## Protocol

新增独立冷路径 `scripts/model_capacity/focused_cases.py` 与 `focused_eval.py`，复用 OllamaBackend 并增加可选 trace_path 观测参数；不改旧runner、既有分数或业务代码。新输出根为模块级 RESULTS_DIR 派生的新目录，禁止覆盖。本次75案固定长度档8/16/32/48/56 Ki，各档seed101/202/303、五类任务；按seed轮换长度和任务顺序，在运行前写完整顺序。seed同时是语料生成与Ollama采样参数，不能与早期未固定生成seed的live案当成配对重测。

每案证据正文预算为该档减2048 tokens，为系统提示/工具模板保留余量；65536总窗口固定，计划为8192输出及工具增长空间。请求num_predict=1024、全案180秒、至多6次生成/工具返回，不据结果改预算。每次发出前用固定tokenizer计数完整messages（包含assistant tool_calls和工具返回）与tools的规范化JSON，再加1024模板误差预留，估算不得超过57344；越界不派发，记录input_budget_exceeded/null并停止矩阵。这个保守估算不声称等于Ollama模板token数。

冻结75案前以相同预算函数检查所有初始payload，必要时只裁背景padding，保留全部事实/oracle和目标位置，并保存实际正文token量。此校准发生在任何模型结果前；冻结后不得为过线缩短失败案。

报告使用实际每步prompt_eval_count，不以目标长度当作实收；另计所有可见message.content的token总和，实收少于此下界32 tokens以上即confirmed truncation。下界匹配只能称none_observed。实际每步输入不得超过57344，必须model精确alias、digest与actual context_length **等于**65536并full_gpu；旧helper的>=判断不作为本次上限证明。缺usage或采样、预算/身份失效均为null，保留答案作诊断。

## Cases and Scoring

用独立随机事实和大量相似设备/型号/架次背景行，目标证据位于约1%/50%/99%。目标ID、来源ID、规则常数和日期不由固定seed公式可猜。没有把oracle作为消息、工具schema或工具输出额外字段传给模型。每案完整原文、预期结构和来源关系单独保存；问题中的目标设备是必要查询键。

75案为15个(seed,kind)基础场景×5长度：同一基础场景跨长度固定事实、问题、oracle与工具DTO，并保存base_scenario_sha256；独立padding RNG只增长中文/英文混合PHM背景并移动证据位置。它们不是75个独立业务场景。样本顺序预先固定，不挑成功案复测。

- multi_hop：跨首段设备→型号、中段型号阈值、末段目标架次观测，比较数值并回答状态/阈值/观测及三条引用。
- version_conflict：同设备不同架次、同型号不同有效日期手册并存；按固定观测日期选择唯一有效版本，忽略顺序靠后的过期证据；回答当前周期/版本及引用。
- missing_evidence：目标设备有型号与外观，其他型号有维护周期，但目标型号缺周期；必须明确insufficient_evidence和null，不借用相邻设备事实。
- tool_single：在八个明确命名的只读PHM工具中选择正确手册检索、合法参数并消费返回；schema含同领域干扰工具。
- tool_chain：必须依次lookup_asset→read_timeseries→lookup_manual；后一步用前一步实际返回的随机型号/架次/参数字段，禁止在同一次assistant返回里猜测未来参数或读取oracle。工具执行均为确定性PHM DTO仿真，记录实际模型工具选择与每步返回，不宣称重新启动Java/DM或算法。

严格答案要求原始文本为唯一JSON对象且字段与预期一致。原始JSON语法/对象形状/键与类型契约分别记录，和字段值正确分开。另记录单层代码块容忍后的对象字段命中和来源集合命中，诊断不回写strict分数；预期null的字段也必须实际存在，缺key不算命中。工具成功要求完整规定序列、每次参数合法、依赖来自更早一次assistant后的工具结果；同批预测、重复调用、遗漏或先错后改均留下协议失败。最终正确但过程错不能算工具成功。拒答不接受猜测数字；null不转0。

## Resource and Failure Ownership

启动前记录系统Ollama模型列表与显存；必须没有任何驻留模型（包括同alias），不能把既有驻留当成本次owner。用既有RAG隔离bundle启动自有RAG进程，实际retrieval预热并检查BGE-M3在GPU、reranker在CPU和torch支持sm120。保留boot_id、PID/start_ticks/cwd/argv、来源配置SHA、日志与就绪HTTP。确认仍为空后才加载目标模型，保存本次owner。矩阵期间单请求，RAM至少3GiB、整卡余量至少768MiB，实际model/digest/window/full_gpu逐案核验；预热不计成绩。

可选trace_path以排他创建保存HTTP解码后的原始响应body字节，先落盘再解析NDJSON；包含非2xx body、坏JSON、末尾半行及超时之前的partial。finally另存每次GPU采样（包括None）及是否完整，任何缺测使本次资源证据不可验证。文件以x模式创建，未开启trace的旧调用行为保持。这个观测扩展有真实进程内流/超时反例，不把重建的JSON声称为原始流。

基础设施超时/异常停止整组，保留部分响应和剩余未执行清单；不自动重试或在取消未确认时继续发请求。收尾仅在alias/digest与原owner匹配时卸载，轮询确认已不驻留；RAG按完整进程身份停止，既有Ollama服务保留。代码不管理上游Java/数据库或其他组件。

最终执行器在个案result落盘前再次核验共享RAG；期间失联必须将该案score置null并停止。该后置收尾补丁在75案实测结束后加入，实测源码保留在run/code-snapshot。该系列用下一案前检查（末案用shared-after）逐案核对同boot/PID/start_ticks与就绪状态，75案全部通过；shared-boundary-audit.json绑定每案两侧证明，没有回写原分数。

## Validation and Rollback

测试仅tests：单元覆盖生成/位置/随机性/证据冲突/严格与诊断分离，固定golden在tests/fixtures；进程内E2E经fake backend验证真实执行器的工具时序、先错后改、超时null、原始落盘、不覆盖、缺usage及输入截断。先红后绿；独立critic/defender完成设计和实现审计后再跑GPU。输出进入新data目录，旧档案SHA不变；回滚撤回新增冷路径脚本即可，无shared_state/热路径/前端变化。

不以三个seed形成通用成功率保证。最终同时列旧短工具12/15、旧原版PHM11/24、新各类各长度结果；新模拟工具用于定位模型边界，应用层上下文压缩由已有实际OpenCode/live证据说明。新矩阵不承诺覆盖全部PHM算法或真实诊断准确性。
