# Critic Review — Minimal Native-engine Backport

**Review date**: 2026-10-29
**Target**: REQ-005/006、design Minimal Backport Alternative、tasks Native-engine Backport；另只读核对numeric原版Fast v2协议。
**Mode**: 冷路径运行时实验设计，质量归因与现有隔离边界。没有编译、安装、测试、模型调用或代码/HEAD修改。

## Decision

- Critical: 0。
- High: 0。
- Medium: 1，F-03为runner/构建身份的欠定义，主Agent已接受下述替代。
- Low: 0。
- **没有反对最小回移方向的实质范围阻断。** 先保持原版Fast v2独立120的代码/HEAD冻结，结束后按澄清后的设计做隔离构建与上游mock红绿；不能把设计准入写成GPU、格式、事实或最终组合已通过。

P2先留作已审设计，暂不编码。当前优先固定旧推理路径再验证已知格式缺陷，可减少同时改变运行时与业务提示造成的归因混杂。

## F-03 — Native engine source is not the installed runner binary

- **id**: F-03（接续本runtime原F-01/02）。
- **severity**: Medium，critic §2 Medium(a)：冷路径构建身份/归因契约欠定义；不修改生产热路径，不构成新High故障。
- **label**: suggestion (blocking)。
- **location**: design Minimal Backport Alternative的“复用当前0.24原生runner”；官方v0.24.0 `llm/server.go::StartRunner` 与CGO构建路径。
- **symptom**: 原文字容易读成只换server路由而继续执行已安装的原runner二进制。官方StartRunner实际通过os.Executable启动当前二进制的runner子命令；go build会重建包含CGO的同源runner，不能字面保持原发行binary。
- **impact**: 若将新编产物当作原发行二进制，会把编译工具链/构建与单行格式修复混为一个已证明的因素，并可能忽略未加载同版GPU库的CPU路径。影响实验解释及资源/性能比较，不要求升级生产或增加模型预检。
- **root_cause**: 将“原生推理引擎源码/路径不变”与“runner可执行产物不变”混为一谈。
- **recommendation**: 明确保持完整v0.24源码及原生引擎路径，仅改forceImmediate生产源行，使用同版GPU动态库；go build重建runner，产物是隔离回移构建，不是原发行binary。保存原设计已有源码、diff、构建与实际加载记录；若必须换新引擎、库版本或模板，停在新设计阶段。最终NLI/QA/Fast仍对最终构建组合验证。
- **verification**: 静态复读StartRunner与库发现代码；之后按原计划做上游mock红绿、构建日志及原正式首槽的实际runner/GPU加载记录。CPU-only构建成功不能算满足旧GPU组合，无需为此新增真实模型预检或另设哈希门禁。
- **status**: accepted-by-defender；主Agent已接受，独立defender逐项裁决接受；critic已复读REQ-005及design最终文字，设计欠定义已解除。构建/实际加载/最终质量尚未实施，不提前声称实施closed。

## Source and Mechanism Review

`praise (non-blocking)`：官方 [#15901差异](https://github.com/ollama/ollama/pull/15901/files) 的生产逻辑只将gemma4专名条件改成非空builtinParser且HasThinkingSupport，并保留req.Think显式false。v0.24.0的 [ChatHandler](https://github.com/ollama/ollama/blob/v0.24.0/server/routes.go#L2332) 已有相同结构，[Qwen35Parser](https://github.com/ollama/ollama/blob/v0.24.0/model/parsers/qwen35.go#L40) 也已返回HasThinkingSupport=true，不需要迁入新版llama-server实现。

原format不为空、think=false时，旧代码会把格式置空并等待一个不会发生的思考到正文转换；该行回移可让约束传给首次completion。Format=nil时，该条件不会改变Fast普通生成请求的格式路径。这是源码层面的适用边界，不保证重新构建后的数值行为或最终生成质量逐字相同。

上游同一PR包含mockRunner回归，扩展gemma4、qwen3.5、qwen3-thinking并检查首次且唯一completion收到format。按本方案先在未改源码上红、只改路由后绿，再保留think=true/无format/gemma4控制，是直接验证该机制的最小证据。mock不证明实际引擎会产出合格JSON，原真实162仍必需。

## Build, Scope and Attribution

[v0.24开发文档](https://github.com/ollama/ollama/blob/v0.24.0/docs/development.md) 与 [go.mod](https://github.com/ollama/ollama/blob/v0.24.0/go.mod) 支持固定Go1.26.0及CGO/C++隔离构建。工具下载、源树与测试位于实验目录，测试源码在tests/integration子树并精确本机忽略，系统安装及RAG依赖不改；不需把上游源码树作为业务交付。

[StartRunner](https://github.com/ollama/ollama/blob/v0.24.0/llm/server.go#L312) 解释了F-03的实际构建边界。[GGML库加载](https://github.com/ollama/ollama/blob/v0.24.0/ml/backend/ggml/ggml/src/ggml.go#L50) 可使用明确的OLLAMA_LIBRARY_PATH，同版库不应与0.31.2混入；该加载器还限制可接受路径。Linux [CMake配置](https://github.com/ollama/ollama/blob/v0.24.0/CMakeLists.txt#L99) 仅在发现CUDA编译器时构建CUDA backend。因此现有gcc/cmake和新Go不能独自证明GPU后端具备；复用已安装同版GPU库是本设计的实际前提，失败时沿原规则停下，不能静默以CPU耗时替代。

本方案保留原应用P1提示、schema、权重、模型参数、claim/context，P0/P1在同一回移运行时只差single契约。它能验证“该最终组合是否合格”，不能把与旧已安装binary的全部差异科学归于一个源码条件；编译产物和运行时变更必须如实标注。原0.24失败与0.31.2失败分别保留，不能拼接好槽。若确需更强的编译因素归因，应先提出新的最小实验，而非在本轮悄悄添加模型调用。

原隔离netns仅lo、ollama身份、只读模型及同版资产、NOPRUNE/NO_CLOUD、GPU互斥、先结束进程再删namespace/卸载挂载均继续适用。构建用新进程也不应与正式GPU实验/计时并行；当前原版v2运行期间已明确不编译、不跑测试、不改HEAD。回移无需更改应用端点、模板、默认开关或系统服务。

## Original-runtime Fast v2 Admission

已只读深比较numeric `development-protocol-v2.json` 与v1：全部30完整case对象、pre_call_applicability、E3/E4与E4/E3顺序、120生成、4原16token预热及完整quality_gate完全一致；仅protocol_id、冻结时间、runtime与运行时说明变化。没有借回到旧引擎放宽遗漏、语言、版本/单位/工况、额外事实、引用或60/60不退步要求。

**可先执行原已部署0.24的独立120，不需等待回移构建。** 开始前无推理卸载0.31.2并确认GPU互斥，保持业务代码、HEAD与模型权重不变；原系统服务可用于此已授权对照，数据单独保存。v2只识别旧引擎上的数值辅助方向，不能自动赋予尚未构建的回移运行时QA、留出或部署资格。新版v1失败继续全文审阅，不以运行中v2替代。

## Remaining Qualification

设计阶段未见新C/H阻断，F-03澄清后可在v2结束后进入构建验证。真实162格式81/81、覆盖、78事实与所有理由及逐槽不退步都不变；失败不从字符串猜bool、不移出分母。最终QA/Fast、新留出与正式完整流程仍使用最终候选组合，默认持续OFF；P2只在后续证据支持重新选择该路径时实施。
