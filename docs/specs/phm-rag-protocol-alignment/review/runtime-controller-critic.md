# Critic Report — RAG Runtime Controller

**Review object**: `tests/integration/_rag_protocol_controls.py`、`rag-protocol-controls-v1/controller-registration.json`及本轮self-test日志。
**Review mode**: 有界冷路径实现审查；不审计历史评分，不执行测试、模型或服务。
**Review date**: 2026-09-15

## Summary

- Critical: 0；High: 4（沿用F-01及新增F-02–04）；F-02/F-03修订已核验，F-01当前加载身份、F-04截止边界仍待修订。
- 暂不进入实机派发。剩余修订只涉及临时控制器的身份与计时，不需要改生产API或重试逻辑。
- 本次独立执行仅为源码/JSON读取及SHA计算。日志中的self-test由主任务执行，不能表述为本critic独立重跑通过。

## Findings

### F-01 — Current load ownership must survive same-alias replacement checks

`issue (blocking, must-fix)`；沿用执行设计F-01，补充实现边界。

- **id**: F-01。
- **severity**: High；critic §2的资源归属失效边界。初始空态门禁正确，但“本控制器曾加载”不能覆盖随后同alias替换。
- **location**: 初审控制器`owned_load`与末尾卸载分支；修订94be9f93中的第79–86、401–414行。涉及运行归属和不卸载其他加载的合同。
- **symptom**: 空态→本控制器加载成功后，daemon或runner退出并以同alias/digest/65536重载。`resident_verified`仍为真，控制器自身PID/boot也未变，当前代码可继续派发并发出卸载。
- **impact**: 同alias的新加载被当成原加载，末尾可能卸载不再属于本次取得的资源；前后驻留证据也掩盖运行实例更换。
- **root_cause**: owner只保存控制器身份和模型内容身份，没有本次实际加载实例的不可复用身份。
- **recommendation**: 在加载时登记可核验的daemon/runner boot、PID、start_ticks及argv或等价load标识；逐案及卸载前验证。身份变更或不能核验时停止且禁止卸载。若权限不允许取得这种绑定，可采用不发送卸载、仅观察自然空态的保守替代，并明确不能声称主动清理。
- **verification**: 全mock保持alias/digest/ctx不变，仅改变daemon或runner PID/start_ticks，断言后续派发/卸载均未发生；同一实例正控仍可结束。现有五个初始非空/未知负控应继续保留。
- **status**: open（初始空态部分已验证；本轮替换边界待处理，不回写原设计评审为已closed）。

### F-02 — Freeze the controller and registration before side effects

`issue (blocking, must-fix)`；defender独立发现，当前修订已采纳。

- **id**: F-02。
- **severity**: High；critic §2的冻结契约失效边界，允许派发与登记不同的执行逻辑或参数会破坏比较依据。
- **location**: 初版`run`只检查`registration.source_sha256`；当前`run`首部新增`controller-registration`校验。
- **symptom**: 初版登记后修改临时控制器或登记参数，原生产源码SHA仍匹配，因此仍能加载和请求；登记的控制器快照没有被执行路径核验。
- **impact**: 案件看似遵循已冻结协议，实际可能使用不同截止、条件或清理逻辑。
- **root_cause**: 控制器登记只是旁证，没有成为任何副作用之前的前置条件。
- **recommendation**: 当前修订已在`run`最前方要求本文件、冻结副本、主登记均出现在控制器SHA清单中，并逐一核验全部登记来源，随后才创建条件目录/launch/load；保留此顺序。
- **verification**: 静态核对这三项必需键和校验到launch/load之间的控制流；本轮SHA计算确认执行文件与冻结副本均为94be9f9330cbf9ea8bbf6f573dfee743e44d419629a605323ee83fe6e70143e8，登记引用一致。未把初始六项ownership自测当成冻结漂移负控。
- **status**: accepted-by-defender（实现修订与冻结SHA已读回；提交/真实执行尚未完成）。

### F-03 — A dead sampler must not leave reusable valid evidence

`issue (blocking, must-fix)`；defender独立发现，当前修订已采纳。

- **id**: F-03。
- **severity**: High；critic §2的监测失效边界，会把资源不可用隐藏为既有已知证据。
- **location**: 初版`monitor`和逐案`not samples`/`None`检查；当前`verify_monitor`与监测线程。
- **symptom**: 初版线程在写盘或采样异常后退出，列表仍含此前已知样本；后续检查没有检测线程停止/样本过时，仍会派发。
- **impact**: 当前案件缺少有效资源证据，却可沿用历史样本声称持续监测；违背未知不能充作已验证的合同。
- **root_cause**: 有过样本被等同于监测线程仍活跃且当前有覆盖。
- **recommendation**: 已改为捕获线程错误、成功写盘flush后才发布样本；逐案前后要求线程存活、无错误、无`None`，所有相邻间隔及最新样本年龄不超过5秒。复制列表后再取当前时刻避免并发追加造成虚假负年龄。
- **verification**: 已读`controller-self-test-v2.log`及实际分支：死线程、过时样本、内部断档、线程错误、GPU为None五个负控，以及已知连续样本正控；本轮由主任务运行且无网络。本critic未执行测试。
- **status**: accepted-by-defender（修订及对应六项自测记录已核验；未提前声称真实采样全程通过）。

### F-04 — Use one deadline and reject responses observed after it

`issue (blocking, must-fix)`。

- **id**: F-04。
- **severity**: High；critic §2的截止边界未闭合，会使同一180秒协议出现不同计时起点或超期成功。
- **location**: 初审`request_case`第195–209行；`started`早于AsyncClient构造/进入，`asyncio.timeout(budget)`在其后重新计时，返回前只记录elapsed。
- **symptom**: 客户端上下文进入耗时，或响应读取/同步解码跨过截止时，可能返回`error=None/status=200`且已记录的`elapsed_s>180`。取消被底层抑制后晚归响应同样没有最终单调时钟拒绝条件。
- **impact**: 临界或晚归响应可能作为期限内成功进入后续评分；原始延迟与成功判定不一致。
- **root_cause**: 相对timeout和结果计时没有共享单一绝对截止，且缺完整响应观察时刻的最终判定。
- **recommendation**: 以实际派发计时起点冻结唯一deadline；所有等待使用该deadline/剩余预算，完整响应后再次比较单调时钟。超期保留原始观测到的status/body作诊断，但必须明确质量不可用/超时，不将其填为成功；900秒观察不能更改此判定。
- **verification**: 全mock覆盖截止前完整响应、一直滴流但不完成、客户端准备消耗预算、取消后晚归200。断言超期主结果保持未知且不经观察恢复为成功；不用实机等待180秒。
- **status**: open（已告知主任务；未执行反例或实机请求）。

## Other Bounded Checks

`praise (non-blocking)`：每组初始`models`严格空列表、同alias非空和未知shape拒绝、不先卸载，以及主动加载后才记录owner均已落实。原五个负控与空态正控直接覆盖该初始合同。

- 本次登记三请求均非SSE，trace由`X-Trace-ID`传入；现有TracingMiddleware在非流式handler返回后写对应POST日志。当前控制器同时要求该trace日志和新增provider目录全部有已知终态，并在每次轮询重新取目录集合，没有固定使用180秒时的旧ID集合。未知provider状态或观察超时会停止，不以health/ps空闲代替终态。
- 请求仅取`case.request`，另加独立session_id，没有向模型发送expected。原HTTP错误/超时先保存，随后终态观察另存；未见重跑本案或观察后改写原结果的路径。
- 自有RAG/recorder使用独立session/process group；停止前验证boot、launcher完整身份及PGID，先发本组SIGTERM，再确认组退出和端口关闭。该检查不授权停止系统Ollama；F-01指的是模型卸载归属的额外缺口。
- 条件目录与证据采用独占创建，异常保留controller-error并抛出；没有遇到未知状态自动清理、接管或重跑的分支。180/900秒及模型身份的实际完成证明仍须由后续原始记录提供。

本报告当前对应94be9f93修订；最终准入须在剩余F-01/F-04修订及登记快照更新后补充裁决。没有改业务、测试或原始结果文件。

## Final Revision Admission

**Review date**: 2026-09-15。以下为主任务完成F-01/F-04后再次只读核验的最终裁决，替代前述初审“暂不进入实机派发”的结论；原发现与中间状态保留。

- **剩余Critical/High: 0。允许按已冻结的18案协议开始实机执行。** 这不是18案已通过、模型质量已达标或真实后台清理已完成的声明。
- 执行控制器与`controller-frozen.py`均为SHA256 `3ad0a6e6d65e27fd0d1065593f46ef9c5c2a9a79153571daa35cbe00e3f9bc41`。
- `controller-registration.json`为SHA256 `6adf10b2e882694d1814f2c28614739e95bf7f510b087f725c9b2ece614910d9`；登记引用的全部8份来源SHA均与当前字节一致，包括两份控制器、主登记、三份self-test日志和两份设计评审。
- `controller-self-test-v3.log`为SHA256 `5852cc1b4efd4834c72536b82d900d5a1694df63143d6abc7cf0b4c7654577cb`。四组共18项控制记录通过：初始归属5负1正、同alias加载替换2负/卸载1正、采样5负1正、HTTP截止3项。该日志由主任务实际执行，本critic只读核对代码与日志，没有重跑。

### F-01 Implementation Disposition

`backend_binding`读取systemctl的实际MainPID，以及`/proc`的boot/PID/PPID/start_ticks/完整argv；加载前要求无runner，加载后要求daemon保持原身份，且恰有一个包含冻结权重digest的直接runner。owner保留该完整绑定，逐案派发前、原handler/provider终态后及显式卸载前均重新验证。

当前`owned_unload`先核验驻留内容身份，再核验当前进程绑定，随后才允许POST卸载。保持alias/digest/ctx相同、分别替换daemon或runner的两个密封负控均断言只有GET，不能POST；相同绑定正控仍能卸载。当前已经空态时只记录`explicit_unload=False`，没有为维持“清理成功”叙述而补发卸载。

因此F-01本轮实施缺口已修复且对应控制记录通过；真实每案前后绑定、自然空态/主动卸载的实际分类仍以即将产生的原始证据为准，不提前标closed。

### F-04 Implementation Disposition

`request_case`在客户端准备完成、即将派发HTTP时取唯一event-loop单调时钟起点与绝对deadline；`asyncio.timeout_at(deadline)`覆盖完整body读取，随后再次读取时钟判定。客户端关闭位于HTTP测量之外，完整响应的elapsed与判定共用同一起点。

取消后返回的晚到200仅进入`late_observed`；主`status/body`保持null，`deadline_exceeded=True`及错误原因明确。三项MockTransport控制分别覆盖截止内完整200、已有部分body但永不EOF、吞取消后返回200；后两项均不能成为主成功。实际900秒观察仍是独立后续阶段，未增加重判或重跑路径。

因此F-04已由最小截止修订覆盖且对应控制记录通过。F-02/F-03此前修订在最终文件中保留，未因本次变更退回。四项均不再阻止当前冷路径执行准入；提交/tracking及真实运行证据仍待主任务归档。

本次补审仅读取上述新增函数、自测及登记，进行SHA计算，并追加本节；没有运行测试、服务、模型或下载，也未修改其他文件。
