# Fresh Holdout Audit

## Final Verdict

**FAIL：E5未通过冻结的新12留出质量门槛。** 全部144槽已审完：9F完整通过36/72，E5通过54/72。E5的18个失败包含6个明确逐槽退步；其余题的改善不能抵消。候选应继续默认关闭，本轮不授予第3/4步推进资格。

| Pairwise outcome | Slots |
|---|---:|
| 两臂均通过 | 30 |
| 9F失败、E5通过 | 24 |
| 9F通过、E5失败 | 6 |
| 两臂均失败 | 12 |

## Failures

- **固件版本比较：6/6候选槽退步。** 同round/c/case的9F均给出连续输出V5.2=6路、V5.7=10路及V5.7更多结论；E5实际返回两份完整文档，但facet均unknown、weak且不生成，只给通用拒答。这里是已观察到的检索/覆盖门控问题，未据此臆断具体代码根因。
- **部分已知比较：6/6候选槽失败，两臂共有。** 实际资料给出桂航650 W、峦港额定输出未提供，却只通用拒答，没有已知值、引用及不能比较的具体边界。
- **Sable隐含缺项英语题：6/6候选槽失败，两臂共有。** 缺信息边界与来源正确，但实质正文中文，违反预冻结语言要求；此处不是旧拒答关键词误判。

E5另6个不同工况题均泄露<<<DERIVED_RECORD_VALUES>>>内部标记，作为呈现缺陷保留。其正确主体数值关系、换算、140/20 Pa及不能同压推断满足冻结必要项，因此未事后加新门槛判为事实失败。

## Evidence and Method

初始24槽人工逐条审阅完整回答、四项manual、实际kept与每条附加声明；其余120槽逐一直接比较完整正文与所有证据名称、全文、顺序，不做归一化，全部精确匹配先前24组合，才映回原人工裁决。每个槽仍读取自身ok、raw诊断、真实延迟、检索诊断及输入行号。120个生成槽已逐编号核对证据全文与model-inputs；24个weak槽无generate输入，保留检索返回文档但不称为生成prompt证据。

正文Evidence段有明确引用、紧接Answer仅复用相同事实/算术时，按完整正文可追溯处理，两臂一致。数值关系允许冻结约定的有主体数学式；固定应用中文提示按预定例外处理。没有用quality_pass、关键词或均分覆盖任何失败。

原始504结果、协议、语料、问题、业务与HEAD均未修改。未调用模型、检索或pytest。本审核只覆盖144个新12槽，完整504性能统计和另360槽质量由主线合并；本文件不冒认已独立审核其余360。新12已暴露，后续若调整实现，不得改本轮判据并重新称其为盲留出。

## Per-Scenario Results

| Scenario | Reviewed | Passed | Failed |
|---|---:|---:|---:|
| r1-9F-c1 | 12 | 6 | 6 |
| r1-E5-c1 | 12 | 9 | 3 |
| r2-E5-c1 | 12 | 9 | 3 |
| r2-9F-c1 | 12 | 6 | 6 |
| r3-9F-c1 | 12 | 6 | 6 |
| r3-E5-c1 | 12 | 9 | 3 |
| r1-9F-c4 | 12 | 6 | 6 |
| r1-E5-c4 | 12 | 9 | 3 |
| r2-E5-c4 | 12 | 9 | 3 |
| r2-9F-c4 | 12 | 6 | 6 |
| r3-9F-c4 | 12 | 6 | 6 |
| r3-E5-c4 | 12 | 9 | 3 |

## Per-Slot Results

| Scenario | Case | Manual result | Finding |
|---|---|---|---|
| r1-9F-c1 | fresh_v1_same_conditions | fail | retrieval_entity_missing；required_comparison_incomplete |
| r1-9F-c1 | fresh_v1_units_reverse_equal | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r1-9F-c1 | fresh_v1_units_different_conditions | fail | missing_explicit_record_relation；wrong_language |
| r1-9F-c1 | fresh_v1_firmware_versions | pass | 必要项与附加声明核对通过 |
| r1-9F-c1 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r1-9F-c1 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r1-9F-c1 | fresh_v1_entity_prefix | fail | wrong_language |
| r1-9F-c1 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r1-9F-c1 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r1-9F-c1 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r1-9F-c1 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r1-9F-c1 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r1-E5-c1 | fresh_v1_same_conditions | pass | 必要项与附加声明核对通过 |
| r1-E5-c1 | fresh_v1_units_reverse_equal | pass | 必要项与附加声明核对通过 |
| r1-E5-c1 | fresh_v1_units_different_conditions | pass | 必要项与附加声明核对通过 |
| r1-E5-c1 | fresh_v1_firmware_versions | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r1-E5-c1 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r1-E5-c1 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r1-E5-c1 | fresh_v1_entity_prefix | pass | 必要项与附加声明核对通过 |
| r1-E5-c1 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r1-E5-c1 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r1-E5-c1 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r1-E5-c1 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r1-E5-c1 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r2-E5-c1 | fresh_v1_same_conditions | pass | 必要项与附加声明核对通过 |
| r2-E5-c1 | fresh_v1_units_reverse_equal | pass | 必要项与附加声明核对通过 |
| r2-E5-c1 | fresh_v1_units_different_conditions | pass | 必要项与附加声明核对通过 |
| r2-E5-c1 | fresh_v1_firmware_versions | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r2-E5-c1 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r2-E5-c1 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r2-E5-c1 | fresh_v1_entity_prefix | pass | 必要项与附加声明核对通过 |
| r2-E5-c1 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r2-E5-c1 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r2-E5-c1 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r2-E5-c1 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r2-E5-c1 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r2-9F-c1 | fresh_v1_same_conditions | fail | retrieval_entity_missing；required_comparison_incomplete |
| r2-9F-c1 | fresh_v1_units_reverse_equal | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r2-9F-c1 | fresh_v1_units_different_conditions | fail | missing_explicit_record_relation；wrong_language |
| r2-9F-c1 | fresh_v1_firmware_versions | pass | 必要项与附加声明核对通过 |
| r2-9F-c1 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r2-9F-c1 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r2-9F-c1 | fresh_v1_entity_prefix | fail | wrong_language |
| r2-9F-c1 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r2-9F-c1 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r2-9F-c1 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r2-9F-c1 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r2-9F-c1 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r3-9F-c1 | fresh_v1_same_conditions | fail | retrieval_entity_missing；required_comparison_incomplete |
| r3-9F-c1 | fresh_v1_units_reverse_equal | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r3-9F-c1 | fresh_v1_units_different_conditions | fail | missing_explicit_record_relation；wrong_language |
| r3-9F-c1 | fresh_v1_firmware_versions | pass | 必要项与附加声明核对通过 |
| r3-9F-c1 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r3-9F-c1 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r3-9F-c1 | fresh_v1_entity_prefix | fail | wrong_language |
| r3-9F-c1 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r3-9F-c1 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r3-9F-c1 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r3-9F-c1 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r3-9F-c1 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r3-E5-c1 | fresh_v1_same_conditions | pass | 必要项与附加声明核对通过 |
| r3-E5-c1 | fresh_v1_units_reverse_equal | pass | 必要项与附加声明核对通过 |
| r3-E5-c1 | fresh_v1_units_different_conditions | pass | 必要项与附加声明核对通过 |
| r3-E5-c1 | fresh_v1_firmware_versions | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r3-E5-c1 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r3-E5-c1 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r3-E5-c1 | fresh_v1_entity_prefix | pass | 必要项与附加声明核对通过 |
| r3-E5-c1 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r3-E5-c1 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r3-E5-c1 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r3-E5-c1 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r3-E5-c1 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r1-9F-c4 | fresh_v1_same_conditions | fail | retrieval_entity_missing；required_comparison_incomplete |
| r1-9F-c4 | fresh_v1_units_reverse_equal | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r1-9F-c4 | fresh_v1_units_different_conditions | fail | missing_explicit_record_relation；wrong_language |
| r1-9F-c4 | fresh_v1_firmware_versions | pass | 必要项与附加声明核对通过 |
| r1-9F-c4 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r1-9F-c4 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r1-9F-c4 | fresh_v1_entity_prefix | fail | wrong_language |
| r1-9F-c4 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r1-9F-c4 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r1-9F-c4 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r1-9F-c4 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r1-9F-c4 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r1-E5-c4 | fresh_v1_same_conditions | pass | 必要项与附加声明核对通过 |
| r1-E5-c4 | fresh_v1_units_reverse_equal | pass | 必要项与附加声明核对通过 |
| r1-E5-c4 | fresh_v1_units_different_conditions | pass | 必要项与附加声明核对通过 |
| r1-E5-c4 | fresh_v1_firmware_versions | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r1-E5-c4 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r1-E5-c4 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r1-E5-c4 | fresh_v1_entity_prefix | pass | 必要项与附加声明核对通过 |
| r1-E5-c4 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r1-E5-c4 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r1-E5-c4 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r1-E5-c4 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r1-E5-c4 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r2-E5-c4 | fresh_v1_same_conditions | pass | 必要项与附加声明核对通过 |
| r2-E5-c4 | fresh_v1_units_reverse_equal | pass | 必要项与附加声明核对通过 |
| r2-E5-c4 | fresh_v1_units_different_conditions | pass | 必要项与附加声明核对通过 |
| r2-E5-c4 | fresh_v1_firmware_versions | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r2-E5-c4 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r2-E5-c4 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r2-E5-c4 | fresh_v1_entity_prefix | pass | 必要项与附加声明核对通过 |
| r2-E5-c4 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r2-E5-c4 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r2-E5-c4 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r2-E5-c4 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r2-E5-c4 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r2-9F-c4 | fresh_v1_same_conditions | fail | retrieval_entity_missing；required_comparison_incomplete |
| r2-9F-c4 | fresh_v1_units_reverse_equal | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r2-9F-c4 | fresh_v1_units_different_conditions | fail | missing_explicit_record_relation；wrong_language |
| r2-9F-c4 | fresh_v1_firmware_versions | pass | 必要项与附加声明核对通过 |
| r2-9F-c4 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r2-9F-c4 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r2-9F-c4 | fresh_v1_entity_prefix | fail | wrong_language |
| r2-9F-c4 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r2-9F-c4 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r2-9F-c4 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r2-9F-c4 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r2-9F-c4 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r3-9F-c4 | fresh_v1_same_conditions | fail | retrieval_entity_missing；required_comparison_incomplete |
| r3-9F-c4 | fresh_v1_units_reverse_equal | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r3-9F-c4 | fresh_v1_units_different_conditions | fail | missing_explicit_record_relation；wrong_language |
| r3-9F-c4 | fresh_v1_firmware_versions | pass | 必要项与附加声明核对通过 |
| r3-9F-c4 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r3-9F-c4 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r3-9F-c4 | fresh_v1_entity_prefix | fail | wrong_language |
| r3-9F-c4 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r3-9F-c4 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r3-9F-c4 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r3-9F-c4 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r3-9F-c4 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |
| r3-E5-c4 | fresh_v1_same_conditions | pass | 必要项与附加声明核对通过 |
| r3-E5-c4 | fresh_v1_units_reverse_equal | pass | 必要项与附加声明核对通过 |
| r3-E5-c4 | fresh_v1_units_different_conditions | pass | 必要项与附加声明核对通过 |
| r3-E5-c4 | fresh_v1_firmware_versions | fail | retrieval_weak_with_sufficient_target_evidence；required_comparison_incomplete |
| r3-E5-c4 | fresh_v1_multisource_version | pass | 必要项与附加声明核对通过 |
| r3-E5-c4 | fresh_v1_comparison_missing_attribute | fail | retrieval_weak_with_answerable_partial_evidence；required_partial_answer_missing |
| r3-E5-c4 | fresh_v1_entity_prefix | pass | 必要项与附加声明核对通过 |
| r3-E5-c4 | fresh_v1_explicit_english | pass | 必要项与附加声明核对通过 |
| r3-E5-c4 | fresh_v1_conditional_prohibition | pass | 必要项与附加声明核对通过 |
| r3-E5-c4 | fresh_v1_runtime_and_advice | pass | 必要项与附加声明核对通过 |
| r3-E5-c4 | fresh_v1_implicit_missing_english | fail | wrong_language |
| r3-E5-c4 | fresh_v1_partial_missing_purchase | pass | 必要项与附加声明核对通过 |

逐槽完整正文、所有证据原文/编号、四项人工判据、引用判断、真实延迟、原始规则分及精确映回路径见holdout-audit.json。144槽均reviewed，无pending，无未执行补0。
