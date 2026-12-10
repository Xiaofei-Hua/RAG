# Defender Report — Final Native Holdout Controller

**Review date**: 2026-09-15  
**Scope**: `_phm_final_native.py`、执行登记、自检记录及所调用既有接口的有限静态核对；未运行测试、模型或服务，未修改控制器、生产代码或原始语料。

## Decision

当前控制器 **Critical 0 / High 0，可按冻结登记执行原生45案**。F-05未知终态清理与F-06完整选择门禁的设计替代已落实。此为实施准入；允许结果不达标，未提前证明45案安全终态、严格41/45、工具18/18或后续PHM九案通过。

## Guard Assessment

- `run()`先核执行清单、源码与快照、selection、manifest/tokenizer及每case SHA，再进行端口/空驻留检查和daemon启动。`schedule_gate`严格核对P12、4101/4202/4303、4096/8192/16384、五题型完整笛卡尔积、45唯一ID及18工具案；options、Thinking、有效policy和tools SHA均核对。没有只接受“任意未暴露seed”。
- 模型完整权重SHA与二进制SHA在启动前验证。模型alias的存储manifest为2080…，不冒称与旧存储manifest逐字相同；实际0.24 `/api/show`须在warm前与冻结旧P12的template及parameters一致。有限读取确认旧参数为presence_penalty、temperature、top_k、top_p、num_ctx五个单值项，当前转换适用该固定对象；本审查不把它推广为通用多值Modelfile解析器。
- 自有daemon固定loopback与模型缓存，初始无子runner；warm使用原backend、保留流并核末条done和GPU采样。随后记录唯一携带权重digest的runner。`load_check`验证boot、daemon完整身份/存活、唯一runner完整身份、权重及系统daemon空驻留，作为现有execute_case每生成前后的回调，末尾显式卸载前再次调用。
- 正式案直接调用原 `execute_case`，不调用带finally卸载的run入口。原六次生成/180秒、57344输入预算、原评分及资源门禁保留。`safe_to_continue`非True立即停止；各案流末条done必须明确。只有45案全部走过这些条件后才卸载、确认ps空、核对daemon身份并停止自有daemon。
- 异常分支保存原错误、已返回案与未执行清单并抛出；finally仅关闭客户端和日志，没有卸载、kill或重启。因此未知结果不会因退出作用域被自动清理。未把等待超时或清理成功当成答题成功。

## Five-step Adjudication

**F-05**：旧run的finally行为确实与“未知保留服务”冲突，直接复用会触发；资源归属影响高且属于本轮范围。调用同一execute_case并由外层显式管理生命周期是成本小的等价替代。当前无异常/finally卸载路径，接受实施。

**F-06**：辅助selection校验不足以防止不同新seed或不完整矩阵，可能污染固定分母；完整前置核对属于实验协议必需边界。当前控制器在加载前核精确集合、唯一性及协议/来源SHA，接受实施。两项均按事实、可触发性、影响成本、范围和等价替代裁决；真实结果与提交/tracking不提前closed。

## Evidence and Pending Results

控制器SHA256独立核对为 `c61da730bf8c20f372e54e6be9655dc2b3a8b7b4d70942d0ce296504ae156ed1`。`controller-self-test-v2.log`为主任务已有记录：冻结协议正控、8个schedule/protocol负控、owner正控与4个身份替换负控；SHA256为 `500ac0c6383e98ffe4a886aaca19349bff49c1944a357ea884400d3689e1125e`，与登记一致。本defender未重跑，亦不将简单owner负控称为完整实机生命周期测试。

初始执行登记SHA256 `9cbcb007d411f7e8ef7a6df826f5c9710764888699ad2ce01fb83c85cc23b3c5`保留；当前为 `6825d298007aa593e131c3b28be16fa9863c1c5e6b2d2fd8ac2e64ab72191b62`。独立比较仅设计defender文档的SHA项变化，控制器及其他登记字段未变，属于已说明的行尾空格规范化，不是实验协议或模型结果修改。

接下来以实际model-show、warm、逐生成load记录、45案原响应/评分、采样与清理证明闭环；本次未对尚未产生的结果作通过判断，也不扩展修改其他模块。

## Final Stream Inventory Revision

差量读回接受critic对F-05的补充：原先只遍历存在的流文件，缺失文件可被空遍历跳过，属于可触发的终态证据缺口。修复成本小、影响清理安全且在本轮范围内；当前 `case_terminal_gate` 要求 `safe_to_continue is True`、非空steps、流文件集合恰为 `stream-0` 至 `stream-(len(steps)-1)`，并逐条核验末条done。调用位于下一案派发及最终卸载之前；失败进入保留daemon的异常分支。接受此最小替代，更新前述初审结论。

独立读回新增六种密封控制：unsafe、空steps、缺一流、全缺、末条done为false、额外流，以及完整流正控。已有 `controller-self-test-v3.log` 记录全部通过，本defender未重跑。`controller-terminal-red.log` 实际为helper尚未定义的NameError，不能称为原glob逻辑六种行为均已红复现；原缺口依据源码控制流成立，修后控制与run接入相互对应。

当前控制器SHA256为 `febd4e3de2fa66462f4ba9d41754314efdbe9b165f20b5f53514e595770d139a`，执行登记为 `913bfc4634316ba794c487d9ac729f288f21f0e3ac579d3d0ffb58189a9e91bf`；旧版本与登记保留。最终有界实施准入 **Critical 0 / High 0**。真实45案、实机终态及提交/tracking仍待后续证据，不提前closed。本次仅静态差量复核和读取既有日志，未运行测试、模型或服务。

## Startup Quiescence Revision

本次仅差量核验 `wait_startup_idle`、接入和已保存清理证据。首次目录的 `controller-error.json` 为 `owned process has exited`、completed为空、45案全部not_executed；没有warmup或case流文件。控制器先保留daemon，后续 `startup-stop-before.json` 中PID 141358的start_ticks/cwd/argv与原owner一致，children及models均为空；`startup-stopped.json` 记录该PID消失、端口关闭。接受此次加载前失败及独立核验后的自有资源收尾，不将它计作45次答题失败、成功或模型卸载。

新增等待持续检查daemon身份及严格空驻留，只读取子PID集合，须本次独占新日志出现 `inference compute` 且子进程为空才返回；调用在model-show、warm及正式派发之前，返回后仍重查空态和binding。启动失败继续走保留daemon的异常分支，没有新增失败时自动清理。它针对短命GPU探测子进程退出的已见启动问题，未改变selection、45题、评分或每案时限；输出改为新的 `native-execution-v2`，旧目录保留。

已有v4日志的启动转变正控、owner/resident/deadline三负控及原控制全部通过；本defender只读源码与记录，未执行测试。当前控制器SHA256 `18f1aa2ce0d7377eadc2149c9de2381f4ee938c522cc90a82ef7f601bf4224bc`，登记 `accbd42a6ee2d3914a3250563b42a90245a339dc4832acd63e4f44212c6df317`，冻结副本及v4日志哈希匹配。此差量 **Critical 0 / High 0，可按新登记执行**；实际启动成功及45案结果仍待新证据。
