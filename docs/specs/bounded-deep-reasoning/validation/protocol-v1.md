# Fixed-input Protocol v1

## Scope and Freeze
只验证专用小判别器能否替代反复生成式核验。不是API实现、完整质量验收或默认启用。首次推断前提交本协议、development-v1.json与holdout-v1.json，并完成独立critic/defender输入评审。下载已完成；尚未推断。精确参数见protocol-v1.json。

## Inputs
开发53项来自原27项、完整20项和真实scene-2-H1的6个judge payload。保留全部原claim、标签及原对象；41项硬标签（27正/14负），12项manual-only。27项按原P3协议：15项kept-set使用原source-on renderer，12项context_blob逐字；20项使用其原context，6项直接提取真实请求中的完整上下文，不新增标题/问题/前句。源metadata存在与否不混为一谈。
留出24项为12个新正负对，每种语言12项；六类别各4项：事实值、主体/版本、条件/否定、缺失值、单位/零值、跨资料比较。已冻结手工标签与依据；先独立审标签，开发阈值落盘后才推断。开发语义重叠与三轮重复不增加独立质量样本量。

## Execution and Decision
固定revision 8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c、GPU FP32、TF32关闭、batch16、完整pair最多512tokens，无截断。模型输出0/1/2为entailment/neutral/contradiction；neutral是语义未支持，运行Unknown是无法可靠判定，不混同。
完整pair超长、加载/forward异常或非有限概率保持Unknown及原因，不丢项、不变成false。每批长度为16（尾批可更短），先完整编码并检查长度，仅合格项送一次前向；原顺序输出。raw概率与最终阈值判定均归档；manual-only记录raw判别但不计真值分数。
开发三轮固定顺序。只用第一轮41硬标签，从预先六个阈值中选择最小的可行阈值：错误事实误放0，正例支持率及负例拒绝率分别至少80%；Unknown占分母。无可行阈值则固定0.90用于诊断，并锁定NO-GO。阈值文件写出后才进行留出三轮。留出不改阈值/标签/输入；即使开发不合格也执行一次留出，定位跨语言/算术等缺口，不能借留出翻转开发NO-GO。
留出准入仅指可以设计adapter：0错误事实误放、正例支持与负例拒绝各>=80%、不存在整个类别正例或负例全漏判。80%是可行性筛查，绝不称为不退步/默认门禁；真实API原质量配对仍在后续。当前只使用一个候选和一次校准，失败停止本候选推广。

## Timing and Resources
模型加载墙钟、GPU峰值和进程内存分别记录。每个进程用固定“蓝色物品”16对预热一次，独立标识；不计为新质量样本。三轮开发及三轮留出分别记录每批墙钟（完整编码、同步、forward、后处理）；只对实际16项完整批次汇总P50/P95，尾批另列。逐项绑定批次和长度，不把摊销时间冒充单条独立实测。目标暖态16条P95<=3s，少量样本只描述本机本输入。单进程外部300秒上限；失败不重试更换dtype/批量。
本轮生成式LLM调用0，主Ollama服务和产品开关不变。旧9B历史结果只作诊断参照，不能宣称同轮完整API提速。CPU/GPU其他负载如存在要记录，不能杀其他工作进程。

## Validation Matrix
仅冷路径实验：先写最小失败测试，再实现tests/integration临时探针。测试完整53/24守恒、source-on输入、manual-only隔离、0概率与Unknown区别、阈值选择、完整pair超长不截断与批量分配/映射。用fake tokenizer/model证明探针只走sequence classification forward且不走generate/LLM API。无业务API变化，进程内产品E2E和前端此阶段N/A；后续adapter按设计完整补齐。
