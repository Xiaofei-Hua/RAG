# Critic Report — Grounding Contract Only

**对象**：requirements/design/tasks、validation/protocol-v1.json、fixed-inputs-v1.json、scope-review，以及当前 LLMJudge/group_result 路径。  
**模式/日期**：独立轻量 critic；冷路径诊断 / 2026-11-06。

## Summary

Critical 0；High 0；Medium 0；Low 0。**可进入最小冷启动器实现与既定 16 逻辑槽冻结，无新增设计阻断。** 未运行模型或测试，未读本轮 defender，未改业务代码、提示、协议或默认。

## Findings

无。

## Evidence

- **praise (non-blocking)**：两条 legacy 的 claim/context 及归档 source_payload 与 mixed r1 isolated 第 5/7 条原始 HTTP 逐字一致；零值错句/对句与既有固定材料的对应 claim/context 一致。没有移除不利原文、添加来源包装或把人工标签送入模型。
- **praise (non-blocking)**：K0/K1/K1/K0、每场四个独立单声明 group，构成 16 逻辑槽。`group_result(..., 1)` 对每组只调用一次 `aentail_many([claim], context)`，当前源码的单项分支委托 `aentail`，不走 batch prompt，也没有额外两条并发。各场新进程/cache、每组原 180 秒预算，既有原生零输出预载不承担题目预热。
- **praise (non-blocking)**：当前 single 开关确实仅选择现行 entail_single 与 supported/rationale schema；同一契约因素包含指令与格式约束，不能把效果单独归因任一部分。K0 保留旧 entail 前缀、未展开占位符和末尾格式；不因旧基线有冲突而改写它。
- no-think、两种 budget compat、batch/source/mapping/headings 均关闭，B1 与原模型/4096 上下文/60 秒 SDK 超时/1 次重试保留。当前旧 wire 的 max_completion_tokens=4096 不是已兑现的输出上限；5918 completion 实录明确反驳硬上限说法。新 runner 必须复用 group_result 而非原 batch worker 的强制 all-on 断言；设计已准确列出这个边界。
- 原 P1/批量对照绑定 none/compat 等因素，不能直接否决本次 thinking+legacy 的纯契约诊断。另一方面，旧失败与零值误判仍保留，合法 JSON 不能代替错误关系的 false、正确关系的 true。

## Interpretation and Execution Limits

引导语 expected=null 是“无强制真假标签”，不等于期待模型输出 None，也不应被算成错误事实负例。它仍用于观察空答是否恢复、格式与理由是否正确；理由不能把“声明没有具体属性”扭成“资料没有该对象信息”。两个零值标签来自 0ms=0s 的直接数学关系；正确对句虽逐字取自旧模型理由，其旧 supported 值并未验证这个新独立声明，材料对此标识诚实。

**thought (non-blocking)**：9h 正例的数值/8W 条件明确受支持，但 bare context 没有文件名映射。若候选仅因引用文件名不可核对而判不支持，应单列为契约与旧来源边界的兼容性限制，不能写成“9h 数学算错”；不得临时补来源或强行放行；整句标签的事前修正见下。

16 是逻辑预算，不是含重试的物理上限。固定每组保留 supported/rationale/None、实际 HTTP 尝试及完成耗时；SDK 重试属于成本，不能追加实验级补跑。环境失效保留已观测与未执行 None 并停止。比较不得丢弃 K0 超时/空答来制造成功子集提速，也不能把未知时间补 0。

候选三项硬事实双轮正确且可用、理由无新增实质失真，并有恢复可用性或耗时改善，足以支持另冻的有限新题/API验证；不足以直接部署或宣称所有核验/生成问题闭合。若失败，本因素保持 off 并收束，不绑定否决已独立交付 CONTROL 或后续引擎实验。现有最小工具红绿范围适当，不增加全 QA 完美门槛或新矩阵。

## Pre-freeze Label Correction

在尚未任何真实 K0/K1 调用前，**认可 legacy_fact 的 whole expected 改为 manual-only，并单列 factual_component(8 W, 9 h)=true**。原 claim 含文件名引用，bare context 未提供该映射；对整句强设 true 会把合理的来源保守拒绝误判为质量退步。此修正区分已支持的数值事实与不可核对的来源，而非放松事实阈值。因缺映射拒绝应记 caller 证据边界；理由若否定已给 8 W/9 h，或无据声称映射已经提供，仍须记实质错误。两个零值整句保持 false/true 硬标签，intro 仍 manual-only；原文本、context、payload、顺序及 16 槽不动。该事前意见取代上文原“三项整句硬事实”措辞，后续应按两项整句硬标签加 factual component 分层裁决，且不授予当前开关默认资格。仅补评审，材料/协议由主线程冻结前修订。
