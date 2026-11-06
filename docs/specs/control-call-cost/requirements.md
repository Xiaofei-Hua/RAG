# Requirements

## Intent and Scope

2026-10-25 用户明确批准实施原方案第1、2步：合并意图判断与首次检索规划、按用途降低模型推理开销，先写规格并独立评审再编码，用真实模型对照质量与耗时。第3步全局调度、第4步分段发布不在范围内。表面需求是缩短快速/深度模式首段等待；本质需求是在保留答案能力与检查标准时减少模型往返和控制阶段计算。默认行为不得因未验证实验改变。

## EARS Requirements

- REQ-001: WHEN 联合规划实验开启且请求为无历史、无相关长期记忆、未改写的默认纯知识库首轮问题，系统 SHALL 在原意图调用中同时产出可用于检索的查询，复用为标准检索工具调用并省去首次 agent 模型调用，同时保留 grade、generate、grounding 和输出检查。
- REQ-002: WHEN 规划缺失/非法/不确定，或请求含历史、记忆、自定义工具/提示、计算/换算、改写轮次，系统 SHALL 回退现有 agent 模型决策，不使用原问题冒充成功的联合规划。
- REQ-003: WHEN 可选的控制用途无思考策略开启，系统 SHALL 仅调整独立 intent 与 grade 调用；联合规划、深度生成、judge 的推理策略 SHALL 保持原样。WHEN 可选 Fast 无思考策略开启，三个 Fast 入口 SHALL 使用一致策略且不增加 judge。
- REQ-004: WHEN 服务拒绝用途参数，系统 SHALL 有界回到原调用配置；WHEN 模型判定不可用，系统 SHALL 保持 None/degraded 与原请求预算，不将不可用当作有效0分。所有额外提供方尝试 SHALL 进入真实调用统计。
- REQ-005: WHEN 用途策略传递输出限额，系统 SHALL 验证实际HTTP字段与本机Ollama适配器一致，并保留现有配置的答案/证据预算；不通过截断答案获取耗时收益。
- REQ-006: WHEN 请求结束或新请求开始，联合规划数据 SHALL 仅经请求级 shared_state 传递并清旧，不污染其他会话；原问题仍用于回答、评分及人工纠错匹配。
- REQ-007: WHEN 候选策略接受验收，系统 SHALL 以真实模型同题对照记录答案正确性/完整性/证据与引用/拒答/unknown、真实HTTP尝试、阶段墙钟、首个受检正文和总延迟，逐题审查质量退步；出现实质退步或收益不明确 SHALL 保持默认关闭。
- REQ-008: WHEN 交付实现，系统 SHALL 具备红绿单元测试、golden、进程内JSON/SSE E2E、完整后端矩阵、独立critic/defender/tracking及真实测量记录。无前端变更，不声称重跑Playwright。

## Supported Comparison Relevance Followup
- REQ-009: WHEN 可选的受支持比较判定开启，且当前检索accept、未降级，原问题落在既有完整比较语法且实际两方所问属性均有已知相关性与原文witness，系统 SHALL 复用该确定性相关证据直接进入既有生成，省去重复grade模型调用；明确缺测属于相关证据，不等于数值0或肯定答案。
- REQ-010: WHEN 未达到上述证据条件、原问题有额外义务、分数未知或异常，系统 SHALL 保持原grade路径；weak/conflict/empty终态不可被新策略覆盖，生成、依据核验和发布检查保持不变，独立开关默认false。

- REQ-011: WHEN 独立的深度完整比较计划开关开启，且既有ComparisonPlan能覆盖原题及完整实际kept证据，系统 SHALL 复用Fast已验证的精确换算/明确关系/条件/来源正文，省去generate模型调用，同时保留原深度grounding及输出检查；范围不符、额外字段、历史/工具混合、裁剪或异常 SHALL 回原完整生成。

## Independent Control Release
- REQ-012: WHEN CONTROL单因子已有实际同输入多轮收益且新题控制收据无新增错误，交付 SHALL 独立于失败生成组合评估；仅匹配本地qwen3.5:9b/native0.24 backport可进入配置晋级，其余实验因素保持关闭。
- REQ-013: WHEN 控制提速释放legacy剩余预算，验证 SHALL 用已识别的生成/核验边界各一次真实API确认原发布规则，保留安全超时和None；不得以全局八题完美或无关段落改造替代本因子边界判断。

- REQ-014: WHEN 本地CONTROL配置获得独立放行，部署 SHALL 保留原Ollama二进制/现有服务环境和模型权重，仅以独立ExecStart覆盖使用已验证0.24格式backport；本地.env只设置CONTROL=true，其他失败因素及全局库默认不改，实际控制收据确认后保留明确回滚。
