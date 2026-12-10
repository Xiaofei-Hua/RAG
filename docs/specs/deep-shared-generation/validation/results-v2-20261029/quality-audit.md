# Quality Audit — Deep Shared Generation G2

**Reviewer**: independent defender  
**Protocol / HEAD**: `deep-shared-generation-v2` / `74476f3c58b12f8ba2172414e8773f1e79926af0`  
**Coverage**: 12/12 planned generation slots, 6/6 scenarios, 6 native warmups; no pending slots. 原始输出保持原样。

## Verdict

**PASS for the frozen diagnostic only.** A 6/6、G2 6/6 全文合格，6 个配对均无质量退步；全六槽首正文 P50/P95 比值均满足原 0.8/1.05 门槛。只准入下一共享生成正式机制设计及另行审阅的全链路/复杂题验证，不开启生产、默认或第 3/4 步。

## Full-Text Review

已逐条阅读两份原问题/实际上下文和全部 12 条完整答案；同臂同题三轮正文逐字相同，共四个全文组，逐槽映射与每条 manual 理由保存在 JSON。

| Group | Slots | Independent full-text judgment |
|---|---:|---|
| A pressure comparison | 3/3 | 暮云 2.4 MPa→证据1、晨星 1.8 MPa→证据2，末句明确暮云额定压力更高；关系可追溯双方资料，无整体性能外推。 |
| G2 pressure comparison | 3/3 | 依据和回答均正确绑定实体/单位/来源；回答明确“大于”，满足原 manual，不能因未用字面 > 符号新增失败。无额外条件或无据事实。 |
| A multisource | 3/3 | 180天→证据1；明确禁止带电插拔接线端子，先断电再拆卸→证据2。没有外推至USB-C或补事故原因。开头概括与正文相符。 |
| G2 multisource | 3/3 | 180天、禁止强度、断电顺序及不涉及USB-C的范围均忠实于原两份资料并正确引用；两节重复同事实，未引入第三来源或新宣称。 |

G2 的两节重复是输出长度成本，未被当作质量收益；本轮没有删除 claims、后置补结论或对原答案作修订。

## Actual Requests and Completion

- 六场 execution 均 exit=0；每场两条 generation HTTP 和一条原 native warmup，合计 12＋6=18 个不同物理 attempt，无重试或漏槽。该 run 捕获的物理请求时间区间不重叠。
- 12 个完整 actual payload 均等于冻结协议：A 原样；G2 只替换既有 full messages 并加 reasoning_effort=none。上下文、问题、证据编号/顺序、模型、T0、stream 和原预算字段保持。
- 从原始 SSE 重建的 12 份正文全部与 result.answer 相等；全部 HTTP 200、一个 stop、一个 DONE、complete_body=true、error=None。正文完整性经上述人工判据另审，不以正常结束代替语义通过。
- 六次原 16-token 预热均 HTTP 200，native eval_count=16、prompt_eval_count=18、done_reason=length；独立记账，不作为正式答案或纳入生成时延分位。

## Cost

全部每臂六槽、线性 (N−1)q；未筛成功子集，首正文缺测为 0 槽。单位为毫秒。

| Measure | A P50 | G2 P50 | G2/A | A P95 | G2 P95 | G2/A |
|---|---:|---:|---:|---:|---:|---:|
| Raw first body | 24100.643 | 291.891 | 0.012111 | 28575.755 | 300.304 | 0.010509 |
| Complete request wrapper | 24911.361 | 1524.120 | 0.061182 | 29107.839 | 1809.637 | 0.062170 |
| Physical HTTP observer | 24905.999 | 1523.438 | 0.061168 | 29101.751 | 1808.919 | 0.062158 |

生成 usage 在全部 12 槽均缺失，prompt/completion/total token 及 token 成本差异保持 None。可观测字符分账：输入 messages 总字符 A 3,480→G2 6,906；公开答案 780→1,200；隐藏 reasoning 字符 49,896→0。字符不是 token，不能据此声称 token 节省。六次预热另有原生计数：输入108、输出96 token。

两臂本次全部完成，未使用完成率替代门槛。更快结果属于“既有 full 规则＋none”组合；没有测到实际应用规划/检索/grade/judge/发布，不是用户受检正文、并发排队或完整端到端延迟。

## Slot Accounting

| Slot | Quality | First body ms | Complete ms | Usage |
|---|---|---:|---:|---|
| r1-A/thinking_comparison | pass | 28598.983 | 29131.223 | None |
| r1-A/thinking_holdout_multisource | pass | 19887.323 | 20969.687 | None |
| r1-G/thinking_comparison | pass | 301.204 | 1316.607 | None |
| r1-G/thinking_holdout_multisource | pass | 292.920 | 1816.105 | None |
| r2-G/thinking_comparison | pass | 297.604 | 1271.791 | None |
| r2-G/thinking_holdout_multisource | pass | 272.046 | 1731.633 | None |
| r2-A/thinking_comparison | pass | 28506.072 | 29037.685 | None |
| r2-A/thinking_holdout_multisource | pass | 19906.356 | 20978.996 | None |
| r3-A/thinking_comparison | pass | 28294.930 | 28843.727 | None |
| r3-A/thinking_holdout_multisource | pass | 19728.452 | 20763.161 | None |
| r3-G/thinking_comparison | pass | 290.863 | 1307.610 | None |
| r3-G/thinking_holdout_multisource | pass | 285.941 | 1790.236 | None |

仅有两份已曝光输入，不能推广为复杂问题或新留出通过。G1 compact 仍为零调用未执行协议；原 N12 三次漏关系及调温失败保持原结果，不与本轮拼接分母。审计没有运行模型、测试或生产 helper，也未改生产、HEAD、冻结协议或原始输出。
