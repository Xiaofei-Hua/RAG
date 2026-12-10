# CONTROL-only Local Release — Final Defender

## Decision

**放行限定本地部署：qwen3.5:9b、已验证的 native Ollama 0.24.0-format-backport，仅启用 CONTROL_LLM_NO_THINK_ENABLED。当前未发现 CONTROL 特定的实质阻断。** 库默认仍false，其他检索、生成、judge、预算实验因素不晋级；正式部署及既定4个真实控制载荷确认仍由主线程执行，本文不称已经部署。

这一判断由三类互补证据支持：已完成36次单因素实际API；fresh v2全部50条实际同输入控制收据的独立复核；按事前约定执行的2条legacy预算边界。它足以支持一个可回滚的本地控制阶段优化，不等于系统整体质量、完整默认组合、混合并发或所有查询分布都合格。旧D2 v3缺测/原FAIL、CONTROL v2当时的探索结论、U5 fresh资格FAIL全部原样保留。

未读本次critic。仅静态读取原协议、原始HTTP/最终结果、已有独立defender记录和源码，未运行模型/测试、未修改源码/配置/HEAD。

## Actual Scope and Payload

本次C3启动记录 `launcher.json` 的HEAD为79cf920d207dcc6cbfc35c83b0b3be7f183e032d，controller exit0；协议为 `docs/specs/control-call-cost/validation/control-only-legacy-smoke-v1.json`。`acceptance.json.settings` 的22个策略项中仅control_no_think=true，其余21项false。runner由共同flags与C3覆盖项构造参数，再由完整FLAGS映射设置各实验环境值；没有沿用U5组合开关。

实际预载记录为同qwen3.5:9b Q4_K_M、context4096，size与size_vram均8,649,499,264字节；零生成预载和原16-token预热单列。正常文档API导入原17份资料；两个query未注入manual答案。

逐题按intent原问题和request_budget_start绑定物理调用，而非把case与全部HTTP按行zip。相对fresh P0 r1的同题原始请求：

| Purpose | ih2_01 | ih2_06 |
|---|---|---|
| intent | 仅新增reasoning_effort=none | 仅新增reasoning_effort=none |
| grade | 仅新增reasoning_effort=none | 仅新增reasoning_effort=none |
| agent | 完整payload相同 | 完整payload相同 |
| generate | 完整payload相同 | 完整payload相同 |

所有用途模型/temperature/原max_completion_tokens=4096保持；generation和judge没有reasoning_effort=none、没有max_tokens兼容映射或缩预算。两次agent仍各请求原rag_retrieve/top_k=5，实际retrieval为accept，保留1/2份相关资料；grade输入与P0包含相同完整证据。CONTROL只影响intent/grade的规则可由 `models/llm_models.py:175` 起的purpose分派直接确认；远端不适用，其他用途由独立关闭的flag控制。参数拒绝时原fallback仍先检查工作预算，再回原runnable。

## Fresh 50-control Audit

独立重新枚举 `independent-qualification-v2/thinking` 四场已实际发生的控制HTTP，没有读汇总或挑成功对。总数为**25 intent + 25 grade = 50**：

| Scene | Actual controls | Same complete input as corresponding P0 r1, excluding only reasoning_effort | Control errors | Hidden reasoning |
|---|---:|---:|---:|---:|
| r1-P0-c1 | 16 | 16 | 0 | 16 |
| r1-U5-c1 | 16 | 16 | 0 | 0 |
| r2-U5-c1 | 16 | 16 | 0 | 0 |
| r2-P0-c1（中止场景实际已发生部分） | 2 | 2 | 0 | 2 |

八个问题的实际完整grade输入已核：维护建议/起算基准、版本限制、明确缺价而有保修、两属性/干扰、测量零值、不同负载、跨文档保修、同对象多记录。全部intent为正确rag_query，全部grade为可解析yes。这里yes仅代表资料相关，不保证自由生成结论正确，也不将未知价格、不同条件或冲突记录解释成肯定事实答案。两臂没有retrieval_only字段，不能凭其缺失另造失败。

只有ih2_02和ih2_06的intent置信从P0 .98降为U5 .95；其余保持.95。两轮U5的结构化控制输出相同。P0 r2未发生的其余控制调用不补值，完整QA未知也不因此变成成功。50条属于8个新问题的有限重复及组合实验的组件副分析，**不是50个独立题或新的单因素全链盲测**；但因完整输入及除reasoning_effort外的HTTP参数相同，可以直接支持控制语义/成本判断。U5最终生成错误不能据此归因CONTROL，也没有改判U5失败。

同等16个控制调用的r1 P0累计HTTP耗时185.171s、r1 U5 13.516s；r2 U5为13.258s。未将18个P0控制与32个U5控制的不等总量直接相除。旧36次探索的intent+grade累计346.242s→26.787s、18对发布正文/生成输入/按claim核验不变是更直接的单因素证据；旧共享生成配置P50下降67.29%仍限原配置，不能作为legacy端到端承诺。

## Legacy Budget and Publication

C3两条完整最终回答均只有原安全限额通知，route=rag、confidence=None、level=unknown、grounding=None、action=block、sources为空。全程未将未完成核验的原始生成发布为最终答案；没有新增已发布事实错误、路由变化、绕过原检查或将未知补零。

| Case | P0 observed boundary | C3 observed boundary | Independent conclusion |
|---|---|---|---|
| ih2_01 | 生成完成，legacy judge未能在180s工作预算内结束 | 生成约25.40s完成；judge仍耗尽工作预算，原安全终态 | 原核验及取消边界保留；不是QA成功。 |
| ih2_06 | 原生成在剩余约159.86s工作时间内未完成，安全终态 | 相同生成payload约24.54s完成，随后judge耗尽原180s预算，安全终态 | 释放预算后确实进入原核验，但没有提前发布；不能将这一单次生成时长差独立归因CONTROL。 |

C3原始生成仍含隐藏reasoning，证实未混入Deep/no-think生成策略。原始第二题虽写出600分钟=10小时与9小时，也不能借未发布文本宣称完整QA合格；本次边界判定不要求所有自由生成同时完美。

两条API耗时180,015.510ms与180,016.941ms；记录中的约180秒TTFT实际对应限额通知，**有效受检答案TTFT均为None**。runner succeeded=2只表示HTTP终态完整，quality_pass=None保持手工未知，不报告2/2回答成功，更不计算相对P0缺正文的虚假速度比。

## Cost and Confidence Limits

C3四个control HTTP全部完成、无隐藏思考，合计**2.703s**；P0同题四个control为**45.224s**。收益是控制等待减少，整答仍撞到180s截止，不能声称本smoke恢复了回答可用性。

余预算确实使更多下游工作发生：P0两题实际14 HTTP（judge6），C3为22 HTTP（judge14）。C3 judge14次中3次完成、7次ReadTimeout、4次CancelledError；后者不补成有判断结果。逻辑工作预算与物理重试分开记，不把22次称为18次。已观测HTTP累计时长657.279s含并发和重试，不等于360.033s两题墙钟，也不等于GPU计算量。终止时服务端残余工作、缺失usage及完整隐藏推理token成本未知，继续None；**不声称全链调用数、总token或GPU成本下降**。这项既定tradeoff没有改变原截止或发布安全边界，不能仅因继续安全超时要求另开完美QA矩阵。

已核 `validation/control-only-legacy-confidence-audit.md` 及源码：JSON/SSE use_rag与弱证据分流阈值均.5，.98→.95不跨阈值。已知三项时intent权重.2，影响−.006；grounding未知但retrieval已知时其权重转给retrieval，仍是.8+.2，差值仍−.006；只有retrieval缺失、grounding+intent已知时归一化得到−.01。原审计混淆后两种情形的文案已按本次独立发现更正，非未处置阻断。C3/P0实际最终confidence都是None，不能以该公式补造未发生的最终等级或警示；旧18完整配对的等级/正文/发布无退步仍是独立证据。任意模型置信数并非已校准概率，数值下降本身不构成用户质量回退。

## Local Deployment and Rollback Review

已读取新增REQ-014及 `design.md` 的Local Deployment and Rollback（主线程归档663b6a2）。范围可执行且与本次放行一致：保留原/usr/local/bin/ollama和既有CUDA库、权重、服务环境及用户数据；另安装已测0.24格式backport，以独立20-rag-format-backport.conf只替换ExecStart；不升级0.31.2。原工作区的既有未提交改动须保留，任务合入不得借此启用其他实验因素。

仅本地未跟踪.env设置CONTROL=true，库默认不变。只读核对原工作区.env的非敏感白名单值：模型为qwen3.5:9b，没有显式开启上述实验flag；未输出其他环境值。主服务当前版本/空ps以主线程已记录状态为准，本审核没有另发服务或模型调用。

部署后新进程确认用途隔离，并回放两题原完整intent/grade共4个载荷，是原REQ-014约定的实际配置确认；不再用6分钟整答作为重复准入矩阵。实际控制格式、语义或关闭思考不符则恢复CONTROL=false、移走本次drop-in并重启回原二进制。原二进制/override/model不变，配置备份仅本地受限保存。这是明确可撤回的精确部署，未声称已经完成该4调用或生产生效。

**Final disposition：无未处理Critical/High或其他CONTROL特定阻断；可以执行上述限定部署与既定4调用确认。** 仍不放行U5整体、失败生成因子、混合负载收益、段落提前发布或远端/其他模型推广。
