# Critic review

评审对象为 a46877f 的设计。本轮涉及检索、生成和状态，已按热路径评审。Critical 和 High 各零项，Medium 两项。praise (non-blocking) 设计把不同模式的原生执行、配置、持久化和已暴露题单独列入验证。本轮可以进入实现。

## Findings

| ID | Severity | Location | Symptom | Impact | Root cause | Recommendation | Verification | Status |
|---|---|---|---|---|---|---|---|---|
| C-01 | Medium，suggestion (non-blocking) | design.md 的 Candidates，REQ-003 | 只统计总非空行也会将文档整理列为实现推进 | 不易复核两次无进展条件 | 物理计数未分类型 | 每轮记录实质变更和净减，最终分出实现、docstring、注释 | 复用既定 count.py 对每棵树计量并核对变更业务文件 | accepted |
| C-02 | Medium，suggestion (non-blocking) | design.md 的 Invariants，agent/skills/generate/skill.py 的 _prepare_evidence_unchecked 和 agent/harness/orchestrator.py 的 _skill_runnable | 旧消息与显式空检索结果走不同证据分支，条件边与普通节点的输出类型也不同 | 两者若被视为可互换则恢复状态、生成路由可能改变 | 公共 I/O 契约相似但状态所有权不同。现有实现已分别处理 | 有措施触及上述路径时，在对应既有兼容性测试补足差分，保留两条入口的既有语义 | test_shared_state.py、test_shared_rag_workflows.py、test_answer_publication_api.py、test_audit_tool_evidence_repairs.py | accepted |

## Invariants

答案发布检查、SQL 和网络访问边界保持各自实现。技能仍由请求级上下文交付状态，既有断路器与 judge 的 None、保留选项、工具 ID/证据/顺序继续作为真实行为核对。与热路径计算、状态或失败模式相关的实际发现须记录并解决。

## Agent implementation and verification

以下数字以 4e0f033 同口径统计 agent/ 的 Python 业务文件。每次保留改进均重新计算连续无进展轮数。

| Commit | Change | Nonblank delta | Evidence |
|---|---|---:|---|
| 99bfc9b | 语义记忆先取 ID 和正文，排名后批量读回、复核并更新访问次数 | −15 | 30 条命中从 31 次 SELECT、30 次 UPDATE 降为 2 次、1 次。并发更新、删除与不可用的向量模型均有覆盖。先 2 项失败，后专项 88 项通过 |
| f95c839 | 复用 SQLiteStore 的锁和读操作，保持反馈、升级、推理记录各自的关闭与事务语义 | −77 | 88 项通过 |
| 5faedc5 | 请求内成功绑定后复用逐段评分链，绑定失败仍可为后续段落重试 | −30 | 合并同步与原生异步判分输入。先 2 项失败，后 126 项通过 |
| 3508b43 | 共享单条、批次及在线判定的字段定义，单次解析 verdict，流式累计上下文精确率 | −93 | 先 1 项失败，后 181 项通过 |
| 95f1681 | 发布保护按已识别的 PII 区间拼接答案，共用已完成的检测 | −132 | 先 1 项失败，后 190 项通过 |
| dbafc11 | 最强重排分数的概率只转换一次，弱证据批次提前结束，三个图节点共用问题查找 | −33 | 先 1 项失败，后 125 项通过 |
| 1125f30 | 评测历史只保留所需摘要，合并用例构造 | −112 | 15 道离线回退题逐字段相同。先 1 项失败，后 97 项通过 |
| ccfcc31、032e655、1a163c3 | 全部引用声明可本地判定时跳过异步模型调度，保留分数不可用时的逐段降级和公开的 entail/aentail 调用 | +9 | 先复现 2 项失败，后 332 项通过。恢复显式 judge 契约后 157 项通过 |
| 0d659c4 | 简化模式规划和技能注册，失败追踪序列化一次，保留可分别修改的两个输出字典，浓缩重复的编排文档 | −232 | 先 1 项失败，后 109 项通过 |
| 0213384 | 确有待判事实时才渲染拼接后的 judge 证据串 | +1 | 先 1 项失败，后 274 项通过 |
| e2979ba | 按项目 Ruff 规则展开较长的语句和评测用例 | +80 | 全部触及的 Agent 和测试 Python 文件通过 Ruff 检查 |

合计从 11,426 降到 10,792 非空行，净减 634 行。实现从 9,576 降到 9,372，docstring 从 1,332 降到 982，独立注释从 518 降到 438。最后对 67 个相关测试文件执行 pytest，覆盖单元和进程内 HTTP 端到端。1,120 项通过，4 项按外部服务标记排除，3 项依赖告警。

500 条候选、返回 190 条、固定向量的记忆微测每组 101 次。P95 原版 2.369 ms，两次候选分别为 1.803 和 2.019 ms。5 条和 30 条的两次复测各有一快一慢。完全本地可判的来源声明用 12 段共 294,912 个字符、257 次同步调用复测，回执一致，P95 从 39.47 降到 9.70 µs。两项微测只涉及对应的本地步骤，整问端到端耗时另见主报告。

## Consecutive unsuccessful alternatives

1. 尝试反转 sigmoid 概率阈值，把每段比较替换为原始 logit 与 `log(p) - log1p(-p)` 比较。令 `s = i/256`，`i` 从 −4096 到 4096，分别取阈值 `p = stable_sigmoid(s)`。8,193 个边界样本中有 2,261 个本应合格的值被截断。在固定配置 0.35 上，围绕理论边界的 25 个相邻浮点数也出现一处差异。保留逐段的现有概率语义，以及已验证的批次最大值优化。
2. 实际以 `format_documents(documents)[0]` 替换 MCP 的 `documents_to_tool_content` 进行差分。首条为空时，MCP 保留原序号，第一条可见引用是证据2，共享格式器将其编为证据1。16 条都非空时文本一致，带 64 个额外元数据字段的每条文档经共享格式器会额外创建结构化结果。257 次测量 P95 从 5.81 增至 14.48 µs。保留 MCP 文本入口。
