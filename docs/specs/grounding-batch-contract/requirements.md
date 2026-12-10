# Requirements

## Scope
用户已授权自主完成核验契约、减少多轮调用并独立真实验证。本质瓶颈是逐声明模型解码成本与有效判定缺失，而非单纯HTTP次数。已有B4沿用冲突的旧entail模板；已修single规则/schema未接入batch。先做这一已复现错位的最小修复与冷路径对照，不把失败U5生成作为共同发布门槛，也不把NLI局部通过等同完整QA资格。

- REQ-001: WHEN JUDGE_BATCH_CONTRACT_ENABLED=true且endpoint为现有本地Ollama范围，2–4条核验 SHALL 使用现有instruction-only entail_single事实规则和唯一verdicts列表契约，不发送未填claim/context或entailed字段。
- REQ-002: WHEN batch契约开启，每项 SHALL 保持输入顺序对应ID、supported布尔及rationale字符串；缺失/重复/非法ID或bool仍为None，其他声明不是证据，禁止自动逐条重试补答。
- REQ-003: WHEN profile/绑定/模型/解析不可用，结果 SHALL 保持相应None及现有降级；取消继续传播，首16上限、完整分母、原预算及发布检查不改变。
- REQ-004: WHEN 新开关关闭、非本地或单条调用，原对应路径 SHALL 保持；新开关默认false，不隐式打开none/single/budget/source-mapping，不污染共享LLM。
- REQ-005: WHEN 对照B1/B4，两臂 SHALL 共享完整声明/上下文、none、有效原预算、单条契约和同模型运行时；仅分组及其列表协议不同。全部真实输出、理由、未知及耗时保留，不能用调用减少代替实际延迟收益。
- REQ-006: WHEN 真实材料尚有新增实质误支持/漏判或无实际等待收益，候选 SHALL 保持关闭并收束该分组方向；仅冷路径通过不能默认启用，仍需独立留出及原真实API发布边界验证。
