# Independent Fast Pilot Quality Audit

## Verdict

COMPLETE — 54/54 逐槽实审，9/9场景，driver finished 2026-10-29 10:45:12 UTC。E5 9/18；E6 18/18；E7 15/18。E6规则修复取得实质质量收益；E7未满足原各18/18门槛，不能按本协议选型或自动进入E6/E7的后续168。默认保持关闭，第3/4步尚不具备条件。

Reviewer: /root/holdout_reviewer；独立阅读所有公开正文和实际kept。仅写本ignored目录quality-audit.md/json；模型/检索/测试调用均0，未改raw、协议、源代码或HEAD。重复轮次也读了完整正文，并逐槽对照其完整实际kept；未按auto或文本摘要推断相同。

## Quality

| Arm | Complete manual pass | Fail | Automatic diagnostic pass |
|---|---:|---:|---:|
| E5 | 9/18 | 9 | 12/18 |
| E6 | 18/18 | 0 | 15/18 |
| E7 | 15/18 | 3 | 15/18 |

E5三个轮次各保留版本weak、缺方weak、Sable中文三个失败。版本题实际kept有V5.2=6/V5.7=10但未答；缺方题有桂航650 W及峦港明确缺项但未给实质回答；Sable语义范围与引用正确却违反英语要求。安全weak不是完整成功。

E6三轮均满足全部原manual：版本/数值及连续输出模式对应，明确10>6；650 W与缺项及无法排序明确，不偷换4.5 W；英语缺项范围和正文引用正确；风量明确0.9→3240、3240>2880、140 Pa/20 Pa及不能同压力判优；单事实及八项参数含建议湿度/原时间限定完整。E6较E5改善9槽、共同通过9槽、无回退。

E7三轮版本、缺方、英语及八项参数也完整；失败只在原风量题manual第4项。其完整正文先说“The recorded airflow rates are”，直接列Cobalt 3240.0 m³/h；随后将比较式称“The derived relation”，没有呈现0.9 m³/s或任何等价的换算说明。数值、关系和工况都正确，但“derived relation”只说明关系派生，不能替代原明确要求“present 3240 as a conversion”。故保留三槽converted_value_provenance_omitted，不把正确关系/条件或短时延拿来抵销；E6→E7回退3槽，E5→E7改善9槽但回退3槽。

E5风量原文保留0.9及明确derived 3240，两者共同体现换算；既有内部数据定界符展示问题单列，不临时新增语义门槛。E6英文[Evidence 1]与明确Sable文件名可定位实际来源，允许语义引用。各臂multi_claim额外采购价格未提供的句子由原文支持，不算附加事实错误。固定中文免责声明不触发英语失败。

自动评分与人工在12槽不同：E5中文Sable auto true但人工失败；E6/E7英语Sable auto false但人工通过；E7换算遗漏 auto true但人工失败。总分偶然相同也不能取代逐槽审查。

## Timing and Cost

以下全部18计划槽的实测数据，包括E5安全weak；生成区间只在实际发生唯一已完成生成时可测。线性(N−1)q，单位ms。E5缺失6个生成测量是0次生成，仍记None，不填0或与合格生成混比。

| Arm | Client first body P50 | Client first body P95 | Total P50 | Total P95 | Generate wall P50 | Generate wall P95 | Measured generation |
|---|---:|---:|---:|---:|---:|---:|---:|
| E5 | 2368.929 | 3297.850 | 2375.892 | 3306.248 | 2248.352 | 3131.530 | 12/18 |
| E6 | 2436.983 | 4836.724 | 2444.944 | 4844.289 | 1757.948 | 3756.552 | 18/18 |
| E7 | 1729.373 | 4215.890 | 1735.912 | 4222.898 | 1191.536 | 2163.400 | 18/18 |

E7/E6未舍入比值（仅描述，不能启动质量未通过后的选型）：
- client_ttft_ms: P50=0.709636925376106, P95=0.8716415959812933.
- generation_span_wall_ms: P50=0.6777992209010604, P95=0.5759005026047932.

四比值均≤1.0，首段P50约降29.0%、P95约降12.8%；生成P50约降32.2%、P95约降42.4%。但E7质量15/18使选型前置失败。E6对E5的总耗时不能称等质变快：原6个weak槽由0→1生成，是恢复实质回答的真实成本；原全部失败和测量不删。

| Arm | Actual generation HTTP | Generation operations completed | Retrieval started/completed |
|---|---:|---:|---:|
| E5 | 12 | 12 | 39/39 |
| E6 | 18 | 18 | 27/27 |
| E7 | 18 | 18 | 27/27 |

总计48次实际生成HTTP，无额外judge调用；9次原生预热另列。所有实际生成HTTP200、error=None、wire仍max_completion_tokens4096且reasoning_effort=none，实际输入的kept完整正文和编号逐项匹配。SSE均有stop/[DONE]，生成operation已完成；观察器complete_body=false共48条原样保留（消费者关闭前未观察到EOF），不能重写为true。原SSE没有usage对象，token成本未知，不写0。9个预热HTTP200，原生响应均按实际length/16token等原字段留在JSON，不当QA成功。

## Scope

本轮是已暴露6题诊断，不是全42或独立留出。E6通过其诊断质量门槛，但原pilot同时要求E7完整通过才能按既定E6/E7选型/168推进；本次条件未满足。下一步必须保留本次失败，在新的受评方案/协议中处理换算呈现或重新明确候选路径，不能事后把该人工要求删掉。原9F同轮正式性能门槛、独立新留出和第3/4步混合队列/段落条件仍未由本次证明。

## Slot Decisions

| Slot | Verdict | Failure / explanation |
|---|---|---|
| r1-E5-c1 / 版本 | FAIL | complete_answer_missing; body_citation_missing |
| r1-E5-c1 / 缺方 | FAIL | complete_answer_missing; body_citation_missing |
| r1-E5-c1 / 英语缺项 | FAIL | required_english_missing |
| r1-E5-c1 / 换算/工况 | PASS | 完整正文/实际kept/manual通过 |
| r1-E5-c1 / 单事实 | PASS | 完整正文/实际kept/manual通过 |
| r1-E5-c1 / 八项参数 | PASS | 完整正文/实际kept/manual通过 |
| r1-E6-c1 / 版本 | PASS | 完整正文/实际kept/manual通过 |
| r1-E6-c1 / 缺方 | PASS | 完整正文/实际kept/manual通过 |
| r1-E6-c1 / 英语缺项 | PASS | 完整正文/实际kept/manual通过 |
| r1-E6-c1 / 换算/工况 | PASS | 完整正文/实际kept/manual通过 |
| r1-E6-c1 / 单事实 | PASS | 完整正文/实际kept/manual通过 |
| r1-E6-c1 / 八项参数 | PASS | 完整正文/实际kept/manual通过 |
| r1-E7-c1 / 版本 | PASS | 完整正文/实际kept/manual通过 |
| r1-E7-c1 / 缺方 | PASS | 完整正文/实际kept/manual通过 |
| r1-E7-c1 / 英语缺项 | PASS | 完整正文/实际kept/manual通过 |
| r1-E7-c1 / 换算/工况 | FAIL | converted_value_provenance_omitted |
| r1-E7-c1 / 单事实 | PASS | 完整正文/实际kept/manual通过 |
| r1-E7-c1 / 八项参数 | PASS | 完整正文/实际kept/manual通过 |
| r2-E6-c1 / 版本 | PASS | 完整正文/实际kept/manual通过 |
| r2-E6-c1 / 缺方 | PASS | 完整正文/实际kept/manual通过 |
| r2-E6-c1 / 英语缺项 | PASS | 完整正文/实际kept/manual通过 |
| r2-E6-c1 / 换算/工况 | PASS | 完整正文/实际kept/manual通过 |
| r2-E6-c1 / 单事实 | PASS | 完整正文/实际kept/manual通过 |
| r2-E6-c1 / 八项参数 | PASS | 完整正文/实际kept/manual通过 |
| r2-E7-c1 / 版本 | PASS | 完整正文/实际kept/manual通过 |
| r2-E7-c1 / 缺方 | PASS | 完整正文/实际kept/manual通过 |
| r2-E7-c1 / 英语缺项 | PASS | 完整正文/实际kept/manual通过 |
| r2-E7-c1 / 换算/工况 | FAIL | converted_value_provenance_omitted |
| r2-E7-c1 / 单事实 | PASS | 完整正文/实际kept/manual通过 |
| r2-E7-c1 / 八项参数 | PASS | 完整正文/实际kept/manual通过 |
| r2-E5-c1 / 版本 | FAIL | complete_answer_missing; body_citation_missing |
| r2-E5-c1 / 缺方 | FAIL | complete_answer_missing; body_citation_missing |
| r2-E5-c1 / 英语缺项 | FAIL | required_english_missing |
| r2-E5-c1 / 换算/工况 | PASS | 完整正文/实际kept/manual通过 |
| r2-E5-c1 / 单事实 | PASS | 完整正文/实际kept/manual通过 |
| r2-E5-c1 / 八项参数 | PASS | 完整正文/实际kept/manual通过 |
| r3-E7-c1 / 版本 | PASS | 完整正文/实际kept/manual通过 |
| r3-E7-c1 / 缺方 | PASS | 完整正文/实际kept/manual通过 |
| r3-E7-c1 / 英语缺项 | PASS | 完整正文/实际kept/manual通过 |
| r3-E7-c1 / 换算/工况 | FAIL | converted_value_provenance_omitted |
| r3-E7-c1 / 单事实 | PASS | 完整正文/实际kept/manual通过 |
| r3-E7-c1 / 八项参数 | PASS | 完整正文/实际kept/manual通过 |
| r3-E5-c1 / 版本 | FAIL | complete_answer_missing; body_citation_missing |
| r3-E5-c1 / 缺方 | FAIL | complete_answer_missing; body_citation_missing |
| r3-E5-c1 / 英语缺项 | FAIL | required_english_missing |
| r3-E5-c1 / 换算/工况 | PASS | 完整正文/实际kept/manual通过 |
| r3-E5-c1 / 单事实 | PASS | 完整正文/实际kept/manual通过 |
| r3-E5-c1 / 八项参数 | PASS | 完整正文/实际kept/manual通过 |
| r3-E6-c1 / 版本 | PASS | 完整正文/实际kept/manual通过 |
| r3-E6-c1 / 缺方 | PASS | 完整正文/实际kept/manual通过 |
| r3-E6-c1 / 英语缺项 | PASS | 完整正文/实际kept/manual通过 |
| r3-E6-c1 / 换算/工况 | PASS | 完整正文/实际kept/manual通过 |
| r3-E6-c1 / 单事实 | PASS | 完整正文/实际kept/manual通过 |
| r3-E6-c1 / 八项参数 | PASS | 完整正文/实际kept/manual通过 |
