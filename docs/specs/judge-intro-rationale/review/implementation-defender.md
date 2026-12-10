# Implementation Defender — Judge Intro Rationale (P4)

**Date**: 2026-10-29  
**Scope**: P4 生产文本 diff、golden、真实 adapter 的 JSON/SSE API 断言、红绿日志、192 槽协议及临时 P1/P4 配置。  
**Independent verdict**: 无新增生产 Critical/High。当前实现符合已审的同次提示语义澄清；可完成原实验准备，尚无真实理由改善、质量通过或默认开启资格。

## Implementation Assessment

生产变更仅在 `core/prompts/domain_profile.py:160` 的原 entail_single 后追加设计文本。原 P1 对数字、主体、条件及来源的要求保留；新增文字区分没有具体属性的引导语与资料没有信息，并明确引导语内事实仍核查。没有改 claim 切分、删声明、强制 bool、改写理由或新增模型调用。

judge 构造、同步/异步单次调用、schema、解析、cache 与 None 路径没有 diff。完整新 prompt 沿原缓存键区分；默认关闭和仅本地单声明适用范围未扩张。golden 只增加这段文本，原 claim/context 及不可信分隔仍各出现于原位置。不能把测试 mock 返回的正确理由理解成模型已经修复。

`tests/e2e/test_answer_publication_api.py:690` 在已有 JSON/SSE、source-context 与 single-contract 组合中核对 P4 实际到达 judge HTTP，关闭时不存在。原断言继续要求一次生成、两条 claims、两次模型核验、完整总数/coverage 和原 true/false 聚合值。它验证传输与计数，而不是删除引导语来取得较高分。原 unavailable/None 与原始 false 语义继续由已有矩阵覆盖。

## Evidence Read

| Evidence | Observed result |
|---|---|
| `judge-intro-local/red.log` | 9 failed、8 passed：golden 及八个启用路径的 P4 实际输入断言先失败，关闭路径保留。 |
| `judge-intro-local/green.log` | 161 passed，17.02s。 |
| `judge-intro-local/probe-red.log` → `probe-green.log` | I1/I4 的 mapping/预算/none/模板配置先 2 failed，修订后 28 passed。 |
| `fast-record-answer-local/frozen-probe-first.log` → `frozen-probe-green.log` | 临时回归 2 failed → 30 passed，含 I1 原文本精确恢复。 |
| `record-intro-full-matrix.log` | 最终 2482 passed、6 skipped、3 warnings，273.10s；退出 swigvarlink warning 亦保留。 |

日志均位于 `data/eval/readiness-recovery-20261025/`，本 reviewer 未运行任何测试。

## Actual Input and Experiment Boundary

192 协议前 27 个完整 case 对象与原 source-mapping 协议相同。新增 actual 的 claim 和五个新增 case 的 context 均逐字等于原 r1-TjJ-c4 HTTP 第 15 行内的对应分隔内容；没有重包裹上下文或传入离线期望答案。正确 180 天、错误 90 天、错误“没有任何信息”、另一对象无据属性四个控制均具备可判的真实上下文。

I1 保留完整原 P1 文本，I4 使用生产 P4 且探针在调用前核对协议文本。两臂 none、budget、single contract 与 mapping 相同，仅提示规则不同；纯来源仍走原 helper，其他仍一次 aentail。原 four source cases 不冒充模型输出。

只读审阅还发现临时 QA 的 P1 加载曾把反斜杠和 n 当作 rstrip 字符，留下文件末尾 LF，不能逐字重放原 P1。主线已最小修正，新增 `test_qa_frozen_p1_has_exact_original_instruction` 在红→绿中确认；NLI 的 P1 加载原本使用正确 LF。该问题未修改生产或原始失败结果。

协议的旧 M0/M1、26 事实、69 模型等继承文字也已清理。当前 I1/I4 各 96 逻辑槽，含 90 事实及 6 引导语；预期各 84 模型＋12 本地，合计 168 模型＋24 本地，仍以实际执行和重试为准。strict 只统计真实模型；本地 N/A；引导语允许任一可解析 bool，但理由必须完整且忠实，未知仍不合格。旧 P1 的错误理由保留，不以自动分或覆盖率代替全文审计。

## Adjudication and Readiness

独立实施复核没有新增生产 finding。已发现的临时 P1 换行与协议继承文字均在本轮修正并复读；没有新增真实预检或扩大原门槛。已交叉复读 `review/implementation-critic.md` 全文，其新增未解决 finding 为 0；生产范围、计数、None、golden/transport 与旧 P1 恢复的证据均与本次独立结论一致，无需额外替代。

当前实施无剩余阻断；最终提交/Ruff 和协议冻结仍由主线完成，之后可按已审 192 槽执行；当前不能授予候选合格或直接越过 NLI 进入 QA36。

后续候选必须对全部计划槽审核标签、完整理由、严格格式、None、调用及耗时，再按原设计进入同轮 QA36、独立新留出及原资格判断。P4 的真实输出长度、重试和延迟尚待测量；默认及第3/4步保持原状态。E6/E7 与 F-02 不属于本报告。

本次只读实现、保存日志及已有实验输入，并写本报告；未运行模型、测试或业务 helper，未修改生产、raw 或 HEAD。
