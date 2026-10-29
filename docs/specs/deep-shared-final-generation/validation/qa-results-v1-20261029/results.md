# Deep Shared Final Generation QA Results

Date: 2026-10-29 (UTC)
Frozen implementation: 05bccac
Protocol: [qa-protocol-v1.json](../qa-protocol-v1.json)
Raw archive: [raw.tar.gz](raw.tar.gz)

## Decision

**FAIL / STOPPED。候选未获得整组通过资格，默认启用继续关闭，步骤 3、4 继续暂停。** D1 完成的 12 个回答正文全部满足原 manual，但完整契约只有 10 PASS、2 FAIL，另有 6 个未执行槽。D0 只有首轮 6 个完整客户端收据，其中 5 PASS、1 FAIL；其余 12 槽客户端数据缺测。保留原 36 QA 和 6 次预热计划，不补跑、不拼接修订结果、不把未测值记为 0，不以成功子集或正文合格率替代整组门槛。未揭示的新 12 题未读取、未使用。

停止于 2026-10-29T15:31:32.492425+00:00，控制器收到 SIGINT。两位独立审阅者已确认 D1 多源题在两轮重复出现失实核验理由，继续同配置重复不能消除既有质量失败，按冻结协议停止。execution.json 原样仅含 3 个完成场景；第 4 个场景 r2-D0-c1 的部分记录仍完整收录，不能因没有 result.json 而丢弃。

## Scope and Independent Reviews

本轮模型为 qwen3.5:9b，Ollama 0.24.0-format-backport，T=0，c1；两臂共享 P4 judge/none/scoped4096，intent、agent、grade 保持原思考。D0 为原最终生成，D1 使用共享完整回答规则及最终生成 none；异步 API 的 max_completion_tokens=4096 保持不变。没有引入 ComparisonPlan 或缩短版生成规则。

质量依据为独立 [candidate-quality-audit.md](/home/outsiderzz/Projects/RAG/data/eval/readiness-recovery-20261025/deep-shared-final-qa-v1-20261029/candidate-quality-audit.md) 及其 18 槽 JSON；基线、成本与交叉复核依据为独立 [baseline-cost-audit.md](/home/outsiderzz/Projects/RAG/data/eval/readiness-recovery-20261025/deep-shared-final-qa-v1-20261029/baseline-cost-audit.md) 及其 18 槽 JSON。两套完整原文、逐槽裁决和证据均在压缩包中。本次工作仅整理既有证据，未追加模型、检索、测试或业务 helper 调用。

## All 36 Planned Slots

下表的 PASS/FAIL 指完整 QA 契约；None 表示完整客户端资格缺测，不能用服务端 checkpoint 反推客户端首正文或完成耗时。

| Case | r1 D0 | r1 D1 | r2 D1 | r2 D0 | r3 D0 | r3 D1 |
|---|---|---|---|---|---|---|
| fact | PASS | PASS | PASS | None：仅服务端完整 | None：未执行 | None：未执行 |
| comparison | PASS | PASS | PASS | None：仅服务端完整 | None：未执行 | None：未执行 |
| unanswerable | PASS | PASS | PASS | None：生成中断 | None：未执行 | None：未执行 |
| multi_claim | FAIL：八项未交付 | PASS | PASS | None：未执行 | None：未执行 | None：未执行 |
| negation | PASS | PASS | PASS | None：未执行 | None：未执行 | None：未执行 |
| holdout_multisource | PASS | FAIL：理由失实 | FAIL：理由失实 | None：未执行 | None：未执行 | None：未执行 |

D0 次轮前两题服务端正文、核验和工具收据完整且语义通过，但客户端 status/TTFT/total 均为 None；第三题生成被中断，只有部分 reasoning，没有正文、stop 或 DONE；后三题未启动。第三轮两臂均未执行。D0 的 18 槽组成是 6 个完整客户端结果、2 个仅服务端完整、1 个部分生成、9 个未启动；D1 为 12 个完整客户端结果、6 个未启动。共 18 个完整客户端结果、18 个完整客户端缺测槽。

## Quality Findings

D1 两轮的事实、比较、缺项拒答、八项参数、否定和多源正文均完整保留原事实、条件、明确关系与来源，正文 manual 为 12/12。两轮各 47 条真实 judge 输出均符合严格 JSON，unknown=0、coverage=1；但共 94 条完整理由中有 2 条失实，不能据自动通过或合法 JSON 豁免。

两条失败均为 holdout_multisource，分别在 r1-D1-c1 和 r2-D1-c1 的 thinking-c1/model-http-responses.jsonl 第 69 行。claim 仅为标题“### 回答”，理由却声称资料未提供设备日期、电压、功率、温度、校准、接口和维护限制等具体事实。实际同条 context 已提供这些信息，标题也没有作出所指的参数断言。失败依据是理由与真实资料、claim 不符；不是把标题判 false 本身列为错误，不新增标签门槛。

D0 首轮 multi_claim 的八项证据齐全，但两次生成分别耗时 92.538s、54.952s，产生大量 reasoning 后正文为空；第三次生成被次数预算拒绝，约 175.267s 发布安全消息。两次实际 HTTP 均为 200、stop、DONE，因此传输完成不等于回答完成，也不能改写成一次 60s 超时。原 grounding_assessment=None 保留。其余首轮五题完整通过。

实际 assistant rag_retrieve 调用与成功 ToolMessage 的同 ID 关系、完整 kept 和各条理由由两份独立审计核对；原 checkpoint 抽取内容保存在审计 JSON。D1 的 12 条生成观察记录原 complete_body=false 不改写；捕获字节中的 stop/DONE 及重建正文与实际发布一致，该观察字段不能替代语义裁决。

## Physical Calls and Cost

| Scene | intent | agent | grade | generate | judge | Application HTTP |
|---|---:|---:|---:|---:|---:|---:|
| r1-D0-c1 | 6 | 6 | 6 | 7 | 12 | 37 |
| r1-D1-c1 | 6 | 6 | 6 | 6 | 47 | 71 |
| r2-D1-c1 | 6 | 6 | 6 | 6 | 47 | 71 |
| r2-D0-c1 interrupted | 3 | 3 | 3 | 3 | 4 | 16 |
| Total | 21 | 21 | 21 | 22 | 110 | 195 |

实际应用模型调用 195 次，另有 4 次原生预热，共 199 次实际模型请求；计划中的另 2 次预热未执行。D0/D1 应用调用分别为 53/142，执行题数不同，不能直接作单位请求成本比较。所有 195 条实际 HTTP 与输入记录均由成本审计配对；没有用逻辑 claim 或本地映射冒充物理响应。

只比较完整首轮六对，D0→D1 的最终生成调用 7→6，judge 12→47，应用调用总数 37→71。D0 的 7 次包含空输出后的重试；候选完整正文增加了实际核验声明，原规则也把标题纳入核验。生成调用减少没有带来总模型调用减少，35 次新增 judge 也不能全部归作与正文完整性无关的纯冗余。

D1 首轮生成 HTTP 耗时范围为 844.775–2571.099ms，约 **0.84–2.57s**。这是生成段的收益，不是完整受检正文的等待时间。D1 12 次生成缺 provider usage，整体 token 成本仍为 None；其余 130 次已知部分为 prompt 76047 / completion 5886 / total 81933，不能将已知部分当完整成本。

## Descriptive First-Round Latency

仅首轮全部六对有完整客户端测量；包含 D0 八项题安全失败与 D1 错误理由槽，未筛选成功样本。按协议 (N−1)q 线性插值，单位为秒：

| Measurement | D0 | D1 | D1 / D0 |
|---|---:|---:|---:|
| Client checked body P50 | 52.219 | 23.703 | 0.453917 |
| Client checked body P95 | 145.877 | 33.785 | 0.231601 |
| Client completion P50 | 52.235 | 23.718 | 0.454067 |
| Client completion P95 | 145.951 | 33.803 | 0.231605 |

两臂各 18 个计划槽的整组 P50/P95 均为 **None**。上述首轮配对数值只描述已完整观测的首轮，不授予全组性能、质量或下一阶段资格。judge 的物理耗时可能包含服务端排队和解码，重叠调用之和不等于墙钟；本轮没有独立 queue_ms，也未测混合负载吞吐或公平性。D0 长空生成已很快收到 headers 并持续输出 reasoning，不能将这段时间统称排队等待。

## Archive Contents and Handling

raw.tar.gz 收录 105 份既有运行证据及 1 份既有冻结协议，共 106 个文件。运行根目录名保留为 deep-shared-final-qa-v1-20261029；协议位于 protocol/qa-protocol-v1.json。内容包括两份独立审计各自的 MD/JSON、停止决定、原 execution、4 次预热、三个完整场景结果/acceptance、四个已启动场景的实际输入/HTTP/日志/路径记录，以及原始资料文本。中断场景没有的 result.json 未虚构补齐。

不打包数据库、WAL/SHM、锁、缓存或 venv；同 ID 工具证据的既有 checkpoint 抽取保留于审计 JSON，原数据库仍留在运行目录。归档前对所有入包文本及 JSON 检查非空凭据字段、Authorization/API-key 值、常见 token 与私钥标记，未发现凭据；未读取任何环境密钥，原始证据未修改。没有将新留出、后续运行或修订结果混入本包。
