# U5 Supported Controls — Code Defender

**Date:** 2026-11-06  
**Scope:** 当前 U5 的 comparison selection 抽取、GradeSkill、GenerateSkill、两个独立 flag、相关 unit/API 测试及已有日志。只读源文件；仅写本 ignored 报告。未运行模型、测试或业务函数，未读取或修改新8题包。

## Decision

原发现1项具体范围边界偏差F-SCC-01（High），现已最小修复并由直接回归验证；未修复实质发现0。状态为verified-by-test，fix commit待归档，不提前closed。其余新增实质发现0；不要求扩大解析算法、添加模型调用或增加留出门禁。

## F-SCC-01 — Sync Plan Checks a Different Endpoint

- **id:** F-SCC-01
- **severity:** High。按 critic 模板§2的边界回退未闭合，且涉及生成热路径；不是Critical，未发现数据外发或计划算术错误。
- **location:** `agent/skills/generate/skill.py:186,313,957–964`；`agent/skills/base.py:151–165`。对应REQ-011及design中实际本地shared-generation入口适用范围。
- **symptom:** 在两个Deep开关开启、默认general配置及完整受支持证据下，注入的 `llm.openai_api_base` 为本地，而同步SDK的 `utils.env_utils.OPENAI_BASE_URL` 为远端。新helper第186行按本地注入对象认为shared入口成立，产出计划、跳过同步生成；原 `_invoke_with_reasoning` 第957–964行实际会用远端endpoint，shared判定应为false并保留原生成。
- **impact:** 同步路径在承诺不接管的远端入口配置下也接管，实验范围与关闭边界不符。此处不声称确定性计划的数字因此错误；实际影响是本应回原的生成入口被替换。普通同源本地配置不受此分歧影响。
- **root_cause:** 两条入口复用helper时，未将同步SDK真实endpoint传入其已有 `_generation_prompt` 判据，默认使用了异步chain的对象地址。
- **recommendation:** 为 `_comparison_answer` 增加可选endpoint参数并传给 `_generation_prompt`；同步调用传与 `_invoke_with_reasoning` 相同的实际SDK endpoint，异步保持当前self.llm入口。无须增加通用配置审计。
- **verification:** 一条本地注入对象/远端SDK地址不一致的同步回归，断言计划不接管、原生成被调用；保留现有本地同步/异步计划及共同NLI回归即可。评审未自行执行该场景。
- **status:** verified-by-test-test_sync_plan_uses_actual_sdk_endpoint；fix commit待归档，不提前closed。以上symptom/location保留发现时的历史事实，当前修复见下文。

### Defender Adjudication

1. **事实成立：** helper读取self.llm默认endpoint；同步SDK明确读取另一配置。两处调用实参不同，不是仅命名差异。
2. **可触发：** BaseSkill构造公开接受注入llm，同步实现仍独立读取SDK全局配置；组合没有代码约束排除。
3. **成本与影响：** 一处可选实参及对应同步传参可恢复已约定边界，不值得以范围声明替代修复。
4. **属于范围：** 新DeepPlan的适用判据直接导致接管，是本次实现内容。
5. **替代方案：** 没有必要扩大到全局模型配置重构；沿实际入口传endpoint是等价最小方案。接受。

### Fix Verification

静态复核当前 `generate/skill.py:171,186`：helper接收可选endpoint并传入 `_generation_prompt`；同步第313–317行使用 `OPENAI_BASE_URL or "http://localhost:11434/v1"`，与SDK第967–968行的实际入口判据一致。异步第831行不传覆盖值，继续使用self.llm，符合两条真实入口的区别。未改变计划算法或共同NLI/发布流程。

永久回归 `test_sync_plan_uses_actual_sdk_endpoint` 明确设置远端SDK地址、本地注入对象，断言原同步生成调用一次且交付其正文。只读 `endpoint-red.log` 确认旧实现为1 failed（原模型调用0次），`endpoint-green.log` 确认相关unit/selection/control/API共147 passed、1条既有warning。这是直接覆盖本发现的红绿证据；没有为此新增模型或大范围验证。

## Remaining Implementation Review

`comparison_is_supported`保留原全题语法、原集合metadata版本冲突、既有真实分数resolver及两对象属性witness；False仅表示未建立快捷判据。selection仍先要求原plan一致，再保留目标对象记录及跨源引用回退，未改变原筛选范围或把None当0。

GradeSkill同步/异步均在终态及批准纠错分支之后判定；accept、`should_generate is True`、`degraded is False`与非空结构化证据条件齐全。使用当前HumanMessage和实际evidence转换，异常回原grade。输出仅正常generate路由与诊断metadata，不写共享状态、不伪造模型分数或confidence。

DeepPlan除F-SCC-01外符合设计：默认独立false，默认profile/prompt、未裁剪/降级、无注入历史/普通工具证据、原正文完整等条件保守回原；实际prepared编号交给原build/render，没有修改解析算法。BudgetExceeded继续传给原预算处理。同步仅替换 `(answer, reasoning)`，异步仅替换answer来源，随后共用conflict notice、NLI、confidence、最终预算检查、状态写回和harness发布；没有提前return或流出未经检查的计划正文。

两个新FLAGS映射分别控制grade与DeepPlan，未绑定selection或改变默认值。现有独立开关测试已追加两项。没有新增模型/检索调用或请求持久状态；收益仍需真实U5测量，不由静态复核推定。

## Observed Validation Evidence

只读日志：unit red为8 failed/21 passed；green-first为50 passed、1条既有jieba/pkg_resources warning。API初次为4 failed/116 passed，修正fixture后e2e-green为4 passed/80 deselected；原失败日志保留。Ruff已通过。修复F-SCC-01之前的完整矩阵为2687 passed/6 skipped/3 warnings；修复后按范围定向147 passed，不把前者误标为修后全量。

新unit直接用已暴露开发输入证明明确缺测可跳过原no模型，额外义务/未知/降级/无receipt/异常回原，weak/conflict/empty终态不重开；计划开关覆盖三个已复现错误、同步/异步以及原NLI None仍降级。API四场景走实际harness、JSON/SSE及既有生成后检查，分别证明缺测保留一次生成、完整计划零生成、二者零grade/rewrite，并保留实际judge调用、None、PII脱敏和最终持久化。其测试替身不冒充真实模型质量通过。

本次未依据新留出内容调整任何代码或测试。U4失败记录保留；F-SCC-01已通过直接修复验证，可完成fix commit归档并以新冻结候选实测决定资格，不提前认定真实质量或默认资格。
