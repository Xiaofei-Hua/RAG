# Critic Review — P3 Complete Rationale

**Review date**: 2026-10-29
**Target**: REQ-007、design Revision P3、tasks P3 Revision；另审rag-judge-budget-policy/design的Unmeasured Preparation Accounting。
**Mode**: 独立设计评审。只读源码、设计与已完成实验，不运行测试/模型/性能，不改业务或HEAD。

## Decision

新增Critical/High/Medium/Low均为0。**P3可进入已设计的单句profile红绿与原P1/P3三轮162准备；尚未取得真实完整理由、QA36或默认资格。** P2继续只保留设计，不与P3合并。正式推理阶段仍冻结源码、HEAD和运行时，测试/编译与模型实验串行。

已完成backport全文实审见`../../ollama-structured-output-runtime/validation/nli-backport-v1-audit-critic.md`：P1标签78/78、strict81/81、unknown0，但虚构来源三槽rationale只停在文件名，只有75条事实理由完整可证。不能因为字符串合法、标签正确而由评审补足理由。本设计直接针对该已复现缺口。

## Minimal Change Assessment

`praise (non-blocking)`：在原P1可选常量末尾要求先表达具体支持/不支持依据、再按需补名称，直接减少只复述claim或先输出带引号名称便结束的风险。文本没有case实体、值、文件名或预期bool；它表达通用任务要求，不是对单题答案的硬编码。

仅追加该句即可保持归因：schema、字段顺序、尾部格式、实际claim/context及定界、parser、来源与分母均不改。原单次请求、SDK retry1、T0/none/4096/60s及失败None继续保留；不得在输出后补理由或增加第二次核验。完整prompt已进入cache key，无需改cache机制。off/非本地、batch/其他metric的原行为也不应随常量修订改变。

只读复核[官方结构化输出说明](https://docs.ollama.com/capabilities/structured-outputs)：文档说明schema约束及在prompt中说明schema的建议；先前已核对的[#15901](https://github.com/ollama/ollama/pull/15901/files)只修复think=false时格式约束传递。两者都不证明合法字符串必然是完整解释，也不证明本句提示一定有效。P3是待实验的最小假设，不据此宣称grammar根因已完全定位。

新增数十字符会增加输入，完整解释也可能增加输出；保留实际usage/耗时，不预称加速。没有新状态、执行面、外发或权限变化，原资料中指令无权改变任务的边界不弱化。

## Comparison and Validation

保存原P1常量作临时基线，P3用生产新常量。既定实际HTTP mock应核对完整请求仅差追加句、schema与预算相同、实际资料/claim仍只出现一次；不能只检查新词存在。沿已有single/default/local/cache与来源JSON/SSE回归和稳定矩阵验证，不扩测试面。

两臂共同使用最终backport，原27完整case、P1/P3→P3/P1→P1/P3三轮162、0预热保持。基线残句原样保留，不能补写、删除困难case或从旧运行拼成功槽。候选须完整78事实、81严格格式/覆盖及全部理由实审，逐项不退步后才另冻结QA36。理由完整性按实际语义裁决，不增加最短长度、标点或关键词门槛；intro保持原任意可解析bool及不新增不实事实的诊断身份。

## Existing F-03 Observation Alternative

**准入；不是新finding，也不是既有F-03实施关闭。** 已只读核对run_acceptance.measure_scenario：准备异常分支为剩余pass构造cache=unmeasured及每题Sample(False,0,0,None,0,...)；成功或实际发起请求的pass走另一分支。既有critic F-03/defender D-03已要求把未执行占位与实际等待区分，本次仅落实该冷路径观察契约。

在原measure_scenario完成后，仅对明确unmeasured的pass保存独立的完整legacy_raw快照，再将样本status_code/latency_ms/ttft_ms/token_events/answer置None并标unexecuted_preparation_failure，保留error、原case IDs、三槽分母及quality未知。快照不能与随后修改的对象共享可变引用而丢失原0。其他pass和实际请求失败的真实耗时逐字保留；保存规范化result并向上层返回同一规范化视图，避免顶层聚合再读旧0。原successful-only summary的失败/未知语义不应被改成通过。

已设计的原measure_scenario native warmup HTTP500 MockTransport回归能直接验证真实分支：三槽无QA请求、主计时未知、legacy_raw仍有旧占位；已发请求后失败的正控验证真实elapsed没有被抹除。无需真实模型重跑或改生产run_acceptance、runtime、重试或调用数。临时测试与包装按既定归档后清理。

该观测准入不解除NLI残句的QA阻断；实施、红绿及数据复核仍待完成，不能将设计接受写成原F-03已关闭。

## Implementation Review — 2026-10-29

只读实际diff、临时probe及回归、原始红绿日志和最终P3协议。**未发现新增Critical/High/Medium/Low；P3与F-03观测实施符合已审设计。** 主线完整矩阵仍在运行；本节准入限于等待矩阵通过并统一冻结后，串行开展原P3 162与E5 120，不提前宣称真实理由或QA资格。critic未运行测试或模型，未改业务或HEAD。

生产仅在profile entail_single末尾增加已批准句子，golden相应增加；judge、schema、parser、来源、预算、cache和批量路径没有本轮代码改动。临时configure_instruction_for_arm仅给P1恢复冻结旧常量，且在构造judge前执行；P3使用生产新常量。两臂策略均开启single/source/judge budget/none，全局budget保持false，每arm-round独立新进程/cache。

独立文件比较确认entail-single-p1.txt等于上一阶段P1指令；p1-actual-payloads.json中的negative_fabricated_source与nli_condition_pos两条完整请求，等于backport历史r1-P1实际HTTP。新增回归通过真实LLMJudge组装来源组和通用组请求，以密封的AsyncClient.send返回fixture：P1完整payload相等，P3仅将base替为追加句后的常量，其余字段相等，实际发送两次。它证明因子没有混入schema/预算变化，不证明模型理由已经完成。

F-03的normalize_unmeasured只处理cache=unmeasured，先deepcopy完整pass到legacy_raw，再置五个未测字段为None并标unexecuted_preparation_failure；case、error、quality未知及原summary保留。measure_observed保存规范化result并把同一内容返回上层聚合。原measure_scenario及生产调用逻辑未改。回归实际经过原native warmup HTTP500分支，只观察到一次/api/chat、没有QA请求，保留三槽、原0与HTTPStatusError，且落盘对象等于返回对象；另一个已测HTTP500/17.2ms样本完整不变。原summary只统计成功样本的时延，无成功时分位数原本已为空；未测0不会作为成功耗时进入该summary。

证据为data/eval/readiness-recovery-20261025/entail-p3-red.log（golden及两个probe/helper入口共4失败）与entail-p3-green.log（154通过，17.86s）。主线报告Ruff/import修正和格式化已完成；完整entail-p3-full-matrix.log在本次裁决时尚无最终汇总，不能把定向154通过替代全矩阵结论。F-03可记implemented/targeted verified，正式归档状态由主线在其原tracking中维护，不把这次观测验证当成QA通过。

已深比较nli-protocol-p3-v1.json：全部27完整case不变，原78事实、81格式/覆盖、intro、None和相对质量规则保留；P1/P3、P3/P1、P1/P3仍162逻辑且0预热、同最终backport，全部物理尝试另计。发现的三处继承P0/旧schema因子说明已由主线修正并复读确认：两臂都source on及single-contract-v1，本轮schema固定，只比较新增句。semantic_pass/candidate_gate已显式保留REQ-007完整具体依据要求，不靠长度、标点或关键词评分。正式推理前完成矩阵与冻结后，无剩余本轮实施阻断。
