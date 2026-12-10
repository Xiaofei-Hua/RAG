# Design

## Evidence and Research

原生0.24回移已修复think=false的schema失效。P1及追加完整理由句的P3各完成162对照，均标签78/78、格式81/81，但虚构来源的三条理由仍只有名称片段；P3没有解决问题。本阶段恢复P1，去掉无收益提示成本，不拼接或回填旧结果。

按§1.5沿[Tianyu Gao主页](https://gaotianyu.xyz/about/)→[ALCE](https://arxiv.org/abs/2305.14627)→[实际eval.py](https://github.com/princeton-nlp/ALCE/blob/main/eval.py#L328)：实现先从引用编号定位文档、以范围规则拒绝无效编号，再把对应材料交给NLI核验事实。借鉴的是引用身份可确定核对、事实支持仍需语义判断的职责分开；不迁入其额外模型、多次引用消融、缺信息记0或删除引用的做法。来源文件名相等核对是本项目kept元数据契约上的最小迁移，需本轮验证，文献不替代效果证据。

## Algorithm and Data Flow

新增GROUNDING_SOURCE_MAPPING_ENABLED=false，由GroundingGuardrail构造冻结。增加纯函数source_mapping_verdict(claim, evidence)，返回现有JudgeVerdict或None，不保存状态或模型缓存。只在开关on、原batch_size=1时使用。

语法仅接受整条“依据：[证据N] 来源=filename.ext”（依据前缀可省略；标记周边普通空白可有）。文件名只允许Unicode字母/数字/下划线、连字符、点，最后为点加1至10位ASCII字母数字扩展名；不接受空格、引号、路径、句子标点、追加事实或额外引用。该保守范围覆盖已复现来源行，不要求覆盖所有合法文件名；其他表达仍LLM。不改split_claims，分流所见的是原切分结果。

证据仅由本次prepared/evidence也即shared_state.generation_evidence显式传递。编号按renderer的enumerate(evidence,1)，不信任item自带编号、不去重。整份列表必须有非空字符串source，且与现有renderer的显示转义结果相同；无法确定显示身份则None。不读content/title，也不从contexts中解析来源。实际来源名可以超出窄声明语法，此类声明保守回LLM。重复文件名对应不同编号仍各按原位置核对。

确定结果的理由使用有具体编号的完整语句：匹配说明证据N来源与声明一致；不匹配说明该编号实际来源与声明所写不一致；已知越界说明该编号不在本次保留资料范围内。理由不复述原文件名，不假装来自模型。未知资料或异常返回None，随后沿原单次LLM调用；不新增重试、修补模型输出或在模型理由后补文字。

GroundingGuardrail.check/acheck及两个模块便利函数新增可选keyword evidence=None，原两个位置参数保持兼容。GenerateSkill同步/异步grounding在新开关on时显式传本次generation_evidence；off仍原两个参数调用。OutputGuardrail继续复用已有assessment，不新增第二轮；其无assessment的旧路径本阶段不接新元数据，沿原模型核验。新机制资格限于显式传入同次kept证据的Generate/guardrail入口，不声称覆盖所有调用方。没有新shared_state键，generation_evidence和grounding_assessment仍原owner/浅合并整键语义。

保留_prepare原先的contexts非空与judge.available检查，不借此重构熔断；judge不可用仍原degraded/None。先按原max_claims形成batch，再在单条batch内试确定性核对；不适用继续原entail。同步顺序、异步semaphore/gather/取消及回填索引均不改变。batch2/4全部原路径，不为节省调用重分组。_result仍接同序verdict列表，total包含原全部声明、截断外仍unknown，来源行不删除。

## Contracts and Cost

judged代表取得有效判定的声明数，可能来自确定性身份核对或NLI；total/unknown/coverage语义不变，原不足覆盖的置信度降级不变。模型调用数由现有request_cost与实际HTTP观测，不能把确定性判定伪装为模型返回或声称它有provider tokens。实验额外记录每槽method及确定性/模型时间，缺模型时延为None、本地总耗时另留。生产收据不新增字段或持久化。

纯函数O(kept证据数＋claim长度)，本地开销目标热P95<1ms；收益来自每条纯来源行少一次judge调用，实际QA节省及首受检正文以同轮对照测量。临时逐条探针在M1先调用生产source_mapping_verdict，非None记录确定性结果，否则沿原LLMJudge.aentail，保持原27实际claim/context逐字；同步/异步完整GroundingGuardrail集成由单元/E2E及随后QA36验证。只在实验中记录helper方法，不新增业务模型请求。关闭并重建guardrail回原模型路径；source context/single schema等旧开关独立保持。

原P3两行与golden恢复到保存的P1，同时在新协议共同冻结P1，不把提示回滚与映射效果混为两个臂差异。默认仍全off，实际.env不改。

## Verification

先独立critic/defender设计评审，再红绿。单元验证当前4类纯来源行、编号重排/重复来源、known mismatch/out-of-range、缺元数据/显示转义异常、混合事实/额外引用/路径/带空格名称退LLM；零分与不可用区分。原sync/async/max_claims/批量/并发请求隔离/取消回归保持。golden恢复P1，并固定确定性理由及来源对应结果。

进程内JSON/SSE走真实GenerateSkill与输出检查：本次kept元数据传入、源正文伪造映射不能改变身份、来源行仍在total，事实语句照常发一次真实HTTP mock且schema/原context保持，缓存assessment不重复核验。off与无evidence的调用/输出沿旧行为。测试仅tests/；无前端改动。稳定版本unit/e2e完整矩阵与Ruff。

在最终同一backport上，原27完整case/标签/上下文/顺序不变，M0全LLM P1、M1仅纯来源映射分流，三轮M0/M1、M1/M0、M0/M1共162逻辑判定、0额外预热。先离线冻结确切适用槽和预期模型调用数；两臂其余LLM载荷须与原P1逐字相同。不得要求确定性槽提供不存在的raw JSON：strict格式指标只计实际模型返回，另列完整162逻辑覆盖与每条理由。候选所有原事实、来源、理由完整且逐槽无退步，未知0；全部实际LLM响应严格格式合格。该不同方法的准入另立协议，原P1/P3失败不改判据或抽除声明。

通过后新QA36两臂共同使用映射＋P1＋source/context＋judge用途预算，只隔离judge none，保留所有实际生成claims、工具往返、覆盖与全文质量。Fast新留出及最终504仍独立资格。第3/4步继续要求质量合格组合、真实排队和段落重放证据，不提前上线。

## Safety and Limits

实际边界是来源身份和正文事实不能混用。只使用代码持有的本次kept元数据，正文中的伪造来源文字不提升为映射；混合命题绝不由名称相等直接通过。文件名只是身份，不证明资料事实真实。原PII/权限/可见性、check-before-publish均保持；不新增外发、执行内容或通用安全包装。helper异常回原LLM，原LLM失败仍None；没有可核对元数据时不能构造false。
