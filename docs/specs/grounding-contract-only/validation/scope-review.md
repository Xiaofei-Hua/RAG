# Contract-only Thinking Scope Review

结论：值得做固定 16 次独立冷路径诊断；已查相关历史归档，没有发现保持 thinking、legacy budget 与其他因素不变而只切换 `JUDGE_SINGLE_CONTRACT_ENABLED` 的真实对照。当前证据不支持把 no-think 数学误判直接归因到单纯契约修复，也不支持现在部署该开关。

## Direct evidence

- `mixed-load-diagnosis-v1/observed/r1-C3-c1/thinking-c1/model-http-responses.jsonl:5`：原声明“基于提供的上下文，回答如下：”，HTTP 200/完整响应，59,501.345 ms，reported completion_tokens=5918，content为空；reasoning末尾重复争论 `entailed` 与 `supported`。这是实际空答和提示冲突证据，尚非全部耗时的单因果证明。
- 同文件行7：赤砚 8 W/9小时事实，24,086.430 ms、2414 completion，最终正确事实 JSON；reasoning同样反复讨论两套字段。输入没有 reasoning_effort 或 response_format，仍发 max_completion_tokens=4096。
- 5918 大于请求4096说明该字段不能被当成本运行时已兑现的生成上限；本次应保持它，不借契约试验同时修 token 映射。

## Historical isolation

- `docs/specs/grounding-entail-contract/design.md:29` 原 P0/P1 162槽：两臂 source、judge scoped budget、none 全开，只能证明该组合条件内的契约效应。
- 同文件60、76行 P1/P2、P1/P3 同样共用 schema/source/budget/none；不能回答当前 C3 thinking+legacy 情况。
- `docs/specs/grounding-batch-contract/design.md` 的 B1/B4 共用 single/none/compat；其零值误判和 B4 新错拒应保留，但不能排除 thinking 下单独修契约。
- `tests/integration/run_judge_policy_probe.py:39–44` 的全部现有单契约臂均绑定 none+compat，且部分绑定 source/mapping；P1 还在49–57行覆盖历史旧提示。不能直接将 P1 改名当本次目标。

## Smallest executable path

- 现有两 CLI 均不是仅改协议即可直接执行：policy probe 有上述 arm 绑定；`run_grounding_batch_contract_probe.py:84–85` 硬断言 single/batch/none/compat 全开。
- 可复用 `tests/integration/run_grounding_batch_contract_probe.py:21–55` 的 `group_result(judge, group, batch_size=1)`：每组只放一条声明，内部原 `aentail_many` 单项分支转原 `aentail`，自带180秒 RequestBudget、原 None/异常槽及预算收据；不产生批量或两条并发。
- 最小实施是一次冷路径启动胶水调用该函数，并复用原环境隔离、LLMJudge、HTTP capture/runtime 观测；不用修改生产或现有探针。独立进程/空cache按4场运行，四声明顺序固定；轮次 `(off,on)/(on,off)`，总计4×2×2=16正常逻辑调用。
- 只切 `JUDGE_SINGLE_CONTRACT_ENABLED`；两臂 CONTROL 仍true，JUDGE_LLM_NO_THINK、JUDGE_TOKEN_LIMIT_COMPAT、OLLAMA_TOKEN_LIMIT_COMPAT、BATCH、source/mapping等其余候选均false。采用当前冻结 profile 的 entail_single，不调用历史 P1 提示覆盖。
- 保持当前本地 qwen3.5:9b、native0.24-format-backport、ctx4096、temperature0、4096请求字段、60秒 provider timeout/retry1；每声明原180秒预算。记录重试等全部物理调用，16不是含重试的绝对物理上限，不能补跑失败槽。
- 真正允许的 wire 差异是统一指令与 response_format schema，属于现有同一 contract 因子；不是仅文字替换或仅schema的各自因果证明。两臂均不得出现 reasoning_effort=none 或 max_tokens 映射。

## Four exposed inputs

1. 上述 mixed 行5原引导句与完整原 context：直接复现空答/循环；作为格式、可用性、理由及时间诊断，不强制定 true/false 事实标签。
2. mixed 行7原赤砚8 W/9小时声明与完整原 context：事实控制；实际数值有支持，原 context 未提供文件名映射的限制单列，不由新增 source 包装消除。
3. `grounding-batch-contract/validation/fixed-inputs-v1.json` 的 `zero_relation_wrong`：逐字保留原 claim/context，预期false。
4. 同材料的 `zero_relation_correct_existing`：逐字保留既有理由复用声明及原 context，预期true；不能因曾来自模型就自动算正确，真值依据0毫秒=0秒。

标签与索引在调用前冻结，期望值不进入模型输入。两个轮次只是四种声明的重复，不是八个独立质量题；新实验不借用历史B1成功槽补齐。

## Decision boundary

逐槽看原文、bool、完整理由、有效JSON、空答/None/取消和实际调用成本；分母保留全部计划槽。只在有效完成上讨论时间，不能把缺失时间填0或把超时当有效TTFT；小样本分位数仅描述，不外推整答收益。
若新契约恢复直接冲突声明且三个事实控制无新实质错误，足以进入有限应用复验；若仍长思考/空答或产生新错误，按固定范围停止，保留结果，不追加提示/轮次。当前不要求整个QA全优，也不授予默认资格。
本次仅只读材料并写本 ignored 报告；没有运行模型/测试、变更工具/源码/协议/HEAD，未改变正在执行的混合实验。
