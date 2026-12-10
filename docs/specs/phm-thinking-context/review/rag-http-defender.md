# RAG HTTP Controls — Defender Review

**Date**: 2026-09-15  
**Scope**: `docs/research/phm-thinking-context.md` 的 RAG HTTP Controls 与 `docs/research/artifacts/phm-thinking-context-rag-http.json`。  
**Method**: 独立只读解析已落盘 HTTP、JSON/SSE、日志、资源和清理身份；未运行模型、测试、服务或下载。仅写本报告，不改原始证据或评分。

## Decision

新增 Critical/High 为 **0**。九案支持报告中的参数传播、最终答案、来源引用与两次输出耗尽的描述。接受保存为两道已暴露问题的接口控制观察，不构成新留出、长上下文或全部 PHM 功能验收。

## Evidence and Attribution

155 项 SHA 全部一致。补充实发预算键说明后的 artifact SHA 为 `1ece521ab7c63b6d47c7ad35d0a6987c1e6a7fed9d97656c42f43223092c720d`；登记中的四份源码 SHA 与当前文件相符。

完整分母为 none/high/default 各三个真实 `/api/chat` POST，按登记顺序运行，共九案。每组两个 fast 请求各生成一次，thinking 图的一个请求生成四次，故为 **18 次供应端请求**；预热没有混入分母。逐份核对 provider 的请求/响应字节 SHA、长度、模型、HTTP 状态、JSON/SSE 完成原因、原始 usage 和内容，均与 artifact 相符；三组 recorder 目录中没有漏列的额外请求。

这批 provider 的 `session_id` 全为 null，归属不是由 OpenCode 的 session header 证明。可用依据是每条件独立 recorder、各案记录的 provider ID 集合、精确用户问题、生成答案，以及 RAG trace 日志的非重叠 POST 时间区间。18 次请求及响应完成时间均落在对应 HTTP 区间内；七份公开答案包含原始生成的最终文本，另两份 HTTP 错误与空生成相符。不能将此归属办法外推为支持任意并发的请求追踪。

18 份实发请求均使用 `temperature=0.0`、**`max_completion_tokens=4096`**；不是实际发送了 `max_tokens` 键。artifact 的 `max_tokens` 是预算归一化字段，新增 `actual_budget_key` 已逐项记录原键。none/high 分别显式发送 `reasoning_effort`，default 完全省略该键，并非发送 JSON null。none 六份响应无非空 reasoning，high/default 各六份有；default 与 high 相同表现是这次既有模型/后端下的观察，不是所有默认配置的保证。

## Results

| Condition / case | Graph | HTTP | Answer facts | Source ID / filename | Known input max | Missing usage | Seconds |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: |
| none / 1 | fast | 200 | 1/1 | yes / yes | 701 | 0 | 2.928 |
| none / 2 | fast | 200 | 2/2 | yes / yes | 798 | 0 | 4.513 |
| none / 3 | thinking | 200 | 2/2 | no / yes | 771 | 1 | 8.523 |
| high / 1 | fast | 502 | 0/1 | no / no | 699 | 0 | 41.831 |
| high / 2 | fast | 200 | 2/2 | no / yes | 796 | 0 | 31.785 |
| high / 3 | thinking | 200 | 2/2 | no / yes | 1470 | 1 | 54.703 |
| default / 1 | fast | 502 | 0/1 | no / no | 699 | 0 | 41.637 |
| default / 2 | fast | 200 | 2/2 | no / yes | 796 | 0 | 31.536 |
| default / 3 | thinking | 200 | 2/2 | no / yes | 1470 | 1 | 54.342 |

none 三案均有最终答案，字面事实出现项 5/5；high/default 各两案有答案、出现项 4/5。来源编号出现分别为 2/3、0/3、0/3，正确来源文件名出现为 3/3、2/3、2/3。来源文件依据响应 `sources` 中包含目标来源编号的真实内容筛选，并核对其文件名在**最终答案**中出现，不是把返回 sources 元数据当作答案引用。

手工读回同时确认答案把 17 天、11 天及处置代码绑定到正确问题，未仅依靠字符串偶合。表中事实分子仍是登记的字面诊断，不额外构造严格通过分；第二、三案重复同一道业务问题，五项不是五个独立事实。502 没有最终答案，其 false 表示未交付对应内容，不代表检索组件不可用的“0 分”；原数据没有把它们写成新的模型验收总分。

## Exhaustion and Missing Measurements

high 的 `80531ff250fe4f0d9e1eb66782dcf3ea` 与 default 的 `5e5d1575e17844b6ae5c0145ed552214` 均为**完整非流式 HTTP 200**，`finish_reason=length`、输出 usage 4096、最终 `content` 空，reasoning 各 12485 字符。输入实际包含目标来源及 17 天事实；不能解释成检索未提供答案。RAG 原始响应均为 HTTP 502 与“模型未返回可展示内容，请重试”，SHA 一致。

既有代码路径支持这一观察：`api/routers/chat.py:718` 的 fast 分支调用现有生成，再由 `api/routers/chat.py:483` 对空公开答案返回 502。这不是断流、未知 HTTP 被当作正常成功，也不是本轮证明了 async GenerateSkill 的空输出恢复。每个失败案例只存在一次对应 provider 生成，没有重试后择优。尚未单独改变温度和输出上限，不能将两次失败归为某个已证明的唯一机制。

三组 thinking 图各有一份流式响应以 stop 和 `[DONE]` 正常结束，却没有 usage；请求也没有 `stream_options.include_usage`。原始流、recorder 与派生字段的输入/输出均保持 **null**，未用估计值或 0 补齐。其余记录的 1470 只是**已报告输入的最大值**，不是九案全部请求的已知最大输入；不能计算完整输出总和、完整吞吐或以此通过容量测量门禁。非流式首次响应字节包含完整生成等待，也不能称 token TTFT。

## Resources and Cleanup

逐项重算 **509 个 GPU/RAM 样本**：none 31、high 240、default 238，无缺测或非有限 RAM 值；峰值 14396 MiB、最低余量 1907 MiB，与 artifact 相符。所有记录满足原 768 MiB GPU、3072 MiB RAM 门槛；这里只描述采样观测，不保证间隙不存在瞬时峰值。

每案前后共享证明的进程、配置与本组初始 proof 一致：同一 boot 下 none 的 RAG PID/start_ticks 为 44701/329247，high 为 45579/332907，default 为 47342/347418。BGE-M3 配置 CUDA，CPU reranker 已加载且未降级；模型驻留记录始终为同一 9B 别名/digest、65536 窗口。该阶段复用已驻留模型，没有将复用行为冒称新模型所有权。

三组 RAG/recorder 清理记录的 owner 与原登记 boot/PID/start_ticks/cwd/argv 一致；各自日志中的 Started/Finished server PID 对应清理成员，正常终止后的 wrapper exit 143 有据可查。准备阶段停止旧 P2 的六个自有服务，也保留 stop-before 与 original_owner 的相同身份及 absent-or-zombie 回执。清理对象没有系统 Ollama；这不等于声称整机或所有 PHM 数据库服务均停止。此处只读历史清理证据，没有重新探测或操作当前进程。

## Adjudication and Limits

完成独立轮后已读正式 `rag-http-critic.md`；双方没有新增需编号的 C/H finding，计数、归属和边界一致。其预算键的非阻断建议按五步裁决为 **accepted**：① 原始请求确为 `max_completion_tokens`；② 混称实际键会误导协议复现；③ 影响限结果文档且修正成本很低；④ 属本次证据解释范围；⑤ 采用保留归一化值并新增原键说明的最小修订，已读回全部 18 个事件，不改变实发、原分或测试协议。没有把未执行的测试或后续后端实验提前标为通过。

当前报告已经保留单次、固定 none→high→default 顺序、两道已暴露问题、事实/来源分列、三条 usage 缺失和“不能宣称 Thinking 不可用”的限制。现有输出支持 **none 在本批真实 RAG 问题中更快且避免两次预算耗尽**，不能据此推广到任意任务或证明默认配置更改已通过验收。新增 0.34 权重迁移与后端加载证据属于另一个审查范围，不由本报告提前确认。
