# Defender Report — RAG Runtime Controller

**Review date**: 2026-09-15
**Scope**: 临时控制器、其登记及自检日志。独立静态核对后读取runtime-controller-critic.md；未运行控制器、测试、模型或服务，不审计历史实验。

## Current Decision

对应控制器SHA256 `94be9f9330cbf9ea8bbf6f573dfee743e44d419629a605323ee83fe6e70143e8`，冻结与采样修订已接受。**Critical 0，剩余High 2：F-01当前加载实例归属、F-04唯一截止。** 等待这两项修订及冻结更新后再准入实机；不要求改生产API或重新设计本18案。

## Five-step Adjudication

| Finding | Fact / reachability | Cost / scope | Alternative / disposition |
|---|---|---|---|
| F-01 High：当前加载归属 | 原owner仅包含控制器身份和模型alias/digest。daemon或runner重启后同模型重载，resident检查仍可成功，原owner无法排除新加载。 | 干扰非本次加载的影响高；属于已批准清理边界。 | 接受critic问题。记录本次daemon/runner不可复用身份并在派发/卸载前核对；不能证明时禁止卸载。当前open。 |
| F-02 High：冻结前置 | defender独立发现初版run只校验生产来源，未校验临时控制器或主登记；改动后仍可加载。 | 小量前置校验即可阻止未登记条件，不需新框架。 | 修订已在任何mkdir/launch/load前要求自身、冻结副本、registration三必需项并校验全部SHA；静态接受，未声称执行过漂移负控。 |
| F-03 High：采样失联 | defender独立发现线程退出后旧已知samples仍通过门禁，真实当下无覆盖却可继续派发。 | 当前资源未知不能沿用旧样本；修复限临时控制器。 | 修订捕获线程异常、flush成功后append，检查线程存活、无错误/None、全部相邻间隔及当前age≤5秒；复制样本后取now。前后门禁均调用，接受修订。 |
| F-04 High：唯一180秒截止 | started早于client构造，而timeout在构造后另起180秒，最终只记录elapsed；准备延迟或取消后晚归可保留200且elapsed超限。 | 影响固定期限评分；统一deadline是等价最小修复。 | 接受critic问题，使用同一绝对截止并在完整响应时检查。晚归原文可作诊断，主结果不得算期限内成功；当前open。 |

上述按事实、可触发性、影响成本、既定范围、等价替代五步裁决。F-01/F-04为静态控制流发现，未声称已在实机触发；各项提交与真实执行证据未提前closed。

## Other Bounded Checks

初始加载门禁每条件严格要求models为空列表，未知及同alias非空均不接管；成功预热并验证驻留后才登记load owner。请求只使用case.request并附独立session_id，不发送expected。案例/条件证据独占创建，未知状态保存异常并停止，没有自动重发或覆盖原超时的路径。

终态轮询每次重新扫描派发前集合之外的provider目录，要求对应trace的POST日志与新增目录全部已知终态；不会固定沿用180秒时的一份ID集合。900秒仅用于终态核查，晚到证据另存。当前登记请求为非SSE；本审查不将此推广为任意流式HTTP handler的通用终态方案。

RAG与记录器以独立进程组启动；停止前验证boot、launcher完整身份/PGID、当前组成员，再等待组退出和端口关闭。该顺序不授权终止系统Ollama；模型卸载仍受F-01待补条件约束。

## Existing Validation Evidence

当前控制器SHA与controller-registration一致。原self-test仅为5个初始归属负控和1个正控；v2增加5个采样负控（线程停止、最新样本过时、历史断档、线程错误、GPU None）与1个正控。`controller-self-test-v2.log` SHA256为 `18fd38031d54ea13d43968a34a2227959529f651a7de5f8ffe6775feb4142544`，与登记一致。

这些为主任务已保存的密封自检日志，本defender只读核对。它们不证明实际180秒、晚到handler、当前daemon/runner、GPU全程或最终清理已经成功；最终修订与证据将在此追加。

## Final Fix Verification — 2026-09-15

本节更新上文94be9f93版本的准入状态，保留原发现。**当前剩余Critical/High为0，F-01至F-04均接受，可按冻结登记进入实机控制执行。** 真实18案结果、终态和清理仍待原始证据，不提前closed。

- **F-01**：`backend_process/binding`读取系统服务MainPID及boot/PID/start_ticks/ppid/完整argv，拒绝僵尸和空argv；加载前无runner，加载后要求daemon不变且恰有一个携带权重digest的新runner。每案前后再次比较完整绑定，`owned_unload`在实际POST前核对同一绑定；已自然空驻留只记录未显式卸载。两项同alias下分别替换daemon/runner的密封负控均断言没有POST，同一实例卸载正控保留。五步裁决中的最小替代已实现，接受修订。
- **F-04**：计时起点明确移到HTTP派发；同一event-loop单调时钟产生唯一deadline并用于 `asyncio.timeout_at`。完整响应文本读取后再次比较；吞取消后晚归只写 `late_observed`，主status/body保持null并标记超时。客户端准备和关闭不再计为HTTP答复时长，也不会另给第二份预算。即时成功、无EOF响应体、吞取消后晚归三项MockTransport自检与上述分支一致，接受修订。
- F-02冻结前置与F-03采样门禁仍保留。本次仅静态读回新增代码/调用位置，并读取主任务v3日志四行通过结果，未自行运行自检、测试或服务；没有把这些记录称为已完成实机证明。

独立重算并核对登记：控制器SHA256 `3ad0a6e6d65e27fd0d1065593f46ef9c5c2a9a79153571daa35cbe00e3f9bc41`；controller-registration SHA256 `6adf10b2e882694d1814f2c28614739e95bf7f510b087f725c9b2ece614910d9`；controller-self-test-v3.log SHA256 `5852cc1b4efd4834c72536b82d900d5a1694df63143d6abc7cf0b4c7654577cb`。当前源文件与v3日志均匹配登记；实际执行仍先核验全部登记来源及冻结副本。
