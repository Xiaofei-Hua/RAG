# Acceptance Implementation Defender Review

**Review date**: 2026-09-14  
**Scope**: `scripts/phm_system_eval/acceptance.py` 的新增thinking入口、旧12案兼容、`tests/unit/test_phm_optimization_acceptance.py`及持久红绿日志。只读静态核对和文件SHA，没有重跑测试、模型、服务或读取尚未完成的工程矩阵结果；仅写本报告。

## Verdict

剩余 Critical/High 为0。新增原生45案/18工具联合门槛和PHM9案/27事实门槛与冻结设计一致；旧12案入口保持原判定语义。F-01所要求的最小验收函数与永久回归已落实，可用于后续冻结的留出统计；当前没有新留出结果，不提前称模型通过，提交与tracking继续待办。

## F-01 Decision

| Finding | Severity | Decision | Evidence |
|---------|----------|----------|----------|
| F-01 | Medium | accepted；实施与回归已核对 | `thinking_native_acceptance:44–58` 联合总体≥41/45与工具18/18；`thinking_live_acceptance:40–41` 固定9案/8报告/25事实，并由共享helper要求9条完整链及27项事实可观测。 |

五步核验：原 `strict_acceptance(..., 41)` 确实没有工具子集约束，且旧live入口只接受12案；总体41成功但其中一个工具失败是真实可构造的误判，永久测试通过把另一普通题改成功保持总数41来覆盖。独立添加两个入口、复用原严格分母和事实计数，成本低且属于本轮验收范围。当前实施保持旧入口的12/11/33参数，是比全局修改旧门槛更小的等价方案；无需改grader、业务代码或旧成绩。

## Boundary Check

- 原生入口验证45个计划ID、18个唯一工具ID及其从属关系；总体和工具分别使用原严格完整性检查，工具还要求 `tool_protocol_correct is True`。总体刚好41通过不会掩盖一个工具案例失败，也不能用总体严格分数替代工具协议。
- 原 `strict_acceptance:6–33` 保持不变：唯一完整ID、每案明确数值0/1及safe=true同时满足才complete。缺案、重复、null、unsafe不缩小分母；bool不当数值分，NaN/Inf也不在已知0/1内。已测质量不足可complete=true但passed=false，保留不可用与模型失败的区别。
- 新live入口通过 `_live_acceptance:61–87` 要求9案、至少8份报告、9条full链、末轮27项全部为布尔观测且至少25项正确。仅末轮恰好三个固定事实键计数，不从前轮补齐；少轮、缺键、null不会被当作False后继续满足完整观测。允许两项明确错误属于既定阈值，不等于允许两项缺测。
- 旧 `live_acceptance:36–37` 仍固定12案、至少11报告、12链、36项可观测且至少33正确。diff只把原常量抽入私有helper，没有替旧结果改阈值；原四类live负控仍在本次24项日志中。
- 严格JSON不是新live聚合器中的另一通过门槛，符合设计另列格式诊断的规定；不能在报告里将25/27事实门槛或业务报告得分改称严格probe JSON通过。

## Regression Evidence

只读日志 `data/phm_system_eval/thinking-context-v1/acceptance-red.log` 为15 failed / 9 passed，15项红因两个新入口尚不存在而ImportError，不能称所有语义断言都曾各自击穿旧实现。`acceptance-green.log` 为24 passed in 1.61s；本reviewer没有执行pytest。

新增原生七类负控覆盖工具得分、协议、总体、缺失、null、重复、unsafe；PHM八类覆盖报告、真实链、事实不足、未知事实及完整分母四类失效。PHM正控恰好25/27，原生正控恰好41/45且18/18，验证阈值边界而不只验证全满分样例。旧九项回归与新十五项共同通过。

读回源码SHA为 `5cccc6045e7a13f3dfcc4805259e0651b2a50bff2c9b51a4d2e90727c71dfdff`；测试SHA为 `26f8d113d5e6eb87ef8aeea134c888a8ed9febca6f5ab1f8eab95c5364f0bdd7`；绿日志SHA为 `de183a8634a576687993756c3d7294438d7f942734ece90ddbe750f6aa80669b`。

## Remaining Boundaries

函数是已评分结果的聚合入口，依赖调用方从首案前冻结的manifest取得完整expected_ids与expected_tool_ids；它不会自行识别种子是否暴露、工具ID是否被换成普通题、或重新审计HTTP/raw/resource证据。实际使用必须保留冻结选择和源文件SHA，并由原runner的资源/证据门禁产生score与full字段。当前源码搜索仅见新增定义及测试调用，因此本轮只确认函数契约，未声称后续实际留出已调用或已通过。

完整可观测分母是必要条件，不是45个独立业务场景或普适能力证明。当前全工程矩阵仍由主Agent执行，本报告只确认上述已完成的24项定向日志，不预填全量成功。
