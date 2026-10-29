# Defender Report — RAG Decoding Root Cause

**Review date**: 2026-10-29
**Review target**: `requirements.md`、`design.md`、`tasks.md`、`validation/protocol-v1.json`，以及独立 critic 的 F-01。先独立读取设计、原始请求、原冻结题目与本地引擎证据，再交叉裁决。仅进行文件读取和离线 JSON 对象核对；未执行模型、测试或业务 helper，未修改生产或 HEAD。

## Independent Judgment

本设计可进入临时探针红绿与实施评审。它针对真实的无正文长推理成本，改变当前原生引擎确实消费的温度因子；没有将采样、提示、预算兼容和运行时迁移混成一项实验。四个已曝光请求、24 次单次生成及 6 次原生短预热与问题规模相称，不需要再加模型预检或重复完整生产矩阵。

当前 **0 Critical、0 High；1 项 Medium 方法口径已按设计修订解决，无剩余设计阻断**。这不是立即执行许可：原计划中的临时探针验证和实施评审仍须完成。也不预授真实质量、生产延迟、QA/新留出或第 3/4 步资格。

## Direct Input Review

对下列四个 `actual_payload` 与对应原始 JSONL 行的 `payload` 做完整对象核对，均相等；四个 `original_case` 也分别与原 `judge-intro-rationale/validation/thinking-qa-protocol-v1.json`、`fast-conversion-attribution/validation/diagnostic-protocol-v1.json` 的整题对象相等，包含完整人工标准。

| Frozen input | Physical source | Full quality obligation retained |
|---|---|---|
| Thinking comparison | `judge-intro-qa-v1-20261029/r1-I1-c1/thinking-c1/model-http-responses.jsonl:9` | 晨星 1.8 MPa、暮云 2.4 MPa，实体、单位、引用及暮云更高的明确关系；不推整体性能。 |
| Thinking multisource | 同文件 `:13` | LQ-6 校准 180 天、禁止带电插拔接线端子、对应双来源；不将限制扩大到 USB-C，也不编造原因。 |
| Fast Cobalt | `fast-conversion-diagnostic-v1-20261029/r1-E8-c1/fast-c1/model-http-responses.jsonl:4` | 英语正文，0.9 m³/s 到 3240 m³/h 的换算性质、Rowan 2880、明确大小关系、140/20 Pa 条件及不能证明同静压优劣，逐项引用。 |
| Fast multi_claim | 同文件 `:6` | 八项参数完整；检查周期保留“每运行”，更换周期不擅加原文没有的运行限定，湿度保持建议属性，逐项引用。 |

Thinking 多源选的是原首请求空 stop，不能称为已经通过的正控；`design.md:10` 已准确修订为第二个问题/完整性控制，样本无需替换。Fast Cobalt 是已失败的 E8 实际请求，继续保留其原计算数据和提示，未混入暂停的 E9。原题中的 `expected_tools` 是旧全链路出处；本回放只评价这份实际生成输入的正文，不产生或冒充新检索/工具执行证据。

计划有 24 个不同的 `(round, arm, case)` 槽，每模式每臂恰为 6，顺序 A/S、S/A、A/S。原生预热 body 与原 QA `native-warmups.jsonl` 的实际 body 相等：相同模型、原消息、temperature=0、num_predict=16。它是共同准备成本，不能算作题目成功或在失败时暗增一轮。

## Causal and Cost Assessment

- 每对只变 `temperature`：Thinking 0→1，Fast 0→0.7，按模式分别裁决。`top_p` 保持缺席；既有 `max_completion_tokens=4096` 兼容缺口、思考方式、模型权重、runtime 与全部消息不变。其余参数能力限制已在根因报告中记录，不把它们顺手修入本次。
- 原生 T0 直接 greedy，非零 T 才进入既有 top-k/top-p/min-p/RNG 路径。因此能够归因的是这项温度设置及其实际激活的采样路径；不是仅缩放 logits，也不是完整复现官方推荐配置。现有源码没有消费 presence/frequency/repeat penalty，拒绝将接口接受等同于生效是必要的因果约束。
- 共同 60 秒墙钟上限对两臂相同，适合回答“在此限额内能否完整结束”。它与原应用 180 秒截止不同，不复现原全链路成本，也不能把 60 秒截断或安全短句称为生产提速。一次 HTTP、无重试保留该因素的实际失败率，避免原多源第二次成功掩盖首请求空答案。
- 首网络 chunk、首 reasoning、首正文及总墙钟必须区分。此探针没有检索、judge、发布缓冲和应用并发，无法授予受检首正文或纯排队收益。`complete_body=false` 的旧 observer 含义原样保留；应依实际 finish、DONE、错误和正文判断完成，不能只凭 HTTP 200/stop 判成功。
- fresh Python 隔离实验客户端状态，不等于重置服务端模型/KV/RNG。固定交错顺序与相同短预热是小诊断的合理控制，但三轮不提供广泛成功率或统计显著性证明；T0 自身也已有同 payload 不同结果。无需因此增加另一轮重置/冷启动门禁。
- 全部 24 槽、6 预热、异常和实际已发送耗时均保留。未发送、无正文首到达或缺 usage 为 None；字符只报告字符，不估成 token。采用失败数与可用全组延迟的分开判断后，不会用较短但不完整答案抵消质量失败。

## Adjudication

| Finding | Severity | Decision | Evidence and reasoning | Design revision |
|---|---|---|---|---|
| F-01 | Medium | accepted；设计文档层已解决 | 初稿“明显减少无正文/循环”没有唯一判据，基线空正文时全 6 首正文分位也不可直接求值。独立复核原多源空 stop 和比较空流可真实触发该缺口。当前明确完整质量前置、失败数分支与可测全组分位分支，保留 None，消除事后选择成功子集。 | `design.md:15`，同时 `:10` 澄清多源样本性质。 |

F-01 的事实成立、触发就在已选样本中；影响是路线选择可解释性，不是热路径错误。修订属于当前实验范围，只有冻结口径的文档成本。当前替代已落实：S 每模式 6/6 全质量前置后，Thinking 某题 S 三轮完整而 A 至少一轮在 60 秒内未完整可记录完成率改善；循环仅作为原始现象描述。另一分支须两臂该模式全 6 首正文时间可用，采用线性 `(N−1)q`，S/A 的 P50≤0.8 且 P95≤1.05；缺失保持 None，不筛成功子集。没有加新调用或扩大旧质量门槛。

## Scope and Remaining Limits

没有需新建 backlog 的范围外 finding。预算映射、原生串行执行位和确定性 ComparisonPlan 是已识别的后续独立问题，本实验刻意固定它们以回答采样问题；不能将它们的已知缺口当作本轮必须一并修复的理由。

质量先行且分模式判断仍必要。Thinking 即使消除空答案，也未证明检索、声明核验与并发端到端能通过；Fast 即使更快，也必须完整呈现转换性质、条件、语言及引用。若 Fast 仍漏换算，按既定设计停止叠提示并考虑完整确定性交付的独立设计，不能降 manual 或用 Thinking 改善覆盖它。所有历史 36/168/504 与中止 QA 原始失败保持原判。
