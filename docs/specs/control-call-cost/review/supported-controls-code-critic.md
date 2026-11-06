# U5 Supported Controls Code Critic

**Date**: 2026-11-06  
**Scope**: 当前 diff 的 `comparison_selection.py` 抽取、GradeSkill、GenerateSkill、FLAGS，以及新增单元与 JSON/SSE API 场景。独立只读复核；只写本 ignored 报告，未改 tracked 文件/HEAD，未运行模型、测试或业务函数，未读取新留出题。

## Decision

历史发现 **High 1，Critical/Medium/Low 0**；F-SCC-01 已完成最小修复并通过直接红绿验证，当前未修复的实质阻断为0。状态为 verified-by-test，待修复 commit 填入后正式闭环。其余共同核验/发布、相关性和None边界符合已审 REQ-009–011。不能据此翻判 U4 的4个Thinking失败或提前启用默认。

## Code Evidence

- `core/retrieval/comparison_selection.py:68` 的 `comparison_is_supported` 原样保留完整问题范围、原集合 metadata 版本冲突保护、全部分数已知、每对象>=.35完整witness。未知/异常返回 False 仅表示快捷判据不可用。selection 仍先校验当前plan，之后保留原名称/依赖规则；抽取没有放宽实际删文边界。
- `agent/skills/grade/skill.py` 两入口均在既有终态/精确纠错后调用同一快捷判据。要求 accept、字面 should_generate=True/degraded=False、非空结构化证据；用当前HumanMessage与真实metadata复验。返回SUCCESS/路由和诊断metadata，不写state、不伪造模型分数或confidence；开关默认false。None、未知、异常仍走原grade的未知/降级路径，原weak/conflict/empty不会被新策略重新打开。
- `agent/skills/generate/skill.py:171–202` 限定原general profile/prompts、shared-generation判据、未截断/未降级且完整保留的kept（同步本地endpoint判据偏差见F-SCC-01），无实际历史注入或普通工具证据。复用原build/render，未修改数值算法/记录语法；不满足或异常返回None回原生成。预算超限继续抛给原BudgetExceeded安全终态，不作为普通模型失败吞掉。
- 同步/异步仅改变answer产生方式；后续冲突提示、原深度grounding、confidence、active预算检查、原AIMessage/shared_state结果以及mandatory输出/PII/发布均保持共同路径。没有计划成功后的提前return，也没有搬入Fast弱核验。实际kept编号用于引用；无推理串和未受检正文先发。
- `scripts/control_call_options.py` 仅增加两个独立映射。原遍历注册/环境映射覆盖它们，缺省仍false；对应独立开关测试已补。没有新模型/检索调用、API、持久化或请求级实例状态。

`praise (non-blocking)`：省grade与省generate是独立因素，明确缺测仍需正常生成；精确比较只在现有完整plan支持的范围直接交付，其余复杂义务回原模型。热路径收益与边界集中在已有纯函数和共同后处理链，改动范围相称。

## Finding

### F-SCC-01 — 同步计划准入使用的 endpoint 与实际 SDK 不一致

`issue (blocking, must-fix)`

- **id**: F-SCC-01
- **severity**: High；critic §2热路径边界失效。既定“仅实际本地shared-generation入口”约束在同步配置组合中未闭合，并非新增范围要求。
- **location**: `agent/skills/generate/skill.py:186,313` 对比 `938–965`；生成热路径的适用范围/关闭回原契约。
- **symptom**: 注入的 `self.llm.openai_api_base` 为本地，而 `utils.env_utils.OPENAI_BASE_URL` 为远端；当前新 helper 调 `_generation_prompt()` 会按注入本地地址批准计划。原同步 `_invoke_with_reasoning` 实际以环境地址创建 SDK，并用该地址决定 shared=False。新同步计划因此绕过了一个本应保留原生成的远端入口。
- **impact**: 开启实验开关会在未获准的同步远端入口替换模型行为；反向不一致配置也会漏掉实际本地适用机会。没有证据表明本次已冻结本地实际API配置受此影响，但边界须在交付前对齐。
- **root_cause**: 两入口共用helper时，准入复用了异步LangChain的endpoint来源，没有传入同步SDK的实际endpoint。
- **recommendation**: 为helper增加可选endpoint参数；同步调用传与 `_invoke_with_reasoning` 完全一致的 `OPENAI_BASE_URL or localhost`，异步保留其实际LangChain地址默认。无需重构SDK、扩展provider规则或增加模型实验。
- **verification**: 一条直接回归：local注入LLM + remote SDK env，开启新开关仍调用原同步生成、不得取得planned_answer；原本地支持/关闭/异步定向回归继续保持。先红后绿，critic只读收据。
- **status**: verified-by-test-test_sync_plan_uses_actual_sdk_endpoint（修复 commit 待填；尚未记正式 closed）

## Read-only Validation Receipts

| Receipt | Observed result |
|---|---|
| `red.log` | 8 failed / 21 passed；新grade快捷路由与6个同步/异步精确比较场景红 |
| `green-first.log` | 50 passed / 1既有jieba依赖warning，含原selection回归 |
| `e2e-first.log` | 116 passed / 新4场景failed；假intent使新题进入general_chat |
| `e2e-corrected.log` | 新4场景仍failed；旧fake分数metadata不足，进入原弱证据/无正文路径 |
| `e2e-green.log` | fixture对齐真实intent/概率metadata后，4 passed |
| `ruff.log` | All checks passed；3文件格式化、4文件未变 |

新增单元直接断言关闭时调用原模型、开启时避开预置错误输出、grounding仍执行、None保留及confidence_degraded；历史/工具/裁剪/profile/异常回原。新API覆盖完整比较与明确缺测各自JSON/SSE：分别0/1次generate、0grade/rewrite，仍调用grounding，raw_score=None不变，邮箱被PII处理，最终持久化答案等于实际发布答案。

E2E初始4失败属于测试入口/评分fixture修正，不冒称额外生产红证据；核心行为的真实红绿在单元日志中保留。最终完整矩阵尚由执行方进行，本报告不提前记通过，不要求无依据扩大矩阵。

## F-SCC-01 Verification Followup

已独立只读确认：helper 现接收 `endpoint=None` 并显式传给 `_generation_prompt(endpoint=endpoint)`；同步调用传入与原SDK完全相同的 `OPENAI_BASE_URL or "http://localhost:11434/v1"`，异步继续按实际注入LLM判断。原profile/证据/None及共同后处理链未因修复改变。

直接回归 `test_sync_plan_uses_actual_sdk_endpoint` 使用本地注入LLM、远端同步SDK配置：`endpoint-red.log` 为1 failed（原同步模型错误地被调用0次），修后 `endpoint-green.log` 为147 passed / 1既有warning，覆盖control、selection、generate及JSON/SSE API。原修复前 `full-matrix.log` 为2687 passed / 6 skipped / 3既有warnings，136.10秒；不把它冒称修复后全量，也无需为这处入口实参调整再重复全量。

`ruff-final.log` 的lint为All checks passed，但该收据同时报告一个generate文件需format；本报告不将那条format检查改记为通过，按既有提交流程处理即可。当前没有新增实质finding；F-SCC-01等待fix commit归档。
