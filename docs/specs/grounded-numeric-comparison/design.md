# Design

## Evidence and Method Selection

E3的剩余题没有计算错误：1800、2100、100/0 Pa均正确，但漏掉“记录值2100>1800”这个请求。先按独立critic建议做两题模式诊断，首轮E3T英语题实际HTTP200、约180秒、reasoning 69156字符、正文0，不能用隐藏思考补正文；完整12槽仍按原协议保存。可确认至少一个候选质量失败，无需把更慢思考默认启用来推动后续。

方法仍从[Wenhu Chen主页](https://wenhuchen.github.io/)→[PoT论文](https://arxiv.org/abs/2211.12588)→[实际单样本代码](https://github.com/TIGER-AI-Lab/Program-of-Thoughts/blob/main/run_gsm8k_zs.py)出发。仅借鉴把可确定计算结果与自然语言解释分离：本项目不让模型生成或执行代码，不加外部推理轮次。关键假设是“显式、来源可追溯的数值关系输入可减少模型省略该子问”，不是算术错误修复，也不声称论文证明了当前RAG效果。

## Algorithm and Scope

新增core/retrieval/numeric_comparison.py纯函数，输入原question和本次kept evidence list，输出小型primitive dict或None。复用comparison_instruction_applicable、typed_comparison及现有归属子句算法，不改变它们的召回或阈值行为。英文沿已有属性词形归一化；中文只接受完整属性短语的直接匹配（作为单个term），不为辅助初始化jieba，不推广模糊字段匹配。仅在两个实验flag同时on才调用。

1. 原question先通过保守直接比较选择器。通过typed_comparison得到两个anchor及单一attribute。问题必须只明确提到一个受支持的目标流量单位；没有或多个不同目标单位均None。体积流量词表仅m3/s、m³/s、立方米每秒、cubic metres/meters per second及对应hour/小时形式。统一结果可用标准m³/s或m³/h；不从出现的Pa等工况量推测目标单位。
2. 逐个kept evidence正文按现有归属子句遍历；只取所问attribute明确归属于对应anchor的直接标量字段，不用source文件名推断实体，不解析已格式化标签或历史。外层enumerate的1-based序号就是实际送入生成模型的证据顺序。
3. 数字必须紧随完整请求属性词组及可选“为/是/冒号/等号/is/are”，其后紧接一个受支持单位；英文属性词组沿原词形归一化，中文用原完整属性短语。允许字段前只有已识别实体（及英语possessive）或the/a/an，不能在任意句子中搜索一个属性数字。这样“某设备引用其他实体的值”等非直接字段不产出候选；已有known-peer/主体继承规则继续有效。
4. 在切分归属子句之前，先看每份kept原完整正文：若所问anchor和完整attribute相关线索共现，且有或/or、±、近似/约/about/approximately、范围/数值区间、上下界/不等式等歧义标志，整个请求辅助立即None。该共现仅用于保守拒绝，不用于肯定归属；另一份clean同主体材料不能覆盖此blocked情况，不静默跳过有歧义资料。无关第三份证据可忽略，英文标志用词边界，record中的or不命中。中文完整短语/英文归一词组检查仅作相关性拒绝；无法确定时保守None。否定缺项、范围、近似、上下界、±、或同字段多数值等不能当精确单标量；对应字段不能在无归属情况下从后句借值。标量单位之后只允许句末或at/under/在/当等工况后缀；for-other-entity、未知关系后缀均回退。条件后缀只保留在原文，不通过本函数解释为可比条件。两anchor在全部kept中须各恰好一个候选；即使多个候选值相等，也不做去重猜测；缺方/多方返回None。
5. 所有Decimal乘法/除法均在localcontext内启用Inexact trap；任何不精确运算直接None，不允许默认28位静默舍入。m³/s到m³/h乘3600、反向除3600。有限正负和0均按数值本义计算；None不是0。结果包含每方entity/attribute/source_number/original_value/original_unit/converted_value/unit及relation（<、>、=）。若乘除不能在当前精度精确表示，回退None，避免四舍五入制造相等；结果用format(value, 'f')作无舍入输出，不调用normalize。科学记数、复合范围、其他单位尚不支持，不自动扩库。
6. 结果只表达“这些记录值在统一单位下的关系”，绝不计算同工况推断、差值收益、效率、整体优劣或其他未问属性。原全部证据正文保持，供模型做原条件解释；不把辅助当第三份来源。

该算法只在支持形态内给出有来源的数据，复杂度O(kept总字符数)，最多两条输出记录。当前复现题和另一中文同类题都处于支持形态；其余样本适用情况在首调用前记录，不能按结果临时扩大适用。性能预算调用<1ms；本函数不初始化jieba或模型。首次import及实际函数耗时仍记录，不能藏进不计时准备。

## Integration and Prompt

新开关FAST_NUMERIC_COMPARISON_ENABLED=false，加入已有control选项/.env.example，实际.env保持false。Fast三个入口在保留证据和coverage/publication检查完成后，传入同一_prompt_values(question,context,kept_documents)；只有on且E3 on才附加由documents_to_evidence重建的实际kept结构，off返回原两个键，不多做数据格式化。生成模型及预算仍原E3 none。

_get_prompt的每请求render读取结构化kept输入，局部求辅助。DomainProfile新增fast_numeric_comparison_rules常量，作为可选追加段：标明下方是基于原证据的数值转换结果，回答记录值比较时给出该关系并标原引用；转换不是原文直引，条件必须按原文说明，不据此推断同工况性能。结果JSON放入独立不可信数据定界，实体名/属性只作为字段数据，不作指令。原E3正文/比较/语言规则保持，不删除或改写原问题。

非空辅助才追加该段；否则与E3消息逐字相同，不能残留空标题/额外空行。辅助构造或可选模板格式化失败仅回原E3，保留生成与检查；原profile不完整时仍沿已有prompt回退。缓存只保存模板/常量，禁止缓存首题记录或数值。无新shared_state/API字段，三个Fast入口的来源均使用同一kept顺序。

本次不在已生成答案后追加通用大小句，不截断模型正文，不做第二轮补写，不替模型把unknown转结论。最终原输出检查与正文发布顺序不变。任何数字/来源变换只进此请求的额外辅助数据，其他检索策略不变。

## Validation and Experiments

先三段式及parallel critic/defender评审。红绿永久单元覆盖实际两题、反序证据、等值/零/负标量、单位转换、混入工况Pa、缺值/未知单位/范围/近似/多记录/第三主体/被裁剪资料；golden固化两方数字、派生关系和引用，不靠文件名。辅助失败应回E3而非给0。同一缓存链双请求交错不串记录。

进程内E2E使用client/mock单例核对三Fast入口及JSON/SSE的实际一次HTTP、原context逐字、默认off/非适用逐字、辅助内容/引用序号、最终检查/PII不被绕过。不新增前端；完整矩阵和Ruff在稳定版本收尾。

开发E4候选=E3+numeric辅助，先冻结原30 actual-inputs-v3及原人工要求，E3/E4、E4/E3共120生成（2轮每臂30），每臂独立进程，沿原16token预热4次，与此前E3开发流程相同；温度/预算/超时/原SDK retry保持。E3 wire必须重现v3实际消息；E4只在函数判定适用时追加计算数据，记录每题辅助/是否适用；不得发送manual。所有原完整输出、实际HTTP、已执行/未执行/None、生成时序保存。

E4全60严格通过且逐项不退步，才由独立审阅者创建未曝光12题（含新实体/数值/单位方向/同条件可推与不可推/未知/非比较语言等），并沿原504正式流程。无论开发收益如何，默认质量与性能门槛不变；对9F的同轮正式P50/P95≤+10%独立报告，不用对较慢思考的收益替代。

## Invariants, Failure and Rollback

原始证据被当不可信数据；新增辅助也是数据，其引用只能指实际kept位置，不能让文件名/工具历史成为新事实。未修改已有SSRF/上传/PII边界或通用注入框架。函数异常或歧义None回原E3，绝不冒充0/相等；检索weak/empty/conflict仍原终态，不因辅助放行。关flag并重启即回E3，无持久化迁移。

该候选只能尝试补完整性；第3步仍等质量合格组合与混合队列证据，第4步仍等真实完整段落不会被后文限定推翻的重放，不提前发布。

## Design Review Repairs

F-01 High：既有归属切句会抹去逗号后的or/或/误差±，故仅检查yielded clause不足。采用整份原文的相关歧义veto，命中令整体辅助None，不能丢掉歧义证据后选另一份clean记录。明确无歧义的新实体字段仍独立支持；不把“未提供另一工况”当作当前标量否定。永久回归含中英1或2、误差后缀、同主体clean+ambiguous两份资料、无歧义双对象正控、原两题实际输入。

F-02 High：Decimal默认28位可能把1.00000000000000000000000000001×3600舍成3600。用所有乘/除Inexact trap及无舍入format f；该长小数回None，原整数/有限转换/相等/零正确，非有限除法None。两位独立评审接受最小替代，待实现永久回归。


## Implementation Review Repairs

F-01的已复现补充：原文的逗号/and无主语标量续列也会被切句丢失；相关整文新增连接词、逗号、分号、换行或句点后直接数字的歧义veto，整体None。显式第二主体的and字段仍可各自归属，不修改共享切句。

F-03：目标单位必须完整匹配，通过单位前后完整定界拒绝cm³/h、m³/s²、hourly、kg/m³/h及m³/s⁻²等子串/前后缀命中，不扩单位词表；未知回原E3。永久回归先红5失败1正控通过，再与完整辅助/HTTP矩阵验证。

最终回归49 passed（含三入口/JSON/SSE实际HTTP）；修订中转义错误及其失败日志完整保留，未作为最终结果。稳定版本矩阵与真实实验资格另行记录。

## Runtime Consistency

正式120两臂共同使用已隔离的Ollama 0.31.2及原qwen3.5:9b权重（同核验契约候选运行时），消息/温度/预算/原30案例不变。旧0.24输出仅作问题证据，不与新数据拼接；只在同一新运行时两臂归因数值辅助增量。该变化可能影响其他题，因此仍要求全部60逐槽实审与新留出，不能借旧E3合格题跳过。
