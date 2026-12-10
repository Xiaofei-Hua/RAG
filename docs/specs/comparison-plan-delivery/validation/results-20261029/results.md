# Real API Diagnostic Results

冻结907b338，2026-10-29，原6题/57资料、三轮AB/BA/AB、36完整API。独立全文审计E8=15/18、E10=18/18；3个Cobalt修复，其他15配对完整正文、实际kept全文/编号与实际HTTP输入完全相同，0质量退步。

| Metric | E8 | E10 |
|---|---:|---:|
| Client checked body P50 (all18, ms) | 1548.914770 | 1146.859328 |
| Client checked body P95 (all18, ms) | 3989.361791 | 4076.875248 |
| Physical generation calls | 18 | 15 |
| Whole answer quality | 15/18 | 18/18 |

P50 -25.96%，P95 +2.19%；如实保留尾延迟增加，均满足冻结门槛。适用Cobalt三次受检正文182.49/153.67/154.32ms，对照2219.10/2085.93/2085.16ms；程序输出完整原0.9→3240、各压力和明确缺测、大小关系、同压不可推断及对应引用。三个模型span均None，实际调用0，不冒称0ms模型推理。其他问题仍单次生成，无额外judge/修补调用。33真实生成+6独立native预热完整保存。

原自动规则Sable误报false、E8 Cobalt误报true及六runner_exit=1原样保留；依据独立全文manual而非关键词。Fast grounding仍unknown/None、judged0，不伪造模型语义核验分数。原SSE complete_body=false、usage=None保留，实际stop+[DONE]和完整API已核。

PASS仅授原42广覆盖回归资格。独立新12尚未揭示，默认保持false；未授第3/4步。原始数据、独立逐槽审计和所有分母见本目录。
