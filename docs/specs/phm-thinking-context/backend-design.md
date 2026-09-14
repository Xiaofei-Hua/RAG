# Backend Comparison v1

## Evidence and Purpose

对应 REQ-002/003/006。官方 Ollama 0.34.0 `llm/server.go` 明确 GGML 使用 upstream llama-server；`llm/llama_server.go` 将 presence/repeat/frequency 参数传给该进程。当前0.24.0 Qwen Go runner 未接入这些参数。因此在保留既定提示/背景消融之外，增加同权重后端对照，避免只在未执行参数的引擎中重复调参。

官方 registry 当前 qwen3.5:9b 的模型层为 `sha256:dec52a44569a2a25341c4e4d3fee25846eed4f6f0b936278e3a3c900bb99d37c`、6594462816字节，与本地旧模型实际 runner 的权重SHA相同。归档的registry manifest SHA为 `6488c96fa5faab64bb65cbd30d4289e20e6130ef535a93ef9a49f42eda893ea7`。这一证据允许在自有模型目录公开拉取相同权重，不访问受保护的系统模型目录。

## Frozen Protocol

1. Phase A 完成并确认原模型卸载后，在原已拥有的0.34.0二进制启动新的 loopback11435 服务。系统11434保持原样；记录二进制SHA、版本、PID/start_ticks/argv/cwd/boot及环境白名单。继承原自有模型目录中的Gemma缓存，新增Qwen权重，不覆盖旧模型标签；新自有别名可与系统原生别名同名但只写11435。
2. 拉取前检查空闲磁盘和端口；正式推理不与模型下载、构建或重测试并行。公开下载必须完整校验上述权重层SHA和文件大小；若官方标签变化导致层不匹配则停下，不将其他权重当同模型。创建alias的显式参数与旧show匹配：num_ctx65536、T1、top_p.95、top_k20、presence1.5；实际请求仍由profile覆盖。
3. 使用 P5/P7 同题 seed1101、三长度、五类题，各15案，共30案。同本轮旧后端的对应15案配对；原case字节、请求参数、Thinking、总窗口、每次4096输出、全案180秒均相同。不同后端默认值/模板/解析器/内核可能同时变化，结论是“后端栈变化”的观测，不能只归因惩罚参数。
4. 保留官方backend日志、每案raw/usage、GPU采样。新0.34的MemorySize在全部层offload时归一total=vram，缺buffer解析时甚至用模型文件大小代替二者，所以 /api/ps 的98%比例只作辅证，不能证明物理驻留。新增冷路径后端证据门禁：在正式运行的预热后、首案前及每案/重载前核验当前自有llama-server子进程身份和对应本次加载日志，必须取得全部N/N层offload、GPU/CPU model/KV/compute buffer记录、65536单序列配置与f16 KV实证；日志缺失/估算fallback/部分offload/身份变化均score=null并停止，不能沿用旧加载日志。配置环境和ps只是辅证，全卡采样仍要求至少768MiB余量。不静默CPU offload后比较延迟。门禁须先单元红绿及密封E2E：缺buffer但ps100%、部分层offload、旧PID/日志、错误ctx/KV均拒绝；完整真实格式日志为正控。旧0.24路径不变。
5. 如新的P7仍有输出耗尽，可从该后端P7派生仅num_predict改8192的新诊断profile，先红绿再冻结；不能直接套用会改变policy或采样的P4/P12，单列条件；如新的P7明显改善，可在同后端冻结“只将presence_penalty设0”的诊断profile，三长度×五类题15案。该新增profile需先永久红绿测试和协议冻结，不能用只改参数的临时monkeypatch。所有测试都属于探索，不能变成留出。

## Interpretation and Transfer

新的后端比较不会抹除 Phase A 或既定 Phase B；样本按后端分组。若选择新后端为候选，选择记录必须同时冻结binary、模型层、实际模板/解析器配置、profile及所有暴露种子。原生新45案和实际 PHM 测试必须使用被选择的后端重新验证，不能沿用旧后端的共享证明或旧PHM结果。

本设计使用已有部署工具/API与focused_eval，并补充评测专用后端证据门禁；不修改生产服务，不要求升级系统Ollama。停止新服务前重新核验完整进程身份与空驻留；保留下载和原始失败证据。改变后端可能造成协议/容量回归，因此保留原0.24.0回滚路径。本阶段不预判新后端一定提升准确率。

## Download Recovery

首个自有下载服务未继承终端代理，下载较慢。为保证正式推理期间没有并行下载，先核验pull控制器完整身份后显式SIGINT，工具确认exit130；再核验自有daemon身份及空驻留后SIGTERM，确认停止，保留分片与全部旧日志。该操作证据为 `backend-v034/stopped-for-phase-b.json`，不将超时或旧owner文件当作已停止证明。

后续只在正式推理完成并确认空驻留后恢复下载。终端有效的 `https_proxy` 不含嵌入凭据、query或fragment；通过该代理只读取得公开registry清单，HTTP200、SHA及目标权重层与原下载完全一致，证据为 `backend-v034/proxy-preflight.json`。按 [Ollama FAQ](https://docs.ollama.com/faq#how-do-i-use-ollama-behind-a-proxy) 将其规范化为自有下载进程的 `HTTPS_PROXY`，不继承 `HTTP_PROXY`，保留loopback排除；不输出代理值，也不改变系统服务环境。网络预检只证明该路由可用，不提前声称完整下载速度改善。

下载服务使用新的owner/日志目录，不覆盖已停止的首次尝试；完成后仍校验6594462816字节及完整权重SHA。正式0.34推理前停止代理下载daemon，再按原推理白名单启动干净自有daemon，重新捕获实际身份和加载日志；下载网络配置不混入推理条件。
