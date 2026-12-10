# Critic Review — Comparison Plan Delivery

**Date**: 2026-10-29  
**Scope**: requirements REQ-001–005、design当前v2、tasks；静态核对numeric/comparison、Fast三入口、evidence转换、profile及预算/输出检查。  
**Mode**: 完整critic。未改生产或HEAD，未运行模型、测试或业务helper。

## Verdict

- Critical: 0；High: 2（均已采用设计替代方案）；Medium: 0；Low: 0。
- **当前无剩余设计阻断，可以进入红测试及实施。** F-01/F-02为`defended-with-alternative`，不冒称已closed；修复实现、验证/永久回归及提交四列仍待实施阶段完成。真实质量、适用率、零生成收益与默认资格均未授予。

**praise (non-blocking)**：方案将已确定的事实直接控制整份正文，完整计划前不调用生成模型；没有给模型再次填写同一数值，也不将任意自由解释拼在正确关系旁。新完整语法、旧路径退回和本次kept来源保持局部范围，符合当前核心瓶颈。

## F-01 — Built-in General Equality Rejected the Actual Default Configuration

- **id**: F-01
- **severity**: High；模板§2(a)配置适用边界未闭合。原默认加载路径就会回退，目标零生成机制不可达；不是安全或None契约Critical失效。
- **location**: 初版design Complete Task Grammar；当前`design.md:15`。依据`core/prompts/domain_profile.py:289–309,340–362`及`data/profiles/general.yaml`。
- **symptom**: 原要求active profile完整等于`DomainProfile.general()`。实际默认加载general.yaml，其中refusal_message/部分关键词与内置defaults不同，因此正常默认配置也不满足条件。
- **impact**: 候选全回原E8生成，既不能修复真实转换遗漏，也不能省调用；只以工厂构造profile的测试会漏掉真实默认路径。
- **root_cause**: 将完整内置默认对象误当成仓库实际加载的默认配置。
- **recommendation**: 采用当前替代：name=general、空section_template、完整prompts等于`DomainProfile.general().prompts`；不以可变active文件自比。其余路由/拒答字段继续由既有路径处理，免责声明和PII继续finalize。
- **verification**: 当前第15行已准确落实；实施时须有实际loaded general正控，以及任意定制prompt/非general/领域结构负控。只读确认默认YAML无prompts覆盖，`general()`与加载路径均经from_dict注入同一纠错规则。
- **status**: defended-with-alternative；主线已修订、独立defender接受，设计层解决，未标closed。

## F-02 — Prepared Evidence Could Lose the Signal That a Record Was Truncated

- **id**: F-02
- **severity**: High；模板§2(a)证据边界未闭合，直接影响新热路径“全记录已消费”的正确性。
- **location**: 初版design Evidence Proof；当前`design.md:20,35`。依据`core/retrieval/evidence.py:114–162,302–378`及`core/fast_mode.py:167–176`。
- **symptom**: `document_to_evidence`将正文截为4000字符并标degraded，`evidence_to_document`不保留顶层degraded；Fast只返回kept/context/publication。合法测量前缀加空白填到4000，再附条件/版本说明时，截断后的kept可能完整匹配新语法，但原文仍有未消费限定。预算丢块/child替换也不能由当前kept独立证明无丢失。
- **impact**: 新分支会把不完整记录当成完整证明，绕过原模型直接交付遗漏限定的答案。该问题由并行defender指出，本critic独立逐行复读确认。
- **root_cause**: 全记录证明建立在已转换的kept上，准备过程的裁剪/替换信息已丢失。
- **recommendation**: 采用当前替代：新`_planned_result`额外接本次原documents，仅检查原/kept数量及逐项完整page_content完全相等；不等或缺原documents则无计划。事实仍只来自kept，不恢复被裁掉的内容；旧prepare/evidence及旧生成不改。
- **verification**: 当前第20/35行已落实该局部资格边界。实施永久回归覆盖4000后置限定、丢块、child替换/重排触发原路径；完整短记录正控仍进入计划。无需新增通用metadata校验。
- **status**: defended-with-alternative；主线已修订、独立defender接受，设计层解决，未标closed。

## Remaining Design Assessment

| Boundary | Assessment |
|---|---|
| Entire question | 新语法必须fullmatch整问，不使用现有typed/numeric非None代替任务覆盖。额外保修/原因/属性/语言或格式尾句回原路径；有限实体和属性集合不按样本名硬编码，范围可执行。 |
| Entire relevant records | 两个相关主体各恰好一份完整受支持记录；第三相关记录、重复/多主体、未消费条件/版本/否定均无计划。结合F-02原/kept检查，不从裁掉内容或文件名补事实。无请求实体的证据不参与数值证明，原workflow/coverage仍优先。 |
| Values and citations | 原值/单位、转换值/目标单位、关系及证据序号从同一已校验记录生成；复用现有Decimal和归属，不改旧helper。原始证据字符串保留，不能把casefold片段冒称原文。负/零/相等正常表达，未知不填0。 |
| Conditions | 显式同静压追问需双方明确静压；缺失回旧路径。不同静压保留记录值关系但不判同静压优劣；相同静压也仅限该记录条件，不泛化其他工况或整体性能。同静压缺测与实际测量矛盾则回旧路径。 |
| Complete delivery | 渲染必含原值、实际换算说明、引用、明确关系及应答条件，不再附自由模型解释。新flag默认false，在coverage及空证据检查之后、get_llm之前成功返回，设计上确能省去一次生成；不宣称检索/embedding无成本。 |
| Failure and publication | 无计划/解析失败回原一次生成；预算失效不能被吞成LLM回退，取消传播。输出仍经原finalize/PII，stream只发同一sanitized正文；失败安全结果不计质量通过。grounding保持None、judged=0，不伪造全语义认证。 |

## Validation Adjudication

先完成已列真实中英golden、整问/全记录正负边界、三函数与JSON/SSE的0/1调用、同正文、预算/取消、None及请求隔离红绿，再做独立实施评审。此处的核心证明是完整正文由计划必然构造且适用路径不取得生成模型，不再以“提示进入请求”代替效果。

新小试另冻0/1调用协议合理：E8对E10，同六题三轮，原57语料及manual，六次原预热。候选18/18整题合格且无逐项回退后才授下一阶段；原E8转换失败不能降低候选要求。全部18槽受检正文P50/P95≤1.10及适用题收益分列，未适用/失败留原分母；无模型span时model_latency=None，实际调用数0是真实省调用，不是一次推理的0耗时。

现阶段只允许进入红绿实施；原42与独立新12、同轮9F/c1/c4及正式质量成本资格仍待相应冻结与实测。窄语法的收益受实际覆盖率限制，应如实报告，不推广成全部比较或Thinking故障已解决。第3/4步及另一生成解码设计不并入本轮。

## Manual-only Adapter Review — 2026-11-06

独立冷路径评审见[报告](manual-labels-critic.md)，无新增finding，允许最小缺标签返回None修复及定向验证。原产品评审结论保持。
