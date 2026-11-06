# Defender — Runtime Headroom Followup

独立审阅design末节、原T三槽、本地Ollama0.24转换/生成代码及最新sampling修订。新增 findings 0，可在S之后按既定条件冻结三次H。H是8k原生入口的绝对质量探针，不是生产切换、同期性能对照或默认资格。未运行模型、测试或编译。

## Evidence and Controls

独立重组T2确有6823个非空纯reasoning事件、无content/tool事件。`runner/ollamarunner/runner.go:784–851` 每次采样一个token，未完整Unicode/停止前缀会累积，flush仅发送聚合一次；`openai/openai.go:325–329` 的非混合响应不再拆分。该路径支持生成token数量超过4096的下界判断，不是精确usage。T1/T3没有足够计数证明越窗，不能将全部旧失败归因为上下文。

`openai/openai.go:103,584–609` 只接受max_tokens映射num_predict；原max_completion_tokens字段不是4096硬输出上限。penalty仅非nil时覆盖模型值，top_p缺省则设1。最新设计已纠正初稿的显式penalty0：native仅设置temperature0、top_p1、num_ctx8192、num_predict=-1，其余继承同一模型参数，避免另改presence/top_k因子。

`llm/server.go:1620–1622` 对num_predict=-1使用10×ctx派生上限，因此H不是保持同一个硬输出token上限的纯窗口消融；设计已限定绝对质量观察，可如实保留这一解释边界，不必再扩臂。nativeusage用于报告prompt_eval_count、eval_count及与8192的关系；缺项None，不从字符数推token，也不因finish=stop自动认定整答有效。

`server/routes.go:2439–2452` 的debug-render分支在调用模型前返回；比较两入口渲染文本/think前缀是本次已知兼容差异的直接核对，不是新增通用审计门禁。完整messages和原三源保持，不能同时采用S筛选或M提示。零输出预载与33/33GPU确认符合固定GPU实验条件；不全驻留则保留槽为None，不以CPU混入后的时间冒充同条件。

## Outcome Boundary

[Ollama相关问题讨论](https://github.com/ollama/ollama/issues/14939)只能提供同架构机制背景，不能替代本地T/H因果。H三次仍按原完整义务检查缺条件、空答、伪对话与无据身份；质量阈值不随窗口探针放宽。成功只允许进一步讨论精确生产配置及API/多题资格，失败不追加轮或归咎质量门槛。

只改变隔离运行时的请求窗口，主服务和生产配置不动；无混行模型测量，后续恢复4096按实际驻留状态确认。旧T不是新同期对照，不能由历史时间计算净收益，首模型内容也不是受检首段。

## Execution Addendum — 2026-11-06

已读取 `data/eval/readiness-recovery-20261025/reasoning-headroom-native-v1-20261106/results.json` 与 `data/eval/readiness-integration-20261106/resource-conflict.txt`。8192零输出预载完成后仅32/33层GPU驻留，size=8933014464、size_vram=6445453312；准备期间存在另一chat的资源占用。按已冻结条件未启动生成，H1/H2/H3结果均None、实际生成0次，不能判H质量失败或成功。该资源限制仅影响本轮实测资格，不阻止继续独立设计/开发，也不要求停止他人任务；后续实际资格仍用资源空闲后的新冻结运行。补充仅写入 `RAG-readiness`。
