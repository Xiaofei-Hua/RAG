# Critic Review — Thinking Performance

**Review target**: `requirements.md`, `design.md`, `tasks.md`（初版设计）  
**Review mode**: 完整 critic；对新增 judge prompt 做限定范围 STRIDE 检查  
**Review date**: 2026-10-24

## Summary

- Critical: 0
- High: 1
- Medium: 2
- Low: 0
- 结论：批处理方向与实测瓶颈相符；补齐以下实验定义后可进入编码。不得仅凭核验覆盖率和答案得分决定打开批量开关。
- 评审边界：只检查性能假设、评分有效性、核验算法和预算语义；不新增哈希、一致性对账或外围防御工程。Stage 1 旧 `/tmp` 快照已丢失的问题由主 Agent 更新为持久 Git 恢复点，本报告不重复立项。

## Findings

### F-TP-01 — SQuAD2 的无答案标签需要保留原段落范围

- **id**: F-TP-01
- **severity**: Medium。依据 critic §2 的接口/指标契约欠定义；该项只影响离线评测，故不套用热路径最低 High。
- **label**: suggestion (blocking)
- **location**: `docs/specs/thinking-performance/design.md:19-22`；根 `AGENTS.md` §0.1 收益验证，REQ-002/003。
- **symptom**: 当前设计把所有抽样段落放入一个可检索 corpus，却直接沿用 SQuAD2 的无答案标签。官方标签表示“给定段落没有答案”，没有保证其他抽样段落也没有答案；在新 corpus 中找到有效答案仍会被统计为错误拒答行为。这是评测范围变更造成的标签语义问题，并非声称已抽出的 64 题必然有冲突。
- **impact**: 拒答精度/召回和总质量门槛可能奖励错误拒答或惩罚正确回答，使批量实验的质量结论不可解释。
- **root_cause**: 抽取问答的原始上下文范围与新 RAG corpus 的检索范围未绑定。
- **recommendation**: 在 `design.md:21-22` 明确 SQuAD2 有答案与无答案题均限定在该题原段落对应的检索 scope，复用已有 filter 能力；若坚持混合 corpus，则必须另行审定其中无答案标签，不能沿用原标签。注明该组测量段落内检索/拒答，不将其文档 recall 与跨文档检索成绩混称。
- **verification**: `tests/unit/` 固化两个段落的 fixture：A 的问题在 A 无答案，但 B 明确包含答案；确认 A 的评测请求只允许 A。另有有答案题同样受 scope 约束，避免仅对无答案题额外提供提示。数据构建测试保存原段落 ID 与问题 ID 的对应关系。
- **status**: open

官方依据：[SQuAD2 项目页](https://rajpurkar.github.io/SQuAD-explorer/) 将无答案判定限定为给定 paragraph，不是任意外部 corpus。

### F-TP-02 — 批量核验的启用条件缺少声明级误判门槛

- **id**: F-TP-02
- **severity**: High。依据 critic §2 High 的“热路径改动缺必要回归测试”；直接涉及 `core/AGENTS.md` §3 在线 grounding / LLM judge。现有安全降级设计成立，不将问题升级为 Critical。
- **label**: issue (blocking, must-fix)
- **location**: `docs/specs/thinking-performance/design.md:32-35,44`；`agent/guardrails/grounding_guardrail.py:125-145`；REQ-005/006。
- **symptom**: 核验器对同一批所有声明都返回合法 `true` 时，judged/total 仍是 100%，unknown 仍为 0；固定生成答案与引用也可以完全不变。因而当前列出的延迟、调用数、答案/引用和覆盖门槛不能单独区分正确批量判定与误报支持。设计提到支持原句和明确矛盾 golden，但尚未要求逐声明真值评分，也未覆盖“资料没有提到”的常见非蕴含情况。
- **impact**: 可能把减少判定能力造成的速度收益误认为等价优化，批量互相干扰所致 false support 无法从聚合分数识别。
- **root_cause**: 质量门槛主要约束输出答案与是否完成核验，没有明确约束核验 verdict 本身的准确性。
- **recommendation**: 在 `design.md:35` 明确固定输入实验的逐声明真值：来源直接支持、明确矛盾、证据未提及三类；以现有公开文本组成少量混合真假的批次，保存声明 ID、期望判定与依据。对 B=1/2/4 分别报告 false support、false reject、unknown 和逐项分歧。混合批次及顺序置换应保持相同对应关系。默认启用至少要求这些固定 golden 无新增 false support、总体判定正确数不下降，且原有 coverage 门槛满足；样本不足则仍保持 B=1。此处不要求新建大规模 NLI 数据集或另一套外部 judge。
- **verification**: `tests/fixtures/` 保存混合支持/矛盾/未提及声明及期望 ID 结果；`tests/unit/` 检查一个全 true 的合法响应在质量评分中必然失败，乱序响应仍按 ID 正确评分；真实模型 A/B 对同一组 frozen claims/context 统计上述错误数。原有预算耗尽、未知和取消测试按设计继续保留。
- **status**: open

### F-TP-03 — 答案评分和证据指标需要固定操作定义

- **id**: F-TP-03
- **severity**: Medium。依据 critic §2 的字段语义欠定义；仅离线评分逻辑，不改变热路径。
- **label**: suggestion (blocking)
- **location**: `docs/specs/thinking-performance/design.md:22,35`；REQ-003/005。
- **symptom**: “标准归一化 EM/token F1”未明确中文 CMRC 与英文基准是否采用各自官方 scorer；“文档级 recall/precision”也未区分原始召回、送入生成器的 kept-set 和最终引用。同一结果可因中文分词或证据集合选择得到不同得分，无法提前解释“不下降”的判据。无答案题的 gold evidence 集合为空时，常见直接相除或填零处理还会产生无意义证据指标。
- **impact**: 无法稳定比较优化前后，也可能把正确的两文档召回与只引用一篇的回答视为同一种证据覆盖。
- **root_cause**: 数据集官方答案评分、项目文档级证据评分和最终回答引用评分尚未分别定义。
- **recommendation**: 在 `design.md:22` 固定每个数据集的 normalization/多参考答案 max 规则；若为便于落地采用项目统一分词，明确命名为项目指标，不称官方成绩。文档 ID 精确映射 qrels，至少分开 generation evidence 与 final citations 的集合指标；Hotpot 支持句原始标注保留，文档级分数明确不是官方 supporting-fact F1。无答案 gold-empty 的 recall/precision 标记不适用，并列出分母/样本数，不伪造 0。拒答的 operational definition 需区分正常无证据终态与超时/服务异常；后者仍进失败分母，不计正确拒答。
- **verification**: `tests/unit/` 使用中文部分重合、多参考答案、Hotpot 两支持文档只保留一篇、重复 chunk 引用、空 gold、请求异常等小型 fixture 固化精确预期；同一结果重复评分得到相同值。
- **status**: open

## Accepted Decisions

- praise (non-blocking): 一次只改变批大小，先冻结输入再进行 HTTP A/B，初始默认 1，收益不足保持关闭；这一边界能产生有解释力的性能结论。
- praise (non-blocking): 64 题按来源和类型分层、调优前冻结留出集，并明确小 corpus 不是官方 fullwiki 排行榜；无需为本轮扩大为全量 leaderboard 工程。
- praise (non-blocking): request span 只记录时间和结果，不放正文；阶段墙钟取区间并集，native replay 独立报告，residual 不冒充队列时间；这些 profiling 口径正确。
- praise (non-blocking): 批量结果不写入旧单条缓存、仍限制 16 条候选/16 次 judge/32 次模型调用、每请求并发不超过 2、预算耗尽保持未知；允许降级多消耗一次批调用，不能为了覆盖率放宽预算。
- praise (non-blocking): sync/async 同步实现、取消传播、无新 shared_state 键、完成检查后发布，均与现有编排契约相容。

## Invariant and Safety Check

| Area | Result |
|---|---|
| Stateless skills / request isolation | 保持预算对象私有请求状态，未新增单例请求属性 |
| Sync / async symmetry | 设计显式要求；待实现回归 |
| shared_state ownership | 无新键；request_cost 仍由 harness 整键写入 |
| Unavailable is not zero | 缺失/重复/非布尔等保持未知；原预算内降级，设计可接受 |
| Local judge / temperature / cache | 复用现有 `_ask/_aask` 的本地 temp=0 和缓存，不要求另建缓存体系 |
| Spoofing / elevation / repudiation | 未改调用者身份、权限或审计接口，无新增工作项 |
| Tampering / prompt injection | 新 batch prompt 继续资料/声明定界和忽略指令，保持现有边界 |
| Information disclosure | 只用公开 benchmark；profile 无正文/凭据 |
| Denial of service / budgets | 复用现有模型、judge、期限和并发限制，不扩大配额 |

## Review Evidence

已只读检查最新根、agent/core/tests `AGENTS.md`、critic 模板、三个规格文件，以及现有 judge、grounding、request budget 实现。未运行真实模型、未改实现、未改索引、未创建提交。

## Design Recheck — 2026-10-24

**Gate result: 可进入编码。** 以下为修订设计的复核结论，取代初版 Summary 的设计阻断结论；当前设计级未解决 Critical / High 均为 0。实现及真实模型验收尚未执行，不把设计修订记为已测试通过或已提交关闭。

| Finding | Revised decision | Design gate |
|---|---|---|
| F-TP-01 | SQuAD2 请求限定原 paragraph 所属文档；CMRC/Hotpot 在各自 corpus 检索；明确无答案标签范围 | 已解决 |
| F-TP-02 | 至少 32 条支持/矛盾/未提及控制声明，含混合真值、主体/数字替换、中英文；B=1/2/4 独立报告真实错误，新增 false support 或 false reject/unknown 增加即不启用 | 已解决 |
| F-TP-03 | 分别采用三个数据集的官方答案评分语义；区分 generation evidence 和用户可见 citations、原文档去重、空 gold 不伪造 recall；异常终态不算正确拒答 | 已解决 |

Profiling 已明确为模型操作墙钟并集与累计量，未观测预处理/hooks 等留为请求余量；不是完整 skill 计时，native residual 也不代表精确排队。此限定足以支持本轮批量核验假设，无需扩大 tracing 范围。

Stage 1 已正确替换为真实 Git 恢复点 `5a9bfda6ac` 和完整组合基线 `1f293a5051`，不再依赖丢失的临时快照。此处只核对设计叙述，本次未重复做 Git 历史审计。

后续仅需按已约定测试/实验验证上述修订及原预算、未知、取消语义；默认值是否改变由冻结的质量与性能门槛决定。本次复核未新增范围或发现。
