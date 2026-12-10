# Critic Report — Mixed Load Diagnosis

**对象**：requirements/design/tasks、validation/protocol-v1.json，以及拟复用的 load_test、acceptance runtime、QA transport probe。  
**模式/日期**：轻量独立 critic；纯冷路径诊断 / 2026-11-06。

## Summary

Critical 0；High 0；Medium 0；Low 0。**可进入限定冷路径工具实现；没有新增设计阻断。** 未运行模型或测试，未读本轮 defender，未改业务代码、协议或默认。本结论不等于工具已经实现或验证。

## Findings

无。

## Direct Evidence and Implementation Boundaries

- **praise (non-blocking)**：与 control-only-legacy-smoke-v1 直接比较，17 篇 corpus 完全相同；06/01 的 query、manual、条件/来源要求均未改变，只新增 thinking/fast 模式。人工评审字段不进入请求。模式切换是本次负载定义，不冒充原双 Thinking 场景的纯并发消融。
- **praise (non-blocking)**：配置以 common_flags 加 C3 覆盖后仅 CONTROL 为新策略启用；其余生成/检索/judge 因素关闭，保留原 workflow、180 秒请求预算、60 秒单次模型超时/自身重试和 judge 并发 2。新增 JUDGE_BATCH_CONTRACT 明确 false。模型路径在新 worktree 实际解析到协议原 embedding/reranker 目录。
- **praise (non-blocking)**：isolated→mixed→mixed→isolated 共 8 API，deep 06 在前、mixed Fast 01 固定 30 秒到达；deep 提前结束也不改时点或补跑。隔离场景是 Fast 实际发送后的服务时间参照，不把发送前空档算成其等待。独立应用进程/存储及每场一次既有预热使不同场景边界可辨。
- 新 wrapper 必须落实已经写入设计的逐题 `case.mode`。现有 `options_for_entry` 读取顶层 `configuration.mode=thinking`，`measure_scenario` 对所有题传同一 mode 并立即 gather，不能原样使用其请求循环。保留准备/摄取/观察器，按既定模式和到达过程调用原 `run_one` 即可；记录计划与实际发送时刻，方便区分事件循环迟到和服务等待。
- `runtime_environment` 清理宿主业务环境、禁读 dotenv；`policy_environment` 加 control_call_experiment 块会关闭原 runtime 默认开启的候选 funnel。新 wrapper 应复用完整这条配置路径，而非只复用一个 runtime_environment；这是保持已定义 C3 的必要实现项。额外配置字段继续按冻结值落实，不能漏装完整 corpus 而退回内建小集。
- `load_test.run_one` 在 semaphore 获得后计时，且任何非空 token 都设置 ttft。因此其原值只能作为传输 TTFT 保留；预算/阻断通知须按设计派生有效正文 TTFT=None，不能把 180 秒安全消息算作有用首答。部分流、失败和未执行保留状态/None，不折算 0。质量另按实际全文评审，不用自动 quality_pass=None 判失败。
- `qa_transport_probe` 按每次真实 send 记录 attempt、purpose、budget_start、headers/chunks/完成或取消，能够保留 SDK 自身重试并按请求预算关联；不应按 JSONL 行序 zip 两题。应用跨度和物理 HTTP 可以显示交错/占用证据；首 chunk 等待包含 prefill、思考、传输，缺引擎执行起点便没有精确 queue 时间。

## Interpretation Boundary

**praise (non-blocking)**：本轮不要求旧 U5 全部质量合格；只按同模式同题的 isolated/mixed 完整正文与终态识别新增损失，原共同缺陷照实保留。安全超时仍是不可用答案，不能因是安全终态就算提速成功；同样不因它存在而否定负载诊断本身。

只有观测到干扰且有保持输入、预算、公平和取消的具体空间，才支持设计调度候选。Parallel:1 与重叠长调用可以支持排队机制解释，不能证明应用队列能提高吞吐或满足 20% 门槛。四场只作描述性对照，不授予可靠 P95、默认资格或调度有效性。

现有 tasks 所列模式/到达/有效正文 None/无补跑定向验证，与本次冷工具范围相称；无需新增全系统质量门禁或重复完整后端矩阵。正式冻结前仍应核实新 wrapper 的实际行为，不能由本设计评审代替实现验证。
