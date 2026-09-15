# Critic Report — Live Control Results

**Review target**: [Live Control Results](</home/outsiderzz/Projects/PHM-integration/RAG/docs/research/phm-thinking-context.md:126>)、[六案派生 artifact](</home/outsiderzz/Projects/PHM-integration/RAG/docs/research/artifacts/phm-thinking-context-live-controls.json>)，及其中引用的 P0/P2 原始结果、请求、SSE、会话、工具与资源记录。
**Review date**: 2026-09-15。
**Review mode**: 冷路径结果与统计解释审查。
**Method**: 独立只读 SHA/JSON/SSE 解析，重算答案、用量、资源和现有 live gate；未运行模型、服务或测试，未修改源码、原始证据或分数。只写本报告；不重做 Phase A/B，也不审定后续 RAG 生成 HTTP 验证。

## Summary

- 新增 Critical / High：**0 / 0**。
- 新增 Medium：**1**，采样差异误描述已在本轮修正文案和派生说明，独立回读通过；原登记保留勘误，不改原始结果。
- 554 项源文件 SHA 全匹配；六案、71 次供应端生成、42 个实际工具调用及全部主评分与原始证据一致。
- 接受六次已暴露 seed 1 控制观察的有界结论：严格报告 P0 **2/3**、P2 **3/3**，实际链均 **3/3**；末轮事实均 **9/9**，全程事实分别 **18/18、16/18**。不能据此宣布新留出通过、普遍优于或更换生产默认配置。

## Findings

### F-04 — Describe sampling from actual requests, not the original profile narrative

**suggestion (blocking at discovery; corrected in reviewed documents)**

- **id**: F-04，沿用本 feature F-01–F-03 后的编号。
- **severity**: Medium。按 critic §2，该项是冷路径实验契约/文档事实差异，会误导比较解释；不修改热路径、主分或不可用状态，不构成新的 C/H 失效。
- **location**: `docs/research/phm-thinking-context.md:128`；artifact 的 `limitations[1]`；原 `live-p2-control/execution-registration.json` 的 `comparison_scope`。
- **symptom**: 初稿称 P0/P2 同时改变 Thinking 与采样。实际 71 份请求均为 `temperature=1`、`top_p=.95`、`max_tokens=4096`；两份 `prelaunch-model-show.json` 中别名的 `top_k=20`、`presence_penalty=1.5`、65536 窗口和输出预算也相同。请求的 `reasoning_effort` 为 none/high。
- **impact**: 把没有发生的采样变化作为混杂因素或实验因素，错误描述已执行协议；但六案成功/失败及现有资源数字不因此变化。
- **root_cause**: 沿用原登记的概括，未按实际请求和别名配置修正结果叙述。
- **recommendation**: 只更正主报告与派生 artifact，列实际一致的参数和 none/high；保留原登记及显式勘误，不回写 raw，不把修正进一步夸成完全相同输入的确定性实验。
- **verification**: 已逐份读取 36 条 P0、35 条 P2 请求，并核对两份冻结 model show；修后报告及 artifact 的 `sampling_description_erratum`、`limitations` 与证据相符。各配对首请求仍存在模型别名/工作目录等 system 内容差异，后续真实回包也不同，修后因果限制保留。
- **status**: accepted-by-defender（文案与派生修订已独立核验；待最终归档 commit，不伪称运行了回归测试）。

同轮已澄清表头为 `Strict probe answer`：它同时检查裸 JSON、字段、类型和值。P2 两次 null 回答的 JSON 语法合法，纯语法为 9/9，完整契约才是 7/9。该定义现在明确，无需改变分数或另立重复 finding。

## Complete Denominators and Scores

**praise (non-blocking)**: artifact 的 554 项来源 SHA 全匹配，合计约 9.74 MB；P2 活动服务日志通过冻结副本入清单，未拿仍增长的日志冒充固定字节。P0 首次完成记录保留只有 4K 的状态，后续 completion 另列 8K/16K；P2 completion 列出三个档位。没有把一次中途记录故障当成完整重跑，也没有重复计数 P0/4K。

六项对应六个独立会话。每项六个用户 prompt 均 completed，合计 36 个；71 次供应端生成与 71 个完成 assistant 一一对应。按档位的请求数为 P0 `12+12+12=36`，P2 `12+12+11=35`。每案恰有 7 个模型实际调用的工具事件，共 42 个唯一 call ID；多工具同轮会使请求数不同，不是漏计 P2/16K。预热请求不混入这个 71 分母。

从原始报告文件、oracle 和 18 个 probe 文本重算字段、类型、值和格式，所得结果与原 result 及 artifact 一致：

| Profile / target | Report | Live chain | Final facts | All facts | Strict probe answer | Provider requests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 / 4K | 1/1 | 1/1 | 3/3 | 6/6 | 0/3 | 12 |
| P0 / 8K | 0/1 | 1/1 | 3/3 | 6/6 | 3/3 | 12 |
| P0 / 16K | 1/1 | 1/1 | 3/3 | 6/6 | 3/3 | 12 |
| P2 / 4K | 1/1 | 1/1 | 3/3 | 6/6 | 3/3 | 12 |
| P2 / 8K | 1/1 | 1/1 | 3/3 | 5/6 | 2/3 | 12 |
| P2 / 16K | 1/1 | 1/1 | 3/3 | 5/6 | 2/3 | 11 |

每组的 9 个末轮事实是三个长度上的计分观察，同一 seed 重复使用相同的三个目标事实；全程 18 项同样是六个事实跨三长度的观察。它们不是 9 或 18 个独立业务场景。

P0/8K 唯一报告差异确为 `algorithm_version` 遗漏 `source-git:`，后面的源码 SHA 正确；仍计 0，未放宽要求。P0/4K 三个 probe 全部事实正确，但有 JSON 围栏，严格问答 0/3 保留。

P2/8K 与 16K 第二轮均将 `handover_ticket_2` 的 `SYN-CD613E30D8F16ADF` 答为 null。独立匹配该轮最后 user 文本、原始最终输出与请求，目标值分别在 `5e2a63c4e2ae4a019de08b035cd336ed/request.json` 和 `b2039b0156274bdd98b6faca2bf09434/request.json` 中存在。这是已提供事实未被正确交付，不能归为工具不可用、缺证据或纯 JSON 格式错误；不据此断言内部机制。第三轮问的是其他字段，其 3/3 不能覆盖第二轮失败。

## Actual Reasoning and Tool Continuation

独立拼接全部原始 SSE，核对 usage、终止帧、响应内容、时间区间和工具参数：71 条均正常完成、HTTP 200，request/response 内部 SHA 与文件字节一致，session/model 归属无交叉。42 个调用都与会话中 completed 的工具名称、call ID 和解析后参数一致。

P0 的 36 条响应没有非空 reasoning；P2 的 35 条全部有，累计 **11824 字符**。这是字符数，不是推理 token 数。

P2 的 21 个工具 call ID，各自在时间顺序上的首次后续请求中都可找到同一 assistant 工具调用及与原始流 UTF-8 字节相同的 reasoning；路径、长度和一致性均与 artifact 相符。多个调用可共享一个 assistant，因此这不是 21 次独立实验。它证明本轮工具续轮保留了这些内容，不证明任意长期会话、压缩或模型都具备相同性质。

## Real Chain, Resources and Measured Context

用当前未修改的 `evaluate_live_chain` 对六案原始会话和 private 证据重算，均与保存的 live chain 全字段一致。24 份 PHM 工具 public/private 投影和 SHA 可以回连各自 workspace；每案包括真实设备、Entity、时序、算法及当前手册 RAG 调用。

六份算法回执有六个不同 execution ID，各自包含直接实例 POST 的 HTTP 200、256 行输出和完整 0–255 ID，返回结果与随后 state 一致。各案读回的时序规范化 SHA 均等于算法输入 SHA，未把旧 state 或另一次模型工具调用替作本案成功。这里沿用冻结的有限 full 定义：选定 Java/DM/Entity/原版算法/RAG/报告路径；IoTDB 为旁侧服务，不能扩为全部 PHM 功能或真实飞行安全验收。

原始样本重算得到 P0 366、P2 497，共 **863 个** GPU 样本；采样完整、缺测 0。每案 runtime 前后、桥接安全、配置窗口和供应端测量均通过，六案没有 timeout/unknown 被改计为 0。P0/8K 的 0 是报告契约失败，full=true 仍表示实际链执行完整。

| Profile / target | Max actual input | Case time (s) | GPU peak (MiB) | Minimum reserve (MiB) |
| --- | ---: | ---: | ---: | ---: |
| P0 / 4K | 13256 | 103.41 | 14325 | 1978 |
| P0 / 8K | 17980 | 40.98 | 14255 | 2048 |
| P0 / 16K | 26376 | 52.83 | 14340 | 1963 |
| P2 / 4K | 14205 | 139.27 | 14466 | 1837 |
| P2 / 8K | 18347 | 55.03 | 14468 | 1835 |
| P2 / 16K | 25936 | 71.59 | 14335 | 1968 |

两组同档实际历史正文为 3919、8040、16275 个本地 tokenizer token；历史分三轮加入，首个请求并不包含全部历史。供应端输入的最大值和末次值见上表，六案最后请求都仍含三段完整历史，未出现 compaction、summary 或 pruned tool。配置窗口 65536 与实收最多 26376 是不同概念，本批没有检验满 64K。采样最低余量 1835 MiB 是观测值，不排除采样间隙瞬时峰值。

P0 三案累计 197.22045 秒，P2 为 265.88751 秒，相差 **34.817%**，报告“约增加 35%”正确。供应端 elapsed 总和分别约 114.703/170.304 秒，output token 总和为 3095/8671，不能视为相同工作量吞吐。两组首个 4K 案的 case elapsed 超出 provider elapsed 总和约 72.92/86.17 秒，包含供应端计时外的等待和流程开销；不能全部归于模型生成，也不能根据这两个首案说较短历史更慢。固定升序、首次初始化、不同实际输出和回包均限制耗时因果解释。

## Recovery and Delivery Boundaries

P0/4K 沿用已经审定的同次派生恢复，原 `measurement_unverified / null` 和 SHA 保留；这里只计一案。补充准确的字节说明：模型 edit 的 `newString` 与报告文件仅差文件末尾换行，JSON 完全相同；旧 critic 中“逐字等于”的措辞应按此理解，不影响答案来源或恢复结论。

本轮证据支持：旧后端上、同采样设置的 P0/P2 在这个受指导 PHM 工作流中均能完成实际工具链，同时存在报告、历史回忆与延迟的取舍。它不证明普遍自主规划、Thinking 一定更可靠、新留出达标或满窗口部署能力。后端对照、原生新留出、PHM 新留出及独立 RAG 生成 HTTP 验证不由这六案替代。

修正文案后剩余 C/H 为 0；当前主报告和 artifact 对六案分数、分母、失败、资源、推理续轮及小样本边界的表达可接受。本 reviewer 不提前关闭其他 feature finding，也不要求改写或重跑这些已归档结果。
