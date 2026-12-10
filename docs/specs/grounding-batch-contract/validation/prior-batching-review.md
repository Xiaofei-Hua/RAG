# Judge Batching — Independent Engineering Scope Review

## Decision

**值得做一个固定输入、仅核验阶段的最小新实验；不值得直接把现有GROUNDING_BATCH_SIZE改成4上线，也不需再跑生成/检索大矩阵来判断这个问题。** 已有批量实现和真实失败实验。当前9B的核验成本有直接证据，但“少HTTP”不等于“少等待”；下一设计须先消除批量路径与已修单条契约的具体错位，保留相同声明、证据及原发布规则。

实际实现位于 `agent/eval/judge.py` 与 `agent/guardrails/grounding_guardrail.py`，当前树没有 `core/llm_judge*`。本次仅读源码、已有规格/原始结果，做JSON计数与算术；未运行模型、测试或业务函数，未写源码/协议。

## Existing Implementation

- `GroundingGuardrail`默认B=1，仅接受1/2/4；构造时冻结配置，回滚须重建实例。先取前max_claims=16，再分批，完整原claims仍用于total。async最多两批在途，结果依原批顺序回填，取消传播；不会把未判定当false或0。
- `LLMJudge.entail_many/aentail_many`已支持2–4条，批内整数ID、严格bool、缺失/重复/越界/非bool保持相应None；一条尾批委托single。**不接受一次送20条的整答批次**，大于4直接返回全None。没有自动逐条补核；只有原SDK重试，已发生调用不退账。
- 原预算仍为16次逻辑judge、32次模型操作、180s工作截止；批调用通过同一work.run/await_run计账。模型逻辑操作不是实际HTTP次数，超时重试均须另记。
- batch≥2继续使用旧profile `entail`；它含未填`{claim}/{context}`和`entailed`格式，然后再拼`verdicts[].supported`列表。single候选已使用instruction-only `entail_single`与JSON schema，但**JUDGE_SINGLE_CONTRACT_ENABLED不覆盖batch≥2**，批量也没有response_format。打开B4会同时改变契约，不是单纯分组。
- `GROUNDING_SOURCE_MAPPING_ENABLED`只在batch_size=1执行；切B4会取消原确定性来源核对。source-context仍可共同保持，但不能声称原2个本地判定继续存在。structural-headings在分批前作用于声明集合，和batch是独立因素。

依据：`grounding_guardrail.py:108–140,164–257`；`judge.py:416–492,549–708`；`core/request_budget.py:14–24`。现有ID解析/预算/None/取消单元已固化，未发现需要先重写这些机制的实际缺陷。

## Why Batch 1 Was Kept

`docs/specs/thinking-performance/results.md`及原始`validation/grounding-ab.json`记录了2026-10-24真实实验：Qwen3:14b、Ollama0.24，8段材料、32个不同控制声明，每组两轮；真假位置平衡，provider缓存共享。独立重数原始行如下：

| Batch | Measurements / claim judgments | Judge calls | False support / false reject / unknown | P50 / P95 |
|---|---:|---:|---:|---:|
| 1 | 16 / 64 | 64 | 0 / 0 / 0 | 10.271 / 12.521s |
| 2 | 16 / 64 | 32 | 0 / 0 / 0 | 14.274 / 30.264s |
| 4 | 16 / 64 | 16 | 0 / 0 / 0 | 10.635 / 31.188s |

B4调用少75%，P50却增加约3.5%，P95约增加149%；未达原先至少15% P50收益，所以保留B1并停止失败候选后续大QA。这不是批量语义全失败，也不是从未实现。旧B1返回rationale，batch不返回；测量是批量协议整体，不是纯网络往返消融。旧模型、旧契约的结果不能直接证明9B+当前格式backport必败，也不能被新实验回溯改判。

## Current Bottleneck and Possible Saving

### CONTROL-only legacy smoke

原始两题共22物理HTTP，其中**judge14**，并非14个都超时：7 ReadTimeout、4 CancelledError、3 HTTP200。后3条中行16在59.393s后只有20,150字符隐藏reasoning、content为空；只有行5和18有有效supported JSON（10.217s与30.874s，分别3,358/10,056字符隐藏reasoning）。因此是**2个有效NLI，12个无有效判定**，不是3个有效或14个超时。

生成已完成后，原核验等待仍把两题推至180s安全终态。已捕获judge的实际前缀仍有占位符/entailed→supported冲突；wire为旧max_completion_tokens、无none/schema。耗时证据首先指向逐条judge长隐藏思考/缺失正文/原预算耗尽，不能只叫HTTP网络开销。批量可能减少重复解码/上下文处理，但一次更大的长思考也可能更慢。

### U5 fresh holdout

两轮每场均109个总claims；16条上限内104个取得判断，其中2个本地来源映射、102个实际judge HTTP，尾部5个unknown（05四个、07一个）。实际请求是qwen3.5:9b、none、max_tokens4096、single schema；每题judge墙钟区间约4.8–11.8s。每场8题的有界条数为7/9/15/15/16/12/16/14。

只用当前B4、保持16上限但取消source-mapping时，正常需2/3/4/4/4/3/4/4＝**28个批请求**，相对102少约72.5%。这是无重试/缓存影响下的调用量算术，**不是延迟或质量收益预测**；原尾部5个仍unknown。若真正核验全部109条则需30批，意味着另改16条上限/调度契约，不能悄悄把它当同一batch-size因子。

本地0.24源码 `server/sched.go:421–423`把qwen35限定parallel1，`llm/server.go:1610–1618`的semaphore直到一次completion结束才释放。应用的两路judge是排队/调度重叠，不能按双倍模型并行解释；累计HTTP时长也不能直接加成用户等待。

## Reuse Earlier Repairs, With Their Boundaries

| Existing work | Actual evidence | Consequence for next scope |
|---|---|---|
| source-context | 来源NLI off→on事实30/42→36/42，unknown6→3；确认旧judge裸正文缺少编号到来源的身份信息 | 涉及来源声明时复用同次kept的编号/来源/正文；不能要求模型从文件名缺失的上下文证明身份。不是扩大检索。 |
| entail-contract | 旧模板冲突/损坏JSON真实复现；原0.24未正确执行think=false格式约束，后format-backport下P1事实78/78、格式81/81 | 批量应复用instruction-only规则与一致的列表输出契约，而非回到旧未填模板。只靠开启single flag不能修batch。 |
| P3 / source-mapping | 追加完整理由句未修文件名残句；来源映射M1用69模型+12本地，事实78/78、完整理由78/78、unknown0 | 不再堆同类提示。纯身份可保留本地判定，混合事实照常NLI；若暂时让两臂都走模型，明确此范围，别冒称保持U5相同方法。 |
| intro-rationale P4 | 既有96逻辑槽完整、90事实全对，实际模型P50较P1增加4.36%；后新题仍存在误判 | 有效语义修复并非免费提速；旧良好控制结果不保证新算术/分句全部正确。 |
| structural-headings | 已证11/47个纯标题属于无效调用，有有限标签实现；无事实标题可以不发judge，含事实标题仍保留 | 本轮固定声明集合，不混入新的删标题/去重收益。既有修复不覆盖所有引导语和引用碎片。 |

这些历史结果保留原判，不因个别理由残句而描述成“所有事实标签失败”，也不要求未来batch把所有内部理由写得完美。

## Concrete Contract Issues, Without Expanding Scope

**批量实验前应处理的直接问题是输出契约错位。** 当前新单条修复与batch不共享base/schema，最后一个单条尾批甚至与其他批使用不同契约。最小修改是给可选批量路径使用同一profile的instruction-only事实规则、单一ID/bool列表schema，并保留原解析与None回填。两臂是否输出rationale须预先一致；若有意一臂省略，则明确比较“批量协议整体”，不归因纯B。不需新增JSON猜测修复或第二次模型纠错。

**实际输入身份必须足够。** 来源编号/文件名声明只能对照本次kept映射。可直接复用已有source-context；在两臂共同冻结相同资料。source-mapping若要继续使用，应在分批前按原位置保留确定性结果再给其余项分组；或第一轮明确两臂共同不使用本地映射。不要把这个策略差异隐藏在B4开关里。

**已复现分句问题是真实的，但不是试batch前必须另做通用抽取器的理由。** U5实际把`” [证据1]`、`” [证据2]`独立发送（r1 HTTP70/73/104/106），得到互相不一致的支持/反对，影响raw与提示；原split在句末引号前断开导致引用与事实分离。批量不能靠删除这些项提升分数。最小后续修复可只把已复现的闭引号/引用尾缀附回原句，另做有限回归；当前批量诊断先保持原集合，以免把提取改动混入收益。

**真正语义误判仍需留在验证材料。** U5 ih2_05行81把“0毫秒与0秒因单位不同不能视为相同”判true，行77却说明零值相等；这是实际false support，不是format/标题问题。批量可能改善也可能加重，不能保证多条一起看就正确，更不能把其他待判claim当成证据。无需为此扩写通用数值正则或要求修复全部生成失败。

## Smallest Next Experiment

1. 在默认关闭分支只补上述批量契约接口；继续复用现有budget、None、ID解析和取消逻辑。直接HTTP回归只证明正确payload与逐位置结果，没有新业务生成或状态接口。
2. 先做固定输入NLI对照，B1/B4两臂即可，不加B2/采样/引擎矩阵。复用两条C3的完整已捕获答案及证据，并纳入已暴露的U5零值错误理由/引用碎片作为负面机制检查。原答案、证据、声明列表/位置、16条边界与尾部unknown冻结；不生成新答案，不重新检索，不向模型给标签。这里是暴露材料的机制验证，不是假盲测。
3. 两臂同模型/native backport/温度/思考政策/实际预算字段及每项输出字段；优先用已存在的judge-none、有效budget、source-context和instruction-only能力作为**共同实验条件**，分组是比较对象。该共同配置并未获新的生产资格，收益不能全记到batch；当前CONTROL-only legacy轨迹只是背景，不作为缺失B1数据的替代。顺序两轮B1/B4、B4/B1；调用数由冻结的实际列表直接算出，不扩大QA题数。
4. 报逐项false support/false reject/unknown、所有实际HTTP及重试、全核验墙钟、输入/输出可得token；未执行/空正文/超时分别保留。观察的是新增错误与真实警示/发布影响，不把raw=1或每条内部措辞全面更优当门槛。若再出现调用下降但墙钟无益，停止batch方向；若有净收益且无新增实质退步，再回到原两条legacy边界做完整API确认，才讨论局部交付。

现有 `scripts/run_grounding_ab.py` 能复用调度和计数思路，但`ordered_controls`硬编码4条、RecordingJudge以claim字符串记录，且未传evidence；不能原样喂完整可变长答案后声称逐位置完整核验。必要冷路径适配只针对这个新输入边界，不重做评测框架。首阶段不提高16条上限；真正“全部109项都核验”属于下一明确范围，而不是通过减少分母/默认为true得到。

## Attribution Limits

不把Qwen3:14b旧batch失败外推为9B永久失败；不把U5的102次正常短NLI直接当作当前legacy14次长NLI的同输入对照；不把有效cap/关闭思考/schema/来源信息同时变动后的收益都叫batch收益；不把pure-source本地核对当模型调用；不把HTTP200空正文或安全限额通知当成功；不把批量header/省rationale带来的输出变化掩为网络优化。现有CONTROL交付不因本review重新设门槛。
