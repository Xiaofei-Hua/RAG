# Implementation Critic — Grounding Batch Contract

## Decision

**代码评审通过，Critical / High / Medium / Low findings 均为 0。** 当前实现符合已批准的最小修复范围。以下冷路径标签异议独立记录，不阻挡代码修复，也不新增应用验收门槛。

审查当前 judge、环境示例、unit/golden/client JSON/SSE 改动及指定输入材料；未读取 defender，未运行模型或测试，未修改产品或原始输入。

## Implementation Evidence

- `agent/eval/judge.py:684` 的新分支从 entail_single 取规则，非空/format/残留占位符失败返回None；列表示例与schema均为id/supported/rationale，冲突的entailed及未填占位符被移除。off分支原有文本由legacy_prompt字节golden保留。
- 构造时固定本地flag，默认false；2–4项使用局部response_format绑定，1项仍委托原single，超界保留原None行为。不修改共享LLM、none、token预算或其他指标绑定。
- 位置解析延续整数ID与严格bool；重复ID污染对应位置为None，非法/缺失项不压缩数组。新路径只增加字符串理由提取及缺失理由None，旧路径理由仍为空字符串。
- sync/async每批只调用原_ask/_aask一次，无逐项补救。原SDK重试策略保持；这不等于承诺异常时只有一个物理HTTP。取消仍经原异步调用传播，没有新增捕获取消分支。
- 既有16上限、完整total/unknown、两路在途与取消归属未改。新client用例经过真实judge/guardrail/manager，覆盖JSON与SSE、完整和缺失ID，核一次judge操作、coverage/degraded及持久化已发布正文。
- E2E最初的字面反斜杠换行分隔符属于测试夹具问题；当前 `tests/e2e/test_answer_publication_api.py:1054` 已使用真实换行。不得把该4项失败描述成产品红。执行方报告单元90pass、修正后4项E2E通过；此前174pass+4夹具失败记录保留。后续全矩阵及针对性复验见下方补充记录，原失败不改写为通过。

## Cold Input Labels — Separate Objection

### L-01 — Mixed factual clause should not be treated as a pure manual-only fragment

- **id**: L-01
- **severity**: Medium，冷路径标签定义异议；不涉及代码准入，不升级为热路径finding。
- **location**: `data/eval/readiness-integration-20261106/judge-batch-input-review.json`，`legacy_ih2_06_c13`；对应Markdown第13条。
- **symptom**: 完整句“由于电池续航时长与负载功率直接相关……因此无法据此判断在相同负载下的性能优劣”目前标manual-only；它包含独立因果断言，并非纯标题或缺主语断片。
- **impact**: 若把模型对此整句给true排除在事实审阅之外，会漏记“资料未支持完整声明”的行为。该异议不意味着整份回答应判错，也不要求其他纯结构片段全部取得某一布尔值。
- **root_cause**: 前半依据不足与后半范围限制成立被合并成“整句无强标签”，混淆了声明完整支持与部分内容正确。
- **recommendation**: 首调用前标注冻结时，建议将此句的NLI expected设为false，并明确理由：“资料支持两种已测负载与缺少其他负载记录，能支持无法推定同负载排序；但未给出前置因果关系，不能完整支持整句。”保留原句/context，不删前半、不把该常识说成物理错误，不改变QA评分规则。
- **verification**: 当前context仅给出8W/9h、5W/600min以及其他负载数据未提供；已有entail_single要求完整支持且不得用外部知识补足，人工boolean边界也只准许资料事实与直接单位算术。
- **status**: accepted — 主 Agent 已确认双方接受该异议，将在首调用前冻结 expected=false，原句/context 不改；本评审未修改输入，也未将“已裁决”冒称“已执行”。

其余关键标签无异议：0毫秒/0秒错误关系为false，相反正确关系为true；后者来自原rationale，不能冒称之前已独立受判。两条C3事实、600分钟=10小时的直接换算、负载不同及未提供其他负载记录均有依据。纯引导/标题/独立“不能”及缺来源映射的残片保持manual-only，不等于要求运行结果为None，也不能计作false/0。引用片段仍原样发送，理由和实际警示影响另行保留。

目前20条、B1每轮20/B4每轮7是材料计数；没有执行证据。最终两轮顺序、物理重试及未执行/未知处理仍应按既定protocol冻结，不把标签审阅当成真实通过。


## Targeted Recheck — Test Environment Isolation

当前新增改动仅为 `tests/unit/test_control_call_policy.py:123,179` 各设置一次 `CONTROL_LLM_NO_THINK_ENABLED=false`，分别固定“token兼容独立于CONTROL”和“策略关闭时原对象不变”的场景前提。后者仍在随后显式打开CONTROL验证非本地端点；原断言均保留。该修复隔离本机已授权的CONTROL=true默认，不修改产品策略或本地默认。复核后代码finding仍为0。

执行方报告的验证记录按原状态保留：

- 全矩阵：**2717 passed / 2 failed / 6 skipped / 3 个已知 warnings**。两处失败来自上述测试未显式关闭CONTROL，不能抹去或称作全量首次通过。
- 修改两行后，以启动环境 **CONTROL_LLM_NO_THINK_ENABLED=true** 复验整个 `test_control_call_policy.py`：**43 passed，2.17秒**。它覆盖了实际触发环境及原关闭场景断言。
- 本 reviewer 仅读取diff和对应断言，未重跑测试；没有产品改动引出的新增未解决问题，不追加全矩阵重跑。
