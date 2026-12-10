# Review tracking

两位独立评审分别核对设计、源码与实际回答。以下修订都在本工作树可查。真实运行按版本在验证报告中分别列出。

| ID | Severity | Requirement | Decision | Revision | Change | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | REQ-001, REQ-004 | 采用现有完整 SSE 耗时，保留含 EOF 的客户端收尾及单一终态检查 | v2 Measurement | 修改本文档的测量口径，采样器沿用原实现 | `scripts/load_test.py:run_one` 及原有传输用例 | `tests/unit/test_acceptance_contracts.py::test_sse_success_requires_checked_body_and_single_completion` | defended-with-alternative |
| F-02 | Medium | REQ-003 | 接受；构链、预算捕获、核验及计时顺序分别固定 | v2 First candidate | 仅合并同步/异步共同片段 | 候选按入口对照构链耗时和异常 | 第一阶段补丁中的非流式入口回归 | accepted |
| F-03 | Medium | REQ-001, REQ-004 | 接受；每模式各 30 题，按全部 60 次池化并单列两模式的值 | v2 Measurement | 修改本文档的解释范围 | 核对池化名次 57/60、两模式 29/30 | 固定原始记录与各自计划分母 | accepted |
| F-04 | High | REQ-003, REQ-005 | 采用双对象证据方案 | Evidence retrieval | 修改 planner，双方均需有归属及支持度，缺一方维持弱证据 | 同一回包，只有一方、另一方未知的高分干扰案例仍阻断；真实海岑和芦原均有见证 | `test_presentation_clause_retrieves_both_owners_by_default` | defended-with-alternative |
| F-05 | High | REQ-003, REQ-005 | 保守识别范围，拆分输出要求与事实义务 | Selective calculation | `comparison_selection.py` 回退手册、附录和附加事实要求；按分词区分连词和“饱和” | 新旧附录、伪装字段、双属性和饱和蒸汽共八类正负例 | `test_source_limit_or_additional_fact_preserves_original_facets`、`test_single_property_containing_conjunction_character` | defended-with-alternative |
| F-06 | High | REQ-003, REQ-006 | 保留零命中时的可用性语义 | Lexical retrieval | 非空索引与非空查询的零匹配用一份快照文档检查真实发布表；失效仍交回原有降级入口 | 删除内存 SQLite 发布表时空元数据会漏报，真实文档探测能识别；排名截断前移除下架项 | `test_no_match_preserves_registry_outage`、`test_rare_query_checks_only_matching_candidates_before_truncation` | defended-with-alternative |
| F-07 | Medium | REQ-003, REQ-005 | 使用相同开关解析与领域约束 | Selective calculation | 检索和 Fast 计算共用原开关谓词及领域资格 | 1、on、前后空白维持关闭，定制模板回到普通计划 | `test_disabled_calculator_value_preserves_planner`、`test_calculation_only_route_preserves_custom_profile_plan` | closed |
| F-08 | High | REQ-003, REQ-005 | 区分证据指令和字段里的 reference / 参考 | Source constraints | 在问题字段中匹配来源语法，保留证据正文的保守识别 | 两个正例、三项限定先红，修正后定向及 API 共 133 通过；冻结 C 与主树 270 份原题计划所有 24 字段一致 | `test_reference_as_property_name_preserves_typed_retrieval`、`test_source_limit_or_additional_fact_preserves_original_facets` | defended-with-alternative |
| F-09 | High | REQ-003, REQ-007 | 仅启用显式配置的本地提供方，默认端点保留既有身份 | Equal-weight alternate runner | 备用 Ollama 采用原生 `max_tokens`，与独立 llama.cpp 区分，按备用端点隔离缓存 | 小上限为 2 时标准键失效、原生键生效；实际 JSON/SSE/工具往返均成功，两端口读回各自缓存 | `test_alternate_ollama_selects_native_budget_and_isolates_verdicts` 和用途矩阵 | defended-with-alternative |
| F-10 | High | REQ-001, REQ-007 | 完整实际装载证明先于引擎计时 | Equal-weight alternate runner | 0.31.2 原始模型 + 原始模板，对照同语料、同物理机器和 4 个在途请求 | 原始摘要相同；34/34 层 GPU，每槽 4096，实际只能用 1 槽；独立 b12864 两次装载错误保留 | 实际工具/预算/JSON/SSE 探针与 E 两模式完整样本 | defended-with-alternative |
| F-11 | Medium | REQ-007 | 采用显式本地测速 origin | Inference engine | 问答和记忆子进程、预热、版本与标签/在载模型走同一地址；显式命令核对已实例化 LLM 的端点 | 旧默认、IPv4 及 IPv6 内存传输观测和错端点回归 | `test_cli_origin_routes_app_and_model_probes`、`test_final_identity_gate_keeps_report_on_unknown_or_changed`、`test_native_identity_records_runner_version_at_selected_origin` | closed |
