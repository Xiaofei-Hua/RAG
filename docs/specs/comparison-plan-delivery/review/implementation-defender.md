# Implementation Defender — Comparison Plan Delivery

**Date**: 2026-10-29  
**Scope**: 独立只读 `comparison_plan.py`、Fast 三入口接入、开关/.env.example/CHANGELOG、永久 unit/E2E/golden 与本轮日志。未运行模型、测试或业务 helper，未读取新留出，未修改生产或 HEAD。

## Verdict

**0 新增 Critical / High / Medium / Low finding**。实现保持完整证明后零生成、无计划回原路径的局部范围。F-01/F-02 的设计替代已进入代码并有直接永久回归证据；修复提交和完整矩阵收尾尚待主线，当前不标 closed。完成既定矩阵、实施交叉与冻结后可执行原 36 API 小试，不预授真实质量、成本、默认或第 3/4 步资格。

## Direct Review

| Contract | Implementation and evidence |
|---|---|
| 整问与全记录 | `comparison_plan.py:78` 用 fullmatch 识别完整请求，单位恰好一次；不支持的额外义务返回 None。`:56` 全篇匹配相关记录；重复、第三相关记录、多主体和未消费尾部均不取有利句。旧 numeric 非 None 只是计算前提，不独自授接管资格。 |
| 数值、条件与来源 | 原记录与 numeric 的 source_number、原值和原单位绑定；精确换算和关系复用旧 Decimal 路径。计划按问题对象排序，保留原证据全文；同静压追问需双方有明确静压，实际测量与同压缺测冲突回退。没有从文件名或未保留文本补事实。 |
| 完整渲染 | `:160` 原值/原单位、发生转换时的 converted to/换算为、统一单位比较式及双方引用必然构造；原静压和明确缺测保留。相同静压只论该记录条件，不同静压不推出同压或整体优劣；不追加模型自由解释。 |
| F-01 | `fast_mode.py:105` 检查 general 名称、空 section、全 prompts 等于 builtin。`test_loaded_general_and_custom_profile` 实际 load 仓库 general，正控可计划，改生成 prompt 后 None，未将 YAML 无关文案误当新生成约束。 |
| F-02 | 同辅助要求本次原/kept 数量与逐项 page_content 相等。`test_preparation_cannot_hide_condition_tail` 经真实 `_prepare_documents` 裁掉 4000 后版本尾句，确认 kept 仍有两条且尾句已消失，然后新分支返回 None；丢块/反序也回退。未改通用 evidence 或旧裁剪行为。 |
| 0/1 与默认 | 默认 flag=false；`:501`、`:623`、`:741` 在 coverage/空证据后、取得 LLM 前调用同辅助。适用直接返回，无计划继续既有链。五入口真实 ChatOpenAI/MockTransport 回归证明开时 0 次模型取得/HTTP，关时 1 次；新 flag 不改变旧 prompt 构造。 |
| 检查、预算和状态 | 开始及原 finalize 的预算检查仍在；BudgetExceeded 用原安全正文，普通 builder/renderer 异常回旧路径，CancelledError 传播。最终 sanitized 正文才进入 token/done/JSON/持久化。PII、检查失败安全结果、grounding None/judged=0/degraded 和并发请求隔离有回归；计划无共享可变缓存。 |

## Validation Readback

只读 `data/eval/readiness-recovery-20261025/comparison-plan-local/`：`red.log` 为 **24 failed / 5 基线 passed**，`green-first.log` 为 **29 passed**，`green.log` 为扩展相关集合 **197 passed / 1 既有 warning / 5.23s**；`ruff.log` 为五文件 check/format 通过。随后复读完整 `full-matrix.log`：**7 failed / 2511 passed / 6 skipped / 3 warnings / 346.25s**，失败项均列于 `test_ci_dependency_routing.py`。本评审不推断原因，不重跑；不能以定向绿代替尚未满足的原矩阵要求，E10 首调仍待该验证收尾。

测试既有中英完整正文 golden，也有真实加载 profile、真实裁剪链、零/负/等值、反向与不精确换算、额外追问/条件、重复/缺测，以及 JSON/SSE/保存正文和调用数。E10 尚无真实结果：local generation_time 是本地构造/检查成本，不是模型时延；预期省掉 Cobalt 三次生成仍须在原 36 槽实际确认，未适用题和所有失败留分母。

## Cross Review

已正式复读 `implementation-critic.md`，其独立 0 新 finding、F-01/F-02 实施符合替代的结论与本报告一致；双方都未将中途或最终失败矩阵称为通过。没有追加模型预检、扩大永久防御项目或改变既定小试门槛。F-01/F-02 维持已接受替代且待提交闭环，不因定向通过提前授真实资格。

## Validation Closeout

随后逐项复读原 `full-matrix.log` 七个失败栈，全部在子进程启动 `uv` 时为 `FileNotFoundError: [Errno 2] No such file or directory: 'uv'`（例如日志第 53、69、84、99、114、129、144 行）。原 **2511 passed / 7 failed / 6 skipped / 3 warnings** 保留。主线恢复子进程规范 PATH、未改代码或测试后，`dependency-path-recheck.log` 对受影响文件给出 **16 passed / 7.32s**。

这些补充证据解决了先前待收尾的环境执行缺口：原矩阵其余通过结果与受影响测试的定向复验共同支持本轮本地验证完成，**不是单次全矩阵全绿**。无需由评审方重复测试；原 36 API 可按既定冻结和串行安排执行，真实质量/收益仍待实审。本人此次仅读日志并追加报告，没有运行检查或模型。
