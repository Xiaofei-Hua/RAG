# Design

## Reproduced Causes
冻结 HEAD 7cd6012 的真实 Fast U1 两轮中 cp01/02/04/11 稳定失败。cp01 的三个 and 触发 MULTI_CONSTRAINT，跳过 typed 分解；四个粗糙 facet 包含输出指令，即使正确两文档都在 sources 仍整体拒答。cp02/03 的“对象风量记录”被 numeric_comparison 当标量，fullmatch 失败后直接返回 None，后面的真实值未被使用；整份记录的严格 _record 本身匹配成功。cp11 英文记录中静压/电压字段打断归属，加上 recorded 修饰词不出现在明确缺测句，导致负证据不被选择。cp04 的生成把“原文依据”当中文复述，只有后面的答案西语。

这不是需要更强模型才能弥补的同一种错误：前两类发生在生成之前，后者才是单次生成的语言约束。cp03 已经明确给出 0=0，不能误称将零当缺测；修正计划适用性后消除其重复且矛盾的限制段。

## Research and Transfer
从 [Arnav Singhvi 的主页](https://arnavsinghvi11.github.io/) 追踪到 [DSPy Assertions](https://arxiv.org/abs/2312.13382)：借鉴把可计算条件从自由文本中分离的思路，保留本项目已有有界完整计划；不引入运行时反复自我修订调用。
[RAGChecker 的实现](https://github.com/amazon-science/RAGChecker) 将检索覆盖与生成利用分开诊断，适合本次定位；不把新大型 judge 引入热路径。
[Google Research 的 sufficient context 研究](https://research.google/pubs/sufficient-context-a-new-lens-on-retrieval-augmented-generation-systems/) 区分足够上下文和有用但不足的上下文，提示不能把明确未知的字段与完全无资料混为一谈。迁移限于源内可归属的负证据，绝不让模型凭自身知识补缺值。

## Minimal Changes
1. Numeric 解析只跳过精确的“当前对象+风量记录”无事实标题（已有完整记录格式）；其他无法解析的属性句仍使推导不可用。不跳过带数字、否定、版本、归属或单位的断言。完整计划继续检查原文全匹配、重复记录和实际 kept 编号。
2. 开启 typed comparison 时允许 MULTI_CONSTRAINT 进入既有明确双对象解析；视觉/全局摘要/程序等优先路由不变。两个对象各一个 facet，属性原串保持，预算不增。仅对本次复现的英文词级 and 连接多个属性，witness 要求每个属性都在同一对象拥有的片段中被覆盖，可跨字段句；不把 and 当属性词。不按中文字“和”拆属性，避免把“饱和温度”错拆；其他语法保持原逻辑。数值推导/完整计划仍只接受单属性。
3. 归属续接只增本次已复现的英文直接字段 static pressure setting / supply voltage（is/are/冒号/数值形式）；不得跨另一个对象、第三方描述或引用继承。多属性内部的续接允许当前所问属性开头的字段，不能继承任意句。明确 no/not/missing 属性句允许省略 recorded 描述词，但不得消去 nominal/rated 等决定含义的修饰词；数值推导继续使用严格原词。缺值只证明该记录未指定，不证明世界上不存在。
4. 单一来源提示明确“依据部分是用目标语言复述，只有真正逐字引用可保留原语言”，同一次回答明确原值到换算值，再给关系/条件。语言 hint 仅新增已复现的显式 Spanish/西班牙语映射；未识别/冲突指令仍交原问题，不猜语言。既有引用和安全提示不绕过；固定平台免责声明属产品文案，不能据此掩盖模型实质正文语言失败。

## Data Flow and Invariants
原问题→既有 planner→每对象 facet 检索→源内归属 witness→既有分数与 selector→实际 kept→完整计划或一次完整生成→既有输出检查/PII/发布。无新 shared_state 键、持久化、API、依赖、重试或 LLM 调用。每个对象的多属性若不能在保留片段证明，仍为未知/弱证据；解析异常沿原降级。新增字段续接不会改变评分数值，None 不转零。

## Validation and Budget
先红后绿：两中文完整记录/零值/逆换算 golden，未知或事实标题不跳过；multiattribute 正/负归属，明确缺测/第三方/未知分数；进程内 SSE 确认两 source、0或1生成和检查后发布；语言及共享生成 prompt golden。定向矩阵通过后仅一次全量矩阵。生产改动目标 <100 行，不扩大通用解析器。

真实开发复验使用已暴露12题两模式，先一轮识别根因是否闭合；有新实质问题立即归因，不盲跑数百请求。稳定后新独立小面板按事前冻结三轮交叉、同GPU运行时/温度/预算对照。样本由独立作者在候选冻结后编制，不能用改名数字代替新结构。比较生成字段与控制调用分别归因；完整组合仍须真实端到端质量核验。默认仍关闭，正式新协议另行冻结。基线错误拒答/超时仍在所有请求分母，但不当作有用答案；是否有完整答案与耗时的联合结果比追求每个内部数值都更优更接近用户目标。

## Risks and Rollback
词法边界仍有有限覆盖，未支持输入保留旧安全路径，不声称任意比较完备。多属性支持不等同完整计划接管；新方案只修已复现的输入类别。关闭原 typed/numeric/comparison/evidence flags 即回旧行为；该阶段不修改默认值。若真实结果显示提示变化损害其他题，保留提示关闭或回滚其单项，不能用平均速度抵消事实/条件/引用退步。

## Reviewed Implementation Detail
数值标题判断为当前anchor与“风量记录”的整串匹配；未命中不得跳过。witness按正连接拆属性，各自校验，所有属性词只作为可选continuation_terms用于归属续接，numeric调用不传它。英文缺测只有句首明确no/not/missing时省略recorded匹配词，rated/nominal仍严格。独立critic/defender均确认此范围可编码；先前“此记录会被再次解析”疑点经同原文回放撤回，原实现只续接“本记录”。

## Followup — Content versus Language Instruction
4f5c477 的 Fast 开发复验已完成12槽，Thinking按预定停止规则未执行。cp02/03完整计划、cp04西语、cp11已知与负证据均恢复；cp01恢复两个属性后却整篇中文，并虚构第三份中文记录是Wickmere的译名。这是实质失误，不能因数值正确算通过。

实际 language helper 将 cp01 的普通“and say which ...”中的 say 当未解析语言指令，因此返回None。下一最小修改仅在未解析语言要求的检测文本中，排除 say 后紧接 which/what/whether/how 且该分句不含 in 的普通内容用法；不删原问题，不删除其后文本，不把未支持语言猜成英语，不增加实体别名或来源规则。若同分句有“in French”仍保持未知；显式回答语言照常优先，引用/否定/混合语言原边界保留。

此修复直接证明的是语言hint的逻辑错误；不能先验宣称别名幻觉由此唯一导致。先冻结同模型/预算/完整25文档下cp01一个请求的实际API重放，唯一生产变化为该提示语言选择；比对实际kept和完整答案，若仍有事实/来源错误则保留失败、不启动大矩阵。成功后再同源全12开发与Thinking验证。旧U2结果不替换，不把新重放称盲测。

红绿覆盖内容问法、含in的未支持语言、否定/冲突/引用边界及共享Fast/Deep实际渲染；仅改变该确定性函数，原矩阵已2617通过，先跑相关定向；源码其余不变时不再次全量。新规则先独立并行审查，默认仍关闭。
