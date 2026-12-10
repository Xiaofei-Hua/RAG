# Integration Defender — Comparison Supported Selection

## Decision

在 `RAG-readiness` 独立审阅 REQ-004–006、Production Integration/Budget，以及当前workflow、selector、coverage和comparison实现。首轮独立检查后又逐行核验critic反例，接受 **F-CSS-01 High**；把下述既有结构化冲突保护补入设计后可进入既定红绿实现，其他新发现0。不是代码验收、完整实测协议通过或默认资格。未运行测试/模型，未修改原工作区。

## Core Correctness

S的3/3语义观察足以支持此有界开发方向；非独占环境的时间与完整协议资格不作收益依据。生产方案比冷路径更保守：先要求typed plan与原问题解析一致、整题落入明确语法，再用现有正文witness和可用相关性确认两对象全部所问属性；覆盖之后保留**所有含任一对象名称的实际候选**，不限完整witness或每对象首份。这样不会仅因一份冲突/补充记录只有部分字段而删掉它，明确缺测亦可保留。

未知/非有限score、覆盖不足、解析不一致或异常均返回原集合，None不填0；名称命中只是保留条件，不宣称该源所有事实已完成归属核验。只减少没有对象命中的补位，与否定这些资料存在或相关性不同。

整题匹配是必要的适用范围：单位表达的FIELD必须为所问属性中的完整词组，未识别额外义务不能由宽松前缀匹配吞掉。明确跨源引用触发保留原集合，为当前可观察依赖提供有限保护；设计已诚实说明不识别任意隐含语义，后续可用具体反例检验，无需为开始实现要求任意删文安全的数学证明。设备名、实体与数值不设白名单，受限的是问法与已有单位语法。

## Integration and Cost

`core/retrieval/workflow.py:231–232,247–251,321–322,336–340` 正是同步/异步初轮与纠正轮的authority排序和evidence评价边界。可选通道已由 `_augment_with_info` 在此前加入；人工纠错在外层 `retrieve/aretrieve` 的 `_with_corrections` 后加。按设计在四处使用同一纯函数，可以让评价所见集合与生成将用的集合一致，又不裁掉随后补入的人工纠错。

纠正轮须使用当前active plan检查实际documents；无新检索身份、预算、重试或模型调用。保留原顺序、document对象及metadata，关闭/不适用/失败时原样返回，避免把筛选改成事实评分或共享状态更新。没有对外API、持久化或发布安全链变化。

新增工作是原final_k有界集合上的两个对象文本扫描及既有witness复用，主要可期收益为减少生成干扰和上下文输入；不能预先保证每题更快。已有明确的未知/异常退路及默认false开关足够，当前不追加审计门禁、额外LLM判断或新的线上往返。

## Validation Boundary

既定矩阵覆盖整题语法/额外义务回退、部分字段/冲突/缺测保留、显式跨源引用、None/异常原样及四处同步/异步接入，并用实际workflow和adapter验证一次生成、来源及受检发布，针对本修改直接有效。12个已暴露题的选择golden只锁定行为，不修改原manual质量门槛；关闭开关仍回原集合。

先处置下述最小设计缺口，再实现与定向单元/E2E、代码独立复核，按计划完成最终矩阵和新的冻结真实API两模式开发对照；后续多轮当前默认对照与新留出承担资格判断。资源条件限制实测解释，不扩大为停止独立设计/开发的要求。

## Critic Adjudication

| Finding | Severity | Decision | Evidence and minimal alternative |
|---|---|---|---|
| F-CSS-01 | High | accepted-by-defender | 既有metadata版本冲突不要求正文含对象名；筛选前对helper原集合复用 `structured_version_conflict`，为真则原样返回，并固化一条回归 |

1. **事实核验**：`authority.py:21–39` 按document_family、applicability、active状态、同authority下不同revision判冲突，与正文名称无关；`rank_by_authority`仅排序。`corrective.py:44–51` 在facet覆盖之前将该集合判为CONFLICT。
2. **可触发路径**：d1有A完整所问属性及familyA/rev1，d2有B完整属性；d3正文无A/B，但metadata为同familyA/applicability/authority的active rev2。各score可用且无跨源引用，原方案允许删d3，导致原结构化冲突消失；这不是假设任意隐含语义。
3. **影响与成本**：会把原应保留冲突/不生成的证据集合转为可接受，属于热路径既有行为边界，High成立。复用一个已有纯函数的成本低，不需新增模型、检索或状态接口。
4. **范围**：新helper直接处于既有冲突评价之前，保留其原入参的冲突信号属于本次最小正确性范围；不要求回溯候选池此前已丢失的资料。
5. **替代与验证**：对helper输入原集合检查现有 `structured_version_conflict`；为真保持原对象/metadata/顺序并让原评价照常运行。用上述无名称但metadata冲突片段的一条回归确认原CONFLICT不被消除即可，不引入通用前后状态对账。主线程已接受，设计补充及后续红绿/commit证据待填，不提前标closed。
