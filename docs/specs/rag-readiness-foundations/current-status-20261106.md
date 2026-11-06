# Current Delivery Status — 2026-11-06

| Scope | State | Evidence / Limit |
|---|---|---|
| Default model | qwen3.5:9b retained | 仓库及本地配置已是9b；本次运行时诊断不推翻历史14B对照，也不声称模型通用能力已被隔离 |
| CONTROL intent/grade | 本机已启用 | control-call-cost/independent-local-release-results.md；36单因子API+新题实际控制收据+2legacy边界+4部署确认，只有此开关晋级 |
| Comparison question scope | 已修复/合入 | comparison-plan-scope：额外问题保留原完整计划，4个unit红到绿、JSON/SSE4项及2696全矩阵；实验开关仍限定原路径 |
| U5 free generation + verification bundle | 默认关闭 | 独立新64计划槽56完整/8无终局；Fast和Thinking双评审均FAIL。零单位关系和英文正文语言问题仍真实存在 |
| Engine replacement 0.31.2 | 中性替换及固定general采样均收束，不切换 | inference-engine-isolation/results.md：同权重完整输入16生成，两轮故障未完整恢复。actual runtime/停止规则有差异，不等于纯kernel归因；supported-sampler-results.md追加8槽，仍仅正常控制2/8，故障未双seed恢复 |
| Optional batch verification contract | 已修复并合入，B4继续关闭 | grounding-batch-contract/cold-results.md：实际40→14调用、P50−16.81%，但两轮新增拒绝正确零值关系，故拒绝晋级；单条也有错核 |
| Step3 scheduling | 同新版双槽实测收益通过有限诊断；默认资格验证后移 | engine-parallel-capacity/results.md：两轮8真实API，Fast中位40.864→23.988秒（-41.30%），全文无新增实质退步；Deep仍180秒无正文。按用户最新优先级先修Deep核验输入，尚不切换默认引擎 |
| Step4 generation overlap | 当前契约路线no-go | 双评审仅隐藏生成的乐观P50收益12.78%，达不到原30%；不取消NLI/PII或提前发布未经检查的正文 |

现在的主要剩余成本是legacy核验：两个实际CONTROL-only请求约25秒生成后仍在180秒工作限额前无法完成judge。局部控制提速没有被宣传成整答已修复；更多核验尝试与None成本保留。比较和语言的新错误不能由“总体可用性提高”抹去，但也不再让失败的大组合无限阻止独立CONTROL交付。

长期goal仍active，不标记全部完成。后续必须围绕可复现的比较语义与核验瓶颈选择有依据的最小改动；不再要求所有内部score全面提高，不重跑已失败的大矩阵，不将未执行混合负载或分段架构说成已验证。

## Next Bounded Mechanism
独立工程回查确认旧B4已有减少调用却变慢的结果；当前batch仍使用与single修复不一致的旧模板。grounding-batch-contract三段式只修此真实契约错位，再用固定完整声明/证据做B1/B4小对照。该54调用冷对照已完成，B4因新增实质错核收束，不与U5生成资格混同。

generation-inference-contract已完成原完整两题8槽：零值数学及已测量结论两轮恢复，英文题仍中文，整体预注册FAIL保留；两名独立审阅者未见新增实质回退。按原规则收束继续追加system措辞，局部收益单列，未取得默认资格。

第3步mixed-load-diagnosis已完成独立评审及两轮8API：同Fast正文约21→81秒，存在可重复共享模型干扰，具备下一隔离优化实验依据。Deep四次180秒没有有效答案，不能靠调度修复其单独核验失效。下一独立比较保留思考的single契约修复与新版实际并发，未经实测不默认启用。长期goal继续active。

## Deep Priority Update
纯single契约并保留思考的16逻辑/27HTTP独立试验已收束：K0可用2/8，K1为0/8；候选没有恢复Deep核验，不默认。见grounding-contract-only/results.md。
新版并行8API有41.30% Fast等待收益，双独立质量复核通过有限诊断；6新题/16QA的发布资格设计和冷工具准备保留但0QA尚未执行。用户再次指出Deep长期无交付后，优先修实际9条核验中的3条无事实引导/标题，保留6个实质声明；这项业务修复在grounding-structural-headings/REQ-005进行。不可把并行收益或工具检查数量说成Deep已解决。

## Bounded Reasoning Research Priority
2026-11-06 Legacy Outline修复已完成设计/实施/结果双独立评审及红绿矩阵：同输入同草稿四API，H0两轮180秒block，H1两轮165.511/161.583秒完整公开交付，保留5/6核验及unknown提示；默认false。用户进一步要求调研其他大模型系统的深度思考，明确不能反复调用大模型。主线转为有界生成及轻量核验架构研究，暂停新提示/采样矩阵与尚未执行的引擎发布资格16QA；不是暂停goal。

## Single-GPU Policy and Classifier Result — 2026-11-07
用户明确16GB/9B现实约束。bounded-deep-reasoning已完成精确协议双独立评审、冻结53开发/24新留出、冷工具6项红绿、一次校准及三轮真实判别器测试。全程0生成式LLM调用，16项batch P95=0.256秒，开发FP32 peak allocated约1.55GiB（未验证与9B共驻）。开发41硬标签26正确/1误放/5误拒/9Unknown；新留出24项20正确/0误放/2误拒/2Unknown。全部六预定阈值开发不合格，单位换算/零值/引用错误明确；双独立结果审阅确认NO-GO，停止本候选推广，默认不变。
推荐路线以hardware-policy-16gb.md为准：主模型Q4_K_M驻留、已有4K基线、按问题自适应单次推理、程序处理明确来源与算术、真实证据缺口最多补查一次；不增加9B路由/逐句核验循环。尚未实现调用1–2次或完整API大幅提速；Step3精确引擎资格与Step4仍遵守原条件，goal继续active。

## One-pass Arithmetic Aid — 2026-11-07
按16GB/减少重复9B调用的路线，bounded-grounding-pass完成设计/输入/工具双独立评审、24冷测试及冻结A旧B4/B一次整批/C一次整批+Decimal时间量附件三轮开发。51次真实judge HTTP全部200/stop，无重试/Unknown；A27/B12/C12调用，C相对A减少55.56%，完整组P50 3.634→3.395秒，P95 7.899→5.501秒。
质量却从每轮15硬标签A13正确到B12/C10正确，C仍支持错误零关系，并新增600分钟=10小时/记录值比较误拒、资料外因果复合句误支持。原输入与正确算术附件均已实际进入模型，且最高total1569tokens，无超时/截断借口。双独立结果复核确认NO-GO，按原规则不运行新16留出/24请求、不调参重跑、不进入adapter。性能门槛已过，拒绝晋级有具体质量原因。
下一步应评估程序完整证明并受约束输出的定量命题，区分主体/属性/来源/条件/问题覆盖与仅字面换算；不得再把仅附等式视为可靠核验，也不能把这条待设计方向当作已取得发布资格。当前goal继续active，Step3/4与快速正文引用/广义比较质量的剩余要求未宣称完成。
