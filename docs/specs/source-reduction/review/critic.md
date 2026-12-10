# Critic review — source reduction

评审对象为 `design.md` 初版，日期为 2026-12-02。采用完整评审，按源代码基线 `46138f4` 核实。当前主工作区的 `agent/` 与 `api/` 下每个 Python 文件都与该基线内容相同。

## Decision

Critical 0，High 0，Medium 1，Low 0。可进入有具体基线的重构批次。本轮已有基线到 19,602 行的差距是 19,271 行。现有证据支持逐项合并，尚不足以预测能实现半数目标。

## Findings

### F-SR-01 — 按实测候选估计可实现的删减量

- **id** F-SR-01
- **severity** Medium，符合 critic §2(c)。该项影响交付判断，不改变运行行为。
- **location** `docs/specs/source-reduction/design.md:9`、`docs/specs/source-reduction/tasks.md:4`，影响根规范 §0.1 的收益报告。
- **symptom** 目标要求移除当前源码的约 49.6%。对 `agent/`、`api/` 的标识符及克隆扫描只定位到局部共用逻辑。在这里，一处只有定义的私有方法是可删候选，另一处是库运行时回调。
- **impact** 若仅凭目标外推剩余空间，很容易把默认关闭、框架发现或历史数据兼容入口误计为死代码。
- **root_cause** 初版设计明确计数与行为契约，但当时尚无候选规模估计。
- **recommendation** 每批实测业务源码前后非空行，保留实际合并项与保留理由。最终按同一口径报告距离目标的行数。
- **verification** 依据七目录非空行重新计数，选取各批一个合并项由基线和结果代码复核，停用开关与注释修改分别归类。
- **status** closed。七目录已实测，分项和与目标的差额见 [tracking](tracking.md)。

## Verified candidates and limits

| Location | Shared behavior | Contract / verification |
| --- | --- | --- |
| `api/routers/chat.py:1274`、`:1443`、`:1305`、`:1573` | Fast 与 Thinking SSE 首批可见内容、尾块，以及正文快照补尾流程。各分支的 done 载荷字段也重复。 | 保留 Fast 的结束信号、Thinking 的 generation_failed 与 fallback 分支；先产生 token，随后持久化并生成 done。验证相同快照、扩展、分叉、中断与隐藏来源，复用 `test_answer_publication_api.py`。 |
| `agent/harness/orchestrator.py:985`、`:1052`、`:1110`、`:1180` | 共用四入口请求的 HumanMessage、循环上限与状态种子。两种 async graph 节点共享完全相同的 span 属性、异常记录与计时。 | 保持同步全局锁、异步按 thread_id 锁、流的关闭范围。Fast 同步入口多返回两个 rewrite 字段。验证 `test_trace_isolation.py`、`test_async_lifecycle_ownership.py` 和 checkpoint E2E。 |
| `agent/harness/lifecycle.py:82`、`:109`、`:131`、`:185`、`:226` | 三个 hook 注册重复构造和优先级排序；同步和异步回调的浅合并相同。 | 保持同优先级的注册顺序、后写覆盖，异步回调继续用 await_owned，预算异常原样传播。 |
| `agent/eval/judge.py:512`、`:554`、`:687`、`:705`、`:815`、`:833` | 两种执行路径重复缓存/预算准备、响应文本处理、格式解析。 | 保留实际 invoke/ainvoke、三态缓存、budget 与断路器。验证 `test_judge_budget_policy.py` 中预热缓存、协议隔离、未知保持用例。 |
| `agent/skills/generate/skill.py:871` | `_ainvoke_with_reasoning` 只在定义出现；活跃的 aexecute 自己用 await_owned 处理工作。 | 查看所有源码、配置、测试、脚本和项目资料；`agent/mcp/retriever_tools.py:214` 的 `_get_relevant_documents` 则是 LangChain BaseRetriever 的方法契约。 |
| `api/routers/chat.py:61`、`api/schemas/chat.py:31` | 两个 ChatRequest 字段完全等价；其他相近的类型只可局部复用。 | ChatMessage 增加 timestamp；ChatHistoryResponse 有额外可见字段；ChatResponse 的 metadata 注解不同。保留 OpenAPI、旧 import 与每个模型的序列化。 |

## Invariants

`praise`：设计明确要求逐批冻结调用行为、取消及线程边界。当前候选可在原位置抽取纯数据组装；节点保留持有请求状态的时机，工具注册表保留框架方法名，普通与异步调用保留各自 I/O。选项、公开字段和消息顺序均有具体入口可验证。该选择不涉及新增安全边界、数据迁移或领域故障诊断算法。
