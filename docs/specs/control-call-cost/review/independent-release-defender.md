# Independent Control Release — Defender

## Decision

**同意独立评估并推进 CONTROL 的有限交付设计。** 已有 36 次单因素真实 API 对照提供了可归因的收益与下游质量证据，不能由失败的 18 因素组合一并否定。新 v2 中严格同输入的实际 intent/grade 调用，可以补充冻结时未见题的组件观察；它不等于这批失败组合重新通过，也不冒充预先冻结的 CONTROL-only 全链留出。

当前只是设计/证据决策，**尚未授予默认启用**。本次读取时 Thinking 尚无完整 scene 的 result，只有 r1-P0 已落盘部分控制收据，尚无对应 U5 控制输出。具体欠缺是草案所列的全量新题控制语义/行为审计还未完成，不是要求系统八题全对。Fast 四场共 24 个实际 generate HTTP，没有 intent/grade，不能用 Fast 的快慢或错误来证明 CONTROL。

若后续全部实际控制调用审计显示：同输入配对的类别/相关性正确、无新增错误路由或失败、置信变化没有造成实质用户损失，且未配对项原因与覆盖范围如实保留，那么 **旧 36 次隔离 API + 新题组件对照 + 现有真实 HTTP/回退/None 契约，足以支持限定到匹配本地 runtime 的 CONTROL 单独配置交付判断**。不必额外要求另一套 18 因素矩阵、全部共同生成缺陷修复或所有内部 score 更优。正式接入仍按草案记录精确配置、原检查策略和真实生效的 smoke，不改变当前运行。

## Existing Evidence Is Substantive

已读 `control-call-cost/requalification-results-v2.md` 及原 final critic/defender。D2/C2 各 18 请求，唯一变化为 intent/grade 的 `reasoning_effort=none`；两臂均 180 次模型 HTTP，18 对生成输入、最终正文及按声明核验结果相同。全部六类任务的用户义务完成，未见新增错误意图、grade、工具收据、路由或发布。不是用少答事实、少核验或减少调用数取得收益。

控制 HTTP 累计 346.2422→26.7865 秒，减少 92.26%；当时全链首受检正文 P50 25.5946→8.3715 秒、P95 36.9910→14.5758 秒。只有六个开发题、三轮、同驻留模型条件；这说明一个实际存在的短控制思考成本，不是总体统计保证。原结果“默认关闭探索通过、尚无默认资格”仍保持，新文件是后续独立交付决定，不追溯改判旧记录。

共有价格引导语误判 false/.8 及对 confidence 的真实作用保留；五个配对 intent 数值下降但类别/等级/路由/正文不变。模型置信数没有被验证为校准概率，单纯降低不能自动判退步，但可见数值与等级也不能被省略为“无影响”。

## Why Fresh Same-input Controls Can Count

`heldout-thinking-v2.json` 中 P0/U5 的 planning、direct retrieval 和全局 token compatibility 均关闭。`IntentClassifier.chain` 在此条件下使用同一意图模板与结构化类型；CONTROL 只绑定 intent/grade。新题相同原问题因而有合理的可配对依据，仍须以实际 wire 为准，不能只依配置推定。

`models/llm_models.py:175–224` 按用途选择独立开关；本地范围为 HTTP loopback、11434、`/v1`。只开 CONTROL 不会开启 fast/generate/judge 或预算兼容。structured construction 后绑定保留原输出解析，BadRequest 回原链前检查请求预算；既有 `test_control_call_policy.py` 覆盖同步/异步实际 HTTP、远端/关闭原样、取消、过期预算及失败保持 None。这里只读这些实现和已归档测试证据，没有重跑。

相同完整消息、模型、schema、采样、预算等、仅 no-think 不同的调用，可直接比较该控制决策与提供方耗时。生成、检索、judge 的其他因子不能改变已经送入这一控制调用的输入；因此这类对照不是无效证据。但它是当前服务状态下的组件观察，缓存/先前执行轨迹也可能不同，不能把其耗时差直接称 legacy 用户首正文收益。

grade 的证据可能因 typed selection 不同；U5 的受限相关性复用还可能跳过 grade。**跳过不是 CONTROL 加速，缺失不是一次零耗时正确 grade**。同一个 query 不等于同一个 grade 输入；必须保留完整 kept 顺序/内容及格式的差异。仅实际相同输入的配对进入 CONTROL 直接对照，其余显示未配对与原因。

## Exact Remaining Analysis

沿草案现有任务即可，不加实验门禁：

1. 枚举每个 mode/round/case 的全部物理 intent/grade，包括重试、兼容回退、取消、None 和跳过；配对只允许排除 `reasoning_effort`，不抹去其他语义参数或证据差异。不挑成功配对。
2. intent 判断实际类别是否正确，必要时读 retrieval_only/query；grade 判断“当前证据是否支持完成或有界回答”，明确缺价等仍可相关，不能把 yes 解释为肯定所问命题。若两臂都错，应记共享错误，不能靠一致性证明正确。
3. 将输出接回实际路由/重写次数、调用预算和置信计算。记录阈值、等级、警示及可见数值；不要求任意模型置信估计数值相等，也不允许正确类别掩盖实质路由变化。
4. 区分“控制错误导致下游损失”和“控制正确、同路径后的自由生成自身失败”。后者不成为 CONTROL 必须顺带修好的任务。保留所有尝试，预算通知/空正文不是有效 TTFT。

**最小缺口分支：** 若新题存在真实同输入 grade 对照且覆盖已观察的相关性场景，就不因另一些 grade 输入不同而要求整题重跑。若最终 grade 全部被旁路或输入都不相同，只能声称新增 intent 证据；那时补的是少量既有真实 P0 grade payload 的 CONTROL-only 对照，保持原问题、完整上下文和原预算，仅切 no-think，不需要把生成、核验、八题总质量和整个混合矩阵一起重跑。若出现新的错误类别/相关性，则按真实错误决定该用途是否保持关闭，而非继续增加无关题数。本报告没有要求现在启动任何回放。

## Release and Attribution Limits

新交付只启用 CONTROL，范围为被验证的本地 qwen3.5:9b / native 0.24 backport 条件；failed factors、generation/judge 策略、检索、安全终态、预算均保持原配置。`chain` 有缓存，接入时须以实际新进程控制 HTTP 和生成/检查策略的 smoke 确认生效，不能只看到环境值便称完成。

旧 67.29% 是共享快速生成配置上的整个请求收益。legacy 长思考生成可能继续支配尾延迟乃至超时；CONTROL 不保证修复它，不能承诺同幅端到端速度，也不能将后续 runtime 集成的收益全部归给此开关。部署到不同引擎/硬件亦不由本报告自动覆盖。

没有依据让当前 U5 的混合 36 请求或 Step4 段落发布成为这个独立控制因子的必做门槛。控制少占用同一执行位是合理机制解释，但没有实际混合结果便不宣称吞吐或排队改善。Step4 的已有 no-go 保持独立；不添加调度、提前发布或弱化核验。

## Scope of This Review

新增设计级阻断 finding：**0**。设计允许推进到完整证据审计和精确限定的发布决定；当前证据未齐的状态不写成已通过。未改源码、当前协议、默认值或 HEAD，未运行模型/测试，未干扰仍运行的 Thinking。恢复诊断评审已另存 `recovery-ablation-defender.md`，不并入 CONTROL，也不扩实验。
