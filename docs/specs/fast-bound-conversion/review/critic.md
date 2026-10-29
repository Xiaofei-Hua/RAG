# Critic Review — Bound Conversion Expression (E9)

**Date**: 2026-10-29
**Scope**: 本草稿requirements REQ-001–003、design、tasks；独立设计评审。直接复读E8诊断中三轮Cobalt的E6/E8完整物理响应、公开正文、有序kept及实际HTTP输入，静态核对当前numeric helper和Fast拼接路径。
**Mode**: 完整critic，重点为算法/来源表达、None、调用与实验成本。未执行业务helper、检索、测试或模型；未改生产、协议、HEAD或原始结果，仅写本ignored评审。

## Verdict

- Critical: 0；High: 0；Medium: 0；Low: 0。
- **无设计阻断，可在QA冻结窗口结束、正式三段式归档及双评审完成后进入红绿实施。** 此裁决只授实施资格，不声称E9已修复真实输出，不授168、新留出、默认开启或第3/4步资格。

## Findings

无新增finding。

**praise (non-blocking)**：方案针对已有数据未被带入正文的实际遗漏，把原值和转换值放在模型已会采用的同一个表达式里；保留E7/E8的失败记录及原manual，没有继续增加指令、模型调用或生成后补句。零值按单位变化处理，而非按数值是否变化处理，直接覆盖本次格式分支的重要边界。

## Direct Evidence

本次独立复核范围是`fast-conversion-diagnostic-v1-20261029`六个Cobalt槽；其他30槽结论引用该run已完成的`quality-audit.md/json`，不冒充本critic重新实审全部36。

六槽均HTTP 200、error=None、SSE stop；离线合并物理content与公开正文前缀一致。同臂三轮完整模型正文、payload及有序source/content分别相同。E6正文明确3240.0 m³/h由0.9 cubic metres per second换算；E8正文把3240.0列为recorded airflow，之后称比较式derived，但全文没有0.9或原单位的换算对应。E8原值、3240、编号、140 Pa/20 Pa及新的完整换算指令均已进入实际请求，故不能把失败解释为输入缺失或新规则未加载。

原kept顺序为Rowan证据1、Cobalt证据2、青石证据3。Cobalt原文0.9 cubic metres per second、140 Pa；Rowan原文2880 cubic metres per hour、20 Pa；分别无对方压力下的测量。当前records已保留这些原值/单位及source_number，而要求单独输出的`record_value_relation`只有3240.0>2880及引用。将来源等价关系绑定到被复制的表达式，存在具体、局部且可检验的作用路径。

## Algorithm and Contract Assessment

| Boundary | Assessment |
|---|---|
| Binding | 每一侧继续以converted_value和统一target作为主项；只有该记录原已执行单位转换时，紧邻加入`(= original_value original_unit)`，再接该记录的原引用。括号表达同一物理量的单位等价，不建立新测量、新来源或同工况结论。两个实体都转换时分别绑定自己的原值，不能共用最后一个候选的局部变量。草稿已允许在唯一候选中携带表达式，或从同一record沿既有单位函数决定格式。 |
| Original calculation | 不改变Decimal、Inexact处理、单位集合、唯一归属、版本、范围/多值拒绝或关系方向。只读取已校验的同次记录，无float重新计算、重新猜测原值或第三份来源。主关系仍比较统一单位，括号不能替代不同工况限制。 |
| Same unit / zero / unavailable | 同单位只是拼写不同也保持旧表达式；原单位确实变化时，即使原值和结果都为0也加入等价关系。正负、反向转换和相等仍沿原算术。原helper None或异常继续回旧生成，不填0、不新增虚构依据。设计中的红绿覆盖这些直接分支，范围充分。 |
| State and publication | 不增records字段、共享状态、缓存或持久化；仍是请求内纯字符串构造。原sync/async共同render、数据定界、忽略数据指令、一次生成及最终检查/PII/发布均保持，默认实验开关关闭。无新的安全基线变更。 |
| Complexity and cost | 两侧既有记录上的格式扩充为常数规模，CPU成本很小；增加输入及必要输出的原值短语仍会增加token与耗时，不能以“无额外调用”代替成本验证。原全部槽分位数门槛已覆盖实际代价。 |

等价式能明确呈现两种单位表达的对应，但模型仍可能省略括号或把来源性质说错；这属于待检验的生成效果，不是设计已证明的可靠性。验收须阅读完整答复，判断原值/原单位确与转换结果绑定且引用正确，不能凭出现括号、等号或原值的孤立关键词判通过。无需另设格式必须逐字复制或必须使用某个英语单词的门槛。

## Minimality and Research

在现有一次生成和完整语义契约内，本方案比继续堆叠提示更贴近已观察到的遗漏；它复用模型已成功采用的完整关系式，而不要求模型从分散字段重新组合来源说明。没有证据支持当前应引入第二次生成、后置确定性正文或通用表达式解析器。已合格E6继续作为可退回的基线；若E9仍失败，原质量门槛会拒绝它，不能因速度更快而降低换算来源要求。

独立阅读了草稿引用的[作者主页](https://wenhuchen.github.io/)、[Program of Thoughts论文](https://arxiv.org/abs/2211.12588)及[作者实现](https://github.com/TIGER-AI-Lab/Program-of-Thoughts/blob/main/run_gsm8k_zs.py)。该方法把计算交给程序执行，支持“确定性计算与语言生成分工”的一般思路；它不证明RAG答案中的括号绑定必然成功。草稿明确保留此迁移限制，没有把外部论文效果当作本地E9的结果。当前不执行模型代码或采用其多次采样机制，范围恰当。

## Baseline and Experimental Adjudication

E6须冻结`f7c038c`完整旧numeric helper与旧numeric提示，compact=false；E9为新helper、E8提示及compact=true。冻结完整helper意味着旧入口仍执行旧`_build`及其格式语义，不能只恢复一个最终调用新globals的旧wrapper。现设计已要求完整helper恢复、mock还原与上一批六题完整实际payload回放，足以在实施时证明这条边界；不追加模型预检。E6不恢复成旧E5 owner/language，既有E5回放继续保留。

新36是同六题/57语料、三轮交叉、另六次16token预热。它检验E9组合能否同时保留合格E6的质量和紧凑收益，不估计括号本身的独立性能贡献。无需重新加失败E8第三臂；其三次失败和全部耗时继续保留，不能拼为新对照或覆盖本轮失败。

两臂各18/18完整质量、18完整单次生成和测量可用后，使用全部18个client TTFT及唯一generate区间的线性P50/P95，四个未舍入E9/E6比值≤1.0，才进入原42题两轮168。None不是0或通过，不能挑成功子集。之后候选84/84及逐项不退步、独立新12和同期9F的全API/c1/c4/三轮及+10%成本门槛继续生效。六题已曝光，重复诊断不作新留出；原manual不改，本设计未降低任何资格标准。

实施阶段按已列golden、五入口实际HTTP、同单位逐字不变、零/负/相等/反向转换、None及原请求隔离回归完成红绿，再复核完整矩阵与实际冻结payload。它们证明构造与传达契约；真实全文是否保留转换性质，只由随后冻结36的结果裁决。
