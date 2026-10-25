# Design

## Evidence and Research

E3实际120结果在../rag-evidence-led-answer/validation/development-v3-results.md。唯一失败G052已将0.5 m³/s正确换算为1800 m³/h，并保留2100及100/0 Pa和不可做同压推断，缺陷是遗漏比较子问；目前没有算术计算失败证据。独立critic因此建议先诊断选择性思考，而非新增数值抽取器；确定性辅助仍是后备路线，不能把PoT公开收益套用到当前遗漏。

重新查阅[Wenhu Chen主页](https://wenhuchen.github.io/)→[PoT论文](https://arxiv.org/abs/2211.12588)→[实际单样本实现](https://github.com/TIGER-AI-Lab/Program-of-Thoughts/blob/main/run_gsm8k_zs.py)：外部程序可分担计算，但该实现仍由模型生成程序，不等于当前可直接使用的归属/单位提取器。当前优先验证是否是推理模式下多子问完成能力差异。

[Qwen3.5-9B官方固定版本模型卡](https://huggingface.co/Qwen/Qwen3.5-9B/blob/ef3d031a90d340a92d71f83ec17d054e100ce713/README.md)说明有思考和非思考模式，旧软开关非正式支持；[Ollama兼容文档](https://docs.ollama.com/api/openai-compatibility)说明实际provider接口。本地使用已经观测过的reasoning_effort=none与省略该参数，而不是给提示新增/think。原E3末尾/no_think保持，是否真的开启思考由原始reasoning字段验证，不能凭配置名称推定。

## Pilot Only

冻结两个已暴露、同类不同语言的actual-inputs-v3：holdout_comparison_units_conditions与readiness_holdout_comparison_units_conditions。原字段/人工要求逐字复制，不读取新留出。三轮E3/E3T、E3T/E3、E3/E3T，12计划生成，每次全新进程、每臂两题，0额外预热；复用已热模型，首槽保留。温度0、原4096 max_completion_tokens、SDK retry1、timeout60、整请求190秒、单并发，与此前E3相同。保留供应端可能忽略旧预算这一已知事实，本轮不混入全局预算兼容（其曾导致thinking截断）。所有实际HTTP及重试另计。

E3T仅令FAST_LLM_NO_THINK_ENABLED=false，其余E3组合和提示不改；已有默认绑定路径可诊断，无生产代码改动。两臂各6槽，必须逐项审查原关系/来源/条件/语言与新增无据事实，不能靠关键词。若E3T有任何缺失/新增错误/无正文，拒绝；若没有观测到reasoning，不认定模式因果；同题两遍以上差异均保留。

诊断成本记录首模型正文、首受检完整正文、总耗时、reasoning长度、usage可得值/None、实际HTTP。若E3T对任一题中位首受检正文超过E3的2倍，标记Fast性能不合适，不据此默认启用；该阈值仅为拒绝继续该明显慢路线的诊断预算，不替代正式相对9F的P50/P95≤+10%。若不超过且质量恢复，再决定是否将现有comparison_instruction_applicable用于生产请求级选择，并先补架构/缓存/三个入口/降级的设计与独立评审，再编码。

## Invariants and Validation

只扩tests/integration临时probe可选模式与协议输入，不新增产品flag/依赖/持久化/API/shared_state。原输出检查和未知None不变，不把reasoning当正文。所有临时工具落tests，原始请求/流响应/消费到达时序归档后移除，不提交脚本。

本阶段校验两臂消息与冻结E3完全相同，只允许wire reasoning_effort的差异；用mock HTTP验证思考与无思考字段、全响应捕获以及已发生错误/未发生测量的区分。已有业务测试不因纯诊断反复全量跑。真实运行与其它模型实验/pytest串行，运行中不改业务/提示/HEAD。默认仍全部off；没有新的外发数据或安全边界。

## Rollback and Readiness

停止诊断即可回原E3；本阶段不改变应用。无论两题结果如何，都不能替代60/60、新留出、504正式、混合负载与段落可独立核验的门槛。不增加模型调用的优先级保持，昂贵思考只有实测适用才继续。

## Pre-call Review Clarifications

F-01 Medium：protocol.cases[].original_payload仅是CR4来源记录，不能作E3消息目标。protocol.actual_e3_payloads已从实际v3 r1-E3的两条HTTP载荷逐字冻结，候选只允许移除reasoning_effort，其他wire字段及消息须一致。

F-02 Medium：只有每题两臂各3个有效首受检正文，才可计算2倍中位成本门槛；任一缺失/超时/未执行时成本不可判，不删除None后推进，不借旧样本补齐。
