# Requirements

## Scope

2026-10-25，承接用户“继续解决直到3/4可推进”的授权及rag-readiness-foundations Stage C。先修正本地Ollama输出预算传输，并给judge独立非思考实验；不改变声明集、核验次数、超时/重试或工具规划思考，不借此默认启用。

- REQ-001: WHEN 本地Ollama且OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED=true，两工厂产生的模型 SHALL 在父类合并调用覆盖后发送max_tokens，不能由旧extra_body静态预算覆盖调用时指定值。
- REQ-002: WHEN JUDGE_LLM_NO_THINK_ENABLED=true且提供方是本地Ollama，judge SHALL 使用reasoning_effort=none、temperature=0及原预算/重试/超时，不新增400后的第二条模型回退。
- REQ-003: WHEN 策略变化，judge缓存 SHALL 区分配置策略，不能把旧配置答案当作新策略实测；失败与不可解析仍为None，真假/未知分开。
- REQ-004: WHEN 验证，系统 SHALL 先做实际预算正负控，再对同题真假NLI做三轮T/T+J，记录实际参数、响应、调用数、耗时和核验覆盖；全量QA再验证真实工具路径。
- REQ-005: WHEN 任一质量或覆盖指标退步，优化 SHALL 保持关闭，保留原失败，修订设计再试；不删除来源声明、不放宽字段解析或把None改0。

- REQ-006: WHEN 仅核验用途预算实验开启，系统 SHALL 只为LLMJudge实例转换预算字段，保留intent/agent/grade/generate/rewrite原配置；全局预算已出现的截断回归不得随judge收益默认引入。
