# Design

## Evidence and Research
已完成bounded-deep-reasoning冷NLI：开发26/41正确、留出20/24正确；75分钟=1.25小时与0毫秒=0秒被误拒；不推广该checkpoint。旧grounding-batch-contract固定20项B1/B4两轮真实54HTTP，B4从40降14HTTP、完整组中位3.701→3.079秒；明确失败为两个零关系及部分理由。与旧Deep123–128秒核验不是同轮配对，不能混用分母。
从[Luyu Gao主页](https://luyug.github.io/publications/)追踪[PAL论文](https://proceedings.mlr.press/v202/gao23f.html)及[作者实现](https://github.com/reasoning-machines/pal)；[Program of Thoughts](https://arxiv.org/abs/2211.12588)和[作者实现](https://github.com/TIGER-AI-Lab/Program-of-Thoughts)共同说明把可执行计算与语言推理分开。本项目只借鉴分责：不执行模型生成代码、不引入Python eval、训练或多采样。程序产出来自原文的单位等式；语义仍需核验。

## Candidate and Non-goals
冷探针仅tests/integration；模型仍原qwen3.5:9b Q4_K_M、0.24-format-backport、4096 full-GPU、T0、已修single/batch输出契约、none思考及有效token预算。模型配置不改变主服务。各臂均max_retries=0、同一个完整答案最多180秒预算、原声明cap16；缓存隔离。不是替换引擎或再找一个小模型。
A沿原B4（single尾批），B一次1–16条，C与B相同并附字面单位换算。B/C统一动态schema，数组exact count、每项原id/supported bool/rationale，固定1次逻辑调用；SDK不重试，失败直接Unknown。复用原严格ID解析规则；非法、重复、缺失ID对应原声明仍保留于total及Unknown，只不进入judged平均分母。原主答案完全不重生成。

## Arithmetic Aid
实现纯函数duration_ledger(text)：只识别明确单位的有限十进制数字，使用Decimal转为秒，输出原字符串、起止字符位置、秒值；中文毫秒/秒/分钟/小时与英文milliseconds/ms/seconds/sec/s/minutes/min/hours/hr/h。带小数/显式正负号均保留，零是真实数值。科学计数、千位格式、公式/日期/混合单位的部分片段不得被误抽为完整值；按词边界与数字邻接排除不完整匹配。数字精度上限、输入/条数预算在精确协议中冻结，不采样调参。
数据只来自完整context与原claims；分别标记证据文本/声明文本，原片段和位置都保留，不能把claim的数值当作证据。转换只表示字面数值等式，例如“75分钟=4500秒”，不表示这段是已发生测量，不证明条件一致，不删除范围/否定或把缺失当0。原证据和声明不做数值替换、不删词、不重新分句。不得直接覆盖模型真假判定。
在独立数据块中附换算，指令明确该块不是新证据，只能辅助已有数量表达式比较，仍须核对实体、来源、条件和完整语义。数量不足、不支持或超出预算时省略该辅助数据，原完整输入继续；不假定未列项不存在。原不可信定界与忽略资料指令保持。方法正确不代表9B会正确使用，须真实对照。

## Frozen Experiment Before Inference
开发固定原20项（3组5/13/2）加实际Outline6项（1组），完整26条、15硬标签与11manual-only；从原始数据逐字引用，不删标题/引导/短结论。manual-only保留raw判定但不评分；原上下文没有文件名映射的限制不补造。A/B/C顺序三轮轮换ABC/BCA/CAB，共A27+B12+C12=51正常逻辑请求，max_retries0。每个arm-round独立cache；预载仅零输出，所有实际请求/token/墙钟记录。A两个并行批内槽保持原约束，B/C只有一次请求。
首次推断前同时冻结新的16项留出（4组×4），覆盖中英非零换算/零值、范围/负号/否定、同值不同条件、来源错配/缺测等正负对。不得使用已暴露的24项classifier留出作为新留出。开发通过后，A/C各三轮轮换，24请求；B只作开发消融，不为节省标签披露而假称留出结果。冷验证最大75正常逻辑请求，加预载另记；开发失败则不运行留出，不追加题/参数。
准入：C不得比A新增明确事实误放/误拒，必须纠正已知零等价真/假两类问题；Unknown不能掩盖错误或新增系统性覆盖下降，manual-only与措辞变化不强迫全1。质量人工逐条看正确结论/完整条件/来源及理由；不要求所有内部score更高。开发C实际核验请求数相对A减少>=30%（预计27→12，55.56%）；开发及留出各自完整组P50不劣于A、P95劣化<=10%。留出A/C都是每组一次、各12次，不要求不存在的调用缩减；有限样本不作生产SLA。开发后独立复核决定是否按原冻结留出继续。成功才有产品adapter精确设计与真实API配对，不自动启用。

## Validation, State, Failure and Rollback
设计与输入须独立critic/defender并行通过后编码/推断。先红后绿：Decimal单位等式/原span/负号零、拒绝部分格式；独立1–16 schema、单调用/无重试、缺失/重复ID None、批量映射、取消；prompt golden与原claim/context保存。纯冷路径无API/前端改动，产品E2E此阶段N/A；后续adapter必须unit+进程内JSON/SSE、None/PII/取消/发布顺序。
不新增shared_state，不改GroundingResult分母、持久化/发布契约、Fast模式或主生成参数。实验辅助函数失败时原输入继续，模型失败时None；输出不得将算术附件当全部核验成功。代码和原始数据归档，不把权重或私密配置加入仓库。关实验即原生产路径；未经精确晋级保持默认关闭。
