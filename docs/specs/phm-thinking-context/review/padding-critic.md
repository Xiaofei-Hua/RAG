# Critic Report — Padding Ablation

**Review target**: `docs/specs/phm-thinking-context/padding-design.md` v1，REQ-002/REQ-003的有界追加设计。
**Review mode**: 独立冷路径设计及测试契约审查；不重复主设计，不涉及生产热路径、权限或故障诊断算法。
**Review date**: 2026-09-14。
**Method**: 只读核对补充设计与现有 `focused_cases.create_case`、`focused_eval.prepare/input_budget` 的字段和分词契约。未读取运行中P7的结果，未运行测试、模型、GPU、服务、构建或下载；仅写本报告。

## Summary

- Critical: 0。
- High: 0。
- 新增阻断finding: 0。
- **Admission**: 可以实施此独立语料变换。下列核验项是设计既有精确配对约束的落地要求；正式派发前须全部满足，不能把设计准入当成已经完成真实tokenizer验证。

## Token Length and Position Contract

**praise (non-blocking)**: 设计选择保留三个任务相关说明行、完整问题和私有真值，仅替换背景；用实际tokenizer精确校准且失败即拒绝，未以宽松误差或删样本维持“配对”。单独模块在推理前完成转换，也避免运行器按结果动态改变输入。

1. 位置的精确定义应落实为 `len(tokenizer.encode(content[:marker_start], add_special_tokens=False).ids)`。现有 `evidence_positions` 是该值除以正文token数的浮点比例，不能用浮点乘法、四舍五入或字符偏移反推原整数目标；从原content及三个唯一marker重新计算。
2. 保留每个marker完整行的原字节和顺序，并明确使用同样的换行分隔；题尾必须是唯一的`\n任务：`及原完整question。异常、重复、错序或非工具题拒绝，而不是猜测哪个相似行是目标。不能通过重建expected、从tool_plan拼写问题或额外解释正确工具来修复异常源数据。
3. 校准每个前缀后，还须对**最终完整文本**重新核对三个前缀整数、完整正文token数、原始问题和marker字节。BPE不是字符数线性计数，不能仅断言重复次数或局部拼接长度；±4搜索只是有界实现策略，找不到精确值即失败。
4. 正文等长与三个前缀等长是本实验定义的文本控制，不等于供应端完整chat模板后的每个token ID或实际prompt usage必然相同。完整请求继续由原 `input_budget` 检查，实际usage单列；不得由正文等长推导缓存、吞吐或完整请求耗时等价。
5. 全部18案对使用实际Qwen tokenizer生成和校验成功后，四个条件的manifest才可共同冻结并开始首案。某案无法校准时保留生成失败说明，整批保持未派发；不能删掉该案继续宣称18案配对。若需要换填充算法，应先另行冻结修订，不能在已见该消融质量结果后调整。

## Source Manifest and Pair Identity

- 源focused corpus本来包含五类题；完整性检查应明确针对声明的3个seed×3长度×2工具题这个18项集合，不能要求源45项全是工具，也不能因一个工具项缺失而把QA当替补。对于选定项，manifest的ID、文件SHA及case内部ID/seed/target_tokens/kind必须一致；拒绝重复ID、缺项、错误组合或冒用另一case文件。
- 原背景case逐字复制，中性case仅修改设计列出的字段和variant ID；父文件SHA、`base_scenario_sha256`、expected、tool_plan及oracle_canary必须保持对应。不能重新调用随机生成器得到“相同seed”后假定字节相同。
- 四个条件以共同的父case SHA配对：原背景P5/P7应相同，中性P5/P7的content也应相同，仅各自继承的Thinking协议不同。profile/options/policy原文及SHA、工具schema和tokenizer协议都需保留，不能由父profile名称推断它们相同。
- 派生manifest保存父manifest精确字节SHA、转换源码SHA及副本、逐case父SHA和绝对位置计数。创建全新目录并拒绝覆盖；生成失败的目录不能被误当作已完成manifest。现有run继续核对协议和case哈希，不因ablation元数据放宽。
- 本轮输入是Phase A已暴露的探索数据，输出同样属于探索。继承selection字段不能使改变背景的已暴露seed重新成为未见留出；不对当前流程增加其他数据来源或自动转换holdout的承诺。

## Truth Isolation and Statistical Boundary

工具题的三个`归档说明`行不含未来实时值；答案和依赖DTO仍只由对应合法调用返回。复制私有expected/tool_plan用于原grader不构成向模型披露，但转换过程不得把它们、oracle_canary或正确来源ID拼入新content；测试应对实际execute_case生成的request断言隔离，不能只检查转换函数返回值。

本设计不强制tool_choice、不修改工具schema、不改最终JSON要求。错工具、同批猜后一步、错误参数、重复或漏调用即使后来答案正确，也仍沿用原协议失分。中性文本生成失败是准备阶段失败，不能计为模型0分；实际运行缺usage、资源或归属证明仍null并停止，固定计划分母不缩减。

72次观察来自6个基础工具场景×3长度×2种背景×2种Thinking条件，并非72个独立场景。原背景重新执行且不择优，支持本轮2×2比较；原背景换成重复ASCII同时改变词汇、语言分布、语义密度和重复性，不能把差异归因于单一抽象“干扰强度”，也不能据此断言自然长文总体或真实PHM部署会改善。设计已保留这些限制，没有新增因果夸大问题。

## Required Verification Before Dispatch

按照已有红→绿计划，永久unit至少覆盖：真实整数前缀重算、最终正文精确等长、marker/question/private字段不变、无法校准时拒绝、所选源SHA/tokenizer不匹配、缺项/重复/身份字段错配、原背景字节不变。确定性小tokenizer用于可控负例，实际Qwen tokenizer对全部18对执行独立计数验证；两者不能互相替代。

进程内E2E复用密封client和ScriptedBackend，执行中性tool_chain的实际runner路径，核对未来来源仅在合法工具回包后进入后续请求、Thinking历史保留、完整依赖事件和漏调用0分；不需要调用真实服务。四个冻结manifest、配对检查及变换源码副本都应在该消融首个模型请求前存在。当前P7运行期间不执行这些测试，也不修改正在运行的runner或grader。

**Final verdict**: 本变换没有新增C/H设计阻断，可进入有界实现；实际token校准成功、密封红绿和四条件完整冻结仍是执行前条件。若其中任何条件未满足，应停止该消融准备并报告，不修改既有Phase A原始记录。
