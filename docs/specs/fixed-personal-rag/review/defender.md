# Defender review

## Selection

支持选用原生 Ollama 的 K7。固定 30 个 Thinking 问题，K7 与 K6 的 30 份正文及 51 个有序公开来源片段完全相同，均为29/30，Thinking 合格 P95 从32.189秒降至28.989秒。独立36槽仍为32/36，全尝试 P95 从119.950降至47.971秒，收益主要来自 Fast。备用0.31.2只用同源码评测了原60槽，不能替代独立场景结论。[选型数据](../../personal-rag-architecture/validation.md) · [独立对照](../../personal-rag-architecture/review/defender.md#formal-thinking-on-k6-and-k7)

## Decisions

| ID | Severity | Decision | Evidence and verification |
| --- | --- | --- | --- |
| D-01 | High | accepted | 用户从模板启动和已配置进程要可区分。旧 `.env.example` 第47–58、223–225行有显式 false。无选择器仅补默认；显式单项值按旧语义处理。支持的本机模板选 personal，configured 继续能逐项回滚。用生产启动方式再验一次，不通过基准自动注入实验标志。 |
| D-02 | High | accepted | 判定真实端点、模型、嵌入后端与有效领域配置。兼容的 API 形状不能说明模型具备 K7 能力。已经在未接触模型的 CPU 测试中复现，同名 general 改检索关键词、工具描述、拒答文案时，既有 comparison_profile_supported 仍返回 True。这项既有比较题谓词不应直接充当整个新默认的许可。 |
| D-03 | High | defended-with-alternative | Fast 复用已有准备函数；Thinking 共用完成结果构造，坚持以该轮已核验结果和本轮保留证据构造对外响应。为两端重建一个检索或 judge 流程会增加工作量。 |
| D-04 | Medium | accepted | 固定默认不等于自动完成工具动作。保留真实 calculator 成功 ToolMessage 以及调用标识和输入；原系统 r12 的“以后调用”无成功收据。自定义工具集、工具与检索混合、改写后、会话承接照原图。 |

## Entry points and transfer

`scripts/run_acceptance.py` 第257–258行把 policy_environment 写回服务环境，以往无 CLI Flag 仍可能写入整套 false。固定默认验证要从无旧实验值的真实应用启动，另将旧选项验收切到 configured。三种模型情形应分别覆盖宿主预设的默认 Qwen、同本地端口的其他模型、宿主本地但实际注入的云端或未知客户端。`models/inference_engine.py` 第7–22行同时识别 Ollama 与显式的 llama_cpp；自动个人模式要按实际受测组合选择。`utils/env_utils.py` 第115–133行解析 auto=local/api 和实际 BGE-M3。显式单项的字符串 true、false、0 等按其原消费者处理。活动 profile 用相同真实配置（含关键词、拒答与工具描述）判断，避免在每个声明上重新构建 DomainProfile.general 或加载模型。

`core/fast_mode.py` 第327–356行已统一用于同步和异步的准备结果，流式入口第448–520行另做发布可见性、空上下文、覆盖和可核对数值处理。适宜将流式接入前者，再按原顺序发布 token 和终态。要区别应透出的弱检索来源、撤销后的空源与正常成功的已打包来源；保留预算取消、首次正文时间及 done 的计时字段。`agent/skills/generate/skill.py` 第320、748行分别接同步和异步 grounding，原同步路径可反思和保留私有推理，异步不公开草稿。原 `_generation_updates` 已仅选择该技能拥有的 shared_state 字段。构造本轮成功消息时复用 grounding_assessment 中 total、judged、unknown、coverage 和真实零分，已有 `agent/guardrails/manager.py` 第218–232行会使用这份收据。没有有效判定继续保留 unknown；异常或拒答清除上一轮的证据。

支持以定向红绿覆盖默认启用及旧配置、同端口替换模型、同名自定义领域，另以固定输入对照两条 Fast 终态和两条 Thinking 生成入口的已核验结果、工具、引用与失败状态。完整同机60槽和独立36槽结果到齐后，方可比较新默认的实测费用与质量。


### Synchronous model selection

`GenerateSkill.execute` 的显式端点来自宿主的 OPENAI_BASE_URL，`_invoke_with_reasoning` 也先用全局模型和端点创建 SDK 并选择提示（设计检查时 `agent/skills/generate/skill.py` 第305、834、841行）。`BaseSkill` 第151–165行允许注入 LLM。默认化审查须覆盖这个同步分支，除了在 bind_task_policy 判定实际 source 外，还应确保自定义模型的同步问题使用自己的原模型/提示。用同一主机预设分别注入自定义云端和同端口的其他模型，假客户端分别记录被调用次数及参数，检验只有原定客户端收到问题；原默认 Qwen 仍保留私有推理捕获能力。


### Selector probes

工作树首版选择器通过18种受支持环境、旧开关、显式策略、嵌入、端点及自定义领域的 CPU 对照。同端口的不同模型或没有 model_name 属性的模型保持原调用；但实际属性存在且值为 None 的客户端被绑定了本机短解码。区分未指定模型参数与实际未知模型，即可保住普通入口对宿主配置的继承。另在缓存预热后调用 personal_rag_enabled 32次，观察到因旧 comparison_profile_supported 再次构造 DomainProfile.general 共32次。缓存只读的通用基准提示即可继续逐次核对当前可变配置。[独立配置矩阵](/tmp/rag-fixed-bnh6j0ee/defender-selector-matrix.json)


## Shared generation differential

以冻结 K7 和完成共用流程后的工作树分别运行单进程 CPU 夹具，给业务计时固定读数，替换原生检索器和模型 I/O，调用真实公开 Fast 函数及 Thinking 技能的同步与异步函数。Fast 12种输入条件各走同步、异步、逐事件流式，36/36对的内容、来源、验证收据、请求费用、终态事件、时钟次数与准备/发布次数相同。含没有文档、证据装包后空、撤销、weak、conflict、已验证直算、空正文、耗尽生成限额和取消。Thinking 11种条件各走同步及异步，22/22对的 SkillResult、事件、工作流自有状态、实际判定次数及真实 GuardrailManager 后的已核验收据相同。含0分、部分未知、judge 异常、同步反思、私有流式草稿、勘误、失败及取消。成功使用一份本轮判定；judge 抛出异常时两条入口也都只调用一次。上述差分验证业务状态和接口，真实模型质量由正式答卷另计。[58组差分](/tmp/rag-fixed-bnh6j0ee/defender-lifecycle-diff.json)
