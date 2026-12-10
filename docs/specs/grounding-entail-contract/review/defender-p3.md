# Defender Review — P3 Complete Rationale

**Date**: 2026-10-29
**Target**: requirements.md:3 REQ-007；design.md:64–78 Revision P3；tasks.md:3–7；附审 rag-judge-budget-policy/design.md:86–90。
**Method**: 完成原生回移162槽独立全文实审后，只读设计、当前profile/judge和原QA准备失败分支；未测试、推理或改业务/HEAD。

## Decision

新增 Critical/High/Medium/Low 均为0。**P3可进入已设计的单句profile红绿及原P1/P3的162槽准备；窄F-03观测转换也可进入既定回归。** 这是设计准入，不是实施通过、完整理由效果或QA36资格。P2仍不实施，默认OFF。

本轮原生回移P1三条虚构来源理由只命名文件，既没有说明来源不符，也没有说明缺依据；独立审阅详见 [NLI audit](../../ollama-structured-output-runtime/validation/nli-backport-v1-audit-defender.md)。格式81/81和标签78/78不能填补该缺口。P3针对已复现的输出完整性，不扩大成通用语言判定器。

## Minimal Change and Attribution

当前 `core/prompts/domain_profile.py:152–156` 是原P1可选常量；`agent/eval/judge.py:549–588` 选择常量后仍使用原资料/声明定界及“一句话理由”尾部。design.md:70–74只在该常量末尾追加“先说明支持或不支持的具体依据，再按需补充原文名称；不要只复述声明”的要求，没有具体实体、数字、文件名或期望布尔。

该顺序是合理的小假设：先形成有判断依据的句子，减少只复述名称后结束的机会。它不能证明结构化解码必然导致旧残句，也不能保证新提示会解决问题。原HTTP只有stop和短输出，未耗尽预算；不得把内部grammar因果写成已证事实。所引格式文档与修复讨论只解释格式能力，不能替代本轮完整理由实验。

schema字段/顺序、parser、真实claim/context、来源及分母保持；不在后处理拼理由、不强迫某个布尔、不新增模型调用。原T0/none/4096/60s/retry1及失败None不变。完整prompt已经是cache输入，增加文本自然区分响应，无需扩缓存机制。off/非本地、批量及其他metric继续走原常量/路径，不因新可选句改变。

新增几十字符可能增加prefill；完整理由也可能增加输出及耗时。实际usage和所有成功/失败时间按原口径保留，不预称加速。没有新API、状态、持久化或权限面；资料里的指令仍没有修改任务的权限。

## Existing Validation Boundary

保存旧P1提示作临时基线，P3用生产新提示。既定golden先红后绿；实际HTTP应比对完整消息仅差追加句、资料/claim仍各一次，schema/预算及原来源JSON/SSE路径不变。这些是本次直接行为验证，沿原single/default/local/cache与稳定矩阵即可，不扩成另一套通用防御测试。

同一最终backport，原27完整对象、P1/P3→P3/P1→P1/P3共162、0预热。旧P1残句全部保留，不从旧运行借成功槽。P3仍需78事实、81严格格式/覆盖、全部理由全文及逐项不退步；intro保持诊断身份，不强制true。理由按是否表达当前判定的具体依据审阅，不用长度、标点或关键词替代语义。若短句完整，即可通过；合法残句仍不能由审阅者补齐。通过后才另冻结QA36，新留出不提前打开。

## Existing F-03 Observation Alternative

本项是已接受 D-03/F-03 的最小落实，不是新增finding或旧finding实施关闭。独立核对 `scripts/run_acceptance.py:315–333`：准备异常为剩余pass构造cache=unmeasured，每题 `Sample(False,0,0,None,0,...)`，quality_pass=None，之后保存/返回。`scripts/acceptance_support.py:26–51` 的现有summary仅对成功样本计算时延，所以不能把规范化后的失败变成成功，也无需重建生产统计函数。

五步裁决如下：

| Step | Adjudication |
|---|---|
| Fact | 原准备失败分支确有0状态/0耗时/0事件及空答案占位，已读源行，不是推测。 |
| Trigger | 既有native预热HTTP500可在任何QA请求前进入该分支；三个计划槽仍应保留。 |
| Cost / impact | 冷路径观测会误导全槽时延；在临时controller返回处窄转换即可，成本小，无须改变模型或生产服务。 |
| Scope | 属既有协议“未执行≠0”的记录要求，保持D-03/F-03原范围。 |
| Alternative | 接受design.md:88–90：只处理明确unmeasured，完整原pass独立保存legacy_raw，样本status_code/latency_ms/ttft_ms/token_events/answer置None并标未执行；保留error、case IDs、三槽分母及质量未知。 |

保存的legacy_raw须保留原内容，不能与后续修改共享同一个可变对象。原scenario完成后再保存规范化result并把它返回给上层，使顶层聚合也看到未知值；其他pass逐字保留，尤其实际发起请求后的失败等待不能抹成None。现有summary的失败/未知含义不改。

设计中的原measure_scenario+MockTransport真实warmup500分支回归，直接证明无QA调用、三槽None及legacy_raw原0保留；已发请求失败的正控保留真实elapsed。这足以验证当前修订，不需要真实模型重跑、额外预热或改生产run_acceptance。临时包装和测试按既有流程归档后清理。当前只接受设计，红绿与实施仍待证，F-03不能提前closed。

## Critic Adjudication and Limits

独立判断后读取 [critic-p3.md](critic-p3.md)，其无新增finding、P3最小提示及F-03窄转换结论一致。接受各项非阻断判断的依据是上述实际残句、profile/judge路径和准备失败源行，而非评审角色权威。

没有范围外问题或新增交付门禁。后续模型效果仍未知；P3设计准入和E5开发准入互不代替，NLI残句的QA阻断只有原完整新对照通过才能解除。正式推理期间继续冻结源码/HEAD，测试与编译按已定纪律错开。

## Implementation Review — 2026-10-29

只读复核实际diff、临时runner/测试、历史HTTP fixture及落盘红绿日志。新增C/H/M/L均为0，代码没有阻止既定162实验的新问题；**在已安排的最终矩阵通过后，可冻结执行本协议，真实完整理由与QA资格仍待证。** 本defender未重跑任何测试或模型。

生产diff只有 `domain_profile.py:156–157` 追加原设计一句，及原完整prompt golden同步。独立读取AST常量，确认等于冻结P1全文加设计的那一句，也等于P3协议candidate_instruction；没有改judge/parser/schema、预算、失败None或调用数。

临时 `run_judge_policy_probe.py:48–57,94–96` 在独立worker configure之后、judge构造之前，仅对P1载入冻结 `entail-single-p1.txt`；P3沿生产profile。每个arm有新进程，因此P1对进程内profile的修改不会串到P3。P1/P3都显式source、single schema、judge用途预算和none开启，其余旧因子不变。

独立逐对象核对 `p1-actual-payloads.json` 的两例（虚构来源、一般NLI条件正例）与已完成backport的r1-P1真实 `model-attempts.jsonl` 全字段相等。`test_complete_rationale_probe_replays_exact_baseline_wire` 经真实LLMJudge序列化捕获HTTP，P1要求完整历史payload相等，P3只替换追加后的常量，仍检查完整对象且共两次请求。不是只测新词存在，也没有把manual或期望标签交给模型。

F-03实施限临时QA控制器：`normalize_unmeasured` 仅处理cache=unmeasured，先deepcopy完整原pass到legacy_raw，再把五个未测字段置None并加状态；原error/quality未知/样本身份和summary不改。`measure_observed` await原measure_scenario后规范化，同一报告保存result.json并返回上层。其他pass不经过变更，未改原生产runner、重试或实际模型路径。

回归直接调用原measure_scenario，以MockTransport触发native `/api/chat` HTTP500；断言只有这一个预热请求、没有QA请求、三槽保留、五字段None、HTTPStatusError/quality未知及legacy_raw原0存在，保存文件与返回对象相等。另构造已有500/17.2ms的已测pass正控，证明转换逐字保持该对象；这部分是转换正控，不冒称又执行了真实QA失败。原分支产生未测槽与转换行为均得到直接覆盖。

已读 `entail-p3-red.log`：原golden缺追加句、P1/P3配置函数缺失、观测包装缺失，共4 failed；`entail-p3-green.log` 为154 passed / 17.86s。原single/default/nonlocal、隔离格式绑定、cache、预算/none、失败无额外修复及来源HTTP回归沿用。主线报告Ruff修正临时文件import/格式后通过；本报告没有将此描述成defender执行。当前 `entail-p3-full-matrix.log` 仍运行，尚不声称最终矩阵通过。

### Frozen Protocol Recheck

`nli-protocol-p3-v1.json` 的27个完整case对象与上轮backport协议逐对象相等，P1/P3→P3/P1→P1/P3、162逻辑、0预热、78事实/81格式及覆盖、原intro诊断和所有失败槽保持。schema相同，新增句是唯一模型侧因子。原runtime/端点、独立cache、物理重试完整记账及首槽冷启动保留。

审阅指出的继承文案已在首调用前修正并复读：两臂source on、两臂single-contract-v1 cache身份，归因改为固定schema下单句效果。semantic_pass和candidate_gate也显式落实已接受REQ-007“完整具体依据，残句资格未获证”，同时保留原bool/格式指标、不设字数/标点/关键词门槛。这是已接受门槛的准确冻结，没有新增实验或放宽条件。

F-03可记为implemented / targeted verified，最终矩阵及新QA执行依各自原流程；不能把观测修好写成QA已获准。P3即使mock及矩阵通过，也只获得真实162实验资格，不能预授候选会生成完整理由。
