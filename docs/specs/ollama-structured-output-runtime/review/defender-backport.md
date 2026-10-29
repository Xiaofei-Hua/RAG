# Defender Review — Minimal Native-engine Backport

**Review date**: 2026-10-29
**Target**: REQ-005/006、design Minimal Backport Alternative、tasks Native-engine Backport、critic-backport.md；另核对原版 Fast development-protocol-v2。
**Method**: 独立阅读官方路由、parser、构建及 runner 源码后裁决 critic；只读检查现有实验文档，没有构建、测试、模型调用、业务代码或 HEAD 修改。

## Decision

没有实质工程范围阻断：Critical 0、High 0。F-03 Medium 的构建身份澄清已被接纳并写入 requirements.md:12 与 design.md:43，设计层面解除，实施证据尚待执行。可在正在进行的原版 Fast v2 完成后，进入隔离构建及上游 mock 红绿。P2 保持已审设计候选，暂不编码。

原版 0.24 的同 30 题 E3/E4 独立 120 条对照可以先运行，不依赖回移产物。它能区分整体引擎迁移与数值辅助方向，不能替尚未构建的回移组合取得最终质量资格。当前正式对照期间继续冻结代码与 HEAD，不编译、不跑测试。

## Finding Adjudication

| Finding | Severity | Decision | Evidence and resolution | Design revision |
|---|---|---|---|---|
| F-03 | Medium | accepted；设计澄清已落盘，实施未 closed | 官方 v0.24 StartRunner 通过 os.Executable 启动自身的 runner 子命令；新 go build 会重建同源 runner。不能声称保留原发行二进制。现设计明确完整 v0.24 源码、同版 GPU 库、仅生产路由源行修补，并承认新构建身份。 | requirements.md:12；design.md:43–45 |

### F-03 Reasoning

1. **Fact**：独立核对 [StartRunner](https://github.com/ollama/ollama/blob/v0.24.0/llm/server.go#L312)：os.Executable 取当前程序，组装 runner 参数后 exec.Command 启动。critic 的事实成立；“原生引擎源码相同”不能推出“可执行产物相同”。
2. **Reachability**：按本方案 go build 新服务后，其模型子进程就是新构建产物的 runner 路径，原文字的歧义在实际执行时会出现，不是设想的异常分支。
3. **Cost and impact**：影响实验归因、GPU 与性能结论，属于冷路径 Medium。修正构建身份表述并保留原计划的实际库/启动记录，成本小；无需增加另一套推理预检或全库校验门禁。
4. **Scope**：这是此次隔离回移的直接构建前提，在范围内。
5. **Resolution**：接受 design.md:43 的修订，保持 v0.24 原生引擎源码和同版库，承认 runner 重建。若必须迁入新版推理组件或模板则按原设计停止重议。构建成功本身不证明 GPU 路径可用；正式槽既有启动日志记录实际加载。最终质量仍在最终产物上验证。

## Mechanism and Benefit

独立核对官方 [#15901 diff](https://github.com/ollama/ollama/pull/15901/files) 与 [v0.24 ChatHandler](https://github.com/ollama/ollama/blob/v0.24.0/server/routes.go#L2332)：生产行为修正将 gemma4 专名判断替换成 builtinParser 非空且 HasThinkingSupport，并保留 req.Think 明确为 false 的条件。v0.24 已有该接口，[Qwen35Parser](https://github.com/ollama/ollama/blob/v0.24.0/model/parsers/qwen35.go#L40) 已返回 true，因此没有为了编译这条修复而迁入新版 parser/llama-server 的接口缺口。

旧路由在 qwen3.5、think=false、format 非空时先清除格式并等待不会发生的思考结束转换；回移直接让首次 completion 接收格式。原 Fast 的 format 为空时，该分支不改变其格式路径。此为源码层面的有限归因，不保证新构建后的生成逐字相同，也不保证 schema 合格就能事实正确。相比同时改运行时和多个业务提示，先复用原引擎路径验证已知根因，更便于解释质量变化。

官方 PR 自带 mockRunner 扩展覆盖 qwen3.5、qwen3-thinking 与 gemma4，并检查首次且唯一 completion 收到格式。按原方案先复现未修补红结果，再仅改路由后绿，保留 think=true/无 format 控制，是机制验证的合适范围；mock 不能替代原 162 的真实格式与全文事实验证。

## Build and Isolation Boundaries

[v0.24 go.mod](https://github.com/ollama/ollama/blob/v0.24.0/go.mod) 固定 Go 1.26.0；[开发文档](https://github.com/ollama/ollama/blob/v0.24.0/docs/development.md) 明确 CGO/C++ 和额外 GPU 库。现有 gcc/cmake 与新 Go 只能说明具备部分构建条件，不能预授 CUDA 成功。采用当前同版 GPU 库、明确搜索路径并在既有正式启动观测中确认实际加载，符合原设计；不得混入 0.31.2 库或用 CPU 成功冒充旧 GPU 组合。

固定工具与官方源树留在实验目录，临时上游测试位于 tests/integration/_ollama_runtime_build 并精确本机忽略，不覆盖系统安装、不改 RAG 依赖、不提交 vendor 源树。专用仅 lo 的 namespace、ollama 身份、只读模型和实验资产、NOPRUNE/NO_CLOUD、GPU 互斥以及先结束进程再删除 namespace/卸载挂载继续适用。没有必要为此新增业务端点或格式 parser。

“只改一处生产源逻辑”与“只存在一个二进制变量”应分别表述。新产物使用固定旧源码和修补后的构建组合；与旧发行版的差异还可能包含工具链/构建因素。当前验证足以回答该最终组合是否达到质量门槛，不足以把跨构建的全部时延或答案差异严格归因于一行代码。若未来需要更强因果分解，应另行提出实验，不能在本轮偷偷增加调用。

## Original-runtime Fast v2 Admission

独立深比较 development-protocol-v1.json 与 v2.json：全部 30 个完整 case、证据顺序、manual_required、pre_call_applicability、两轮 E3→E4/E4→E3、120 生成、4 个原 16-token 预热、完整 quality_gate 与 fresh_holdout 规则相同。只改 protocol_id、冻结时间、runtime 和运行时说明；不因旧引擎而放宽语言、版本、单位、工况、额外断言、引用或 E4 60/60 与逐题不退步要求。

因此准许独立原版对照，前提沿用原方案：先无推理卸载 0.31.2，模型负载互斥，保留原权重与应用代码，结果独立存档。v1 已观察失败仍须全文审阅，不能用 v2 替换、拼接或重标。原 case 名中的 holdout 是已暴露开发资料，不等于尚未创建的新 12 题留出。

## Qualification Limits

原应用 P1 提示、schema、4096/none、27 输入与 162 槽不变；回移后仍需格式 81/81、事实 78/78、全部 rationale 与逐槽不退步，失败/未知不得猜布尔或移出分母。QA、Fast、新留出及正式完整流程必须使用最终候选组合；原版 v2 只隔离算法方向。构建、冷启动和单次请求成本分开，当前没有成功保证，所有默认开关持续关闭。

无额外范围外 finding，也未新增泛化防御门禁。

## Implementation Review — 2026-10-29

独立只读复核 tests/integration/_ollama_runtime_build/ollama-0.24.0 和 data/eval/readiness-recovery-20261025/runtime-ollama024-backport 下的原下载archive、补丁、上游测试、构建日志、版本及启动记录。未编译、运行测试或调用模型。无新增 C/H/M/L finding；F-03 的实际构建身份与同版库边界已得到当前证据支持，可进入原计划的冻结真实实验准备，不能写成真实格式/事实已通过。

### Source and Mock Evidence

对下载archive中的 server/routes.go 与当前源文件直接差异检查，只有 routes.go:2498 的 forceImmediate 一行生产逻辑变化，与 applied-runtime.patch 一致。条件是 builtinParser 非空、支持 thinking、请求显式 think=false；紧接的 req.Format 判断及其余路由未改。保留原 TODO 注释不影响实际行为。原生推理组件未在该补丁中迁移。

上游 TestChatFormatWithThinkFalse 当前覆盖 gemma4、qwen3.5、qwen3-thinking，使用 mockRunner，要求唯一一次 CompletionRequest 的 Format 等于请求 schema。已全文读该测试：不是只检查最终模拟字符串为JSON，断言确实观察了格式参数是否传到首次 completion。与archive比较，测试改动为该方法及其注释，未新增或移除其他测试函数；邻接函数的分段差异仅来自后继注释。

format-red.log 先保留 gemma4通过、两个Qwen失败，均明确收到空Format；format-green.log 随单行修补后3个parser全部通过，已有 Think 相关流式/非流式/structured-output-restart 和 filter 回归也通过（server包0.078s）。因此已复现并修正这条路由传参机制；mock不能证明真实权重的JSON或rationale质量。

### Build and Startup Evidence

toolchain/go/VERSION 为 go1.26.0，符合源 go.mod。build-result.json 记录隔离 go build exit=0 和版本 ldflag 0.24.0-format-backport，产物仅进入实验release/bin。build-configuration.json 中 patched_production=false是红阶段准备记录，不能单独当最终状态；实际补丁、构建结果与健康版本共同说明当前候选身份。

health-before-inference.json 返回版本0.24.0-format-backport、models=[]。server-pid.json 记录仅lo namespace rag-contract-024fix-20261029、127端点、NOPRUNE/NO_CLOUD，以及release、原 /usr/local/lib/ollama、原models三处只读bind；旧0.31.2实验服务/namespace/挂载已撤销。只读进程核对显示55983为runuser包装，实际55984服务身份为ollama，未将包装进程的root误报为模型服务root身份。

server.log 实际监听版本正确，启动的是新二进制 runner --ollama-engine，并发现 RTX5070Ti、CUDA compute12.0、libdirs=ollama,cuda_v13。该记录支持复用当前0.24同版库/原生路径，但尚未记录候选真实模型载入或推理，不能声称GPU分层卸载或模型质量已验证。发现时available约3.8GiB也不证明正式资源已空闲；沿原计划在首槽前无推理卸载旧负载并记录互斥，不新增推理预检。

### Admission and Limits

接受主线直接在该最终候选上做E4/E5共同运行时的原12生成+6预热诊断，省去原发行版再跑一遍同诊断；此为表示候选的同轮比较，不能给回移路由授NLI或最终QA/Fast资格。冻结身份须明确新构建，不把旧0.24或0.31.2成功槽并入本轮。

原27×2×3 NLI仍需格式81/81、事实78/78、全部rationale与逐槽不退步，随后QA及最终Fast仍按原完整范围。真实首槽才记录实际模型/GPU加载，失败/未知不猜布尔、不换CPU数据冒作原GPU性能。默认保持关闭，P2继续未编码。当前裁决只确认实施及已执行mock/构建证据足以进入既定实测，不预授部署。

并行 critic 的独立实施意见同样未发现新 finding，并确认唯一生产源行、原样相邻测试函数、ollama服务身份与只读挂载。其继续保留首槽前互斥及实际GPU加载观测的判断与本报告一致。准许主线冻结HEAD后按原计划无推理卸载宿主驻留并执行backport NLI162；不新增预检或重复实验，真实质量待证。
