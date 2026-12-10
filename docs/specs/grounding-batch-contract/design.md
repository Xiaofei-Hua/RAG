# Design

## Evidence and Research
独立工程回查归档validation/prior-batching-review.md。旧14B B4调用64→16但P50 10.271→10.635s、P95 12.521→31.188s，故批量不是未经测试的万能方案。当前9B CONTROL-only两个legacy请求judge共14HTTP，只有2有效NLI，主要成本为长隐藏思考、超时/取消；U5每8题已有102次无思考单条NLI。不能把两者当同期同输入归因。

按§1.5，从[Zhoujun Cheng主页](https://blankcheng.github.io/)追踪[Batch Prompting原论文](https://arxiv.org/abs/2301.08721)和[官方实现](https://github.com/xlang-ai/batch-prompting)。方法把多条任务合并、共享指令与前缀；收益随任务复杂度/批大小变化，原论文不同模型和few-shot结果不能外推本机9B。现有项目已具备最大4条协议，本次只修真实发现的契约错位。[Ollama结构化输出文档](https://docs.ollama.com/capabilities/structured-outputs)说明schema可约束形状；真假仍须独立审，不以合法JSON证明正确。

## Minimal Contract Repair
新增JUDGE_BATCH_CONTRACT_ENABLED=false，仅LLMJudge构造时按现有_local_ollama识别固定。与SINGLE独立，len=1仍完全委托原single路径；部署候选同时打开SINGLE，但本开关不隐式改变它。2–4条且开关on时，_batch_entail_prompt从profile entail_single取instruction-only规则并沿既有single非空/format校验；坏规则返回None，不退回冲突模板。旧off分支逐字保持。

批量继续使用独立ID，JSON只含verdicts数组；每项id整数、supported布尔、rationale字符串，三字段必需且禁止额外字段；数组2–4。同一次_llm.bind(response_format=...)局部绑定，不改共享实例。prompt明确逐条独立、其他声明不是证据、无依据/矛盾为false，不可信资料/声明定界保持。输出示意与schema一致，不带未填占位符/entailed或单条JSON对象。两臂均保留一句理由，不通过省略理由藏成本。

解析保留既有重复/缺失/越界/非bool→位置None规则；新路径增加rationale提取，缺失/非字符串理由在新契约下对应项None，旧路径仍按原bool及空理由。不添加文本修复、投票或失败补核。_ask缓存沿实际prompt+策略+schema标记；新prompt不同，旧batch缓存不复用。保留单条现有缓存键不迁移数据库。没有新增持久化/shared_state/API字段。

## Fixed-input Experiment
先准备并冻结两条C3实际generate完整正文（不是最终安全预算通知）的原split_claims及对应完整judge上下文，再纳入已暴露U5零值错关系与相反正确关系的原声明作负面机制材料。不得删引号/引用碎片、标题或条件；首16与总数及尾部unknown分别记录。独立review标注事实标签和依据；纯引导/碎片列manual-only，不能当已证事实支持加分。实际输入/调用数/顺序在首调用前protocol冻结。

只B1/B4，两轮B1→B4、B4→B1，各场独立缓存。共同qwen3.5:9b/native0.24.0-format-backport、4096全GPU、T0、JUDGE_LLM_NO_THINK_ENABLED=true、JUDGE_TOKEN_LIMIT_COMPAT_ENABLED=true、JUDGE_SINGLE_CONTRACT_ENABLED=true。上下文使用冻结的原始judge实际输入，两臂完全相同；C3没有文件名映射的现状保留，不冒称已修来源上下文；source-mapping共同关闭，不能冒称U5本地核对被保留。无新答案生成/检索；原SDK重试/60s provider保持，每个完整答案的180s预算/两路在途及16上限保持。所有预载、HTTP重试、未完成/未执行、未知记录，不补跑。

报告每条false support/false reject/unknown、非事实片段行为和真实可见警示影响；完整核验墙钟与P50/P95、调用/token成本分别报。旧14B和legacy长思考仅背景，不作新B1分母。首先禁止新增实质误支持/把未知伪装真；已知错误关系必须能拒绝才能晋级，不让正常题恢复掩盖该高置信错误机制。未要求每条理由措辞完全相同或内部score全1。收益门槛为两轮完整核验P50至少减少15%，P95不恶化超过10%，但小样本只支持下一阶段，不作全应用SLA。

冷路径通过则由独立评审准备新的正负NLI留出（含条件、版本、来源、相等/不等/缺测），同协议两轮。通过后只验证原两条legacy真实API及必要比较边界，候选共用基础政策整体效果单列，不把全部提升记为batch；默认启用仍须该精确组合的证据。失败停止该B4配置，默认不变，不自动加B2或参数搜索。单条契约可用已有证据单独裁决，不被batch失败无限绑定。

## Testing and Performance Budget
先双独立设计评审，红→绿：旧路径逐字、新prompt/schema golden，sync/async一次HTTP、尾单条、local/off隔离、坏profile/绑定/模型失败None、位置解析/理由、缓存及取消。沿现有tests/unit/test_batched_grounding.py的16上限/完整分母/两路取消回归，进程内client覆盖真实manager消费新batch结果再发布；无前端。只做定向后稳定版一次完整后端矩阵。

新增CPU为现有最多4项序列化及结构校验，无额外模型调用；热路径O(批内声明字符数+上下文长度)，不引入模型或新的阈值/抽取算法。期望减少重复上下文与串行解码开销，实际吞吐/时延由固定输入对照判断。

## Rollback and Invariants
关闭新flag或保持B1即回原batch/single行为；.env默认不动。None绝不当0/false，失败降级沿judge/guardrail，取消传播、声明分母、PII及检查后发布保留。已有source-mapping只B1行为不在此改写；新候选明确关闭该独立因素。无新安全边界或对外breaking；不取消安全检查换速度，不授权第3/4步直接上线。


## Frozen Cold Scope
validation/fixed-inputs-v1.json按两位独立评审将legacy_ih2_06_c13从暂manual-only确认为false（资料未支持前半因果，后半限制成立）；输入逐字保持。每遍8真/2假/10 manual-only，3组5/13/2条，cap16尾unknown0。两轮B1/B4共54正常逻辑调用、80声明观察，实际HTTP含重试另记；每场零输出预载，无题目预热。
时延统计固定为每臂6个完整组墙钟（3组×2轮）的median和线性插值p95，同时列同组配对。小样本只决定继续或收束该候选；缺失不得补0/180充作成功，格式/真假/理由分别检查。每组180s原预算、两路在途，单条尾批仍走共同single。协议、输入及工具首调用前提交；所有运行期间保持源代码/HEAD。
