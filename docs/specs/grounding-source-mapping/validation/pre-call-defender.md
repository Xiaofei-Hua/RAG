# Pre-call Defender Review — Source Mapping and Thinking QA

**Date**: 2026-10-29
**Reviewed**: nli-protocol-v1.json、thinking-qa-protocol-v1.json、临时controller/observer及相关实际调用方。与Fast共享部分参见[Fast首调用前裁决](../../grounded-numeric-comparison/validation/pre-call-defender.md)。本轮只读及写评审；没有运行模型、检索、测试或修改业务/HEAD。

## Decision

无新增Critical/High/Medium/Low finding。生产实施及已归档红绿/2453项稳定矩阵没有剩余阻断，完成最终冻结后可执行既定M0/M1。**QA36协议与控制器已准备就绪，但只有M1真实162逻辑对照达到原完整门槛并经双独立审阅，才获执行资格。** 协议准备通过不预授QA质量、默认或第3/4步资格。

## Final NLI First-call Clearance

已确认生产实施冻结于`d606e14`，所审helper/guardrail/Generate/P1/控制旗标及永久测试相对该提交无新diff。2453项稳定矩阵、Ruff及M0/M1探针2红→24绿、当前完整transport26绿均已复读；critic独立实施裁决无剩余finding。**本轮原27×两臂×三轮的162逻辑判定可以在协议/观察器归档完成后开始，预期M0 81模型、M1 69模型＋12确定性，0预热。** 无需等后续QA36或Fast504开始，也不触及新12留出；本裁决只授此既定实验。首槽后保持版本、输入、标准与顺序冻结，全部实际尝试及失败保留，deterministic不是模型JSON通过。

## Protocol and Evidence Population

已独立深比较QA协议与原thinking-qa-protocol-v2：三个完整case、19份完整语料、schedule和quality_gate均相等。必要事实/明确关系/条件/否定/分别引用/工具真实执行与完整grounding收据要求没有删减。只有本轮配置共同增加source context、恢复P1的single schema及source mapping，judge用途预算仍共同启用，Tj/TjJ仅judge none不同。协议frozen_by/revision的旧来源文字已修正，不冒称主线汇编文件由defender原始编写。

两个并发阶段依次c1、配置c4，各三轮交替Tj/TjJ→TjJ/Tj→Tj/TjJ，共12个独立进程/存储scenario、36个用户QA请求。每个scenario仍只有三个不同问题，配置c4最多三个并发请求，不能声称已测四个在途请求。各case_order与原三题顺序相同，所有输出目录身份唯一，无跨臂缓存复用。

准备仍走正常文档上传、索引及既有清理边界；每scenario一次原native16-token预热，共12次，独立计数。36是用户请求数，不是模型调用数：意图/agent/grade/generate/judge、重试及确定性来源判定按真实行为分别报告。未执行样本保留原槽且测量None；有实际失败耗时则保留，不以0填缺失。

M0/M1原27完整case已独立对照旧协议，未改claim/context/标签。候选12确定性来源判定仍在81逻辑覆盖及78事实分母，实际模型strict预计仅69；不把69/69写成81/81模型JSON通过。完整具体理由审阅包含确定性结果及所有NLI结果，不能人工补残句。达到该回归门槛与已有JSON/SSE集成证据，足以进入QA36实验；QA自身仍检验真实生成claims、kept、工具往返、完整正文与发布时延。

## Controller and Actual Call Contract

`options_for_entry`先合并common_flags与当前arm，再遍历全部FLAGS赋布尔值，未列项显式false。当前协议的所有这些值均为真正bool；没有继承宿主业务开关。mode/model/concurrency/timeout来自协议，每scenario passes=1、corpus指向完整冻结文件。runtime_environment仍在进程启动前固定本地端点、general profile、独立路径、禁dotenv与原本地模型；run_acceptance原实验分支固定T0、workflow及相同无facets/无候选漏斗等公共设置。grounding仍原batch1/并发2。

真实调用链为controller→run_acceptance.run→measure_scenario(args, root, mode, concurrency, cases, corpus)→run_one。修复后的measure_observed完整接收/转发cases/corpus；正常资料路由只上传corpus的文件内容，run_one只向API发送query、mode与新session。manual、期望来源、labels及协议不是用户输入，不经本包装器泄入模型。原生预热另由观察器保存；模型HTTP原payload/body/attempt与公开SSE正文、metadata均保留。

位置参数回归为1红→1绿，经过原measure_scenario真实预热500 mock分支；协议options回归为2红→完整transport26绿。代码与证据共同确认新common/arm配置已进入实际环境构造，没有仅检查某个未调用辅助函数。确定性metadata分流由生产实现/E2E验证，controller不在响应后添加判断或答案。

## Measurement and Limits

工具成功、LLM操作、physical attempts、原schema/预算/none字段、总声明/未知/覆盖及完整答案均须沿现有协议人工核对；关键词诊断和runner退出码不取代全文。TjJ每case/round不得语义/引用/覆盖退步，旧基线失败保留。原模型与QA观察器都不修补生产parser或缩小原声明集合。

runner旧分位数summary原样保留；Fast冻结线性插值的正式性能判定另从逐槽数据计算，不能混用旧nearest-rank。QA小样本P50/P95只作描述，不宣称本协议已验证实际四请求队列。最终冻结后所有模型实验串行、无并行测试/业务改动；审阅中间产物按主线约定只写ignored data/eval，避免改变运行中版本。默认OFF。
