# Defender Report — phm-rag-thinking-budget

**Review date**: 2026-09-15  
**Review object**: 三段式设计、原 `rag-http-v1/registration.json`、LLM 配置/实际 HTTP 路径、recorder 与 shared 核验源码。  
**Method**: 独立静态阅读；未运行测试、模型、服务、下载或构建，只写本评审。

## Decision

新增 Critical / High 为 **0 / 0**。修订后的设计可执行：只使用现有配置和记录器，固定三个新条件各三案，无需新增 profile 或业务代码。准入只覆盖实验协议，不预判模型结果，不将既有完整矩阵当作新九案实测。

## Independent Verification

- `utils/env_utils.py:80` 至 `:84` 读取温度、输出上限、reasoning、超时与重试配置；`models/llm_models.py:137`、`:225` 将配置交给 ChatOpenAI。每条件新进程可避免复用已初始化单例。Fast 实际入口 `core/fast_mode.py:405` 调用该模型；Thinking 生成 `agent/skills/generate/skill.py:579` 使用 chain 的流式请求。因此复用 env 可行，但最终预算键和值仍须以实际请求为准。
- 原登记确有三个 payload：一道维护周期 fast 正控，以及同一当前手册问题的 fast/thinking 两条路径。以原 high/T0/4096 为历史基线，T1/4096 只改温度、T0/8192 只改预算；T1/8192 与两个单因素条件分别比较。固定新 **9 案**，不能把两个重复问题称为独立事实样本，也不能删除错误、超时或未执行项。
- 检索片段、图路径或实际 messages 若变化，应报告为配置组合的探索差异；同 HTTP payload 不等于实际模型输入相同。来源编号、手册文件名、事实出现、可展示答案和严格成功分别保留；HTTP200 不代替事实正确，推理内有答案不代替最终内容。
- `scripts/phm_system_eval/recorder.py:145` 的 deadline 属于每次 provider 请求；LLM timeout 也不覆盖整条多调用图。`GenerateSkill.aexecute` 的既有重试会继续调用模型。因此外层从 POST 派发起使用单调时钟限制完整 HTTP/SSE 为 180 秒是必要条件；设计已明确全部内部重试归本案，不能把重试当新增独立样本或只留最终成功。
- HTTP 超时/结束、health200、模型仍驻留或 GPU 利用率为零，都不能单独证明后台推理终止。设计已明确 timeout/null 保留全部已发请求并停止正式派发；只有关联 RAG 请求、全部 provider 终态及相应当前组件归属/退出证据才支持收尾。不能证明完成就保留剩余未执行分母，不按等待时长认定结束。
- `focused_shared.py:11` 核对实际进程、boot、设备 env 及管理员健康；每组仍须取得本次实际 CUDA embedding 预热、CPU reranker 就绪和每案前后证明，不能复用旧 PID。P13 与独立 0.34 结束、系统后端空初始驻留后才开始本组。清理限同一完整身份的自有组件/模型，系统 Ollama 进程与原缓存保持。

## Decision Tree

| Step | Assessment |
| --- | --- |
| 1. Fact | 现有 env/工厂/HTTP 路径支持本次配置；逐调用 timeout 与整案期限不同，源码可核验。 |
| 2. Reachability | 多调用、内部重试或客户端超时后未终止的任务可能越过观察期限；修订后的外层硬期限与未知停组覆盖该边界。 |
| 3. Cost / impact | 用原记录器、外层控制和身份核验即可约束，不需为配置组合复制业务实现。 |
| 4. Scope | 已授权的真实 RAG 生成接口探索；不改变生产默认、评分、其他组件或留出门槛。 |
| 5. Alternative | 接受当前最小方案及已落设计的期限/终态条件；无新增 C/H 需修代码。 |

完成独立轮后已读回正式 `review/critic.md`，无新增正式 finding；上述五步同样支持接受其设计准入条件，不虚构发现编号或关闭尚未执行的模型验收。执行准入补充记录应引用本轮 deadline 解释与两份评审，保留原冻结登记不覆盖。没有新增范围外问题需转单。

## Evidence and Limits

已读新 `rag-budget-v1/registration.json` 元数据：三个条件、三份请求、九案分母、原 high 基线、旧0.24/model digest、exploration 与无并行约束一致。本轮未全量重算该登记所有 SHA，也未检查运行态；正式执行前仍需核对冻结 payload/源码、实际参数及当前资源归属。

这是已暴露问题、历史基线、固定顺序的一次性探索；不是随机交叉或位级确定实验。缺失 usage 保持 null，非流式响应延迟不称 token TTFT；缺测不补 0 分。输入是检索片段，不能外推长文容量、PHM 全链或新 45/9 案留出。旧九案、原始错误和本次未执行项全部保留；预热单列且不事后补跑正式失败案。
