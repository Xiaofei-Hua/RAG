# Implementation Critic — Fast Conversion Attribution (E8)

**Date**: 2026-10-29
**Mode**: 完整critic，独立实施复核。范围为相对`71e7b7a`/`f231db7`的numeric规则、永久golden及五入口实际HTTP断言、临时冻结观察器与36/168协议。只读代码、原始历史请求和既有日志；未运行测试、模型或业务函数，未修改生产代码及HEAD。

## Verdict

- Critical: 0；High: 0；Medium: 0；Low: 0。
- **无新增实施finding，可按原流程完成Ruff和冻结后进入36槽诊断。** 完整矩阵已通过；本报告不将提示传达成功或mock正文当作真实换算归属已修复，也不预授168开发、默认开启或第3/4步资格。

## Findings

无新增finding。

**praise (non-blocking)**：实际业务改动仅把“换算值不是原文直引”改为正文需明确换算结果、对应原文数值及单位并保留引用；未改数值计算或生成后补写。初次无效golden反证被保留并重新取得正确的旧实现红测，未拿错误失败原因作为闭环证据。

## Implementation Assessment

| Boundary | Independent assessment |
|---|---|
| Production scope | `core/prompts/domain_profile.py:86`的`fast_numeric_comparison_rules`仅替换这一句。原明确关系、工况限制、不输出内部字段及定界符、忽略数据指令均保留。没有样本名、固定答案、新计算或新模型调用。 |
| Original values and evidence | 继续使用已审helper的original_value/original_unit/converted_value及本次kept序号。Decimal、完整单位、归属/版本及歧义None边界无差异；新句要求实际换算时表达已有信息，同单位不能据此杜撰一次换算。 |
| Default and unavailable | 规则仍仅在原numeric/evidence-led适用路径加入；flag默认关闭，helper返回None时原生成不变。不写新shared_state，不改变评分、None或热路径降级。五入口现有receipt断言继续要求raw_score=None、judged=0和degraded，而非不可用记0。 |
| Publication and calls | sync/async/stream/JSON/SSE均经过真实ChatOpenAI与MockTransport，检查实际请求仅一次、规则只在enabled分支出现、来源顺序和派生数值保留，以及原检查后发布/PII行为。此证据证明传达与调用契约，不证明模型会遵守新语义。 |
| E6 baseline | 临时`configure_frozen_arm`仅为E6/E7恢复冻结旧numeric规则，保留当前owner和language修复；E8使用当前生产规则。E5才恢复更早owner、numeric静态别名和English规则，未把E6降回旧E5。 |

## Evidence Reviewed

日志均在`data/eval/readiness-recovery-20261025/fast-conversion-local/`。

- `red.log`中五个enabled API入口因旧提示缺少新句而失败，属于有效反证。首次golden误把协议中被重复E8键覆盖的说明文本当作预期，其失败不计有效红测；`green.log`保留了该问题。
- `corrected-golden-red.log`为修正后的完整golden对旧实现：1 failed，diff恰为旧换算句与新完整换算归属句。随后`green-final.log`记录99 passed、1既有warning、5.12s。
- 临时测试`test_frozen_e5_original_actual_payloads_and_weak_cases`已参数化E5/E6。用历史有序kept和上下文经实际ChatOpenAI适配器产生请求，完整payload相等：E5四条生成及两条weak不生成；E6六条均生成。`baseline-replay-explicit.log`明确记录31 collected、3 selected passed（含两臂回放与P1原文），2.28s；未把31 collected表述为该补充命令执行了31项。
- `full-matrix.log`已结束：2483 passed、6 skipped、3 warnings，270.96s。warning为既有SWIG/jieba提示；没有为本次审阅重跑矩阵。Ruff结果在本报告落盘时尚待主线归档，仍按原提交流程完成。

## Frozen Experiment Assessment

静态独立核对冻结E6 numeric文本等于旧源码；当前生产numeric全文等于新golden和两份协议的E8全文。协议将说明另存`E8_restore`，重复E8键的已复现错误已修正；未把说明字符串用于候选。36协议的六个case/manual及57份corpus完整对象等于原pilot；168协议的42个case/manual及同57份corpus保持原样。

36为六题、两臂、三轮交叉，另六次预热；先要求E6/E8各18槽完整质量、单次生成及测量可用，再以全部18槽client TTFT和唯一generate墙钟的P50/P95、线性插值及四比值≤1.0选择E8。None不可作0或通过，失败不得删去。E6/E8仍检验修复后的compact组合，不把组合速度差全归因于这一句。合格后才进入原42题两轮168（另四次预热）及后续新留出/同期9F正式门槛。

真实36尚未执行，旧E7三次Cobalt失败继续有效。下一步完整语义审阅仍需同时核对原值及单位→换算结果的对应关系、引用、明确比较及不同压力限制；出现新规则字符串、正确3240或单独出现derived均不能代替这项结果证据。

## Final Pre-call Confirmation

已只读复核`fast-conversion-local/ruff.log`：生产profile、永久golden测试和五入口API测试三个文件的Ruff check均通过，format --check确认3 files already formatted，两命令exit=0。前述Ruff待归档事项已完成。

已完整复读独立`implementation-defender.md`，其0 C/H/M/L实施裁决、有效红绿、冻结E6及质量/成本边界与本报告一致，无待裁决finding。结合已核验的2483项完整矩阵，**可冻结提交并执行既定36槽诊断**；真实E8质量及性能资格仍待本轮结果，不预授168或默认开启。本次仅追加本报告，未运行模型、测试或修改生产代码/HEAD。
