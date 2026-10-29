# Protocol Review

## Verdict

PASS（首调前协议静态审阅，2026-10-29）。当前 pilot-protocol-v1.json 与本 feature 的 design.md 一致；首次发现的旧 E5/252、12 次预热和 42 槽残字已在首调前修正。此结论批准诊断协议，不证明 E6/E7 真实质量、性能或正式资格。默认保持关闭，第 3/4 步不因本审阅提前推进。

Reviewer: independent /root/holdout_reviewer。本次只读协议、设计、冻结材料、相关探针代码和既有日志；模型、检索、测试调用为 0，未改协议、业务代码或 HEAD。仅写本报告。

## Dataset and Schedule

对照 grounded-numeric-comparison/validation/formal-protocol-v1.json，本协议 corpus 的 57 个文件名与完整正文逐项相等；下列 6 个 case 完整对象也均与原 42 题对应项相等，保留 query、manual、sources、原诊断 keywords 和缺信息边界：

- fresh_v1_firmware_versions
- fresh_v1_comparison_missing_attribute
- fresh_v1_implicit_missing_english
- fresh_v1_units_different_conditions
- fact
- multi_claim

这 6 题是已暴露失败/诊断与基准题，不是新留出；原 42（含原新 12）已经暴露，后续独立留出必须另行冻结。本轮没有借修改题目/原文/人工期望来使候选通过。

每轮三臂，每臂同序 6 题，三轮顺序 E5/E6/E7、E6/E7/E5、E7/E5/E6。合计 9 场景 × 6 = 54 QA，各臂 18；每场景摄入全部 57 文档、完成原 barrier，再单次原生 16-token 预热，总计 9 次。各场景独立进程/存储，c1；准备失败仍保留其 6 个原槽，None/未执行不算成功，不补跑替代。

## Frozen Baseline and Factors

E5 冻结包存在于本 validation 目录。只读核对 run_thinking_qa_probe.configure_frozen_arm：在原 configure 后安装旧 comparison owner 函数，并同时安装 core.retrieval.numeric_comparison._owned_attribute_clauses 静态导入 alias；恢复原 _ENGLISH_MAIN 和 3 个旧规则（evidence-led、numeric-comparison、comparison guidance）。没有只恢复 comparison 模块而让 numeric 偷用 E6。冻结 comparison 的其他函数 AST 与当前一致；语言函数本体 AST 未变，变化由恢复的旧 regex 隔离。旧 numeric 规则不含新“数据定界符”禁令。

E6 使用规则修复，E7 在 E6 上仅打开 compact；其余规划/控制/判定等因子经 FLAGS → options_for_entry → policy_environment 明确置 false，E5/E6 的 compact 同样为 false。三个臂保持 qwen3.5:9b、同 backport/权重、T0、reasoning_effort=none、原 max_completion_tokens=4096 legacy 字段行为、60 秒、SDK 重试 1 和客户端 240 秒，不把预算变更混入结果。

现存 data/eval/readiness-recovery-20261025/fast-record-answer-local/frozen-probe-first.log 归档了复放脚本转义问题的失败，frozen-probe-green.log 为 30 passed、1 项既有 jieba warning。结合只读测试正文，test_frozen_e5_original_actual_payloads_and_weak_cases 对 4 份历史实际 HTTP payload 作完整对象比较，并确认原版本/缺方 2 个 weak 仍不生成；另有 I1 无额外 LF 回归。本 reviewer 仅读取这些证据，未重跑。这是原设计要求的基线复放证据，不替代完整实现测试矩阵。

## Gates and Full Records

E6/E7 必须各 18/18 全文质量合格，逐题逐轮无退步：必要事实、明确比较关系、数值/单位、主体/版本/条件、缺项范围、否定/建议性质、正文引用、语言及额外声明都核对实际 kept 与原 manual。原 keywords/quality_pass 只作诊断，Sable 英语缺项不能因旧中文拒答词规则误判，也不能为了自动通过改成中文。正文引用须支持相邻声明，sources 元数据不能替代引用。

仅在 E6/E7 两臂各 18/18 全部真实完成单次生成，且 client ttft 和唯一 generate operation_span 的 end-start 均 18/18 可测之后，才比较完整 18 槽的首受检正文 P50/P95 与生成墙钟 P50/P95；四个 E7/E6 比值均须未舍入 ≤1.0，线性 (N-1)q。缺测为 None/不确定，不能以 0、成功子集或仅字数下降选型。E5 原失败、0→1 生成和实际检索调用数单列，不纳入 E6/E7 选型分母。

全部原始计划槽、失败/未执行、正文、实际 kept、请求/返回/工具与调用测量应随既有观察器归档；预热单独记录，不当 QA 成功或混入计时。当前代码静态读取可见原输入捕获加完整响应捕获，并保留 preparation failure 的 legacy_raw 与归一化 None；本次尚无新真实输出可审。最终实际 wire、完整正文与时延仍须按协议逐槽实审，自动 true 不能代替。

本 pilot 通过只允许进入原暴露 42 题的两轮 E6/E7→E7/E6，共 168 QA（各 84）。之后才可冻结独立新 12 并确认预计 54×2×2×3=648 的正式协议。正式原同轮 9F 全流程 P50/P95 ≤+10% 不变，不能以诊断 ≤1.0 的局部结论替代正式资格。

## Findings and Resolution

| ID | Severity | Location | Symptom / Impact | Cause | Recommendation | Verification | Status |
|---|---|---|---|---|---|---|---|
| FAST-P01 | High | protocol quality_gate.candidate | 首版写 E5 全部 252，导致候选对象和验收分母与 E6/E7 各 18 不一致。 | 继承旧 formal504 文字。 | 首调前明确 E6/E7 各 18，E5 旧失败单列；保持完整质量和逐项不退步门槛。 | 复读当前候选门槛、metrics 与 design 已一致，6 题原对象未改变。 | Resolved before first call |
| FAST-P02 | Medium | protocol preparation_and_warmup / generation budget / holdout | 首版写 12 预热、失败保留 42 槽及两臂，可能让记录总体与 9×6 计划冲突。 | 继承旧实验文字。 | 统一 9 次预热、每场景 6 槽、三臂，明确原 12 已暴露。 | 当前 schedule/preparation/quality 均一致；算得 54 QA + 9 原生预热。 | Resolved before first call |

当前无剩余协议阻断；首调仍须完成原定完整测试矩阵及实施独立评审。本报告没有宣告这些尚由主线汇总的前置已全部完成。
