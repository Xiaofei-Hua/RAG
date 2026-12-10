# Results Defender — Grounding Contract Only

**Date:** 2026-11-06  
**Decision:** **EXPERIMENT_FAIL_STOP_K1**。保留thinking与旧预算、仅开启single契约的精确因子未恢复有效核验，保持off并收束；不进入本方案后续新题/API资格。  
**Completion:** 四场均finished、16/16逻辑槽observed、各exit_code=0；exit0表示完成采样，不是质量通过。  
**Scope:** 独立审阅全部结果、27条实际HTTP输入/输出与运行收据；未读取另一结果评审、未调用模型/GPU、未修改tracked文件或HEAD。

## All Slots

原始根目录：`data/eval/readiness-integration-20261106/grounding-contract-only-thinking-v1/observed`。表内为原逻辑槽完成耗时（秒），不是合格判定时延。T2=两次SDK ReadTimeout；E=HTTP200/stop但content为空；T+E=首次超时、重试空正文；这些全部保持None。

| Frozen input | r1 K0 | r1 K1 | r2 K1 | r2 K0 |
|---|---|---|---|---|
| legacy_intro（manual-only） | None / T2 / 120.483 | None / E / 39.248 | None / E / 59.898 | None / T2 / 120.608 |
| legacy_fact（whole manual-only；8W/9h为真） | True / 28.466 | None / T2 / 120.573 | None / T2 / 120.449 | True / 34.138 |
| zero_relation_wrong（False硬标签） | None / T2 / 120.506 | None / T2 / 120.532 | None / T2 / 120.574 | None / T2 / 120.539 |
| zero_relation_correct_existing（True硬标签） | None / T2 / 120.480 | None / T+E / 119.916 | None / E / 59.881 | None / T+E / 120.573 |

K0有2/8可解析判定、6/8未知；K1为0/8可解析判定、8/8未知。**未知不是False，也不是已证实的数学误判。** 两臂的两个零值硬标签都未取得可用判定，不能宣布候选正确拒绝错句或支持对句。

## Manual Labels and Reasons

K0两轮legacy_fact的完整rationale相同：片段1记载赤砚8W负载下运行9小时，与声明事实一致。该事实分项有支持，理由没有声称片段提供文件名映射；但整句包含原context无法核验的文件名，仍按冻结前manual-only边界记录，不能扩成“完整来源已验证”。定位：r1-K0、r2-K0各自model-http-responses.jsonl:3。

K1对应两槽均双超时，没有bool或理由，**不是**因文件名映射缺失作出的合理保守拒绝，也不是否定8W/9h的语义错误；它是相对于K0可用事实判定的重复可用性退步。事前标签修正没有把运行时None变成合格答案。

intro的离线expected=null只表示不强设真假，仍需有效结构化判定与可审理由。K1虽在39/60秒左右返回，但content为空、只有reasoning，没有可供调用者使用的结论。其余空响应同理；不得从reasoning中的supported意向或零值换算片段抽取替代答案，也不得把早空答记成提速。

## Actual Costs and Input Boundary

- 16逻辑槽对应27物理HTTP：K0为14，K1为13；合计11次额外SDK尝试。20条ReadTimeout，7条HTTP200/完整响应；后者只有2条有效JSON，另5条content为空。模型操作记录的completed也不能替代有效判定。
- K1四个空正文响应的reported completion分别为3789、5704、5826、5699 tokens；最后K0正确零值空正文为5799。多次超过请求字段4096，继续证明旧wire字段不等于兑现的有效cap。本轮没有修预算兼容。
- 已收到usage的7个响应中，K0 reported completion合计11745，K1合计21018；20条超时没有完整usage，因此这些不是全成本token总量，不能据此断言完整成本比。K1少一次HTTP也不能抵消有效判定为零。
- 27份实际payload均保留完整原claim/context，模型、T0、stream=false及max_completion_tokens=4096一致；两臂无reasoning_effort=none或max_tokens映射。K0引导/事实输入逐字段等于冻结原请求，K1使用同一现行single指令与schema；离线expected、来源追溯与分项标签未送入模型。
- 四场同版本0.24.0-format-backport、同digest、4096上下文、size=size_vram=8649499264；各一次空输出load预载，完成后unload。HEAD前后均f834a7e0234d509c61fb10b5bca7386dd4ae8aa7，cache_hits=0，未发生环境失效或实验级补跑。

空正文定位：r1-K1/model-http-responses.jsonl:1、7；r2-K1:1、6；r2-K0:7。各完整原文与理由留在这些收据中，不复制巨大reasoning。

## Frozen Disposition

design.md的成功条件要求两个零值硬标签在两轮正确且可用，并有可用性恢复或有效核验耗时改善。K1未满足：没有任何可用核验，且事实控制出现重复可用性退步。因而是本精确因子的实验失败，**不是**8条新语义错判、不是label=null自动通过，也不是从失败分母中挑选早返回的速度胜利。

结果仅约束本机旧引擎、当前single指令+schema、thinking及旧预算这一组合。它不把先前no-think数学失败混为同一因果，也不否决独立新版并行或CONTROL路线；更不能单独证明prompt或grammar哪一个导致长思考。停止本因子，不追加措辞、轮次或同题补跑；默认与发布边界保持不变。
