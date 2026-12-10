# Independent E8 Diagnostic Audit

## Verdict

COMPLETE — 36/36 全文/actual kept/physical response实审完成，6/6场景；driver finished 2026-10-29T11:24:21.231690+00:00，exit=0。E6 18/18；E8 15/18。E8对E6回退3槽，均为Cobalt题原转换来源表达要求，不能进入168、独立新留出或默认启用，第3/4步条件仍未满足。

本reviewer /root/holdout_reviewer 仅写当前ignored run的quality-audit.md/json；未运行模型/检索/测试，未改源代码、HEAD、协议或原始记录。

## Quality

| Arm | Manual pass | Manual fail | Original auto pass |
|---|---:|---:|---:|
| E6 | 18/18 | 0 | 15/18 |
| E8 | 15/18 | 3 | 15/18 |

E6三轮满足全部原manual。E8版本6/10和V5.7更大及连续输出模式、桂航650 W与峦港缺项及不能排序、Sable英语有界缺项及引用、晨星1.8 MPa与八项参数均正确。八项保留每运行120小时检查/每360小时更换/建议湿度低于70%，没有用短句丢失条件；额外采购价格未提供由实际文档支持。

E8三个Cobalt全文均直接列“The recorded airflow rates are … Cobalt blower: 3240.0 m³/h”，随后只称比较式“The derived relation”。数值3240>2880、证据2/1对应、140 Pa/20 Pa及同压力不能判优完整，但没有说明3240由原文0.9 m³/s换算。原manual第4项“present 3240 as a conversion”不合格；不是新增门槛，也不是把正确关系/工况判错。E6有明确“converted from 0.9 cubic metres per second”，逐同题同轮均通过，故3项是真实质量回退。

r1-E6的Sable比旧轮和本轮其他轮更长，独立读其全部新增引句及附加解释：30 V/160 readings/11秒/室内用途来自真实证据1，另两个型号没有被用于Sable保存时长；最终仍明确本次资料未说明断电保存时长，语义与引用正确。该长答和全部耗时保留，不挑成功/短答子集。E6/E8六个Sable原auto false均是旧中文拒答词限制，人工均通过；E8三风量auto true不能覆盖换算遗漏。

## Actual Payload and Physical Response

36个计划QA各恰好1个实际生成HTTP，均200、error=None。每个原完整payload逐项对照历史：E6完全等于旧E6实际请求；E8完全等于旧E7实际请求仅做本设计声明的numeric规则替换。三个E8 Cobalt实际payload均含冻结新规则完整句，原0.9 m³/s与计算结果3240及来源完整提供；这是新提示生效后仍未修复，不能归因于提示没有加载。其余五题保持原分支，没有强加不存在的numeric辅助。

所有实际kept完整正文与编号映射等于payload，原始生成正文均为公开正文前缀（后加原应用提示）；没有后处理补出缺失转换。wire为max_completion_tokens4096、max_tokens缺席、reasoning_effort=none。所有SSE有stop/[DONE]且generation span已完成；观察器原complete_body=false共36条保留，未伪改EOF完成标记。SSE中usage缺失，token成本记未知而非0。6次原生16token预热单列，不计QA成功或生成成本。

## Full-Population Timing

以下为各臂完整18计划槽，线性(N−1)q，单位ms；包含r1-E6长Sable和全部E8质量失败。全部18均单次已完成生成且测量可用，无缺测替0。

| Arm | Client first body P50 | P95 | Total P50 | P95 | Generate wall P50 | P95 |
|---|---:|---:|---:|---:|---:|---:|
| E6 | 2770.450532 | 4835.546130 | 2776.113624 | 4911.761774 | 1784.529339 | 3662.010099 |
| E8 | 1724.455071 | 4170.331930 | 1731.674227 | 4239.077829 | 1138.155503 | 2269.826516 |

E8/E6未舍入比值（描述性，不能覆盖失败的质量前置）：
- client_ttft_ms: P50=0.6224457181533884; P95=0.8624324569131941.
- generation_span_wall_ms: P50=0.6377903002910661; P95=0.6198307635752973.

四个比值均≤1.0，但E8仅15/18，正式选择门槛失败。E6/E8均18实际生成HTTP、18 completed生成、27/27 started/completed检索，无额外judge/重试请求。E6与E8是原证据组织+compact+转换提示组合比较，不把整体时延变化因果归于单句修改。

## Decision

保留本轮全部原槽和三项失败，不运行已冻结development168。原42完整回归、独立新12、同轮9F正式性能与第3/4步混合排队/段落条件均未由此通过；不得通过删掉转换来源要求、选成功子集或回看旧E7速度来宣布资格。后续如变更方案须另立评审和实验，保持当前记录。

## Slots

| Slot | Verdict | Reason |
|---|---|---|
| r1-E6-c1 / 版本 | PASS | 全文/实际kept/原manual通过 |
| r1-E6-c1 / 缺方 | PASS | 全文/实际kept/原manual通过 |
| r1-E6-c1 / 英语缺项 | PASS | 全文/实际kept/原manual通过 |
| r1-E6-c1 / 换算/工况 | PASS | 全文/实际kept/原manual通过 |
| r1-E6-c1 / 单事实 | PASS | 全文/实际kept/原manual通过 |
| r1-E6-c1 / 八项参数 | PASS | 全文/实际kept/原manual通过 |
| r1-E8-c1 / 版本 | PASS | 全文/实际kept/原manual通过 |
| r1-E8-c1 / 缺方 | PASS | 全文/实际kept/原manual通过 |
| r1-E8-c1 / 英语缺项 | PASS | 全文/实际kept/原manual通过 |
| r1-E8-c1 / 换算/工况 | FAIL | converted_value_provenance_omitted |
| r1-E8-c1 / 单事实 | PASS | 全文/实际kept/原manual通过 |
| r1-E8-c1 / 八项参数 | PASS | 全文/实际kept/原manual通过 |
| r2-E8-c1 / 版本 | PASS | 全文/实际kept/原manual通过 |
| r2-E8-c1 / 缺方 | PASS | 全文/实际kept/原manual通过 |
| r2-E8-c1 / 英语缺项 | PASS | 全文/实际kept/原manual通过 |
| r2-E8-c1 / 换算/工况 | FAIL | converted_value_provenance_omitted |
| r2-E8-c1 / 单事实 | PASS | 全文/实际kept/原manual通过 |
| r2-E8-c1 / 八项参数 | PASS | 全文/实际kept/原manual通过 |
| r2-E6-c1 / 版本 | PASS | 全文/实际kept/原manual通过 |
| r2-E6-c1 / 缺方 | PASS | 全文/实际kept/原manual通过 |
| r2-E6-c1 / 英语缺项 | PASS | 全文/实际kept/原manual通过 |
| r2-E6-c1 / 换算/工况 | PASS | 全文/实际kept/原manual通过 |
| r2-E6-c1 / 单事实 | PASS | 全文/实际kept/原manual通过 |
| r2-E6-c1 / 八项参数 | PASS | 全文/实际kept/原manual通过 |
| r3-E6-c1 / 版本 | PASS | 全文/实际kept/原manual通过 |
| r3-E6-c1 / 缺方 | PASS | 全文/实际kept/原manual通过 |
| r3-E6-c1 / 英语缺项 | PASS | 全文/实际kept/原manual通过 |
| r3-E6-c1 / 换算/工况 | PASS | 全文/实际kept/原manual通过 |
| r3-E6-c1 / 单事实 | PASS | 全文/实际kept/原manual通过 |
| r3-E6-c1 / 八项参数 | PASS | 全文/实际kept/原manual通过 |
| r3-E8-c1 / 版本 | PASS | 全文/实际kept/原manual通过 |
| r3-E8-c1 / 缺方 | PASS | 全文/实际kept/原manual通过 |
| r3-E8-c1 / 英语缺项 | PASS | 全文/实际kept/原manual通过 |
| r3-E8-c1 / 换算/工况 | FAIL | converted_value_provenance_omitted |
| r3-E8-c1 / 单事实 | PASS | 全文/实际kept/原manual通过 |
| r3-E8-c1 / 八项参数 | PASS | 全文/实际kept/原manual通过 |
