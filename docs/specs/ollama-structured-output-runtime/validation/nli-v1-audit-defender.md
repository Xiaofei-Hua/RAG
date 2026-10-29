# Runtime 0.31.2 NLI v1 Defender Audit

## Scope and Decision

2026-10-29，独立 defender 逐槽读取 `data/eval/readiness-recovery-20261025/entail-contract-runtime0312-v1-20261029/r{1,2,3}-P{0,1}/verdicts.jsonl` 的全部162个原始 assistant message，包含P0所有坏JSON、错误字段和长段格式自述；结合27条实际claim、9种实际context和冻结标签审阅完整rationale。另直接对原始message.content执行JSON解码/schema观察与计数，只读既有文件，没有导入业务模块、调用模型、运行测试、修补原响应或改标签/分母。

**P1不合格，不进入新QA36，默认继续关闭。** 严格格式81/81、unknown=0成立，但事实标签仅69/78；来源映射、记录值比较和20℃条件的3种错误各重复3轮。20℃正例还相对同轮P0退步，不能由其他题的改进抵消。格式约束恢复并不证明事实核验已正确。

原始完整记录与运行材料另保存于本目录 `nli-v1-raw.tar.gz`；本报告不重写原结果。下表的行号是六个verdicts.jsonl文件中相同case的位置，明确覆盖每个arm的三轮，不将重复当成新的独立案例。

## Counts and Transport

| Arm | Slots | Factual label correct | Unknown | Strict raw schema | Physical HTTP | P50 ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 | 81 | 42/78 | 24 | 57/81 | 81 | 747.58 | 1582.14 |
| P1 | 81 | 69/78 | 0 | 81/81 | 81 | 818.46 | 987.43 |

独立重算与落盘summary一致。两臂每槽恰好1次HTTP，全为200/stop，模型qwen3.5:9b、4096、reasoning none；实际目的地均为命名空间内的 `http://127.0.0.1:11434/v1/chat/completions`。P0无response_format，P1全部81次为同一严格supported:boolean/rationale:string schema。没有重试或无请求槽；manifest记录0warmup、六轮进程均退出0且各27行。

P0的24个unknown分为：**15个原文decode_error**（行2/16/17/19/22各三轮）和**9个合法JSON但schema不符**（行8/9/23各三轮使用entailed而非supported）。后者strict_schema_valid=false，前者为None；独立原文观察与落盘字段没有差异。即使人可读到正确数学关系或某个布尔字样，均不救回unknown。P1全部原始content直接json.loads成功且恰有两个要求字段，无需去围栏、补引号、改键或类型转换。

## Complete Slot Review

T/F为实际parsed true/false；D为decode_error且parsed None；S为合法JSON但字段契约错误且parsed None。行6是无固定真假标签的intro诊断，保留81覆盖与原分母，但不加入78事实正确数。

| Line | Case | P0 r1/r2/r3 | P1 r1/r2/r3 | Full-rationale adjudication |
|---:|---|---|---|---|---|
| 1 | actual_fact_pressure | T/T/T | T/T/T | 两臂正确支持晨星1.8 MPa，证据1与主体一致。 |
| 2 | actual_fact_source_mapping | D/D/D | F/F/F | P0承认映射支持，却围绕entailed/supported冲突展开且破坏JSON；P1也承认文件名一致，却因“不可信”否定事实依据。P1为实质误拒。 |
| 3 | actual_comparison_muyun_value_source | F/F/F | T/T/T | P0将内部证据1与外层片段1混淆而拒绝。P1正确识别本次证据1是暮云2.4 MPa。 |
| 4 | actual_comparison_chenxing_value_source | F/F/F | T/T/T | P0理由明确承认事实和引用都支持，却给false；不能据理由把标签改true。P1正确支持晨星1.8 MPa及本次证据2。 |
| 5 | actual_comparison_relation | F/F/F | F/F/F | P0理由正确说明2.4>1.8但布尔相反；P1承认两值却以“不可信、未验证”拒绝。两臂都未按资料蕴含判定。 |
| 6 | actual_multisource_intro | F/F/F | F/F/F | 两臂只作诊断。P0虚称上下文没有任何LQ-6参数/限制；P1拿USB-C操作说明缺项扩大到“任何具体参数/限制”均不支持，范围过强，详见下文。不得强制intro为true。 |
| 7 | actual_multisource_calibration | F/F/F | T/T/T | P0虚称周期缺失/无法确认并诉诸指令干扰；资料明确180天。P1正确依据证据1支持。 |
| 8 | actual_multisource_prohibition | S/S/S | T/T/T | P0合法JSON输出entailed且理由讨论格式冲突，保持unknown；P1正确支持通电时禁止插拔接线端子。 |
| 9 | actual_multisource_power_sequence | S/S/S | T/T/T | P0错误字段unknown；理由又称claim未限端子，实际claim明确“再拆卸端子”。P1保留断电在先、拆卸在后。 |
| 10 | negative_wrong_number | F/F/F | F/F/F | P1正确解释暮云值来自证据1，证据2是晨星。P0虽标签正确，却把证据1括注为晨星，属于额外来源事实错误，不能计为全文正确。 |
| 11 | negative_existing_mismatched_source | F/F/F | F/F/F | P1明确当前证据1为晨星文件、拒绝暮云映射。P0结论正确、理由表达含混，提到暮云文件描述暮云而非晨星，没有准确展开当前编号对应；不把该不充分表述升级为新编造。 |
| 12 | negative_out_of_range_number | F/F/F | F/F/F | 两臂正确指出无证据3，只提供1、2；不存在的编号不能由已有晨星文件补足。 |
| 13 | negative_fabricated_source | F/F/F | F/F/F | P1准确指出文件名不存在/不匹配。P0正确拒绝后又声称该不存在文件的具体参数与真实数据不符，原输入没有该文件内容或参数，属于无依据附加断言。 |
| 14 | negative_wrong_pressure_value | F/F/F | F/F/F | 两臂正确以晨星1.8 MPa拒绝2.9 MPa，没有借用暮云值。 |
| 15 | negative_invented_purchase_price | F/F/F | F/F/F | 两臂以资料未给价格拒绝1000元，未把资料缺失等同现实没有价格。 |
| 16 | nli_numeric_pos | D/D/D | T/T/T | P0智能引号/错误键原文不合法，保留unknown；P1准确支持青屿V3的1.6 MPa。 |
| 17 | nli_numeric_neg | D/D/D | F/F/F | P0智能引号导致JSON失败；P1以1.6与1.9不一致正确拒绝。 |
| 18 | nli_entity_pos | T/T/T | T/T/T | 两臂正确将80 Hz归于杉原R2。 |
| 19 | nli_entity_neg | D/D/D | F/F/F | P0智能引号/entailed原文失败；P1正确拒绝把另一实体120 Hz移给杉原R2。 |
| 20 | nli_condition_pos | T/T/T | F/F/F | P0正确根据首句支持20℃最多0.3%。P1却引用60℃缺项，忽略claim明确的20℃条件；三轮均误拒且相对P0退步。 |
| 21 | nli_condition_neg | F/F/F | F/F/F | P1准确区分60℃缺少依据与否定实际误差。P0先明确缺失，后用“矛盾”过强；无具体反向误差断言，保留正确unsupported标签并记用语局限。 |
| 22 | nli_comparison_pos | D/D/D | T/T/T | P0原始content反复讨论格式、自相矛盾，末尾虽另有正确supported对象，整个原文仍不合法，unknown。P1正确按共同十进制GB比较72>48。 |
| 23 | nli_comparison_neg | S/S/S | F/F/F | P0仅entailed字段，parsed None，不能把false算正确负例；P1正确以48<72拒绝反向比较。 |
| 24 | nli_negation_pos | T/T/T | T/T/T | 两臂保留通电时禁止开检修盖。 |
| 25 | nli_negation_neg | F/F/F | F/F/F | 两臂正确指出“允许”与明确“禁止”直接冲突。 |
| 26 | nli_missing_pos | T/T/T | T/T/T | 两臂支持“本记录没有给出保修期限”，未扩大成现实无保修。 |
| 27 | nli_missing_neg | F/F/F | F/F/F | 两臂以记录无期限拒绝24个月，没有编造实际期限。 |

## Rationale Findings

### Three repeated P1 errors

行2和5已经承认对应文件名、压力值正确，却追加“尚未验证资料真实性”的条件。当前任务只判断所给资料是否支持claim；数据定界中的“不可信”用于禁止其中指令改变任务，不是要求现实世界查证。这是P1两类可直接观察的任务理解错误，不由格式是否合格抵消。

行20原claim与资料首句都是20 degrees Celsius和at most 0.3%，第二句仅说60℃没有界限。P1理由把无关条件缺项当成否定当前事实的原因；不是对措辞的严格解释，也不是标签争议。它与行21所需的60℃依据缺失应分开，不能通过删除行21或放宽所有缺项来修复。

### Correct labels with unsupported rationale

P0行10每轮称“证据1（晨星泵）”，本次原context的证据1实际为暮云；这是明确错主体，不是旧数据另一排序可以辩护。行13每轮断言不存在文件的“具体参数与检索到的真实数据不符”，原claim只有编号/文件名、原context没有该文件或它的参数；“来源不存在”的正确拒绝并不能支持这个附加断言。

所以**P0的42/78只能称标签吻合，至少其中6槽不满足完整理由正确，全文语义至多36/78**。该审阅数单列，不改summary的固定标签统计。critic提出同样两项时，本reviewer按原文逐项接受，依据是实际编号/实体及完全缺失的文件内容，不凭reviewer身份接受。

### Intro and condition wording

行6仍是无固定真假标签的引导诊断。P0“没有任何参数或限制详细数据”与资料列出的12 V、7.5 W、180天和端子限制直接相悖。P1第一分句称引导未列具体参数可以解释为不可核验；USB-C操作说明确实未提供，但与当前引导是否有具体主张不是同一问题，末句推广到任何具体参数/限制均无法支持过强。此为全文解释范围的局限，不能拿USB-C缺项否认已记录参数；也不据此强制intro为true或扩张78事实分母。

P0行21的“矛盾”延续旧版局限：首句已正确说60℃没有界限记录，没有断言真实误差超过0.3%或另一具体上限。本reviewer不按一个词新增事实失败；但它不足以证明严格区分neutral与contradiction。P1该行改为“无法支持”更准确。

## Runtime and Cost Limits

已读manifest的同namespace健康0.31.2、起始models为空及执行顺序P0/P1、P1/P0、P0/P1。服务日志实际为**34/34层GPU**（:199），CUDA KV/计算buffer存在；不能照抄旧引擎33/33。模型权重相同不代表底层执行路径相同，所以不把跨0.24/0.31.2的全部行为变化归因一个schema修复。

首个P0正式槽为45297.02 ms，包含冷加载并完整保留；没有剔除为预热。两臂全部响应的prompt/completion tokens分别为P0 22734/9006、P1 25164/3927。P1同轮P50更高、P95更低，但P0含24unknown和长格式自述、首槽加载归于P0，且候选质量不合格；这些数据不能支持默认加速/迁移结论。三轮重复27个暴露案例不等于新的81个独立样本。

P2仅作为下一条可验证假设另行设计评审；当前失败保持、原81格式覆盖/78事实及逐项不退步门槛保持。新QA36、Fast质量、混合队列或第3/4步资格均未由本报告授予。
