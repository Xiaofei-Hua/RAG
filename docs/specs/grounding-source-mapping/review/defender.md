# Defender Review — Grounding Source Mapping

**Date**: 2026-10-29
**Target**: requirements REQ-001–005、最终design/tasks及[critic报告](critic.md)。
**Mode**: 先独立审阅当前Generate、guardrail、JudgeVerdict、证据renderer和实验原始案例，再裁决critic；本轮只读代码/数据及写评审，未运行模型、测试或改变业务与HEAD。

## Decision

Critical 0、High 0、Medium 0、Low 0。**当前设计可进入已列红绿实施与独立实施复核。** 尚不授予新162逻辑对照已通过、QA36准入、默认启用或第3/4步资格。收益假设明确：对本次kept已决定的纯来源身份关系取得完整判定，每条适用声明省一次模型请求；事实语句仍按原NLI核验。

| Finding | Severity | Decision | Evidence and revision |
|---|---|---|---|
| 无新增finding | — | 与critic独立结论一致 | 下述代码、原27案例和最终设计边界已复核；不从模型标签正确推断理由合格。 |

设计过程中的两项文字/范围澄清已落入最终稿：现有类型为`agent/eval/judge.py:73`的`JudgeVerdict`；`OutputGuardrail.validate`没有shared_state参数，故采用更小方案，保留其无assessment的原LLM路径，只有Generate/guardrail显式传入本次kept的入口适用新机制。该限制由`design.md:19`明确，不需要扩展OutputGuardrail/Manager接口。

## Independent Assessment

原P1/P3的虚构来源槽均标签正确、格式合格，却没有给出不支持的具体依据。把纯来源身份交给确定性核对是改变判定方法，不是回填模型残句或删去失败声明。它仍需覆盖原来源正负例和完整理由要求，历史失败保留。

独立核对[ALCE实际代码](https://github.com/princeton-nlp/ALCE/blob/main/eval.py#L328)后，认可其对职责划分的启发：先定位引用文档、处理编号范围，再以NLI判断事实。ALCE不能证明本项目的文件名相等规则或效果，也不构成本项目增加多次NLI、删除引用或缺信息计0的理由。最终设计准确限定了迁移范围。

`core/retrieval/evidence.py:283`按kept列表原顺序编号，并经`:268`显示转义来源；不能用去重sources、item自带编号、正文或标题重建映射。显式本次参数和无状态helper与`GenerateSkill`在`:227`/`:729`保存的generation_evidence契约相容。重复文件名仍保留各自位置；显示身份无法确定、任一来源缺失、空/未提供证据都应落入已列None回退。完整纯来源语法不会把带压力值、附加事实、额外引用等命题变成名称相等即可通过。

窄文件名范围是可接受的保守适用域：空格、引号、路径或其他表达回原LLM，不是错误判false。确定性理由只说明编号一致、不一致或超出本次范围，已能给出具体依据，无须再次生成原文件名。该依据证明引用身份，不能证明文档事实真实、权威或混合命题成立。

## Existing Contracts

| Contract | Assessment |
|---|---|
| Availability and failure | `grounding_guardrail.py:125`的contexts及`:134`的judge.available前置检查不动。即使来源行理论上能本地判断，judge不可用仍沿原None/degraded；helper未知或异常回原LLM，LLM失败仍None。 |
| Budget and denominator | `:99`先按max_claims截断成原batch；只分流batch_size=1。`:142`的_result同序聚合，total包含全部原声明、截断外仍unknown。省下调用不扩大检查预算，不把来源行移出分母。 |
| Sync/async and request state | 同步顺序、异步semaphore/gather/取消保持；证据是请求参数，不能存为实例级“当前证据”。没有新shared_state键或缓存。 |
| Reuse | Generate写完整assessment供后续输出检查复用；`output_guardrails.py:146`无assessment的旧调用保持原LLM。资格只覆盖明确持有本次kept的入口。 |
| Baseline | 两臂共同恢复冻结P1，P3附加句不成为臂间差异。OFF、无evidence及batch2/4保持原路径，关闭并重建guardrail回滚。 |
| Publication | 不拼接模型理由、不改原答案或发布动作；JSON/SSE仍完整核验后发布，原PII/权限边界保持。 |

## Experiment and Cost Accounting

独立逐条核对原27案例后，只有actual_fact_source_mapping、negative_existing_mismatched_source、negative_out_of_range_number、negative_fabricated_source符合当前纯来源语法。wrong-number混合事实等其余23条必须仍LLM。由此推导每轮M1为4确定性＋23模型，三轮12＋69；M0仍81模型，合计**162逻辑槽、无重试时150实际模型请求、0额外预热**。这只是首调用前待冻结、实施后待实测的预期，不是已取得收益。

候选逻辑覆盖仍81，事实分母仍78、intro仍3；实际模型strict分母预计69。12条确定性结果同样接受完整依据审阅，不能伪造raw JSON、tokens或provider耗时。无模型的这些字段为None，本地计算时间另记；实际HTTP及已有重试若发生照实分账。完整逻辑覆盖与实际模型格式是两个不同指标。

认可临时探针直接使用生产helper、非None记确定性，否则调用原aentail以保持原claim/context逐字的方案。原split_claims会处理标点，不能为了复用完整guardrail而悄悄改变冻结27条输入。探针本身不证明所有集成路径，已列真实Generate JSON/SSE、sync/async/截断/取消回归及后续QA36承担原有集成验证，没有理由额外扩大门禁。

热P95<1ms是待测目标，首次成本也应如实保留。主要收益来自适用来源行省去模型调用；真实生成会产生多少这种声明、QA受检正文能省多少时间，仍由原后续对照回答。当前只凭设计不能承诺端到端收益。

## Critic Adjudication and Limits

独立结论形成后完整复读critic：其事实、方法边界、四类适用集及150模型调用推导均与源码/原案例相符；没有需要按五步树裁决的新增finding。认可当前较小的OutputGuardrail范围，不要求为无元数据调用方新增接口或重构熔断。

本方案不覆盖所有文件名、所有引用表达或batch2/4，也不让judge不可用时绕过原降级。上述是明确的机制边界，不另立无关修复项。实施红绿、golden、矩阵、独立复核和新协议完整质量仍待完成；Fast新12/正式504、Thinking QA36及第3/4步分别按原资格推进，默认全部OFF。
