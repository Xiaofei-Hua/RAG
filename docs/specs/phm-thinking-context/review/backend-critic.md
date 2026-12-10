# Critic Report — Backend Comparison

**Review target**: `docs/specs/phm-thinking-context/backend-design.md` v1，REQ-002/003/006的隔离后端探索。
**Review mode**: 独立冷路径实验设计审查，重点为权重身份、资源证据语义和结论归因；不修改生产Ollama或业务代码。
**Review date**: 2026-09-14。
**Method**: 只读核对设计、归档官方版本源码、registry manifest、旧model-show/journal与现有runner门禁；仅计算小型源文件SHA，没有下载模型、访问受保护的模型目录、运行测试/GPU/服务或查看运行中Phase A的质量结果。只写本文件。

## Summary

- Critical: 0。
- High: 1项，新后端GPU驻留指标的证明缺口，设计修订已采纳。
- **Admission**: 最新设计剩余C/H阻断为0，可进入评测专用门禁的红→绿实现与离线准备；正式新后端测量前必须完成F-03的实际加载证明和测试。无需修改生产代码或系统daemon。设计准入与新后端实际可装载、工具协议和质量通过是不同结论。

## Findings

### F-03 — The new backend can report 100% GPU from an estimate

- **id**: F-03；沿用本feature连续编号，F-01/F-02见主critic报告。
- **severity**: High；按critic模板§2(a)，在换后端后的资源缺测边界，既有判据可能把无法核验的驻留当作已验证。这里只影响冷路径实验准入和报告，不属于生产热路径Critical失效。
- **location**: `backend-design.md:14`；归档 `data/phm_system_eval/thinking-context-v1/research/v0.34.0-llm-llama_server.go:2646–2683`；现有 `scripts/model_capacity/focused_eval.py:resident_verified`。涉及AGENTS§0.3、§7的unknown和有效测量契约。
- **symptom**: 0.34的`MemorySize`在完整model-layer offload时将total设为vram；当`memTotal == 0`且模型文件存在时，fallback直接把文件大小同时赋给total和vram。因此即使真实buffer账目缺失，`size_vram/size`仍可能为1，原`>=98%`检查通过。仅检查整卡有768MiB空余也不能补证这些字节实际位于GPU。
- **impact**: 可能把缺失真实placement证据的请求纳入“GPU驻留达标”的质量/容量或延迟比较；该比例跨0.24/0.34也不再具有相同的物理字节含义。现有模型digest与context检查仍有用，但不能单独解决这个语义变化。
- **root_cause**: 新后端返回值包含规范化和估算路径，设计把同名API字段误当作跨版本等价的独立资源证明。
- **recommendation**: 在新自有runner预热后、首案前归档实际llama-server加载日志并核对模型路径/身份、offloaded N/N、GPU与CPU的model/KV/compute buffers及实际65536 context；确认真实加载记录可解析而非MemorySize文件大小fallback。缺失或不能归属则unknown并停止该组；重新加载或子进程身份变化后重新取证。保留API比例和整卡采样作为辅证，报告将“完整模型层offload”与“所有物理分配的98%”分开，不将正常CPU辅助buffer硬称为0。
- **verification**: 首次正式GPU案前的独立准备记录应关联拥有的runner身份与原始日志SHA，并明确实际层数、context及buffer账目。若用冷路径验证函数，永久负控应让“API返回size==size_vram但加载日志缺失/fallback”不能通过；完整真实日志正控通过，错误PID/模型或不足层数拒绝。该核验可以复用已有启动工具，不要求改生产代码；本reviewer未运行这些验证。
- **status**: open；已向主Agent及独立defender发送具体源码证据和最小替代，主Agent已采纳设计修订；门禁实现、测试、实际准备证明与commit/tracking未闭环，不标closed。

## Source and Weight Reconciliation

**praise (non-blocking)**: 已归档registry manifest的SHA确为`6488c96fa5faab64bb65cbd30d4289e20e6130ef535a93ef9a49f42eda893ea7`；唯一model层为`dec52a44569a2a25341c4e4d3fee25846eed4f6f0b936278e3a3c900bb99d37c`、6,594,462,816字节，与旧model-show的FROM及实际journal runner路径一致。它支持“同一内容寻址权重层”的下载目标，不要求读取受保护的系统目录。

该判断仍以已归档旧运行路径和registry引用为依据，本reviewer没有重新计算受保护旧权重文件的全量SHA。下载到自有目录后必须核验新blob真实字节SHA和大小；tag相同、模型名称相同、参数量相同均不能代替此步骤。配置层、alias digest、模板/renderer/parser、后端和库版本可以不同，不能把“同一模型层”扩写为完整模型manifest或执行系统完全相同。

`sources-backend.json`列出的6份源文件SHA及大小均独立匹配。0.34 `llm/server.go:106–119`明确GGML采用llama-server；`llama_server.go:1574–1577`和`:2173–2176`在两种请求路径传递repeat/frequency/presence。旧0.24的NewSampler没有这些参数，证据支持提出新的后端栈实验，但不单凭源码断言本机新二进制已走到该路径或这些参数已经提高质量。

非阻断归档项：关键`v0.34.0-llm-llama_server.go`当前尚未列入`sources-backend.json`；本次独立计算SHA为`bae8450e77202e810760ad331004ebe244747f5fb98b4f07f4c6c0d6efcc971c`、86,070字节。应在实验冻结清单中补固定官方URL、版本与该SHA，连同实际二进制/子runner路径和原始日志保存。源码SHA和二进制SHA不是可重现构建证明。

## Defaults, Pairing and Causal Boundary

- 两个新15案条件只能与旧后端相同seed=1101、相同三长度和五题型的对应15案比较，不与旧45案全组成功率直接相比。case字节、policy、tools、显式请求options/seed、Thinking与预算逐项冻结；两边输出均按原grader，旧失败保留。
- 旧alias显式num_ctx/T/top_p/top_k/presence与设计一致；新请求仍由P5/P7覆盖。未显式请求的repeat_penalty、repeat_last_n、frequency、min_p、stop等默认值以及renderer/parser、缓存/attention内核应记录可得来源；不可得就标未知。旧后端未接入与新后端传入同名参数的区别本来就是后端栈因子之一。
- “后端栈变化”表述恰当：不能将变化只归因presence，不保证同seed位级相同，也不假定模板或native/OpenAI工具协议未变。若随后只改presence=0，其他默认值、模型/二进制与提示保持，先冻结完整15案及新profile；该探索最多支持此配置中的有界比较，不能证明以前所有失败的根因。
- P7增8192输出继续单列预算组，保留全案180秒、最多六次和null超时边界；增时长需另冻协议。不能因新后端速度较慢就删除未完成案，也不能仅比较幸存的工具成功请求耗时。

## Preparation, Ownership and Transfer

当前设计将下载安排在Phase A完整结束和原模型卸载后，正式测量与下载/构建/重测试分开，边界合理。启动前核对11435空闲和自有模型目录，所有pull/create/show/run/cleanup请求必须显式指向该服务；同名alias不能导致命令回落默认11434。旧缓存只复用自有内容，不覆盖旧标签或停止系统服务。

记录本次新的boot/PID/start_ticks/argv/cwd、二进制身份和环境白名单，不能沿用上一轮已退出进程的owner文件。空驻留、模型层校验、实际llama-server引擎、F-03资源证明及预热应先于首个计分请求；下载或启动失败保留为准备失败，不计模型0分。仅在最后身份复核仍匹配时卸载/停止拥有对象；若出现外来驻留，停止测量并保持其资源不被清理。

原生30案属于探索，不改变既定提示/背景消融或留出分母。选择新后端后必须同时冻结backend/model/profile/模板/解析器和暴露seed，再使用未暴露的45案及独立真实PHM验收。真实RAG共享预热、当前实例/路由、private证据、OpenCode reasoning续轮和RAG HTTP入口均需在所选后端重验；旧PHM成绩或旧PID证明不能移植。新后端只在孤立模型环境跑通，也不能推出共享16GB容量或系统建议。

**Final design position**: 实验方向与同权重身份依据成立；补齐F-03的实际加载证据门禁后，可以用已有API和自有服务执行，不需要改业务代码。本次审查不保证新后端一定改进，不要求改写任何既有原始结果。

## Revised Design Admission

已独立读回修订的Frozen Protocol第4点：现在明确API比例只作辅证，在正式预热后、首案前、每案/重载前核当前自有子进程与本次加载日志，要求N/N模型层、GPU/CPU buffer、65536单序列与f16实证；缺失、fallback、部分offload或旧身份/日志均null停组。设计还明确评测专用门禁的单元红绿及密封E2E，包括“ps100%但缺buffer”的反例，保留0.24路径。此方案直接闭合F-03的设计缺口，**允许进入有界实现，剩余C/H设计阻断为0**；没有提前认定门禁已实现或真实加载已通过。

另读回单列 `research/source-llama-server.json`：固定官方URL与本reviewer计算的`bae8450e…971c`完全一致，因此关键文件已有独立来源回执；总清单汇总只是非阻断归档对齐。第5点同时明确增8192应从新后端P7仅改num_predict派生，不能直接套用policy/采样不同的P4/P12，单因素边界成立。后续实际证据仍按上述条件审查。
