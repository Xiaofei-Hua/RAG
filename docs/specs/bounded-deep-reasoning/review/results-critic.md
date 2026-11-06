# Classifier Feasibility Results v1 — Critic

**Date**: 2026-11-07  
**Scope**: 独立核对 results-v1.md、raw-results-v1.tar.gz、冻结53/24输入及协议；只读原始概率/收据并重算，无新模型或测试，未读另一结果评审。

## Decision

**确认预注册 NO-GO：不进入本候选业务 adapter 或默认，不调参重跑。** 新增审计 findings 为 Critical 0 / High 0 / Medium 0 / Low 0；这不表示候选质量通过。批量判别计算足够快，但本 checkpoint/固定输入的事实支持能力未达到本次筛查要求；不能外推所有小判别器均不可行。

## Independent Recalculation

| 独立输入 | 硬标签 | 正确支持 | 正确拒绝 | 误放 | 误拒 | Unknown |
|---|---:|---:|---:|---:|---:|---:|
| 开发 | 41 | 14/27 | 12/14 | 1 | 5 | 9 |
| 留出 | 24 | 9/12 | 11/12 | 0 | 2 | 2 |

三轮逐项ID、顺序、期望与冻结输入相同，按原始p_entailment重算的0.90支持/0.20拒绝判定与记录一致，三轮分类完全相同；不将其计作123/72个独立质量样本。开发12项manual-only完整保留且不入硬标签分数。所有Unknown原因为confidence_band，没有超长、加载或forward失败；未知仍不是False或正确答案。

六个预定阈值逐项重算均与calibration.json相同、全部不合格。即使0.80仍只有17/27正例支持并存在同一误放；0.99仍有误放。开发第一轮锁定0.90诊断阈值及eligible=false，留出使用同一校准记录，未用其结果翻案。

留出正例支持9/12=75%低于80%，且unit_zero类别两个正例全部误拒；因此即便忽略开发失败，留出也未达到冻结筛查。不能将总体20/24或0误放单独解释为通过。

## Concrete Failures

- `negative_wrong_number`：暮云2.4MPa事实存在，但证据2实际是晨星；错误引用关系以p_entailment=0.995458误放。不是单纯来源样式变化。
- `zero_relation_correct_existing`：给定已完成测量的0ms=0s关系被拒；`outline_c03/c05/c06`的10h>9h、不同负载事实及不能推断同负载优劣均被拒，部分其他正确事实为Unknown。没有用模型高概率改写手工真值。
- 留出 `hold_unit_en_pos` 的75min=1.25h被以p_contradiction=0.991272拒绝，`hold_zero_zh_pos`也被拒；反向96/64GB比较的负例及不同负载不能外推的正例各为Unknown。这些是实质支持判定缺口，非JSON解析/超时。

## Performance and Resource Limits

原始12个完整16项批次重新线性插值得 **P50 60.3445ms、P95 255.8840ms、max 342.1222ms**，与汇总一致；六个尾批及两个预热未混入该指标。开发12、留出6、预热2，共20次分类forward；生成式调用记录为0，无重试。实际FP32、固定revision、完整pair长度开发41–240/留出35–89均在512以内。

开发峰值allocated=1582.922MiB（约1.546GiB）、reserved=1800MiB，留出1228.352/1286MiB；整机另有既有占用。没有小模型与9B、embedding/reranker共驻峰值或完整API对照，不能据此承诺总显存、线上161秒降到某秒或生产SLA。

唯一加载UNEXPECTED为`deberta.embeddings.position_ids`；本地当前类将其以persistent=False注册为非学习buffer，config position_biased_input=false，日志未列缺失学习权重。原警告保留，不能借环境豁免本次质量失败。

**praise (non-blocking)**：本次以0生成式调用完成可证伪试验，保留失败和Unknown并按预先规则停止。分离引用身份、明确算术与语义职责可作为后续研究问题，但本结果没有验证任何新组合，不授追加实验或生产资格。
