# Legacy Confidence Audit

Scope: fresh v2 已实际观测的control-only候选边界，非U5总质量资格。

实际intent均rag_query；仅ih2_02/ih2_06从.98变.95，其它为.95，所有grade均yes且同完整输入。原legacy chat.py的JSON/SSE路由阈值均LOW_INTENT_THRESHOLD=.5；GenerateSkill弱证据分流同阈值。因此.98→.95不会跨路由或弱证据回退阈值。shared_state仍保留实际数值，不捏造一致。

GenerateSkill复合置信原配置 retrieval=.4、grounding=.4、intent=.2；三项都已知时影响-.006。grounding不可用时实现将其权重加给retrieval，成为.8+.2，因此已知retrieval+intent时差异仍为-.006，不把未知当0。仅retrieval缺失而grounding+intent可用时才按.2/(.4+.2)得到-.01。原副分析把这两个条件混淆，已按独立defender指出的源码纠正；本次最终confidence均None，不用该计算填补终态。P0各题实际最终安全预算终态没有完整有效置信，故不声称新题最终等级/警示完全一致；两条C3集成确认会保留实际输出与终态。已完成D2/C2的18配对用户可见正文/等级/路由未回退的证据仍独立有效。

Code evidence: utils/env_utils.py LOW_INTENT_THRESHOLD; api/routers/chat.py use_rag (JSON/SSE); agent/skills/generate/skill.py _should_fallback_or_refuse and _compute_composite_confidence。只读审计，无源码/阈值更改。
