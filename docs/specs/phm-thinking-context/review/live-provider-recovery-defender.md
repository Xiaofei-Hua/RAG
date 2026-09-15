# Live Provider Recovery Defender Review

**Review date**: 2026-09-15  
**Code version**: `81b662b3486fd881369d9172349aa015ad7b70dc`  
**Scope**: `live-p0-control/cases/canonical/seed-01-history-4096` 的原始执行、`provider-path-recovery.json`及派生结果。独立只读核验SHA、原始SSE、会话和业务回执；从已核对HEAD源码提取纯函数重算，没有导入或启动服务、推理、测试运行器，没有修改评测代码或原始结果。独立核验完成后读取critic报告，无新增需裁决的C/H finding。只写本文件。

## Verdict

**可以使用明确标记的派生恢复结果；无需仅为此次记录路径错配复测。新增 Critical/High 为0。** 恢复的是同一次已完成执行的测量证据，不是修改模型答案、阈值或生成新成功样本。原 `measurement_unverified / score=null` 文件必须继续保留，该case在质量分母中只计一次，同时披露原测量故障及恢复来源。

恢复后score=1、full_system_verified=true、最大实际输入13256均可从原始证据复核。safe_to_continue=true只描述该案原结束边界；它不能代替后续案的当前服务、进程、路由和资源检查。本报告不审定之后的8K/16K、P2或整体留出结果。

## Five Step Decision

1. **Fact**：原 `recorder-launch.json` 的argv明确输出到 `recorder/`；`runner.py:517–531` 读取 `provider/*/record.json`。当前相对链接 `provider -> recorder` 确实解析到原目录，原result记录provider_requests=0。该路径缺口是真实原因，不是用评分失败臆测日志故障。
2. **Reachability**：记录器已经完成12个上游请求，但原runner未读取它们。原live_chain只缺provider_completed、usage_verified，随后 `enforce_measurement_gate:44–76` 将score/full/safe清为不可验证。因此“业务已完成、评分为null”与现有控制流吻合。
3. **Cost and impact**：修正读取别名、保留原件并按相同源码重算，比重复推理更小；重复推理会产生新的生成、状态及时间条件，不能修复原请求的归档关系。本案原始测量已经齐全，复测不是证明旧案的必要步骤。
4. **Scope**：变化限于冷路径取证位置和派生汇总。原请求、回答、工具、原始oracle、语料、资源阈值、三轮各180秒的deadline与评分代码均保留；不涉及生产策略或更换模型配置。
5. **Equivalent recovery**：用同次原始记录重建门禁前状态，再执行原summarize、live-chain和measurement gate，全部字段与recovered结果一致。这是有充分来源的等价恢复；不能仅因创建了符号链接便直接把safe、score设为通过。本案通过以下独立证据满足这一条件。

## Identity and Raw Evidence

恢复登记的41项SHA全部匹配：原result、12组record/request/response共36文件，以及session、GPU样本、报告和truth。12条record内部的请求/响应SHA、字节长度与实际文件也逐项一致；不存在同一session未纳入的额外provider记录，后来其他session不纳入恢复输入。

| File | SHA-256 |
|------|---------|
| Original `result.json` | `4b443b5cb5e46e1c594f225e56b0b7c1572918364efee152d6ffc3eae6abb5e2` |
| `recovered-result.json` | `12d7539d286187b2a3a461ddd6901cac25b7851897b95b143190fba3d56b34c6` |
| `provider-path-recovery.json` | `c1b9af391b6c5a9cbbbde9f33fd7e75294477b04c2ea429d4a6637c55d4b0abd` |

12份SSE均HTTP200、正常结束且含usage；重组内容和tool_calls后一一匹配原会话的12个assistant。记录时间落在相应assistant创建/完成区间，session ID、parent user、模型/provider、workspace、token计数、文本及工具call ID/名称/参数均相符。请求统一为原P0：T=1、top_p=.95、reasoning_effort=none、max_tokens=4096。没有把原生P5的另一采样配置混入本案。

九份原corpus文件SHA及除待编辑报告外的工作区输入SHA全部未变，truth与原记录中的SHA相同。最终报告与原模型edit.newString的JSON及十个字段完全一致；实际文件仅比newString多一个末尾换行，不声称两者逐字节相同。edit参数还能回连原始SSE，不存在事后用oracle补写报告的证据。

## Safe State and Exact Recalculation

原result中的live_chain缺项恰好是两项provider证据，没有 `completed_without_quarantine`。这说明原live-chain执行时status已经completed、safe仍true；最终safe=false是随后测量门禁的结果。另独立核对：

- 三轮probe/business共六个prompt都有自己的user/parentID和completed终态，无失败、未确认abort或harness_error；每轮两prompt累计均小于180秒。
- readiness已ready、桥接safe且RAG正控有效；结束bridge health的safe仍true。原前后runtime记录相同且verified，容器ID、启动时间与重启计数未变；共享RAG前后process/config也相同。
- 192个GPU样本全部有效且采样完成，峰值14325MiB、最小余量1978MiB与原结果相同；起始RAM与GPU均满足原门槛，没有降低资源阈值。

因此本reviewer从上述原证据重建completed/safe状态，读取同次12条provider记录，再运行HEAD中原 `summarize`、`evaluate_live_chain`、`enforce_measurement_gate` 的纯函数。所得对象与recovered-result全字段一致，恰好只有登记列出的13个顶层字段改变；原result SHA再次核对未变。rounds、报告、模型身份、elapsed_s、资源记录和工具执行均没有被改写。

## Usage and History

实际provider输入范围为3389–13256 tokens，总生成942 tokens；全部usage同时能与原OpenCode消息token记录对应。原65536配置下，原函数计算的minimum_output_room为52280，是配置窗口减最大实际输入的账面值，不是本案实际填满64K的证明。

三段历史全文均确实进入原provider请求，最后一次请求仍包含三段全文；原会话无compaction或tool pruning。history_truncated=false符合原保守检测规则和原始usage，不能扩写为对任意内部截断的数学保证或全文所有事实均已掌握。

三轮probe事实分别1/1、2/2、3/3，共六个互不重复字段，且本轮目标值此前未在assistant文本中被重新回答。三份原答案均有Markdown JSON围栏，因此**严格JSON为0/3，事实为6/6、末轮3/3**。恢复保留这些结果；业务报告score=1不等于所有严格历史问答通过。

## Real Business Chain

原流与会话共同证明七次实际调用：phm_device、phm_task、phm_timeseries、phm_algorithm、rag_search、read、edit。四项PHM public回执均与对应private raw SHA及workspace绑定，调用原public投影函数重建后完全相同；16条所选上游HTTP观测均200，没有回放标记。

时序证据含本案设备/架次的sortie与mapping查询及Java/DM读回256行，峰值11.35。重算行SHA为 `74b727b8cf8f44ba6e70940f240490944ad8bc14b002a7fe69170879b64224a3`，与算法输入一致。按这些实际行重建原infer JSON请求，其SHA与proof一致；直接POST infer的结果包含256个有限输出和0–255 ID，并与proof引用的响应一致，不以旧state单独作为新推理证明。

算法前后PID/start_ticks/cwd/argv及有效源码SHA一致，source-git版本来自原源码身份。这里比较的是这些身份字段，没有宣称所有connections响应逐字不变。原模型随后真实检索current手册并编辑报告；完整链门禁重算无缺项。

full=true的范围仍是冻结的选定PHM业务链，输入是合成数据，CSV存储是DM，IoTDB是旁侧服务；任务包含明确阶段/工具指导。不能由一案恢复扩大为无辅助自主规划、全部PHM功能或新独立留出通过。

## Use and Archive

汇总应显式将该case映射到同次执行的recovered文件，并同时链接原null和恢复登记；不把两份结果算成两案，也不把原测量故障隐藏成从未发生。归档须保留实际recorder目标目录、相对provider链接、六轮消息、public/private业务证据及其引用，而不能只提供派生分数或孤立符号链接。

当前没有需要复测才能填补的原始证据缺口。若以后发现SHA、session归属或原终态不一致，应撤回相应派生结论并保留原null；不能用新的成功执行替换旧记录。本次独立结论与critic最终审查一致，无新增C/H或范围外问题转单。
