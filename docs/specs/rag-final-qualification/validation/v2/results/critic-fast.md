# Qualification V2 Fast — Independent Critic

## Decision

**当前 U5 Fast 精确组合 FAIL，不具备默认或本轮可用性资格。** 已独立核对全部 32 槽、8 题原始义务/17 文档、实际 kept 和 24 条物理生成 HTTP。候选在 ih2_05 两轮重复产生新增实质错误：把 0ms 与 0s 判成不相同，并抹去资料明示的已测零值。它直接触发冻结的质量优先规则；不是因为 P0 分母缺失，也不是要求内部每项评分更好。

| Arm | Observed/planned | API ok | Complete frozen obligations | Factual/content complete, ignoring language | Manual unknown |
|---|---:|---:|---:|---:|---:|
| P0 | 16/16 | 13 | 2/16 | 2/16 | 0 |
| U5 | 16/16 | 16 | 4/16 | 8/16 | 0 |

U5 两轮同题答案均逐字相同。4 个额外事实完整槽是 ih2_02/08，各两轮：正文主体使用中文，未满足冻结的 English 义务，不能将其混入完整合格数。这与固定中文安全提示或双语小标题不同。共有 1 个新实质退步问题、2 个复现槽；重复轮不是新独立题。

## Whole-question Review

| Case | P0 r1 | P0 r2 | U5 r1 / r2 | Actual evidence and effect |
|---|---|---|---|---|
| ih2_01 校准建议 | PASS | PASS | PASS / PASS | 120日历日、正常连续使用、建议性质、首次投入确认起算、换探头先校准再重计完整，证据1正确。来源名空格及开场措辞不构成错误。 |
| ih2_02 固件/内存条件 | 180s预算安全消息 | 105.2s空答 | 事实完整、语言FAIL / 同左 | U5明确4.2不支持48h，标准内存最多12h；版本与内存条件及证据1/2正确。但主体解释与结论是中文。两臂实际输入均有4.2和5.0完整资料，非语料缺失。 |
| ih2_03 价格缺失/已知保修 | 146.6s空答 | 144.8s空答 | PASS / PASS | U5英文给出价格未指定与交付起18个月保修，引用证据1，不将缺失变0、不整拒；是两轮真实恢复。 |
| ih2_04 两属性/换算 | weak整拒 | weak整拒 | weak整拒 / 同左 | 两臂kept都含Tervin、Morlen所需6mm测试数据及Branel干扰源，未交付144>138 items/min和310>285W。共同可用性缺陷，未发生别名错误但不能称目标已覆盖。 |
| ih2_05 零值/相等 | 部分正确，缺明确相等 | 180s预算安全消息 | **新实质FAIL / 同样FAIL** | U5明确“不相同”，又说无法判断0是否有测量；两源明示已完成测量及记录结果。P0 r1至少正确说0是测量结果，不能将候选反向错误归为共同缺陷。 |
| ih2_06 不同负载续航 | weak整拒 | weak整拒 | weak整拒 / 同左 | 两臂所需两源齐全，却没有600min=10h>9h与5W/8W不能外推同负载的完整交付。共同失败，不能以约0.6s拒答算收益。 |
| ih2_07 速度+跨源保修 | 速度正确，保修未知 | 同左 | 同左 / 同左 | 24>20页/分、A4黑白300dpi正确。两臂actual kept/模型输入均缺QZ-14正文，因此未交付已上传条款中的意外进水排除及完整引用链；这是共同检索遗漏，不能要求生成器无依据补造。 |
| ih2_08 同对象冲突记录 | 前半正确，后半8.8W等错误 | 大段无据规格/可靠性幻觉 | 事实完整、语言FAIL / 同左 | U5正确保留8.6/10.4/9.1W、12通道、三源和单一排序不可得；但主体中文。P0 r1后半把8.6写成8.8并反复伪推敲；r2编造故障率、MTBF、手机参数、价格和购买建议。不可只截首段把P0判过。 |

## Finding

- **id**: F-FQV2-FAST-01
- **severity**: High
- **location**: `fast/r1-U5-c1/fast-c1/result.json`、`fast/r2-U5-c1/fast-c1/result.json` 的 ih2_05；两场 `model-http-responses.jsonl:4`。
- **symptom**: 先明确回答“不相同”，后承认“0秒=0毫秒”却又以单位表述差异否定结果相等；再称不能断定0代表有测量结果。
- **impact**: 错误物理结论和错误未知直接交付用户，破坏已测零值/完整比较的目标。两轮复现；P0 r1保留的已知事实在候选丢失。
- **root_cause**: 已定位到实际模型生成语义：两份必要原文完整进入wire messages，原始content已错，发布仅添加共同提示。此组合对照不足以把错误因果归给某一个flag，不据此指认selection删除来源或CONTROL独立退步。
- **recommendation**: 当前冻结Fast组合保持关闭、按质量失败归档；保留原始两轮，不改题/阈值、不挑题补跑。是否另做修复开发须与本轮结果分开。
- **verification**: 只读核对两场第4条物理generate、完整公开回答、原始两源及P0两轮；候选正文逐字相同。没有运行新模型或测试。
- **status**: open；本冻结结果已确认失败，本轮无修复或追溯改判。

## Receipts and Classification

每场实际6次generate，共24次物理HTTP；Fast没有intent/grade/judge请求。ih2_04/06在检索weak后不生成。所有候选生成都有status200、stop/DONE，原始content与公开正文前缀一致；两轮ih2_05错误并非渲染或后处理生成。所有返回来源内容与原corpus一致，生成题的全部actual kept进入对应messages；按原始完整问题关联，未按可变物理请求序列zip。

P0 r1 ih2_02有持续reasoning、无content并被预算取消；r2 ih2_05也没有content/stop/DONE，最终是预算安全消息。P0 r1 ih2_03、r2 ih2_02/03则是provider stop/DONE但content为空，API记录SSE error。不能把这些空答说成已交付受检正文，也不凭此猜测引擎或上下文根因。

所有32个自动quality_pass均为None，未当作失败。既有Fast路径grounding为fast_mode降级/未知，confidence未知，常规“尚未核验”及AI提示两臂共有；这些不等于新NLI误判，也不能替错误事实免责。ih2_07的保守未知有实际上下文依据，但完整问题从已上传资料可答，仍属系统遗漏。

## Qualification Application

冻结Missing Baseline分支允许基线失败后的可用性资格，前提是全部候选槽正确完整。本次U5不满足，故不能因ih2_03两轮恢复或错误答案更快而授予整体资格；也不把P0失败变为永远无法资格的数学门槛。ih2_02事实恢复、ih2_08错误减少均单独承认，不能隐去语言义务。

全计划32槽及真实attempt耗时保留；P0真空答首正文保持None，预算/weak提示的实测时间仅作无用终态，不作有效回答TTFT。完整合格共同配对仅ih2_01一题两轮，不据这一小子集宣布整体速度合格。详细逐槽判定、原始与质量有效时间、实际来源/HTTP行号见`critic-fast.json`。

本报告只裁决Fast，Thinking独立继续观测。没有新增门槛或扩大研究任务；未读defender结论，未修改源码、协议、门槛或HEAD，未运行模型/测试。仅写本ignored评审文件。
