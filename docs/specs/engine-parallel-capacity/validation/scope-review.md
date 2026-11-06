# Engine Parallel Scope Review

结论：可进入隔离的0.40.15单槽/双槽小试验；必须新增同版本单槽基线，不能拿0.24历史耗时直接当并发收益分母。最小为两个已暴露请求、两臂、两轮，共8个真实应用API；无需重跑0.31.2故障矩阵。本报告没有启动服务、模型或测试。

## Evidence and runtime boundary

- `docs/specs/mixed-load-diagnosis/results.md:8–18`：Fast独立21.419s→混合81.085s，正文相同；Deep四槽均180秒block/有效TTFT=None。r1 Fast有一次60秒重试，r2单请求等待约59.6秒；不是两轮都重试，也不是精确服务端排队测量。
- 本地0.24源码 `tests/integration/_ollama_runtime_build/ollama-0.24.0/server/sched.go:419–423` 对qwen35强制parallel=1；只设环境为2不会得到真实双槽，不应为此删除旧版架构保护。
- 已联网核实 [v0.40.15官方release](https://github.com/ollama/ollama/releases/tag/v0.40.15)：2026-11-03发布，声明 recurrent/vision GGUF 支持同时处理多个请求；这只是候选能力依据。
- [v0.40.15 sched.go:539–546](https://github.com/ollama/ollama/blob/v0.40.15/server/sched.go#L539) 读取NumParallel，除embedding外不再有该qwen35强制单槽；[llama_server.go:395–410](https://github.com/ollama/ollama/blob/v0.40.15/llm/llama_server.go#L395) 将总context设为num_ctx×parallel、普通模型槽数设为parallel，1009行创建同容量sem。
- `inference-engine-isolation/results.md:8–22` 已证明0.24 A与0.31.2 B都未完整恢复三类故障；B还出现4096窗口length终态，不能冒称成功加速。这不否定新版并发能力，也不允许预设0.40.15能修复生成质量。
- 新版可能改变后端数值、采样、模板与停止行为，故N1=0.40.15/1槽既是并发直接基线，也是本配置的新引擎行为观测。旧A/B只作历史解释，不并入新配对统计；无需先建立另一套全系统资格矩阵才能诊断。
- 下载目录 `runtime-ollama-v0.40.15/prepared.json` 记录release已解压、service_started=false；未将“已准备”当本机能力实测。

## Minimal attributable experiment

1. 固定同一0.40.15发行目录、现有qwen3.5:9b权重/模型配置、原17语料和原两题完整义务；CONTROL保持true，其余未合格实验均OFF，尤其single-contract/none/compat均不随另一个K0/K1结果临时改变。
2. N1只设 `OLLAMA_NUM_PARALLEL=1`，N2只改为2；两臂应用并发均2，regime均mixed，Deep先发、Fast在原固定30秒后发。应用concurrency与模型执行槽数是两个独立参数。
3. 顺序 `(N1,N2)/(N2,N1)`，四场各两API=8槽；每场新的应用进程/存储/cache，原16token非题目预热每场一次并单列成本。服务只运行当前臂，每次实际重载并核对runner槽数，不能对已加载模型仅改环境后假定生效。
4. 所有请求保持原180秒工作预算、60秒provider timeout/retry1、240秒client边界、原取消与检查后发布；保留全部计划槽、重试/取消/503/length/None。固定轮次结束，不为“更好看”补跑。
5. 新版N1/N2都用同样预热、驻留、KV类型/flash策略及采样配置；记录实际选中的runner参数。若自动内存策略改变batch等，应称“该parallel配置的整体效应”，不声称只隔离某个kernel。
6. 8槽仅回答本负载下双槽是否减少Fast等待以及成本/终态是否改变；不需要额外isolated格子才能做这一个因果比较。旧21秒不可充当新版无竞争耗时，新版单槽mixed也不代表它的独立服务时间。

## 16 GB and context boundary

- 明确 `OLLAMA_CONTEXT_LENGTH=4096`，原预热num_ctx也4096；两臂每请求都保留4096。按官方实现，N2总context分配为8192，但每槽仍4096；不能将每槽降到2048保总量或同时升到8192。
- 权重通常共享，并非把旧8,649,499,264字节整体乘二；KV/recurrent状态与执行buffer会增加，旧单槽显存数值不足以保证16GB双槽能全GPU。[官方并发内存说明](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests)。
- 等当前K0/K1完成并释放其占用后才准备独占试验。只启一个隔离Ollama服务、同一GPU、同一模型，`OLLAMA_MAX_LOADED_MODELS=1`；不在主服务或其它任务旁增开副本。
- 预热后核每请求context、实际1/2槽和全部模型层GPU驻留，记录空闲/驻留显存及`api/ps`和runner日志；不沿用旧8649499264字节或33/33层常量。若N2部分CPU/OOM/自动缩context，则这次不能称纯全GPU并发比较；保留“当前资源不适用”，不暗改量化/窗口强行凑通。
- [新版OpenAI源码:111–131、751–752](https://github.com/ollama/ollama/blob/v0.40.15/openai/openai.go#L111) 仍是max_tokens→num_predict；保持现行max_completion_tokens字段不能被描述成已生效4096生成cap。真实窗口/终态要观测，不为并发顺手开启compat。

## Existing entry and minimum adaptation

- `tests/integration/run_mixed_load_probe.py:39–87` 已有按题mode、Deep→30秒Fast、实际到达收据；144–175行已有真实API捕获与有效正文None规则，可直接复用这些部分。
- 不能原封不动运行：134–141行硬绑旧驻留字节，190行硬绑0.24版本；需要冷路径参数化期望runtime/ctx/实际parallel与全GPU状态。沿用 `--protocol <新冻结协议> --output <新独立目录>`，不要改已有v1协议或放宽业务成功判定。
- 服务启动/重启及NUM_PARALLEL不由当前runner管理；外层只管理自己创建的隔离服务，运行一场后回收再换槽数。原入口11434地址写死，可复用既有独立网络namespace内11434，不需修改生产endpoint或系统服务。
- 主指标逐轮Fast有效检查后正文时间及两请求完整终态，另列Deep可用性、场景总时长、全部物理模型调用/重试与实际资源。只有两重复，不报业务P95承诺；少调用因提前失败不能算降成本，取消Deep换来的Fast加速也不能算收益。
- `agent/guardrails/grounding_guardrail.py:234–251` 每个Deep可同时发两条NLI；双槽可能仍被同一Deep占满，没有Fast预留或抢占保证。即使无收益也能直接给出本策略no-go，不必增加应用队列改造才能完成诊断。
- 比较原完整事实/条件/来源与发布契约；共享Deep失败保持共享，不归因并发，也不要求先把全QA修成完美。只有新实质回退或靠丢工作获得的表面收益否定该策略；可观测等待收益不自动授予新版默认资格。

报告范围止于上述实施建议；未改HEAD、源码、工具、协议或任何已跟踪文件，当前K0/K1串行实验不受影响。
