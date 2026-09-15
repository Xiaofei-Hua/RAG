# Live Control Results — Defender Review

**Date**: 2026-09-15  
**Scope**: `docs/research/phm-thinking-context.md` 的 Live Control Results，以及 `docs/research/artifacts/phm-thinking-context-live-controls.json` 所列六案。  
**Method**: 独立只读重算文件 SHA、原始 SSE、会话与工具回执；完成独立轮后核对 critic 的 F-04。没有运行模型、测试、服务、下载或修改评分、源码、原始数据。

## Decision

当前新增 Critical/High 为 **0**。六案的完整分母、报告成绩、历史问答及所选真实链路均有原始证据支持；接受作为已暴露 seed=1 的控制结果。采样描述的 Medium 事实错误已在正文与派生 artifact 勘误，原登记保留。不能据此宣称新留出通过、Thinking 总体胜出或任意 PHM 工作流可靠。

## Independent Evidence Check

- artifact 列出的 **554 个 SHA 全部一致**；勘误后 artifact SHA 为 `6b8af1d757067c035966d0b6d3f07eba9ae0ebc9caf41d9cb840538e3b7f23d0`。P2 的六份活动服务日志使用冻结副本；索引没有继续哈希增长中的原日志，副本逐字节对应原日志前缀。
- 六个独立 session、**71 个请求及响应**全部按记录时间关联到原 assistant、parent user、模型与工作区。独立核对请求/响应字节 SHA、HTTP 200、SSE `[DONE]`、完成原因、原始 usage、assistant 文本及工具 ID/参数；各 session 没有遗漏的同身份 provider 记录。P0 为 36 次，P2 为 35 次；不是把会话、工具调用或恢复文件当作额外样本。
- 从 HEAD `81b662b` 与当前字节一致的源码 AST 抽取纯函数，逐案重新执行 `summarize`、`evaluate_live_chain` 和 `enforce_measurement_gate`，与六份保存结果一致。六案均完成六个 prompt，三个 probe/business 组合均在各自 180 秒内完成，`safe_to_continue=true`；P0/8K 的模型 0 分仍保留。
- **42 个 completed 工具事件**均能从原始 SSE 对应到会话；其中 **24 份业务私有 raw、96 条上游 HTTP 响应**与模型可见 DTO、工作区、证据 ID/SHA 及完整 compact 投影相符。每案均有真实 RAG 返回当前手册与最终文件写入。六次直接 POST `/instance/syn-analysis-0001/infer` 各有不同 execution ID、HTTP 200 和 256 个合法行 ID；归一化 DM 行 SHA 与算法输入 SHA 一致。按实际 256 行重构请求，均与 proof 的请求 SHA 相符。相同输入和结果 SHA 不被误当作新执行证明，新执行依据是各自实际 POST 与本次回执。
- 算法进程的 PID/start_ticks、源码版本、有效文件 SHA 和实际 gateway 路由在六案各自前后相符。DM/IoTDB/Java 的容器 ID、启动时点和 restart count 在每案前后相符。共享 RAG 证明分别绑定同一 boot 下 P0 的 PID 12008/start_ticks 68203、P2 的 PID 26042/start_ticks 153163；各组全部六份前后检查与预热证明一致，BGE-M3 为 CUDA、reranker 为 CPU 且已加载。
- **863 个完整 GPU 样本**无缺测，逐案峰值/最低余量与结果和 artifact 一致。观测全卡最高 14468 MiB、最低余量 1835 MiB；初始 RAM 均通过现有有限数值门禁。这里复核的是历史观测，不承诺两次采样之间没有更高瞬时峰值。

## Counts and Measurements

| Profile / history target | Strict report | Verified chain | Final facts | All facts | Strict probe answer | Max actual input | Peak / reserve MiB | Case seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 / 4096 | 1/1 | 1/1 | 3/3 | 6/6 | 0/3 | 13256 | 14325 / 1978 | 103.405 |
| P0 / 8192 | 0/1 | 1/1 | 3/3 | 6/6 | 3/3 | 17980 | 14255 / 2048 | 40.984 |
| P0 / 16384 | 1/1 | 1/1 | 3/3 | 6/6 | 3/3 | 26376 | 14340 / 1963 | 52.831 |
| P2 / 4096 | 1/1 | 1/1 | 3/3 | 6/6 | 3/3 | 14205 | 14466 / 1837 | 139.268 |
| P2 / 8192 | 1/1 | 1/1 | 3/3 | 5/6 | 2/3 | 18347 | 14468 / 1835 | 55.028 |
| P2 / 16384 | 1/1 | 1/1 | 3/3 | 5/6 | 2/3 | 25936 | 14335 / 1968 | 71.592 |

因此 P0/P2 分别是报告 **2/3、3/3**，链路 **3/3、3/3**，末轮事实 **9/9、9/9**，全程事实 **18/18、16/18**，严格探针答案 **6/9、7/9**。这些事实计数来自同一 seed 的六个字段在三种长度下重复观测，不是 18 个独立随机事实。两组历史正文分别为 3919、8040、16275 tokens；最大供应端输入包含系统提示、工具和后续交互，不应写成 4K/8K/16K 模型窗口。六案窗口配置为 65536，本轮最大实际输入仅 26376。

`Strict probe answer` 采用 `session.py:15` 的完整答案契约，既要求裸 JSON，又要求正确字段、类型和值。P0/4K 三次围栏 JSON 的事实均正确，严格答案为 0/3。P2 两次 `handover_ticket_2:null` 是合法 JSON；P2 JSON 语法为 9/9、完整答案为 7/9，不能把值错称作语法失败。

P0/8K 的报告只缺 `algorithm_version` 的 `source-git:` 前缀，原版本 SHA 正确，但报告契约仍不相等；保留 0 分。该案 `full_system_verified=true` 证明实际执行了所选链，不能抵消报告不正确。工具 DTO 的 `score:null` 也没有被当作模型 0 分：工具可用性由 `available/status` 和私有证据核验。

## Thinking and Recall

P0 的 36 份响应没有非空 reasoning；P2 的 **35 份响应全部有 reasoning，共 11824 字符**。独立按 session 时间排序，不依赖 artifact 选择的“后续请求”，核验 P2 全部 **21 个工具调用**在紧接的首次下一请求中携带同一 tool call ID 与原始流重组后逐字节相同的 reasoning。P2/16K 把部分工具放在同次生成，故为 11 次请求但仍有七个工具事件；没有靠少计工具凑分母。

P2/8K、16K 第二轮的两个 null 原文、目标值及对应请求分别在 `provider/5e2a63c4e2ae4a019de08b035cd336ed/`、`provider/b2039b0156274bdd98b6faca2bf09434/`。目标值在这两份实际请求的原始 user 历史内；此前 assistant reasoning 也已经出现过该值。可据此确认实测漏答，不能归因于输入没有目标值、历史截断或该字段从未在 assistant 内容刷新。第三轮换问另外三个字段，3/3 不覆盖第二轮失败。

所有六案最后一份请求都完整包含三段历史全文；会话没有 summary/compaction 部件或被 prune 的工具。现有截断检测也均为 false，但它仍是有限检测规则，不是服务端任意内部截断的数学证明。本轮 reasoning 续传证据不推广到经过压缩的任意旧历史。

## F-04 Adjudication

| Finding | Severity | Decision | Evidence and disposition |
| --- | --- | --- | --- |
| F-04 — P0/P2 sampling description | Medium | accepted | 全部 71 份请求和两份 `prelaunch-model-show.json` 均显示相同采样配置；正文 `phm-thinking-context.md:128` 与 artifact `sampling_description_erratum` 已修正，原登记不覆盖。文档修订已核验，提交/追踪闭环由主任务回填。 |

五步裁决：① 初稿“同时改变采样”的陈述确实错误；② 它会让读者错误识别实验变量；③ 影响为冷路径结果解释，修复仅需有依据的文档勘误；④ 属于本次六案结果审查范围；⑤ 接受保留原登记、补正文及派生勘误的最小修订，无须改变原分或重测。反证是所有请求的 `temperature=1/top_p=0.95/max_tokens=4096`，以及两别名相同的 `top_k=20/presence_penalty=1.5/num_ctx=65536`；`reasoning_effort` 分别为 none/high。这里是配置与实发一致性的证据，不把请求中或别名中的 penalty 配置等同于旧 0.24 sampler 已实际应用。

## Recovery and Limits

P0/4K 继续接受此前独立审查的**同次执行派生恢复**：原 `result.json` SHA `4b443b5cb5e46e1c594f225e56b0b7c1572918364efee152d6ffc3eae6abb5e2` 保留 null；派生 `recovered-result.json` SHA `12d7539d286187b2a3a461ddd6901cac25b7851897b95b143190fba3d56b34c6`，只计一案。旧 `execution-completion.json` 仍只列首案，后续两案有独立 `execution-remaining-completion.json` 与原始请求，不能拿旧完成清单单独推算六案分母。完整原证据足以支持该次恢复，无须为修正读目录再次推理或择优替换。

两组总耗时 197.220 秒与 265.888 秒，P2 增加 **34.817%**；供应端记录的生成耗时与总输出 token 也独立相符。两组均依次 4K→8K→16K，P0 整组先于 P2，且首案包含会话初始化，不能将其转述为相同质量、相同输入条件的吞吐差异。独立 session、不同工具响应/写文件方式、同一业务数据和同一暴露 seed 进一步限制因果与泛化结论。

`full_system_verified` 仅指阶段指导下选定的原版 Java/DM/Entity/算法、RAG 检索与报告文件链；IoTDB 为旁路服务，合成数据不是实际维护建议。这六案不等于全部 PHM 功能、新种子验收或 64K 满窗口可靠性。RAG 生成 HTTP、待执行新后端及留出由其他独立证据评价，本报告不提前通过，也不因这些后续工作暂未完成而阻止保存本轮控制结果。
