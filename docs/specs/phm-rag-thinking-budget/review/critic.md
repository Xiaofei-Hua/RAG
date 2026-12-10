# Critic Report — RAG Thinking Budget

**Review object**: `requirements.md`、修订后的 `design.md`、`tasks.md`，原 RAG HTTP 登记与结果边界，以及现有 LLM 工厂、异步生成、recorder 的 timeout 契约。  
**Review mode**: 轻量 critic，既有配置/API 的冷路径实验；无业务代码改动。  
**Review date**: 2026-09-15

## Summary

- Critical: 0；High: 0；Medium: 0；Low: 0。
- 结论：设计准入。双评审归档、执行准入记录及 P13 / 独立 0.34 终止条件满足后，可按冻结九案执行；不需要新 profile 或生产重试/取消重构。本结论不预判模型优化成功。

## Comparison Review

`praise (non-blocking)`：真实旧基线是 **high / T0 / 4096**，原 `rag-http-v1` 登记、请求与独立结果审查支持这一点。三个新增条件各运行原三份 payload，总计九案；加上历史 high 三案形成四种条件的有界比较：

| Comparison | Intended change |
|---|---|
| 历史 T0/4096 → 新 T1/4096 | 温度 |
| 历史 T0/4096 → 新 T0/8192 | 每次生成输出预算 |
| 新 T0/8192 → 新 T1/8192 | 8192 预算下的温度 |
| 新 T1/4096 → 新 T1/8192 | T1 下的输出预算 |

这不是随机重复实验；历史时点、独立进程、固定顺序、实际检索片段与图路径都可能不同。设计已要求保留这些差异，只解释本次条件观察，不把同 HTTP payload 当作所有 provider prompt 完全相同。原 none/default 仅作背景，不并入新增九案分母。

模型固定旧 0.24.0、原别名及 digest、65536 窗口，reasoning_effort=high；实际温度、输出字段与其他参数以 recorder 捕获为准。8192 为每次生成上限且包含 Thinking，不是整个图的总输出保证。第二、三案是同题的 fast/thinking 图，五个事实出现项不代表五个独立事实样本，也不代表长上下文或完整 PHM 留出。

## Deadline and Ownership Review

独立静态核对确认：`models/llm_models.py` 将 LLM_TIMEOUT 交给 SDK；`recorder.py` 为每次 `/v1/chat/completions` 新建 deadline；RAG `/api/chat` 会运行异步图并可能产生多次调用和既有重试。因此仅设置两个 180 秒配置不能证明整案 180 秒。

该执行歧义已在本轮修订设计中明确解决：外层控制器从 POST 派发起用单调时钟限制完整 HTTP/SSE；内部重试全部归本案；超时保存 timeout/null 与已经发出的请求并停止后续正式派发。只有原 RAG 请求及全部关联 provider 终态，或与本次身份相符的退出证据，才能支持后续收尾。health200、HTTP 客户端结束、`/api/ps` 同模型驻留、GPU 利用率为 0 或等待足够久，都不能单独证明后台已停止。若无法证明，不继续运行剩余案；保留未执行分母。

每条件独立 RAG/recorder 目录和新会话，每案前后重验实际 Python 子进程 boot/PID/start_ticks/cwd/argv、共享 BGE-M3 CUDA 与 CPU reranker、模型 digest/exact64K。旧 shared proof 只能作为历史材料，不能替代本次身份。关闭和卸载只作用于本轮确认拥有的对象；系统 Ollama 与原权重缓存保留。没有 session header 时，以独立目录、请求时间窗和新增 provider 集合关联，不能宣称直接 session ID 绑定。

## Execution and Interpretation Conditions

- 事前登记保留三条件、三原 payload、原 expected、固定顺序和源码副本。已读取 `rag-budget-v1/registration.json`：phase=exploration、case_count=9，条件与旧基线匹配；后续执行准入文件须包含本轮 deadline 解释与两份评审，不覆盖原登记。
- 预热与正式请求单列；不补打正式失败案或只留内部重试的最后成功。正式响应为空、HTTP502、输出耗尽、超时及未知 usage 全部保留。正常流缺 usage 不妨碍检查已返回答案，但不能据此补造 token 总量、吞吐或全局输入上界。
- 事实、来源编号、当前文件名与可展示答案继续分开判定。HTTP200 不是答案正确，推理中出现真值不是用户已经收到答案，来源文件名不自动修复错误来源编号。expected 仅用于外部诊断，不放入模型请求。
- 原始/新数据和生产默认均不修改。最近 1661 项工程通过仅是基础设施证据；本次模型质量、共享资源表现及超时是否实际发生须由新九案证明。如果发现实现缺陷，另行最小 spec 与红绿，不在测量中静默改代码或评分。

本轮只读设计、已有代码和登记，只写本报告；未执行测试、推理、服务、构建或下载。
