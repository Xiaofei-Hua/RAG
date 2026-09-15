# Critic Report — RAG HTTP Controls

**Review target**: [RAG HTTP Controls](</home/outsiderzz/Projects/PHM-integration/RAG/docs/research/phm-thinking-context.md:151>)、[九案 artifact](</home/outsiderzz/Projects/PHM-integration/RAG/docs/research/artifacts/phm-thinking-context-rag-http.json>)，以及 `rag-http-v1` 中的原始 HTTP、provider、资源、身份和清理证据。
**Review date**: 2026-09-15。
**Review mode**: 冷路径实测结果与统计解释审查。
**Method**: 独立只读 SHA、JSON/SSE 和时间窗解析，重算事实/来源出现项、请求数与资源统计；没有运行模型、测试、服务或下载。只写本报告，不修改原始证据、分母或评分。模型缓存迁移及下一阶段后端实验不在本次范围。

## Summary

- 新增 Critical / High：**0 / 0**，没有发现新的需跟踪评分阻断。
- 155 项源文件 SHA、9 次实际 `/api/chat` 和 18 次供应端生成均与 artifact 相符；509 个 GPU 样本无缺测。
- 两次上游正常返回但耗尽 4096 输出、最终 content 为空的事件，确实对应 RAG HTTP 502。另三次流正常结束但缺 usage，保留 null。这两类证据不能合并为“记录器失败”或把缺测转为 0。
- 当前报告对参数传播、有限答案观察与失败表现的结论可接受；不构成新留出、长上下文容量或生产配置普遍优劣的验收。

## Frozen Protocol and Attribution

**praise (non-blocking)**: 原登记先于本批请求，none/high/default 固定顺序、每条件三案、180 秒预算、无成绩重试和两道已暴露问题均保留。三组的实际用户请求与登记逐项相同；第 2/3 案是同一道当前手册问题分别走 fast/thinking 图，不是两个独立问题。登记的四份代码 SHA 当前仍一致。

155 项来源共约 1.73 MB，全部 SHA 匹配。独立比对每份 HTTP body 的内部 SHA 和每个 provider request/response 的内部 SHA，没有差异。18 个唯一 provider ID 全被九案引用，条件目录没有额外未计入的 provider record。

每条件的供应端请求数为 `1 + 1 + 4 = 6`，合计 18；其中 15 条非流式、3 条流式。thinking 图内部多次调用用于编排/生成/评估，不能把它们误数为额外 `/api/chat` 案例。RAG 原日志分别有三次按顺序开始/结束的 POST；每份 provider 的开始和完成均落在对应 HTTP trace 时间窗内。七个成功 HTTP 答案均能回连本案实际生成内容，thinking 图末尾附加的应用提示没有被当作模型新增事实。

provider 的 `session_id` 全为 null，因此归属依据是每条件独立 recorder、各案 provider ID 集合、串行 HTTP 日志时间窗、原请求与最终答案对应，而不是不存在的 session header 绑定。该归属方式在本次串行条件下闭合，不能未经补充用于并发案例。

## Actual Parameters

18 份实际请求均使用 `phm-qwen3-5-9b-p2:ctx65536`、`temperature=0`、`max_completion_tokens=4096`。none/high 各六份实际发送对应 `reasoning_effort`；default 六份完全省略该键，不是发送 JSON null，也不是显式发送 high。

**nitpick (non-blocking, corrected)**: artifact 最初用 `max_tokens` 作为预算归一化名称，却把它写成实际请求键。现 18 个事件都增加 `actual_budget_key=max_completion_tokens`，limitations 明确旧 `max_tokens` 是归一化值；已独立回读确认，无 raw 或成绩变化。

模型驻留快照均为同名、同 digest `306e7440a637ce9b63c75fbe7ef013c2a619138fe01bfd9584883d1457890b0f`、65536 配置窗口。none 没有非空推理内容，high/default 有实际推理内容，支持本次开关行为观察；不能仅由 default 与 high 的这一次相同表现证明所有请求上二者完全等价。RAG 的 fast/thinking 图路由与模型 reasoning 是两个不同因素。

## Answers, Sources and Failures

从原始 HTTP 的 `response` 字段单独检查事实和来源，重算结果如下。来源编号和文件名不合并成新的严格验收分，HTTP 200 也不自动等于答案正确。

| Condition | Nonempty answers | Fact mentions | Expected source ID mentioned | Current filename mentioned | Provider usage missing |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 3/3 | 5/5 | 2/3 | 3/3 | 1/6 |
| high | 2/3 | 4/5 | 0/3 | 2/3 | 1/6 |
| default | 2/3 | 4/5 | 0/3 | 2/3 | 1/6 |

直接阅读七个可交付答案，维护周期分别明确写为 17 天或 11 天，当前手册问答写出 `SYN-INSPECT-BALANCE`，来源对应当前资料。五项事实出现包含同题在两种图上的重复，只有两道问题，不能称为五个独立事实样本或正式准确率。当前字段是字面出现诊断；两次无答案的 false 表示未出现，不是把不可用回答评成错误事实 0 分。

high/default 的第 1 案分别对应 provider `80531ff250fe4f0d9e1eb66782dcf3ea`、`5e5d1575e17844b6ae5c0145ed552214`。原始非流式 JSON 响应完整、HTTP 200，`finish_reason=length`、`completion_tokens=4096`、最终 content 为空，而 reasoning 非空。各自唯一一次调用后，实际 RAG body 为 `{"detail":"模型未返回可展示内容，请重试"}`，HTTP 502；没有重试后只选成功输出，也没有从推理中提取潜在答案补分。

这证明真实 HTTP 生成路径在本次预算下出现未交付答案，不是从原生任务迁移推断的失败，也不是 recorder timeout。其余 high/default 问题能够结束并回答，因此不能概括为 Thinking 整体不可用。固定温度 0、固定输出预算的本批观察不能分别识别温度与预算的因果贡献，更不能宣称增加预算或改变温度一定修复。

## Usage, Latency and Resources

三条缺 usage 的流是 none `2407a44cfd994f48aa99f081110f6193`、high `85401fda62cd4c018225c76a89703599`、default `b5d1020c791044e9bc9362b5c46fc701`。独立解析均有正常 stop 与 `[DONE]`，没有 usage 对象；record 和 artifact 的输入/输出保持 null。缺 usage 不妨碍核对已返回的答案，但阻止给出完整 token 总量、精确 token 吞吐或全案实际输入上界。

其余 15 条 usage 与原始 JSON 一致。1470 是**有 usage 的请求中观测到的最大输入**，不是包含三条未知流的全局最大输入；不能用本节证明全部输入小于该值或验证 4K/8K/16K 长历史。非流式首字节包含生成等待，不是 token TTFT。

| Case / graph | none HTTP / seconds | high HTTP / seconds | default HTTP / seconds |
| --- | ---: | ---: | ---: |
| Maintenance / fast | 200 / 2.93 | 502 / 41.83 | 502 / 41.64 |
| Current manual / fast | 200 / 4.51 | 200 / 31.79 | 200 / 31.54 |
| Current manual / thinking | 200 / 8.52 | 200 / 54.70 | 200 / 54.34 |

以上耗时与原始 case 完全一致，均小于 180 秒；没有把 timeout 改成成功或 0 分。每条件仅一次、顺序固定，且实际生成内容、生成长度和内部工作不同，这些是延迟观察，不是同等工作量吞吐对照。

样本数分别为 31、240、238，共 **509**，GPU/system 字段完整，样本时间在各案范围内。重新计算整卡最高 **14396 MiB**、最低余量 **1907 MiB**，与 artifact 相符。该值限采样时刻，不排除间隙中的瞬时峰值。

## Ownership and Delivery Boundary

三条件的六个 shared 前后检查各自匹配该组实际 RAG 子进程身份和 CUDA embedding 配置，health 为 healthy、reranker `loaded=true/device=cpu`；每案 model ps 保持同名同 digest 和 65536 窗口。RAG 实际进程均属于对应 cleanup 的成员清单，RAG/recorder cleanup 的 owner 与登记的 boot/PID/start_ticks/cwd/argv 一致，退出回执为 verified。旧 PHM 的 OpenCode/Web/Entity/bridge 停止记录与本批各条件 RAG/recorder 清理是不同阶段；不把这些回执扩大成所有数据库或系统服务都已关闭。

本次确认的是冻结身份与清理证据，没有访问当前进程或服务；系统 Ollama 保留不等于本报告重新核实其当前状态。后续缓存迁移、新后端加载及推理不纳入本批 18 请求或 509 样本。

当前报告保留了两次 502、三条未知 usage、事实与来源的区别及小样本限制，新增 C/H 为 0。可接受其“真实参数传播与本次失败表现”的结论；不提前审定新的优化修复、新留出或完整 PHM 能力。
