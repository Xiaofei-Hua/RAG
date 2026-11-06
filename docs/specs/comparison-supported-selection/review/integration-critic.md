# Integration Critic — Supported Selection

## Decision

独立静态审阅 REQ-004–006、Production Integration/Budget 及 workflow、comparison、coverage、corrective、authority 实际源码。**High 1，Critical/Medium/Low 0：须补原集合的既有结构化版本冲突保护，其余设计无新增阻断。** 执行方已接受最小修订，defender已独立确认；F-CSS-01保持open，待实现和直接红绿证据补齐，不提前closed。

仅在 `/home/outsiderzz/Projects/RAG-readiness` 评审落盘，未运行模型、函数或测试，未修改生产/协议/HEAD。S的3/3只作开发语义线索，资源不独占的原耗时/完整协议不作资格依据。

## Finding

### F-CSS-01 — 名称筛选可删除现有结构化版本冲突

`issue (blocking, must-fix)`

- **id**: F-CSS-01
- **severity**: High；critic §2的热路径边界失效。原corrective的conflict状态可能被新筛选隐去，违背冲突保留与安全生成边界，非任意自然语言风险推测。
- **location**: `design.md:25–28`；`core/retrieval/authority.py:21–39`、`core/retrieval/corrective.py:44–51`；core AGENTS §3共享检索/评价降级契约。
- **symptom**: 两方有完整属性witness且所有相关性已知。文档1正文含A，metadata为familyA/applicabilityX/active/official/revision1；文档2含B并完整支持；文档3正文不重复A/B但metadata同familyA/applicabilityX/active/official/revision2，且无列出的跨源文本标志。原 `structured_version_conflict` 为True；设计按名称删文档3后为False，可从conflict转为accept。该路径由现有源码逐分支静态确定，尚未执行回归。
- **impact**: 版本冲突被当成覆盖充分的比较，可能绕过原纠正/拒答边界。保留“所有含名称文档”并不能保护只由结构化元数据确定的同对象版本关系。
- **root_cause**: 新筛选在原版本冲突评价前执行，但其准入只验证正文witness/名称/分数，没有保留既有独立的版本元数据约束。
- **recommendation**: 在新纯函数中对原documents复用 `structured_version_conflict`；为True立即原样返回，不进入名称裁减。无需新元数据推断、自然语言规则、模型调用或pre/post全状态比对。
- **verification**: 固化一条无目标名称、同family/applicability/authority的不同active revision回归，证明原集合保持且原冲突评价不被解除；沿既定同步/异步workflow测试核对接入。其余定向矩阵不扩大，执行方在资源空闲后红→绿。
- **status**: open

## Other Design Checks

`praise (non-blocking)`：生产方案比冷S保守，覆盖充分后仍保留所有含任一对象名称的实际输入文档，包括低分但已知的部分字段、不同条件、重复、冲突和明确缺测；没有退化为每对象仅取首条。未知/非有限分数、解析/覆盖失败、额外义务及明确跨源引用回原集合，None不填零。

- 完整受限语法须与原plan anchors/attribute一致；单位FIELD要求完整属性词组，额外规则/解释不落范围就保留原路径。无须把任意自然语言删文形式化证明作为新门禁，适用率及真实失败仍按既定实验报告。
- 四处接入确实可位于初轮/纠正轮同步及异步的authority后、evaluate前。原selector已经将输入限制到final_k，本函数保留的是该实际输入集合中的相关记录，不冒称恢复此前未召回/已被旧预算裁掉的全部候选。
- 纯函数不改原Document/metadata、不引入state/API/持久化或调用；默认false及异常返回原集合可保持关闭/失败路径。人工纠错在外层enrich，新函数不裁其资料。
- 既定红绿、12暴露题选择golden、同步/异步进程内E2E、一次最终矩阵及新冻结真实API/留出范围与本改动相称。F-CSS-01只增加已有冲突契约的一个直接回归，不增加模型实验或泛化审计。
