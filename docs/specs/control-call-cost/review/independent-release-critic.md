# Independent Control Release — Critic

## Decision

认可将CONTROL独立评估交付的方向，**不以失败18因素组合或全系统8/8完美阻断独立控制收益**。本设计新增Critical/High发现0；当前尚未形成最终默认充分性结论，因为fresh同输入控制配对尚未全量审核，legacy预算边界也需要既定实际smoke确认。只需完成以下具体缺口，不另开泛QA门槛。

## Evidence and Attribution

已读`control-call-cost/requalification-results-v2.md`及原两份最终独立报告。旧D2/C2确是CONTROL单因子36次实际API：18配对最终正文、generation输入及逐claim检查一致，控制隐藏思考减少，P50−67.29%、P95−60.60%，无新增实质退步。只有6个不同已暴露问题，且使用共同优化后的generation/judge；原“默认关闭探索通过、未具备默认资格”的标签保留。67%不能直接宣传为原默认legacy全链收益。

fresh P0/U5中的**完整实际payload只差reasoning_effort**的intent/grade，可提供新题上的直接控制观察。配对须保留所有实际调用、失败、回退、重试和未匹配输入；U5省略grade不是CONTROL省调用，检索证据/提示/预算不同的grade不是同输入因果对照。它是已失败整体试验的事后组件分析，不是重新认证18因素组合，也不是新前瞻CONTROL-only全API留出。

源码`models/llm_models.py:175–224`支持限定：CONTROL只影响本地intent/grade，fast/generate/judge由其它独立开关决定；全局token兼容关闭时不改预算字段，BadRequest回退仍检查工作预算。`core/intent/classifier.py:119–133`的planning用途独立；拟交付其余实验开关全false，范围可实现。Fast实录无intent/grade调用，因此其32槽既不证明也不反证CONTROL，也不能声称CONTROL使Fast变快。

## Exact Remaining Work

1. **完成正在运行数据的全量组件配对。** 当前已只读核P0 Thinking r1的8个intent与8个grade：均status200、rag_query/yes，按相应原问题/实际证据语义合理；此时尚无完整已审候选配对。新题上的等价输出须确认分类、相关性、可选retrieval_only、解析/None、retry/fallback以及实际路由。不能只选成功配对或相同的最终回答。
2. **把置信差异放回legacy状态解释。** 不要求模型数字一致或全分1，但须保留外显confidence及等级影响。intent数值会影响chat路由阈值、GenerateSkill在弱检索时的A/B分流和复合confidence；不能仅用同时改变其它因素的U5最终route证明CONTROL-only无影响。沿P0实际检索/grounding状态核对相关阈值；P0最终状态缺失则保持未知，不填0。旧-.01/-.006外显差异已经说明“数值不同不是自动失败”与“影响不能隐藏”可同时成立。
3. **两条现有预算边界smoke足够具体。** 刚完成的Thinking r1-P0八题均是180s安全预算终态，质量有效首正文全部None；其中ih2_01已完成生成后卡legacy judge，ih2_06卡生成。控制提速会增加剩余工作预算，旧36和其它17因素也改变了generation/judge的U5均不能单独证明这两个legacy终态。待当前测量结束后，仅用这两个已有输入、原完整资料和180s预算，P0其它flags全false、只开CONTROL，各一次真实API确认即可，并入设计已列的实际smoke。可以仍安全超时；重点是控制实际生效、原生成/检查政策不变、剩余预算变化没有导致新的错误正文/路由或绕过发布。不得将安全消息当有效TTFT，不要求这两题必须变为完美答案，更不追加8/8或18因素矩阵。主线程已接受此最小范围。

若fresh有真实控制语义差异，按具体错误及下游影响裁决；若只有未匹配grade，先说明被跳过/证据不同的原因，确需补证时只用对应实际P0输入，不默认加整套题。局部等价不能宣称通用语义等效，但有限配置交付也不需要证明任意输入永不出错。

## Release Boundary

上述组件语义与两条实际集成边界确认后，可据旧单因子全链、fresh有限新题组件证据及既有合同测试独立作狭窄CONTROL交付决定；收益报告以控制等待/成本降低为证，legacy完整可用性及速度按实际smoke如实保留。正式三段式、可逆匹配runtime/配置与既有回滚流程按设计推进，生成/检索/judge候选保持off。原v2 FAIL、E3及其它历史标签均不改判，Step3/4不绑入本因子。

本次仅设计/证据决策；未开启默认、未改源码/协议/HEAD、未运行模型或测试，只写本ignored报告。后续全量control配对与smoke尚不能在此预先记PASS。

## Fresh Control Evidence Update

Thinking完成r1 P0与两轮U5后，已逐条核全量实际控制收据：r1的8 intent+8 grade共16对payload只差reasoning_effort，语义均正确；r2首题部分P0另有2对同输入控制收据，未完成QA终态不被补造。其它r2 P0未执行保持未配对。50个实际控制输出均为合理rag_query/yes，未有解析/回退错误；02/06 intent .98→.95保留。r1控制elapsed合计185.171→13.516s（减少92.70%），属于组件成本证据，不是legacy整答速度比率。完整清单见independent-qualification-v2/review/critic-thinking.json。该数据支持CONTROL独立决策，已接受的两条legacy预算边界实际smoke仍未运行，本报告不预先记为通过。
