# Critic Report — Final Holdout Design

**Review object**: `final-holdout.md`及`final-holdout-v1/selection.json`；仅补读现有focused执行/选择函数、联合门槛及选择所引用的摘要。

**Review date**: 2026-09-15。

## Summary

- Critical: 0；High: 2（F-05/F-06，已在当前设计采用等价替代）；剩余设计C/H: 0。
- **设计准入通过，可推进临时控制器实现及原生45案。** 实机派发前须验证下面已接受的控制器门禁；本结论不是未完成控制器的实施验收，也不批准尚未登记具体操作的PHM九案启动。
- 未运行模型、服务或测试；没有改代码、评分或原始证据。未展开历史结果重新审计。

## Selection and Denominators

选择文件SHA256为`e7fe2d247e62018e5a79502aedadc39a4abf95fbe593aeae404db6ae730a2325`，与文档一致；其引用的四份摘要SHA均匹配。P12的既有15案摘要为strict 9/15、工具6/6、QA3/9。与P11相比预算耗尽减少并不等于通用能力已达标；文档明确保留这种低于门槛的事实，允许留出失败，不据此放宽标准。

当前P12实现对应Thinking开启、temperature 0.7、top_p 0.8、top_k 20、每生成8192、总窗口65536；政策是明确单/复数引用和工具阶段规则的既有版本。旧0.24上的presence_penalty1.5只称请求参数，未冒称已生效。不得为新题另改提示或输出修复，也不得将原生模拟工具成绩转述为OpenCode/真实PHM成绩。

原生分母固定为3个seed×3个长度×5题型=45案，其中18工具案、27 QA案；同一基础场景跨长度配对，共15个基础场景，不能表述为45个独立场景。`thinking_native_acceptance`实施的是完整45案strict≥41且18工具案全部通过，工具协议另须为真；缺案、未知或unsafe不能通过。每生成8192不等于增加整案180秒，最多六次生成，完整messages/tools输入预算仍为57344。

登记中fresh seeds 4101/4202/4303与所列exposed集合不相交。本评审没有进行全历史暴露审计，也不将“数字不同”当成内容从未泄漏的证明。新题开始执行后即已暴露；固定提示、事实/oracle、评分、长度及选择不可依据其输出调整再宣称同一留出。真值只供评分与模拟工具自身按阶段取数，不能额外送入模型。生成输入应在首个模型请求前冻结。

## Findings

### F-05 — Preserve the daemon when native generation is not terminal

`issue (blocking, must-fix)`；主任务同步识别、critic静态核实，修订设计已采用替代。

- **id**: F-05（续本feature既有F-01–04）。
- **severity**: High；critic §2的未知终态/清理边界未闭合。此处为冷路径控制问题，不是生产热路径改动。
- **location**: `scripts/model_capacity/focused_eval.py`的`run`末尾`finally`卸载分支，以及初版`final-holdout.md`沿用执行器的叙述。
- **symptom**: `execute_case`返回timeout/unavailable及`safe_to_continue=False`后，`run`会停止调度但仍进入`finally`；只要alias/digest匹配，就会尝试keep_alive=0卸载，即使此前流没有明确终态。
- **impact**: 与本轮“未知终态保留服务、不取消不明请求”的约束不一致；清理状态不能作为案件成功或后台自然结束的证明。
- **root_cause**: `run`的清理条件未包含原请求终态；外层等待子进程退出不能阻止该内部清理动作。
- **recommendation**: 当前设计明确不调用`run`入口，临时冷控制器直接调用既有`execute_case`，通过`load_check`逐生成验证自有daemon/runner；unsafe立即保存剩余清单并保留服务。只有评测与全部原始流终态明确后，才卸载并观察空态，再停止当前身份匹配的自有daemon。
- **verification**: 控制器密封负控应使case返回unsafe或保留缺done流，断言没有后续dispatch/unload/stop；已知output_limit/错误答案可保留模型0分，但必须有已知流终态。完整终态正控才可进入归属核验后的清理。
- **status**: accepted-by-defender（设计等价替代已读回；控制器实施与实机证据待验证，不标closed）。

### F-06 — The selection helper does not enforce the exact frozen cohort

`issue (blocking, must-fix)`；修订设计已采纳。

- **id**: F-06。
- **severity**: High；critic §2的冻结/分母失效边界。单纯调用现有辅助函数不足以锁定这次45案。
- **location**: `focused_eval.selection_evidence`只检查phase、profile及与exposed的交集；切换到直接`execute_case`后，也不会自动执行`run`原有的协议SHA前置检查。
- **symptom**: 使用另一个未暴露seed或不同长度仍可能通过selection_evidence；若冷控制器仅依赖该返回值，实际执行清单或配置可能偏离已登记选择。
- **impact**: 留出分母、候选参数或题目可变，结果无法按固定45/18门槛解释。
- **root_cause**: “未列入暴露集合”与“正好属于已冻结清单”是不同条件；直接调用case执行函数也不包含run级冻结校验。
- **recommendation**: 当前文档已要求首个load前校验45个唯一schedule恰为4101/4202/4303×4096/8192/16384×五题型，含18工具案；同时验证selection、源码、每case、tokenizer、policy/tools及backend/model/profile/options/thinking，而不是只检查任意未暴露seed。
- **verification**: 冻结后改一个未暴露seed、长度、重复/遗漏一个ID，或改一项policy/options/source SHA，均须在加载/请求之前被拒绝。正控应保留prepare轮转顺序与完整45/18清单。该门禁可以在临时控制器实现，无需改原评分器。
- **status**: accepted-by-defender（设计已明确完整门禁；实现负控及当前45案冻结核验仍待主任务提交）。

## Execution and Scope Conditions

- 自有旧0.24 daemon使用loopback11435、独立可读缓存；原系统daemon不改。启动前系统ps空且计划端口无监听，记录二进制、环境及boot/PID/start/cwd/argv。旧0.24不能借用0.34的llama-server日志门禁，应使用本次实际旧daemon/runner身份核验。
- 主任务已说明私有缓存alias manifest与旧系统存储清单不同。正式load前须比较实际`/api/show`模板与旧P12模板字节、参数JSON语义及同一权重SHA，记录存储差异；同alias名称或只同权重都不足以保证请求渲染等价。本设计审查不提前宣称该现场等价检查已通过。
- 旧0.24的ps分配信息不能被称为全部物理显存驻留证明；本轮以独占场景、实际采样与声明的配置限制解释资源结果。未知、不完整或未执行保留null及固定分母，不为完成45案而自动复测已评分案。
- PHM候选是独立服务组合：OpenCode P2/high/8192，RAG none/T0/4096及显式ollama方言；P12政策不注入PHM，不增加自动路由。该组合还未整体实测，原生结果不能代替其验收。
- 后续PHM仍须新seed41/52/63×三历史目标，联合report≥8/9、真实链9/9、末轮事实≥25/27及共享余量要求，严格JSON单列。具体新入库、进程归属、真实算法新执行与终态操作在该阶段另行登记；此时仅冻结候选，不启动该组。

`praise (non-blocking)`：选择预先承认P12探索表现尚不达标，并将原生与真实PHM配置及门槛分别冻结；本次可以得到明确失败边界，不需要预设成功或更换通过定义。

当前修订已经覆盖F-05/F-06的设计缺口。本critic完成有界设计准入，接下来只需对临时控制器门禁作实施核验，无需扩大历史审计或重新运行已通过的生产测试矩阵。
