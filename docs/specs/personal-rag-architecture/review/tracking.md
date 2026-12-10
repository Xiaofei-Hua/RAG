# Tracking

| ID | Severity | Resolution | Verification | Regression |
|---|---|---|---|---|
| F-01 / DEF-01 | High | 来源映射先逐项执行，仅将剩余声明分组。每个 ID 绑定原位置，重复、缺失和未检查项保留未知 | 9、16、18 项，乱序、重复及取消；独立 25 条含否定和错引 | `test_personal_verification.py`、`test_batched_grounding.py`、`test_source_mapping.py` |
| F-02 / DEF-04 | High | 在线短判定单独命名，保留单条和批量公开 API 及解释，未知分母保持一致 | 接口回归，冷热 cache 与 scope 测试，K 的真实模型回执 | `test_batched_grounding.py`、`test_judge_budget_policy.py` |
| F-03 | High | 在提交模型请求前检查保守的输入字节和输出额度，超出即走原分批路径；每组独立计费、取消传播 | 输入超长回退、真实 CPU/GPU 同权重对照、超预算回归 | `test_personal_verification.py`、`test_batched_grounding.py` |
| F-04 | Medium | 按耗时和各阶段实际启动数拆分报告，H 的提前停止仅记录 4 个 Thinking 观测 | A、F、H、I、J、K 对照；框架微基准与完整交付用独立表格 | 逐题模型回执与框架脚本 |
| DEF-05 | High | 单独的自适应生成开关。已有 Fast 紧凑配置继续只影响 Fast | 原/新配置三类请求渲染比较，首轮合格性对照 | `test_fast_compact_evidence.py`、`test_personal_verification.py` |
| Storage / transport | High | 保留纠错检索的原 filter，SSE 和 JSON 各自的计时、错误与发布路径不变。缓存命中再次做可见性判断 | 21 个聊天契约项目、22 组混合检索差分，前后端正常入口测试 | `test_e2e_chat.py`、`test_frontend_contract_hardening.py`、`test_retrieval_frontier_filters.py` |
| Named grade | High | J 的文件名及高重排分不能证明具体字段归属。K 删除这段实现；只保留原有双对象证据判定/人工纠错，其他问题经原相关性判断 | K 与 I 同步/异步各 15 组合同差分，覆盖错误、未知、取消与初始正例/反例 | `test_personal_verification.py::test_reranked_reference_to_other_subject_still_needs_grading` |
| F-05 / DEF-06 | High | 会话当前用户的范围仅供意图和首次普通工具选择；原问用于存储和生成，实际来源须从本轮发布的文档取得。明确事实指代且误分时才探查 | A、K、K3 与 K4 的相同 r13/r14 当前和异会话对照；另检查完整原件、有标题锚点、无候选及复合指令 | `test_personal_followup.py`、`test_conversational_rag.py` |
| F-06 | High | 通用聊天在 JSON / SSE 共同发布前截断已复现的完整下一角色边界。字面协议示例保留，保存同一正文 | 原模型续写及跨块回放，K3 的公开答案和历史 | `test_general_chat_stops_before_generated_user_turn`、`test_general_chat_preserves_literal_role_examples` |
| Corrections / mixed tools | High | 只将实际保留了更正和原件的 Fast 请求升级为完整证据写法。仅强制路由不能证明工具计算，已否决该原型 | 原案例、两个新题、正常和相邻对象；核对实际工具消息、原值/新值与两方编号 | `test_personal_writeup_distinguishes_approved_edit_from_original`、`test_correction_generation.py`、真实两套留出数据 |
| Corrective expansion (K7) | Medium | 已采用。个人通用本机多查询按实际引擎与端点隔离解码缓存，保留原问题及失败回退 | 正式逐项合格集合相同，独立36槽的32个原合格均保留；完整耗时和计算成本见扩写对照 | `test_multi_query_uses_personal_rewrite_only_for_eligible_local_expansion`、`test_personal_query_expansion_retries_search_and_preserves_empty_sources`、[实测收据](../validation/evidence.zip) |

所有 High 均采用已入工作树且有测试的替代方案。仓库此次没有创建提交或 PR。报告故保留工作树文件与对应回归名。独立评审见 [Critic](critic.md) 和 [Defender](defender.md)。
