# Critic Report — phm-thinking-context

**Review target**: `requirements.md`、`design.md` Experiment v1及本轮已采纳修订、`tasks.md`。
**Review mode**: 独立完整设计审查；实现范围为冷路径评测profile和证据统计，不改生产生成/检索热路径。按仓库规范与defender独立并行，未读取对方未完成意见。
**Review date**: 2026-09-14
**Method**: 只读核对本仓库 `focused_eval.py`、`focused_cases.py`、相关unit/E2E/golden和现有验收helper；没有运行测试、GPU、服务、构建、下载或访问关联仓库。只写本文件。

## Summary

- Critical: 0。
- High: 0。
- Medium: 1项设计契约缺失，修订已采纳。
- Low: 1项配置事实表述不一致，修订已采纳。
- **Admission**: 当前设计可进入P7最小红→绿实现和冻结配对输入；没有剩余C/H设计阻断。P8–P12的具体提示须按设计逐阶段冻结并留golden，背景替换算法仍需按原约定补审。准入不代表模型质量通过，也不表示新的45/9案留出已经完成。

## Findings

### F-01 — Freeze the native holdout decision before observing its results

- **id**: F-01。
- **severity**: Medium；按critic模板§2，原文明确45案分母但未定义原生通过阈值，属于验收契约欠定义。本项仅影响冷路径报告，不触及线上降级或共享状态，因此不按热路径High起评。
- **location**: `docs/specs/phm-thinking-context/design.md:18`、`tasks.md:8`；相关实现 `scripts/phm_system_eval/acceptance.py:6`与`:36`，涉及AGENTS§1.2、§7的冻结验收和测试契约。
- **symptom**: 初稿只写“新45案作独立留出”，同时给出了PHM的8/9、9/9、25/27门槛。对一份原生40/45与41/45结果，初稿没有可在结果出现前确定的通过判据；若只复用总体计数，也不能执行后来增加的工具18/18要求。
- **impact**: 可在看过留出结果后改变“优化有效”的含义，或将总体合格但工具子集未过的结果误称为达到所选验收标准。不会改变原始模型输出，但影响用户选择依据。
- **root_cause**: 新实验继承了题型和原grader，却没有明确继承或重新冻结原生联合验收阈值。
- **recommendation**: 在选择记录前冻结45个唯一case ID、总体严格至少41/45、工具18/18的联合条件及原始评分字段；工具协议诊断与完整工具案例严格通过分别报告，不能临场混换。未知、未执行、重复ID或不安全结果不得缩分母获得通过；所有门槛达成也只支持本轮固定题集，不证明普适代理能力。PHM使用单独9案/27事实契约，保留旧12案/36事实入口语义。
- **verification**: 新验收统计进入实现时，用固定45案证明41通过但一个工具案例失败仍不达联合门槛；证明null、缺案、重复或unsafe不会通过。新PHM9案正控与任一缺链、未知事实、少于25正确事实的负控均固化，同时运行旧12案契约回归。无需为门槛统计调用模型。
- **status**: open；主Agent已在设计`:18`明确41/45且工具18/18，设计缺口解决；实现证据、测试与commit/tracking尚未完成，不标closed。

### F-02 — Distinguish a requested seed from deterministic generation

- **id**: F-02。
- **severity**: Low；按critic模板§2，属于文档与现有配置事实不一致，不改变请求或安全不变量。
- **location**: `docs/specs/phm-thinking-context/design.md:7`、`:30`；实际请求 `scripts/model_capacity/focused_eval.py:217`。
- **symptom**: 初稿称“无确定生成seed”，但execute_case每次明确发送`options.seed=case.seed`，两组相同case会请求同一seed。读取任意该路径的冻结request即可确认，无需运行推理。
- **impact**: 会让用户把请求未固定seed与已固定seed但GPU/服务过程未证实位级确定混为一谈，妨碍复现与因果边界解释。
- **root_cause**: 把非确定生成的限制简写成不存在seed配置。
- **recommendation**: 记录“已请求同一case.seed，但GPU执行未证明位级确定”；明确顺序效应和单次生成的局限，不据单案翻转证明机制。保留原请求参数，不为修正文案更换采样。
- **verification**: 静态检查实际payload与设计一致；新P5/P7请求对比应断言seed与其他options逐项相同，仅think不同。
- **status**: open；已独立读回设计`:7`、`:30`的正确表述，文档修订已采纳；等待归档提交，不标实现测试已通过。

## Accepted Design and Execution Boundaries

**praise (non-blocking)**: P5/P7保留旧提示字节、相同T=.7/top_p=.8/top_k20及4096预算，只切Thinking；没有把采样不同的P6冒充开关对照。旧P5含来源字段歧义仍如实保留为基线，另以P8/P9单因素修订，不回写旧成绩。源码中`profile_options`返回独立字典，新增P7可以保持最小边界。

### Pairing and Denominators

- Phase A是15个基础场景×3长度，每组45次、两组90次观察；不是90个独立业务场景。相同(seed,kind,length)的完整case字节必须一致，跨长度的`base_scenario_sha256`、问题、真值、工具DTO保持一致，只改变背景和相对位置。现有facts/padding RNG分离及配对测试为此提供实现基础。
- Phase B每条件15案，与Phase A只能取相同seed=1101、相同长度及题型的15案配对，不能拿15案率与45案总率比较。中性背景控制为3长度×2工具题×3已暴露seed，每臂18案；具体token对齐/位置算法尚待冻结，不能在看过该变体结果后修改。
- 分组先P5后P7的时间顺序已明确；它可以作为有界探索，但不能靠配对检验消除缓存、运行时点或单次生成噪声。按seed/题型聚类和多重比较限制保留，不宣称总体统计显著。
- 1101/2202/3303已暴露，只用于探索。新4101/4202/4303的选择记录要包含全部已用于调参的seed、profile、policy/options/schema SHA和计划ID，在新结果执行前冻结。若观察结果后再改候选，该批即暴露，不能仍称同一独立留出。当前`selection_evidence`依赖传入的暴露清单，不能替代完整实验记录审计。

### Budgets and Failure Semantics

设计已明确4096/8192为**每次生成**上限，包含Thinking，最多六次生成共用180秒；它不是最终答案额度，也不是全案最多4096输出。P12只改每次输出预算，不能同时放大总时长而仍称单因素。若另改时间上限，应单独冻结和报告。

4K/8K/16K是既有目标标记；`create_case`以target减2048形成正文预算，实际完整请求还含system、工具schema、assistant思考/参数和回包。现有`input_budget`每轮计算完整messages/tools，保留模板余量；报告需给实际usage，不能直接将目标当作模型实际收到长度。实际64K分配、当前模型digest、缺GPU样本、失联共享进程与原始流证据继续沿用现有门禁。

可观测的漏调用、错参数/依赖、重复调用、输出耗尽或严格答案错误为模型任务失败；HTTP/usage/资源/归属不可核验或全案timeout仍为null并安全停止。原“先完成整组”应按已冻结计划完整纳入分母理解，不能越过现有unsafe停止门禁强行续跑；completion中的未执行项继续单列。

### Native Versus Real PHM

原生题使用受控工具回包，能够测八选一及跨轮依赖；工具链题本来已给主要步骤，所以不能称完全自主规划。错误调用只返回错误且不能泄露未来DTO；先错后改即使答案正确仍按原协议失分，不增加自动修复输出。

真实PHM明确独立使用P0/P2、增强说明和compact，而P8–P12提示只用于原生；修订已明确禁止把后一组收益转述成前一组部署改进。PHM的6案探索与9案留出分别报告，不与原生45/90合并。真实来源仍需Java/DM、Entity、当前算法直接执行、RAG原文及private SHA完整门禁，不能用合成oracle产生回包，也不能把完成指定统计工作流扩写为全部系统能力。

共享RAG须新建当前boot/PID/start_ticks/argv与真实预热证据；旧proof文件不能表示当前驻留。P7原生工具续轮的thinking原样保留、实际OpenCode的reasoning回传、RAG HTTP的独立reasoning参数是三个不同入口，应分别取证；mock只证明适配契约，不证明模型实际输出或上游完整互操作。

## Implementation Verification Needed

以下是已授权设计的后续验证条件，不是当前未实现P7的缺陷报告，也不要求扩建平台：

1. P7先红→绿：与P5 options/policy/seed一致、think不同；旧P5/P6 golden原字节不变；冻结manifest和run拒绝篡改；仍拒绝未验证profile部署。
2. 密封进程内E2E将P7加入现有ScriptedBackend续轮路径，验证历史thinking逐字保留、oracle不进入请求、工具结果仅进入后续轮、错/漏/重复调用仍失败；现有缺usage、timeout、partial、资源缺测和输入增长测试保持。
3. P8–P12实施前冻结实际policy原文与golden；来源字段提示只解释schema，不指定答案或正确工具；预算差异在request、manifest与报告一致。中性背景算法仍执行设计承诺的补审。
4. 新45/9案联合验收须有专门参数或入口。现有`live_acceptance`明确要求12案和36事实，直接套用会拒绝新9案；`strict_acceptance(..., 41)`本身也不检查工具18/18。可做最小独立适配，不能无意修改旧报告门槛。
5. 实测期间冻结代码和输入，不并发重测试；交付前完成指定工程矩阵、原始证据归档、拥有对象的身份核验清理及critic/defender结果复核。模型不达阈值是有效结论，代码测试通过不得替代模型质量验收。

## Invariants and Final Admission

本阶段不新增shared_state键、生产降级策略、权限、联网目的地或数据库迁移；不涉及新的STRIDE攻击面或真实故障诊断算法，因此不人为扩大安全/FMEA改造。现有None不转0、工具返回阶段隔离、只操作自有资源与不删除失败记录的约束保持。回滚范围为新增冷路径profile/统计/文档，不修改旧实测原始数据。

两项初审建议均已在设计中落实。**可开始P7红→绿与冻结实验，剩余C/H设计阻断为0**；后续profile和统计的上述条件按阶段验证，不将设计准入提前标成实现、留出或通用PHM能力通过。
