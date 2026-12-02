# Critic review

评审对象为 a46877f 的设计。本轮涉及检索、生成和状态，已按热路径评审。Critical 和 High 各零项，Medium 两项。praise (non-blocking) 设计把不同模式的原生执行、配置、持久化和已暴露题单独列入验证。本轮可以进入实现。

## Findings

| ID | Severity | Location | Symptom | Impact | Root cause | Recommendation | Verification | Status |
|---|---|---|---|---|---|---|---|---|
| C-01 | Medium，suggestion (non-blocking) | design.md 的 Candidates，REQ-003 | 只统计总非空行也会将文档提款列为实现推进 | 不易复核两次无进展条件 | 物理计数未分类型 | 每轮记录实质变更和净减，最终分出实现、docstring、注释 | 复用既定 count.py 对每棵树计量并核对变更业务文件 | accepted |
| C-02 | Medium，suggestion (non-blocking) | design.md 的 Invariants，agent/skills/generate/skill.py 的 _prepare_evidence_unchecked 和 agent/harness/orchestrator.py 的 _skill_runnable | 旧消息与显式空检索结果走不同证据分支，条件边与普通节点的输出类型也不同 | 两者若被视为可互换则恢复状态、生成路由可能改变 | 公共 I/O 契约相似但状态所有权不同。现有实现已分别处理 | 有措施触及上述路径时，在对应既有兼容性测试补足差分，保留两条入口的既有语义 | test_shared_state.py、test_shared_rag_workflows.py、test_answer_publication_api.py、test_audit_tool_evidence_repairs.py | accepted |

## Invariants

法定发布检查、SQL 和网络访问边界保持各自实现。技能仍由请求级上下文交付状态，既有断路器与 judge 的 None、保留选项、工具 ID/证据/顺序继续作为真实行为核对。与热路径计算、状态或失败模式相关的实际发现须记录并解决。
