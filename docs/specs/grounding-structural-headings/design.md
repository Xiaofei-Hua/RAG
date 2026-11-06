# Design

## Evidence and Research
deep-shared-final-qa-v1首两轮D1各6题正文全质，全部47条judge中同一“### 回答”理由错误，两轮均明确否认资料已提供的LQ-6信息。该轮按原停止规则中止，不再重复已知失败。第一轮D0 37物理调用，D1 71（其中judge12→47）；不能把“正常生成一次”混称整个请求调用不增加。纯结构标题贡献11/47个候选judge，属于已复现的无效计算。

按§1.5从[Sewon Min主页](https://www.sewonmin.com/)追踪[FActScore论文](https://aclanthology.org/2023.emnlp-main.741/)及[atomic_facts实现](https://github.com/shmsw25/FActScore/blob/main/factscore/atomic_facts.py)：其计分对象是有信息的原子事实，而非排版标记。其模型式事实提取会增加调用，此处不引入。另核[ALCE论文](https://aclanthology.org/2023.emnlp-main.398/)及[评测实现](https://github.com/princeton-nlp/ALCE/blob/main/eval.py)，引用质量和答案完整性分别评估，引用存在不能替代正确事实。尝试作者Tianyu Gao主页失败，保留该访问限制；从论文直达官方实现。查阅[CommonMark ATX/强调语法](https://spec.commonmark.org/0.31.2/)仅借鉴明确的格式边界，不把“是标题”推断为“无事实”。

迁移选择是本地有限语法，不增加模型调用，不照搬论文中的离线模型提取。外部工作不证明本地规则有效，实际保留声明逐字相等及反例/真实复验决定是否采纳。此处不改通用分句、合并多事实、语义去重、引用片段或batch策略，避免把一个已复现输入缺陷扩成整套评测重写。

## Algorithm and Scope
新增GROUNDING_STRUCTURAL_HEADINGS_ENABLED=false，仅在线GroundingGuardrail的_prepare与_unavailable使用同一筛选入口；离线agent.eval.judge.split_claims行为不变。开关关闭逐字走旧拆分。

开启时在原分句前逐行检查，仅接受：1–6个#与空格后的ATX行，或完整成对双星号包裹的独立行。仅当去掉结构外壳、首尾空白及一个结尾中英文冒号后，完整内容等于有限标签“原文依据/回答/结论/Evidence/Answer/Conclusion”（英文casefold），才删除该纯标签行。标签后任何数值、否定、引用、实体或额外文字都不得删；未知标题保留。不会按长度/无数字猜测事实，也不会对整个段落删减。例：### 回答过滤，### 回答：压力为1.8MPa原样进入旧split_claims。

剩余正文交原split_claims，因原逻辑本就以换行分隔，所以每个保留声明的文本与顺序完全不变。完整生成答案、引用和用户可见标题不改。复杂度O(n)，无网络、无共享可变状态。筛选异常回旧拆分；judge不可用时使用同一声明列表计算total，raw仍None。只有标题的正文无可核查事实，沿已有None/degraded路径，不伪造支持或提升质量分。

## Metrics and Validation
冻结当前r1-D1六份原始生成/context与旧声明序列作golden；预期只删11个纯标签输入，其他36个judge输入逐字不变。D0原实质声明不变，固定旧NLI真假条件/主体/来源/否定用例均保留。标题含事实/否定/条件/引用、未知标题及定制profile式标签是负例，不得被跳过；仅已定义纯标签可省调用。

先红绿单元和进程内API：检查真实已复现标题不进入judge，事实仍全部核验，用户正文保持完整，unknown不变；默认关闭、筛选故障回退和纯标题None。新语义分母为实际保留声明，不把略去标题记为judged或supported；记录真实调用及全量客户端时间，不能通过改分母宣称整题质量提升。

实现独立复核及要求矩阵后，再冻结真实多轮对照协议。先用原六题实际完整输出做保留证明，随后原已曝光题三轮完整API验证正文与全部实际judge理由、工具/来源/预算/发布，无新模型补写。留出仍不揭，等最终规则冻结。收益目标是消除已复现的标题错误理由、每轮至少11次无事实调用，同时完整质量不退步；原全链路时延门槛及默认/第3/4步要求保持。总调用仍可能高于旧短回答，必须如实单列，不能把此局部节省冒称所有开销已解决。

## Invariants and Rollback
不改生成、检索、judge提示或模型、shared_state键、PII/发布次序、缓存和持久化。新增环境开关是opt-in接口，CHANGELOG说明total/judged只计保留声明以及false回旧行为；默认false。无新增外发和依赖，不放松事实核验安全边界。

## Legacy Outline Repair (2026-11-06)
最新实际Deep输出在42.569s完成，随后把三条非事实内容送给judge：引导语55.946s、按记录比较标题42.782s、能否判断同负载优劣标题52.841s（并行重叠，不能求和当墙钟）；有条件的结论/原因到164/178s才获执行，180s被取消。真实原文来自engine-parallel-capacity-v2 scene-2-N2，两份来源与完整生成正文留在原始记录。不是延长deadline问题。

最小修复沿原有限标签机制：加入已复现的完整标签“按记录比较”“能否据此判断相同负载下的优劣”；在已识别的完整Markdown标题/粗体外壳内，仅为匹配上述有限标签去掉一个行首列表序号（整数+点/顿号/右括号及空白），不能改保留行。另只排除逐字完整的“基于提供的上下文，回答如下：”“根据提供的上下文，回答如下：”独立引导行；不泛化删除所有问题/标题/无数字文字。加任何实质后缀、数值、否定、来源仍原样保留。用户可见答案和离线split_claims不改，不伪造supported分数。

真实draft的旧9条拆分只去掉3结构，保留6条完整事实及不同负载限制，顺序/文字不变；未知/失败仍按原None/降级。不顺手切换推理引擎、no-think、sampling、source或预算。先真实draft golden+sync/async+进程内API红绿，再只对已暴露的Deep比较题做有界真实前后两轮交付比较；若不能完成正文，直接报告缺口而不启动大资格矩阵。模型过度思考是独立成本：官方Qwen3.5-9B卡推荐非零采样并提及重复抑制，但过去通用生成preset未恢复全部故障，不将其当已证实本次解法；本补丁不改T0规则。

本轮先关闭具体提取缺陷，独立critic/defender评审后编码，原flag默认false；目标是少3次不该存在的核验并使保留事实获得预算，不承诺仅凭该小修已闭合全部Deep超时。完整API交付、真实调用与事实质量才是晋级依据。

### Bounded Real Validation

`validation/legacy-outline-protocol-v1.json` 冻结原已曝光 ih2_06，完整原17份资料，0.40.15/N2/4096/全GPU、相同CONTROL only，其余实验关闭；隔离Deep请求，H0/H1/H1/H0两轮4请求，每场新进程/存储及既有16-token预热。唯一变量为结构筛选。延用180秒请求预算，不并发Fast，以直接检查Deep是否实际交付；与前一次混合场景不作绝对提速对照。草稿、实际事实判定、HTTP重试/取消、公开正文与有效TTFT全部保留，无法交付为null而非180秒成功。两轮仍超时则本修复只算提取缺陷闭合，立即定位剩余事实核验，不宣称全部超时解决或默认晋级。
