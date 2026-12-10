# Critic Review — RAG Decoding Root Cause

**Date**: 2026-10-29
**Scope**: requirements、design、tasks及`validation/protocol-v1.json`；独立设计/源数据审阅。仅读取文件与官方模型卡，未运行模型、测试或业务helper，未修改生产、协议或HEAD。

## Verdict

- Critical: 0；High: 0；Medium: 1（已修订并经独立defender接受）；Low: 0。
- **无剩余设计阻断，可实现临时探针并按既定MockTransport/实施审查后执行24槽小诊断。** 不要求扩大样本或重复生产全矩阵；本报告不授默认、留出、完整RAG或第3/4步资格。

**praise (non-blocking)**：只改变实际生效的温度路径，固定原始完整输入、预算字段和runtime，并以正文完整性优先于速度；没有同时修复其他已知适配差异来混淆因果。

## F-01 — Selection Criterion Needed an Explicit Missing-data Boundary

- **id**: F-01
- **severity**: Medium。仅冷路径实验裁决欠定义，符合critic模板§2契约/阈值定义项；未修改生产热路径或安全基线。
- **location**: 初版`design.md` Minimal Experiment的路线选择段；现第15行；协议`quality_and_decision`引用该段。
- **symptom**: “明显减少无正文/循环”没有确定口径；A无正文时，全6槽首正文P50/P95不能从成功子集得到。
- **impact**: 可能在看到结果后选择有利解释或遗漏失败，影响下一步路线判断。
- **root_cause**: 完成率改善与首正文时延改善尚未分别定义资格和缺测处理。
- **recommendation**: 保留S每mode 6/6完整质量前提；以同题S三次完整、A至少一次60秒内未完整判完成率改善；另一分支仅在双方该mode全6首正文测量可用时计算固定线性分位，缺失保持None。
- **verification**: 已复读现第15行：上述前提、S/A P50≤0.8及P95≤1.05、线性`(N−1)q`、禁止成功子集均明确；循环只描述原始证据，不另造字符阈值。未增加请求、参数或新门槛。
- **status**: accepted-by-defender；主线已修订，critic与defender均静态确认文档层解决，无待实施修复的生产finding。

## Source and Causal Review

四个`actual_payload`均与协议列明原始HTTP文件及行号完整相等；四个`original_case`分别与原Thinking QA/E8诊断协议的完整对象相等，manual没有改写。协议全层级无重复键；6场各4题，共24唯一计划槽，每mode/arm各6；另6次相同原native16token预热。两臂仅修改temperature，Thinking为1.0、Fast为0.7，未改reasoning策略或其他payload字段。

| Source observation | Direct finding |
|---|---|
| `judge-intro-qa-v1-20261029/r1-I1-c1/thinking-c1/model-http-responses.jsonl:9` | comparison实际约160076.54ms，CancelledError，54358 reasoning字符，正文0，无stop/DONE。 |
| 同文件第13行 | multisource约60734.47ms，17559 reasoning字符，stop/DONE但正文0。design第10行现如实称第二个已曝光问题/完整性控制，不冒称已通过正控。 |
| `fast-conversion-diagnostic-v1-20261029/r1-E8-c1/fast-c1/model-http-responses.jsonl:4` | Cobalt完整536字符，正确数值/关系/压力及引用，但省略0.9到3240的换算来源；新指令确已在请求中。 |
| 同文件第6行 | 八参数完整287字符，保留运行120小时、每360小时、建议湿度性质及引用，作为已通过完整性控制合理。 |

上述路径均位于`data/eval/readiness-recovery-20261025/`。已读取四条正文及Thinking reasoning首尾，未把字符当token。所选输入都是已曝光诊断，不声称随机样本或盲留出。Thinking原case中的工具要求属于原全链路背景；本轮只重放generate，不执行工具，也不能将工具契约报告为通过。

原生源码T0直接greedy、非零温度启用既有采样过滤的事实已有独立源码复核。温度选择与[Qwen3.5官方卡的用途建议](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices)相符，但本轮保持top_p等现状，且当前native路径不消费罚项，故只能称单请求参数温度实验，不是官方完整配置复现。它可支持此runtime/输入下采样路径的条件性判断，不能提前断言T0是所有循环的唯一根因。

60秒共同墙钟限用于判是否及时完整，不将截断时刻当正常完成时延或生产180秒的性能收益。一次物理HTTP、不重试、partial body保留、finish/DONE与非空正文及error联合判断均必要且已写入；stop/DONE本身不足以通过，多源旧响应就是直接证据。未发送/缺正文测量保持None，已发送失败的实际耗时照录。

场间fresh Python不等于重置服务端KV缓存；两臂按相同runtime/预热和交叉顺序运行，结论限此诊断，不冒称冷缓存结果。实施时沿既定串行和取消语义关闭超时流后再进入下一请求，不新增模型预检或额外调用。模型首正文绝非应用受检正文；模式独立6/6及逐题不退步不能互相抵销。Thinking路线条件已冻结，Fast如仍漏转换则继续确定性ComparisonPlan主线，不重启提示补丁循环。
