# QA Protocol Review

## Verdict

PASS（2026-10-29，QA 首调前静态审阅）。当前 thinking-qa-protocol-v1.json 与 P4 design.md 的后续 QA 范围一致。该结论不代表 NLI 或 QA 已合格，也不授予默认启用或第 3/4 步资格；QA 仍须先通过 NLI192 全部语义、完整理由和严格格式审核，并满足原定实施评审、测试矩阵前置。本审阅不阻塞先执行 NLI192。

Reviewer: independent /root/holdout_reviewer。只读核对并写本报告；真实模型、检索、测试调用均为 0，未改协议、业务代码或 HEAD。

## Checks

| Item | Result |
|---|---|
| Same-source contents | 与 grounding-source-mapping/validation/thinking-qa-protocol-v1.json 比较，原 19 份完整语料、3 个完整 case 对象（query、manual、source expectations、expected_tools 等）逐项相等。原 preparation_and_warmup 整体也相等。旧题已经暴露，不宣称新留出。 |
| Counts and order | 3 题 × 2 臂 × c1/c4 × 3 轮 = 36 QA，各臂 18；12 独立场景，各 1 次原 16-token 原生预热，共 12，独立分账。两个并发配置均固定 I1/I4、I4/I1、I1/I4，全部同序 fact/comparison/holdout_multisource。配置 c4 只有 3 题，实际最大并发明确为 3。 |
| Single factor | I1 与 I4 均 judge none、source context/mapping/single contract 开启，唯一差异为冻结 P1 与 P4 理由提示。与旧配置比较，除臂名/双方 none 及对应说明外，其余配置一致。4096 judge max_tokens、其余节点原 max_completion_tokens、T0、60 秒/SDK retry1、180 秒工作预算、240 秒客户端、batch1/grounding concurrency2 不变。 |
| Complete quality | I4 必须 18/18 全文事实、比较关系、条件、来源、正文引用、语言及附加事实正确；原完整 claims 保留，judged=total>0、unknown=0、coverage=1。实际所有理由须真实完整；引导语不强制 bool 标签，却不得编造“没有对象信息”。逐 case/round/concurrency 无退步，自动 pass 仅诊断。 |
| Source and tool scope | 原来源行提取限制单列，全部来源身份仍人工实审；不改提取器缩小分母。按各 case 原 expected_tools 允许名称核实真实调用与同 ID 成功工具结果，不接受调用意图或模拟路径。 |
| Records and timing | 保留全 36 原槽、I1 失败、原 raw_score、原 claims/理由、实际 HTTP/重试/token/本地映射和原测量。c1/c4 各自报告全样本线性 (N-1)q P50/P95，真实生成且完整合格子集另列；缺测 None，失败实测时间保留，不补跑拼接。 |
| Request and publication | 原 request_boundary 逐字保留：只有 query 作为用户问题，manual/期望/协议不得作为提示或答案传入。只发布受检完整最终正文，原 PII/护栏不变。首调冻结 commit、全部协议和条件，首调后不改 source/protocol/HEAD 或择样替换；必要修订另立 run。 |

## Review Findings

首版 tool_contract 写死 rag_retrieve，与原 expected_tools 允许既有检索别名冲突；已在 QA 首调前改为按各题原 allowed names，保留真实调用和同 ID 成功结果要求。首版简写遗漏的原 request_boundary、checked-final-only publication 和首调后冻结约束也已补回并复读确认。没有修改题目、事实标签、语料或质量阈值。

当前无剩余协议阻断。NLI192 完整审核通过后才允许此 QA36 首调；QA 合格后也仅进入独立新留出阶段，原混合负载/段落后置及正式资格条件继续适用。
