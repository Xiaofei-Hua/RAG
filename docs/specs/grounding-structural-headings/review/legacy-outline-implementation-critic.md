# Legacy Outline Implementation — Critic

**Date**: 2026-11-06  
**Scope**: 独立审阅指定四个文件的 git diff、既定 REQ-005、红绿日志和精确四请求协议；未读取本轮 defender，未运行模型/GPU/测试，未修改业务代码。

## Decision

Critical 0 / High 0 / Medium 0 / Low 0。**未发现实施阻断；完成既定矩阵并冻结后，可执行 H0/H1/H1/H0 四次真实验证。** 默认保持 OFF，当前只证明提取修复与接入契约，不宣称 Deep 超时已经消失。

## Code and Evidence

- **praise (non-blocking)**：`grounding_guardrail.py:37–49` 仅精确匹配两条独立引导语；完整 Markdown/粗体外壳后的 `label` 才去掉一个“整数＋分隔符＋空白”序号。实际保留内容仍 `kept.append(line)`，没有重写事实或泛删问句。
- 两个新增有限标签完整匹配才删除。事实后缀、否定、引用、未知标题及 `1.8` 这类数值不匹配纯结构标签；无法借该规则跳过“不能据此判断”的事实结论。
- fixture 中实际 draft 与冻结原文相同；retained_claims 正好是 old_claims 去掉索引 0/1/5 后的原序子集。赤砚 8W/9h、芦序 5W/600min=10h、明确比较、不同负载条件、否定外推及两个来源均逐字保留，9→6 不是删减事实义务。
- `_online_claims` 默认 false 及异常回旧 split 未改；`_prepare`、`_unavailable` 仍共享它。纯结构文本保留 None/degraded/no_verifiable_claims；不会将未核验变成 true、0 分或满分。离线 split、原用户正文、PII/发布次序、缓存和状态接口未改。

## Validation Readout

已读 `validation/legacy-outline-red.log`：8 failed、51 passed、84 deselected，失败确实来自旧路径仍发送三条结构输入或把纯结构计为可核验。已读 green：两个指定文件共 **143 passed in 22.08s**；本审没有重复运行。

单元以 enabled/disabled、sync/async 参数覆盖实际旧/新声明逐字序列，并继续断言离线 split 不变；新增数值/否定/来源/未知标签保留负例。已有默认关闭、过滤故障回退、不可用与 claim-limit 未知契约随本次绿色执行保留。

API 通过实际 LLMJudge 适配器检查发出的六条 claim 内容与顺序、judge started/await 数、grounding receipt，JSON/SSE 均保留完整原正文及持久化正文；纯结构案例 raw_score=None/degraded。judge 返回被 mock 为 true，故这些测试验证输入与接入守恒，不冒充真实数学/NLI 质量验证。

## Four-call Protocol Feasibility

已核 `legacy-outline-protocol-v1.json`：原 ih2_06 全对象与原完整 17 文档逐项相同；H0/H1 仅结构 flag 不同，均 CONTROL=true、0.40.15/N2、4096 每请求、180s 工作限额、60s/retry1，其余实验关闭。顺序 H0/H1/H1/H0，每场独立进程/存储、单 Deep、应用 c1，4 QA＋4 原非题目预热；配置含原 runner 所需 runtime/sequence，单 Deep 不进入 Fast 等待分支，可直接复用已审工具。

有用正文必须是实际公开交付；预算通知为 None，完整草稿不能补成功。原混合场景不是本次绝对提速分母；9→6 也不保证物理 HTTP 恰好少三次，因为重试及后续事实实际获执行情况可能改变。四次全部保留、逐题读真实判定与公开结果即可；若仍阻断，只确认提取缺陷闭合并记录剩余核验成本，不降门槛或启动大矩阵。
