# Current Delivery Status — 2026-11-06

| Scope | State | Evidence / Limit |
|---|---|---|
| Default model | qwen3.5:9b retained | 仓库及本地配置已是9b；本次运行时诊断不推翻历史14B对照，也不声称模型通用能力已被隔离 |
| CONTROL intent/grade | 本机已启用 | control-call-cost/independent-local-release-results.md；36单因子API+新题实际控制收据+2legacy边界+4部署确认，只有此开关晋级 |
| Comparison question scope | 已修复/合入 | comparison-plan-scope：额外问题保留原完整计划，4个unit红到绿、JSON/SSE4项及2696全矩阵；实验开关仍限定原路径 |
| U5 free generation + verification bundle | 默认关闭 | 独立新64计划槽56完整/8无终局；Fast和Thinking双评审均FAIL。零单位关系和英文正文语言问题仍真实存在 |
| Engine replacement 0.31.2 | 中性替换及固定general采样均收束，不切换 | inference-engine-isolation/results.md：同权重完整输入16生成，两轮故障未完整恢复。actual runtime/停止规则有差异，不等于纯kernel归因；supported-sampler-results.md追加8槽，仍仅正常控制2/8，故障未双seed恢复 |
| Optional batch verification contract | 已修复并合入，B4继续关闭 | grounding-batch-contract/cold-results.md：实际40→14调用、P50−16.81%，但两轮新增拒绝正确零值关系，故拒绝晋级；单条也有错核 |
| Step3 scheduling | 已具备隔离优化实验依据，尚无默认收益资格 | mixed-load-diagnosis/results.md：CONTROL-only两轮8真实API，Fast约21→81秒且正文相同；Deep均180秒无有效答案。当前native单槽竞争，不外推所有运行时 |
| Step4 generation overlap | 当前契约路线no-go | 双评审仅隐藏生成的乐观P50收益12.78%，达不到原30%；不取消NLI/PII或提前发布未经检查的正文 |

现在的主要剩余成本是legacy核验：两个实际CONTROL-only请求约25秒生成后仍在180秒工作限额前无法完成judge。局部控制提速没有被宣传成整答已修复；更多核验尝试与None成本保留。比较和语言的新错误不能由“总体可用性提高”抹去，但也不再让失败的大组合无限阻止独立CONTROL交付。

长期goal仍active，不标记全部完成。后续必须围绕可复现的比较语义与核验瓶颈选择有依据的最小改动；不再要求所有内部score全面提高，不重跑已失败的大矩阵，不将未执行混合负载或分段架构说成已验证。

## Next Bounded Mechanism
独立工程回查确认旧B4已有减少调用却变慢的结果；当前batch仍使用与single修复不一致的旧模板。grounding-batch-contract三段式只修此真实契约错位，再用固定完整声明/证据做B1/B4小对照。该54调用冷对照已完成，B4因新增实质错核收束，不与U5生成资格混同。

generation-inference-contract已完成原完整两题8槽：零值数学及已测量结论两轮恢复，英文题仍中文，整体预注册FAIL保留；两名独立审阅者未见新增实质回退。按原规则收束继续追加system措辞，局部收益单列，未取得默认资格。

第3步mixed-load-diagnosis已完成独立评审及两轮8API：同Fast正文约21→81秒，存在可重复共享模型干扰，具备下一隔离优化实验依据。Deep四次180秒没有有效答案，不能靠调度修复其单独核验失效。下一独立比较保留思考的single契约修复与新版实际并发，未经实测不默认启用。长期goal继续active。
