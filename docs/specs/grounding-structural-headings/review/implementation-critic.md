# Implementation Critic Review

2026-10-30，完整模式独立实施复核。**0 Critical、0 High、0 Medium、0 Low 未解决 findings**；当前实现无阻断。完整矩阵与提交仍待主线归档，不提前授真实 QA、性能或默认开启资格。

本次只读 diff、测试、fixture、已曝光原始 QA 及日志；未运行模型、测试或业务 helper，未改生产、HEAD 或未揭留出。

## Implementation Evidence

- `_strip_structural_headings` 使用完整行 `fullmatch`，仅接受 1–6 个 # 后空白或完整双星号外壳；只去掉一个末尾冒号后匹配六个有限标签。任何附加数值、否定、条件、来源或未知文字均保留。未命中行按原字串保留，以原 `\n` 连接；没有重写事实、语义去重或改动离线 `split_claims`。
- 六个 fixture 的完整生成正文与原 r1-D1 原始返回逐字相等；47 个旧声明与实际核验输入对应，保留序列恰为旧逻辑声明顺序减去 11 个标签，计数为 **5/5/5/12/3/6 = 36**。未知 `### 晨星泵参数列表` 和引用碎片仍在。fact 前两个实际 HTTP 发出顺序存在原有异步换序，不能用网络时序否定或替代逻辑声明顺序。
- `_online_claims` 默认 false；只有显式 true 才筛选。筛选抛错时原 answer 仍在，回原分句。`_prepare`、`_unavailable` 共用此入口，judge 不可用与空 context 的 total/unknown 使用同一保留分母。
- 纯标题走既有 `GroundingResult(None, degraded=True, reason="no_verifiable_claims")`；coverage 为 None，不记为 supported。max_claims=1 回归保留两条事实 total=2、judged=1、unknown=1/coverage=.5，未扩大预算。batch、取消、source mapping、缓存和请求级状态未改。
- 四个 API 回归进入实际 GenerateSkill、GroundingGuardrail 与 LLMJudge（模型返回 mock），覆盖 JSON/SSE、纯标题/混合正文。用户正文和持久化正文保持，judge 实际调用与 request-cost 计数一致；纯标题 raw_score=None/degraded，无重复 judge。mock 全 true 只验证输入、计数和发布路径，不证明真实理由质量。

## Validation

`data/eval/readiness-recovery-20261025/grounding-structural-headings-local/red.log`：22 fail、23 pass。其中 **17 个 unit 行为红 + 4 个 API 行为红**；另一个故障注入测试因新增 helper 尚不存在而红，是新增测试接缝，不能冒称原故障复现。绿阶段确实覆盖了该筛选异常回旧分句。

`green.log`：**166 passed，17.06s**。Ruff check/format 已由主线报告通过；本次读取时该目录的独立日志为 red/green/matrix，未将不存在的 Ruff 文件写为已独立复读。完整 unit/e2e/perf 矩阵仍在执行，不把定向绿替代完整矩阵。

## QA v2 Protocol

已独立比对 `validation/qa-protocol-v2.json`：无重复键，原六 case/manual 与 19 文档完整对象不变；D0/D2、D2/D0、D0/D2 共 36 唯一槽、各臂18，c1、六次预热及缺测/停止口径不变。原全部正文、全部实际理由、配对不退步和全槽线性 P50≤.75/P95≤1.05 门槛未放宽。

实际 runner 经 `FLAGS` 识别 `grounding_structural_headings`，D0 两开关 false，D2 共享最终生成与标题过滤 true；P4、模型、T、预算及其它节点策略相同。**这是修后组合对原基线的检验**，不能把全部收益单独归给过滤器；过滤器的直接 47→36 保留证明由固定输出回归承担。

首次复核发现的两处继承文字已修正并直接复读：`prompt_arms` 使用 D2，先前36槽保留且仅缺测/未执行为 None。没有新增行为门槛。完整矩阵及冻结提交完成后，可按此协议开始原36+6；旧失败结果不回写、未揭12不提前使用。

**praise (non-blocking):** 修复限定在在线声明入口，省去已复现的无事实工作，又保留原事实核验和用户完整正文。当前没有需要增加实现范围的发现。

## Final Validation

随后直接复读 `matrix.log` 最终记录及 `validation/local-validation.md`：**2587 passed、6 skipped、3 既有 warnings，270.07s，exit0**；Ruff check/format 通过已在 validation 归档。前文矩阵进行中是初审时状态，当前验证前置已齐。无新增阻断，可冻结提交并开始已审36+6，真实质量/性能资格仍待结果。
