# Design

## Cause and Scope
原Fast和Deep虽然共用generate_system/human，却只有Fast接入了引用、整问重读、有据直接作答及比较结论规则。独立12诊断证明Deep直接none会稳定漏关系；该失败不能用99%原始首token收益抵消。新的假设是把已存在的完整回答输入契约用于Deep最终资料组织，保留前面的规划/检索/grade和后面的NLI；这比同时维护两份不同质量约束更一致，但仍需实测而非宣称确定保证。

当前只做12槽诊断，不改生产。基线A为上一轮相同两份原实际Thinking最终生成payload。G2为现有 core.fast_mode._get_prompt 在完整evidence-led策略下的原生产模板输出：citation=true、reread=true、evidence_led=true、compact=false、numeric=true、answer_contract=false；不改任何模板字句。用原original_case.query和原消息中的上下文字符串构造，不引入期望答案。两个题都是非体积流量，不触发numeric helper；全部原证据定界/编号/文字和原问题必须作为完整子串保留，不能减少来源。

G2只替换messages及设置reasoning_effort=none；temperature0、model、stream、legacy4096字段、引擎、原6 warmups及共同60秒界限不变。这是“现有完整规则+none”的组合假设，不把全部收益归给某一句或参数。当前程序ComparisonPlan仍只在Fast正式路径，本诊断G仍恰好一次生成，没有后置补结论/追加judge/重试。

2原已曝光题×A/G×3轮=12生成，AB/BA/AB，6 fresh worker及原16token native预热；串行、无其它模型或测试。复用已审临时probe的candidate_overrides，新G分支与N使用同一覆盖逻辑。freeze前通过实际HTTP MockTransport证明只有messages/reasoning_effort差异、输入上下文与原问题完整保留、无新题外事实；旧N和温度S回放保持。

## Quality and Metrics
G须6/6整题正常结束、原manual逐项成立，无配对质量退步。两臂全6首正文可测时用线性(N-1)q，G/A原始首正文P50<=.8、P95<=1.05；有缺项时完整分位None，只有G同题3/3完整质量且A至少一次失败可作可用率改善。所有新增文字也必须有依据，内部标记/特殊token不合格。生成完成耗时和原始firstbody分开；无应用检索/NLI时不能冒称用户受检首段收益。

原失败N12、调温24保持原样，不改写或拼接最好答案；不使用其成功子集当新分母。两方独立设计+探针实施复核后冻结输入/HEAD，独立全文审阅。小试失败停止此路线扩大；通过才设计正式共享builder与Deep用途隔离（sync/async/SDK/Fallback一致，defaultfalse），并验证更多问题、来源核验、实际API及留出。

## Invariants and Rollback
诊断无生产状态/接口/持久化新契约，无额外模型轮次。API密钥不进记录，actualpayload沿既有安全observer。无新默认；临时脚本只在tests/integration归档后清理。第3/4步的原质量、混合排队与段落安全条件不减；不能直接将更快未受检文字先展示。

## Revision v2 Before Any Real Call
先前protocol-v1及review保留为未执行G1 compact草案。84广回归新证据已证明compact五项整题失败，故不启动G1的12模型诊断；采用protocol-v2 G2，唯一相对G1的输入变化为既有full evidence_led规则替代compact，未增加任何新句。原完整context/query、温度/预算/模型/12+6/全6质量门槛保持。当前两题均无numeric derived，full消息等于已有E6生成规则。实际臂代码仍G，protocol标识明确v2；不混合未执行G1和新G2。待两方修订及实际payload验证审查后才能首调。
