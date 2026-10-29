# Independent Critic Protocol Review — E9

**Date**: 2026-10-29
**Scope**: `diagnostic-protocol-v1.json`、`development-protocol-v1.json`及`numeric-e6-frozen.txt`；对照已审design和原fast-conversion-attribution的36/168协议。仅离线读取、JSON/AST解析及Git源码读取，未执行任何业务helper、检索、测试或模型，未改协议、生产代码或HEAD。

## Verdict

**两份当前协议忠实于已批准设计，无剩余协议阻断。** 原样本、manual、事实范围和质量/成本门槛保持；本次只批准协议文本，实际旧helper恢复、红绿、矩阵、实施评审和冻结仍按既有计划完成。当前P4 QA窗口不因本报告解除，未授予E9首调用或真实结果资格。

## Verified Contract

| Item | Result |
|---|---|
| Cases and corpus | diagnostic的6个完整case对象、development的42个完整case对象，以及各自57份corpus，分别与原协议逐对象完全相等；包括原manual、question、sources及其他字段，无删改或重新标注。两套case_order均与其原列表完整一致。 |
| JSON keys | 使用保留键对的解析方式核对全部层级，无重复键；候选提示为完整文本，说明字段单列，未再次把说明覆盖为实际提示。 |
| Scheduling | 36为E6/E9、E9/E6、E6/E9三轮，各18槽，6次原16token预热；168为E6/E9、E9/E6两轮，各84槽，4次预热。每场原fresh process/storage、全57语料准备及准备失败保留全部槽/None均不变。 |
| Configuration | 原隔离0.24.0-format-backport、模型、T=0、none、4096预算、timeout/retry、common flags及未列控制项false均不变。E9复用旧E8候选flags；E6 compact=false、E9=true，E9新增绑定helper而prompt保持已审E8文本。 |
| Prompt | 两协议E6完整字符串都等于原`e6-numeric-rule.txt`；E9完整字符串都等于当前未变更的E8生产numeric提示。其他原语言、引用、发布时间与人工全文口径保留。 |
| Helper baseline | `numeric-e6-frozen.txt`完整字节等于`f7c038c:core/retrieval/numeric_comparison.py`，包含`_unit`、`_phrase`、`_build`及公开wrapper。协议明确恢复其自有`_build`命名空间，不能只把旧wrapper挂回新helper globals；仍使用E6当前owner/language，不能误恢复旧E5行为。 |
| Baseline verification | 首调用前要求旧E6六份完整历史HTTP payload回放，同时冻结旧提示与helper。此时还没有E9实施或回放证据，本报告不把静态归档文件等同于已完成实际恢复。 |
| Diagnostic gates | 两臂各18/18完整质量、单次完整生成、全部测量可用后，以全部18槽client TTFT和唯一generate区间的线性`(N-1)q` P50/P95，四个未舍入E9/E6比值≤1.0选择；None不可作0或通过，不筛成功子集。 |
| Development and later gates | 168保留全部计划槽、候选84/84完整质量及逐case/round不退步，原转换/条件/语言/引用/额外事实判据不降级。只有合格后才授权独立新12及同期9F全API、c1/c4、三轮与原P50/P95≤+10%；不授默认或第3/4步。 |

## Review Corrections

初稿有两处继承文字，主线已在本次只读评审后最小修订；复读最终文件确认生效：

- development的`prerequisites`原先将旧“diagnostic36质量及性能门槛通过”缩写为“new36 before conditional168”。现已显式要求全部原完整质量前提及四个E9/E6时延比值≤1.0通过后，才允许任何development调用。设计及diagnostic的pass_action原本已保留该条件，本次只是补齐独立协议的明确前提，不是新增门槛。
- 两协议`numeric_prompt`中无对应运行臂的旧`E8_restore`已删除；E6/E9实际文本、helper说明及其他数据不变。

旧E7/E8失败和全部耗时继续保留；新对照是E9紧凑组合对合格E6，不把整体时延差归因于括号本身。新36仍是已曝光诊断，不能充作独立留出。
