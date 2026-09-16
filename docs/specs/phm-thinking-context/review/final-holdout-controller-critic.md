# Critic Report — Final Native Holdout Controller

**Review object**: `tests/integration/_phm_final_native.py`、本轮执行/源码登记、冻结语料与`controller-self-test-v2.log`。

**Review date**: 2026-09-15。

## Initial Disposition

- Critical: 0；High: 1（F-05的流终态证据实施边界，已通知主任务）；其余指定门禁未发现新增C/H。
- 初审控制器及冻结副本SHA为`c61da730bf8c20f372e54e6be9655dc2b3a8b7b4d70942d0ce296504ae156ed1`。当前执行登记SHA为`6825d298007aa593e131c3b28be16fa9863c1c5e6b2d2fd8ac2e64ab72191b62`，其中10份引用文件均匹配；登记已保留前版。
- 45份case SHA全部匹配、ID唯一、manifest为holdout/P12。八个schedule/protocol负控与owner正控/四个替换负控的日志已读回；它们没有覆盖下述缺流和unsafe的调度分支。
- 本critic仅静态读取、JSON与SHA计算，未运行自测、模型、服务或下载。只写本报告。

## Finding

### F-05 — Missing raw streams must not pass the terminal gate

`issue (blocking, must-fix)`；续设计F-05的未知终态保留要求。

- **id**: F-05。
- **severity**: High；critic §2的证据缺失边界。常规流文件存在时正确，但文件丢失可使“全部原始流有终态”检查失效。
- **location**: 初审控制器第283–285行，safe结果后仅遍历现存`stream-*.ndjson`。
- **symptom**: 一案返回safe且有生成steps，但目录里少一份流文件，或全部流文件缺失；glob只返回剩余文件/空集合，缺失流从不进入`terminal_stream`，因此可继续下一案并最终卸载。
- **impact**: 原始生成证据不完整却被当成完整终态，违反已接受的保留服务、不凭缺失证据推进的合同。此处未声称实际留出已经发生丢文件或错误清理。
- **root_cause**: 遍历已有文件只能校验它们自身，不能证明所有预期生成的流都存在。
- **recommendation**: 使用case结果中非空steps确定预期编号集合，要求实际流文件集合恰为`0..len(steps)-1`，再逐条校验末记录`done=True`；unsafe、缺流或非终态均停止，原score不改，保留daemon和剩余清单。
- **verification**: 密封控制覆盖unsafe、缺一份/全部流、无steps、末done=False及完整多步终态正控，确认拒绝点位于下一次dispatch和卸载之前；不用运行模型或扩展生产评分逻辑。
- **status**: open（等待本轮最小修订与控制记录）。

## Verified Boundaries

- F-06的选择/冻结门禁已落实：选择SHA固定；源码与快照双校验、manifest/tokenizer/case SHA验证在daemon启动前。schedule要求固定3 seeds、3 lengths、五题型的45个唯一组合及18工具案；profile/options/thinking/policy/tools与既有P12一致。
- 本轮直接调用`focused.execute_case(profile="p12", load_check=...)`，未使用原`run`的无条件finally卸载。unsafe在正常卸载代码之前抛出，异常分支保存已处理/未执行案及daemon是否仍存活；finally只关闭客户端和日志，未隐式停止daemon或卸载模型。
- 自有daemon固定loopback11435、实际0.24版本、单并行/单模型、65536/f16等配置；原系统ps必须为空。加载前本daemon无驻留/子进程；随后绑定唯一携带冻结权重digest的runner。load_check核对boot、daemon和runner的实际PID/start/cwd/argv，并检查系统仍为空，每生成前后由原case执行器调用。
- 本机alias清单digest与旧系统不同已显式登记；加载前比较实际show模板和旧P12模板，以及五个现有数字参数的解析值，并验证权重文件SHA。所读旧参数不存在重复stop或多词值；没有把当前简单数字字典比较宣称为通用Modelfile等价解析器。
- 正常清理位于所有45案之后；卸载前再查完整load身份和模型驻留，保存卸载回应及空态观察，再验证daemon身份、SIGTERM、自有handle退出及端口关闭。未知或异常路径不得据清理结果提升模型分数。

正式45案、质量门槛及真实清理尚未执行。缺失/unsafe控制修订后可在本文件追加最终准入，不需要扩大历史审计或重跑生产全量矩阵。

## Final Revision Admission

本次仅复核终态门禁差量。修订后剩余Critical/High为0，允许在冻结登记与实机前置门禁通过后执行这45案原生留出；这不代表质量门槛已经通过，也不包含后续真实PHM九案。

- 控制器及冻结副本SHA均为`febd4e3de2fa66462f4ba9d41754314efdbe9b165f20b5f53514e595770d139a`；执行登记SHA为`913bfc4634316ba794c487d9ac729f288f21f0e3ac579d3d0ffb58189a9e91bf`，12份登记引用均匹配。旧控制器及登记保留于`before-terminal-guard`对应原件。
- 新`case_terminal_gate`要求`safe_to_continue is True`、非空steps、流文件名集合恰等于`stream-0.ndjson`至最后一步，随后逐文件要求非空且末记录`done is True`。该调用位于每案返回后、下一次派发和最终卸载之前；解析异常或证据缺失进入原有保留daemon的异常分支，不改变模型原score。
- `controller-self-test-v3.log`记录六项负控（unsafe、空steps、缺一流、全缺、末done=False、额外流）均不能到达下一派发/清理标记，完整流正控通过；原八项冻结负控、owner正控及四项替换负控继续通过。本critic只读回代码与日志，没有独立执行这些自测。
- 红日志`controller-terminal-red.log`的实际失败是新helper尚未定义导致`NameError`。它证明新增检查尚未实现，不能称为旧glob逻辑的六项行为反例已逐条运行失败；旧缺流问题的证据是上述静态控制流，修后六项行为负控的通过证据来自v3日志。
- v3日志SHA为`91c575a2fc746e76e317705303129495b765f1866653c04e97725ae962e75a6f`；红日志SHA为`33f6133c7093f10c09611cfc04d58e927ba293c6369937f9ae777a583264805d`。

F-05的本轮实施缺口已修复并完成有界验证，不再阻止执行；正式tracking的`closed`仍须关联提交与归档验证，不在此提前填写。F-06的精确45/18与冻结校验结论保持。真实加载、45案结果及实际终态清理仍待执行，本轮未运行模型、服务或测试，未修改原始记录。

## Startup Quiescence Revision

仅复核首次启动失败现场和`wait_startup_idle`差量，新增Critical/High为0，允许按原冻结选择在`native-execution-v2`重新开始。此次失败不构成模型样本或留出暴露后的重跑。

- 原`native-execution/controller-error.json`为`owned process has exited`，`completed=[]`，45个`not_executed`与冻结manifest顺序完全相同。旧目录没有warmup或case生成文件；独立daemon日志记录GPU发现helper、随后`inference compute`及GET，没有`POST /api/chat`。这些证据支持失败发生于首次推理前，不将GPU发现进程当作已执行质量测试。
- `startup-stop-before.json`的实际daemon PID 141358、start ticks、cwd、argv与登记owner一致，children和模型驻留均为空。`startup-stopped.json`记录该PID已消失、端口关闭、case请求为0。旧错误中`daemon_preserved=true`作为当时状态保留，与之后独立登记的身份清理不冲突。
- 新等待先持续核对daemon owner和严格空驻留，仅在本次新建日志出现`inference compute`且`child_pids`为空后返回。它不再尝试解析GPU发现helper的进程身份；返回后仍有原`binding`空子进程检查，warmup前新增系统daemon空驻留断言。异常仍保留现场，不进入原评分或自动卸载。
- v4日志记录GPU发现/子进程回收序列正控，以及owner改变、出现模型驻留、等待未收敛三负控阻止warmup；此前终态、冻结和owner控制保持通过。本critic只读日志与控制流，未运行自测。
- 30秒是当前轮询的观察阈值：同步HTTP调用本身未被该阈值取消，且成功分支位于超时判断前，因此不能把它表述为严格30秒墙钟硬截止。这不改变本次空驻留、子进程回收及无质量样本的准入结论。

控制器及冻结副本SHA均为`18f1aa2ce0d7377eadc2149c9de2381f4ee938c522cc90a82ef7f601bf4224bc`；登记SHA为`accbd42a6ee2d3914a3250563b42a90245a339dc4832acd63e4f44212c6df317`，13份引用全部匹配。selection、corpus、评分与原45/18门槛未变，旧控制器和登记已另存。本轮仅静态读取及小量JSON/SHA核对，只追加本报告；实际新预热及45案仍待执行。
