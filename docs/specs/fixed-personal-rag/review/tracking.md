# Review tracking

独立 critic 与 defender 在编码前分别评估了设计，在实测后分别复核实际请求。下表对应同目录的原始设计发现，修复提交位于本地分支 `codex/personal-rag`。时延波动和业务缺口另列于结果报告。[批评意见](critic.md) · [辩护与验证](defender.md) · [逐项任务](../tasks.md)

| Finding | Severity | Requirement | Decision | Design section | Change | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 / D-01 | High | REQ-001, REQ-002, REQ-004 | accepted | Configuration | 17035b8, d935994 | 正式服务的 auto 选择器与零实验覆盖，27 项配置逐项相符。独立消融使用 configured | tests/unit/test_acceptance_contracts.py 的 test_application_defaults_reach_child_without_policy_overrides 和 test_isolated_ablation_preserves_independent_configured_policy | closed |
| F-02 / D-02（模型） | High | REQ-002 | accepted | Configuration, Final integration | 17035b8, d935994 | 12 个受控 HTTP 请求与 22 组同步异步分派按实际模型、端点与匿名能力判定 | tests/unit/test_deep_shared_generation.py 的 test_fixed_preset_uses_the_actual_client，tests/unit/test_fixed_rag_architecture.py 的 test_fast_chain_is_bound_to_the_selected_client | closed |
| F-03 / D-02（领域） | High | REQ-002 | accepted | Configuration | 17035b8 | 原装 general、本地 BGE-M3、各单项显式值、同名自定义领域、远端或未知模型的配置和暖态复测 | tests/unit/test_fixed_rag_architecture.py 的 test_custom_general_profile_preserves_existing_controls 和 test_default_pin_and_configured_factors | closed |
| F-04 | Medium | REQ-003 | accepted | Shared generation | 17035b8 | Fast 三传输 36 对在固定时钟下的来源、终态、预算和发布行为一致。Thinking 两传输 22 对一致 | tests/e2e/test_comparison_plan_api.py 的 test_plan_uses_zero_models_before_checked_publication，tests/unit/test_deep_shared_generation.py 的 test_concurrent_requests_keep_independent_evidence | closed |
| D-03 | High | REQ-003 | defended-with-alternative | Shared generation | 17035b8, d935994 | 共用 Fast 证据准备和 Thinking 核验后结果。两套传输保留独立的 I/O 和取消，保留 58 组差分。离线评分再做 25 组对照 | tests/unit/test_deep_shared_generation.py 的 test_shared_golden_reaches_each_real_transport，tests/unit/test_eval_closure.py 的 test_sync_and_async_score_the_same_generation_evidence | defended-with-alternative |
| D-04 | Medium | REQ-002, REQ-004 | accepted | Verification and rollback | 17035b8 | 独立夹具检查实际工具收据、未发布文件、撤回与跨会话。r12 只承诺使用计算器，两轮均列失败 | tests/e2e/test_personal_followup.py 的 test_personal_followup_uses_only_current_users_scope，归档夹具 r12 和 r20 | closed |

## Release findings

| Observation | Response | Validation | Status |
|---|---|---|---|
| 实际 Ollama 输出同时含服务端与客户端版本，原部署解析误拒绝 | 4e2884c 读取服务端版本并优先使用已有本机模型 | tests/unit/test_wsl_deployment_contract.py 的 test_wsl_checks_the_server_when_ollama_also_prints_a_client_version，实际模型准备通过 | closed |
| d935994 的留出答案把原位置引向当期勘误 | 11017c4 共用仅针对实际保留勘误和原件的提示。同步 SDK、重试、降级、异步链均使用同一证据元数据 | tests/unit/test_deep_shared_generation.py 的 test_thinking_uses_the_retained_correction_and_original_on_every_request。修复前 6 项失败，修复后相关组 84 项通过。最终两轮 r17 均在 Fast 与 Thinking 引用了正确来源，迁移对照见两名评审 | closed |
| 同权重同源码的尾延迟有波动，集成轮同时出现 Ollama HTTP 500 | 对实际进程独立申请四槽，核实仅分配一槽。两轮最终复测单独报告 | 引擎 33/33 层驻留 GPU、实际 1 槽。没有获得有效四槽对照或单一故障根因 | 运行时观测 |
| 合格 P95 的原版分母、100 倍耗时和源码减半 | 按既定定义保留不可计算项，同时公布可计算的全请求与配对统计 | 原版 11/60 合格，正式两轮 59/60，均只有 2/60 在 1.8004 秒内合格，净减 332 行 | 目标未达到 |

核算工具、语义判定、固定时钟测试和公开答卷已归档。原评审中的阶段性“需验证”按上表的实际复核关闭。[最终验收](../validation.md) · [可复算证据](../validation/evidence.zip)
