# Backend Defender Report — phm-thinking-context

**Review date**: 2026-09-14  
**Review target**: `backend-design.md`、归档0.24/0.34源码和registry、现有运行器及组件启动配置。先独立检查方案，再核对 critic 通知的内存计数路径；独立初稿落盘后读取正式 `backend-critic.md` 并裁决。仅静态读取及小文件SHA核对，未运行测试、模型、tokenizer、服务、下载或构建，仅写本文件。

## Design Admission

同权重公开拉取、隔离后端和30案固定对照具备可执行路径。初审发现0.34的ps比例不能独立证明GPU驻留；当前 `backend-design.md:14` 已补实际加载证据门禁，`:15` 已限定输出预算只从本后端P7派生。独立读回确认后，剩余 C/H 设计阻断为0，允许按修订准备和红→绿实现。F-03仍等待实施验证和实际准备证明，不标closed；新后端正式计分须先通过该门禁。

## Independent Evidence

1. 已只读重算 `research/sources-backend.json` 所列6份源码SHA及字节数，全部匹配；`source-llama-server.json` 单列的 `v0.34.0-llm-llama_server.go` SHA也匹配。registry原文SHA为 `6488c96fa5faab64bb65cbd30d4289e20e6130ef535a93ef9a49f42eda893ea7`，唯一模型层为 `dec52a44569a2a25341c4e4d3fee25846eed4f6f0b936278e3a3c900bb99d37c`、6594462816字节，与设计一致。正式来源总清单应一并纳入该关键llama_server源码。
2. 旧 `optimization-v2/sampler-sources/actual-qwen-runner.log` 的15条启动记录指向同一内容寻址blob和 `--ollama-engine`；旧归档 `runner-ollamarunner-runner.go:897–904` 的NewSampler确实未传三种penalty。本次没有读取或重算受保护旧blob；这是旧runner路径标识与公开registry模型层的对应证据。新公开下载仍须完整重算权重文件SHA/长度，并绑定实际新runner路径。模型层相同不要求衍生alias的整份manifest digest相同。
3. 0.34 `llm-server.go:106–119` 将GGML交给llama-server；`llm-llama_server.go:1563–1579` 的completion请求与 `:2162–2178` 的chat请求均包含repeat/frequency/presence和seed。`:3–6` 同时表明仍存在Go renderer/parser和llama-server模板两条路径。源码支持本轮动机，但不能替代本机二进制、实际子进程和有效路径证据，也不证明旧质量失败由penalty遗漏造成。
4. `focused_eval.py:389–426` 支持显式base_url，并在请求前核对profile、policy、schema、selection、tokenizer和case SHA；`backend.py:55–58` 禁用环境代理与自动重定向。无需新运行器即可把同一P5/P7语料发给自有11435，保持旧11434不变。创建alias和pull也必须显式指向11435及自有模型目录，不能依赖CLI默认端口或历史PID文件。

## F-03 — Accepted Resident Memory Revision

**Severity**: High，证据有效性边界；未改线上热路径，但会影响“同资源后端比较”的真实性。

1. **Fact**: 0.34 `llm-llama_server.go:2674–2675` 在完整层offload时令total=vram；`:2679–2683` 在没有buffer统计时直接令total=vram=模型文件大小。`Load:1063–1070` 对缺少GPU统计仅告警。现有 `focused_eval.py:143–145` 只检查实配窗口及ps的size_vram/size≥.98，不能识别该fallback。
2. **Trigger**: 新runner日志解析失配或未产出buffer统计，但模型文件可读取、ps身份/窗口正确，比例即为100%，旧门禁可继续生成。单卡总显存采样能证明余量，无法把这些分配归属到该模型或证明模型层全在GPU。
3. **Cost**: 有界首案前预热审计即可，无需改上游内存实现。保存当前自有llama-server的PID/start_ticks/argv和加载日志，核验完整N/N层offload、model/KV/compute的实际设备buffer、65536上下文及f16 KV；缺失、矛盾或文件大小fallback则unknown停止该组。
4. **Scope**: 本轮明确要求≥98%GPU驻留和同资源对照，问题在范围内。实际CPU辅助buffer并不自动代表模型层offload失败，应保留分类而非要求CPU字节为0。
5. **Alternative**: 接受以实际加载事实为主、ps与整卡显存为辅的替代证明。预热与正式首案必须是同一runner加载周期；发生重载或身份改变时重验。仅把ps阈值调高、只看启动参数或最终截图均不等价。设计修订与后续密封负控、实际加载记录完成前，不把此问题标closed。

## Pairing, Isolation and Transfer

新30案为seed1101×3长度×5题型×2开关，对应5个基础场景。每个开关只与旧后端相同15案配对；不能拿30案与旧90案总率直接比较。保留case字节、P5/P7请求字段和输出/时间预算，不要求不同后端收到相同seed后产生同一随机序列。模板、解析器、默认值、内核及缓存处理一起变化，所能支持的是后端栈的观察，不是penalty的独立因果效果。null、未执行和中断保留冻结分母。

保持自有loopback端口、模型目录、白名单环境和当前boot/进程身份；公开pull前验证磁盘/端口，完整下载和静态校验结束后再计分，不能与Phase A或其他推理并发。阶段结束只清理当前已核验资源，系统11434与旧数据保持原样。二进制SHA和源码版本归档不等于可重现构建证明。

如扩展P7输出，应冻结“同一后端P7仅num_predict=8192”的新条件；P4与P12不能直接充当该条件，前者采样/提示不同，后者继承P11的引用和阶段指导。presence=0也需独立profile、完整请求差异断言及固定15案计划，不能根据首轮表现临时改字段或挑题。新增条件仍是暴露探索。

若选择0.34候选，选择记录须冻结模型层、binary/实际runner、模板/解析器、profile和完整暴露种子；新原生45案的≥41严格且工具18/18门槛、实际PHM新9案/27事实及共享RAG证明都必须在该后端重新验证。已经看过结果的另一候选留出不能继续称未暴露；任何部署提示变化还需真实发送证据。旧后端PHM通过不能替新候选背书。

## Final Adjudication

| Finding | Severity | Decision | Revision and remaining evidence |
|---|---|---|---|
| F-03 | High | accepted | `backend-design.md:14` 改用当前runner身份和本次N/N、buffer、ctx/KV日志，ps与整卡采样作为辅证；已列缺日志/fallback、partial、旧身份及ctx/KV错配的永久负控。设计缺口已解决，等待冷路径红绿、真实加载证据和commit/tracking。 |

以上五步核验支持正式critic的F-03；不是仅因另一reviewer提出便接受。实现时“重载前核验”也须覆盖同一工具案的不同生成之间发生runner重启，不能因案号未变继续使用旧PID或旧日志证明。日志必须与本次自有加载身份绑定；有正常CPU辅助buffer时按类别如实记录，不要求所有CPU内存为0，也不把N/N改写成全部物理分配100%在GPU。

当前设计可以进入后续实现及准备，不必更改系统daemon或向用户重复确认已有授权。本报告不提前评价0.34的实际容量、协议互通或质量；30案探索、候选新原生45案、实际PHM与共享RAG验证仍分别完成。未新增其他finding或范围外待转单项。
