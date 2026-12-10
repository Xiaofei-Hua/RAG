# Full Fallback Protocol Review

## Independent Defender — 2026-10-29

**Scope**: design 最后节、`validation/full-fallback-protocol-v1.json`、现有 controller/冻结 E6 路径及旧 84 槽的实际请求。未运行模型、测试或业务 helper，未读取未揭留出，未改生产或 HEAD。

**Verdict: 0 behavioral findings。** 撤回已观察到五项共同失败的 compact 配置、保留已完成的程序比较机制，是现有因子的合理收窄。协议可进入原定 **84 API＋2 原预热** 的广题质量回归；不因配置变化重复生产全矩阵，不授真实质量或性能资格。

- 42 cases（含完整 manual）与 57 corpus 整对象等于上一 `development-protocol-v1.json`。E6/E11 各一轮同序 42 槽，共 84 个唯一计划槽；c1、fresh process/storage、正常全部资料入库、预热与失败保留规则均未改变。
- 两臂共同关闭 compact，其余显式 flags 仅 ComparisonPlan false/true 不同。`run_thinking_qa_probe.py:41–58` 仍从 commons＋arm 构造全部 flags，未列因素为 false；`:68–74` 只为 E6 恢复冻结旧 numeric 规则，E11 保留当前生产规则。模型、none、预算字段、SDK 重试、各层超时和检索设置沿原协议。
- 直接读取旧 84 运行的全部物理 payload：E8 的 42 个请求恰有三个包含 DERIVED_RECORD_VALUES，分别为 `holdout_comparison_units_conditions`、`readiness_holdout_comparison_units_conditions`、`fresh_v1_units_different_conditions`；E10 的 39 个请求均无派生块，且逐题完整等于 E8 对应请求。这支持本次“旧/新 numeric 规则差异不进入 39 个回退输入”的假设。新一轮仍须逐条比较实际 E6/E11 消息和调用，不能把上述旧证据当作新实测通过。
- 程序计划仍整份交付、零模型；不适用题沿原生成。预期 E6 42 生成、E11 39 生成＋3 计划是待观测值，不把未测模型耗时写成零，不因适用率意外变化丢题或挑结果。
- 已读旧独立 audit 元信息：84/84 完成，E10 37/42、E8 34/42、39 个全文及 kept 相同的回退对、5 个共同失败。这里只复核其汇总与全部请求归属，不冒称重新完成 84 正文实审。旧失败保持，未揭新 12。
- E11 必须 42/42 完整质量且无配对退步才允许下一独立留出。全 42 客户端受检正文线性分位只作描述；一轮不替代最终 9F、c1/c4 三轮性能，也不授默认或第 3/4 步资格。完整规则可能增加解码成本，质量通过仍不能假定成本门槛通过。

**Final evidence**: 已复读修订后的 provenance，当前基线明确为 E6 frozen full，旧 compact 36/84 结果作为历史失败保留，不为当前配置授资格。`deep-shared-probe-local/v2-green.log` 为 **55 passed / 1 既有 jieba warning / 3.40s**，包含旧冻结 E6 实际请求及 transport 回归；`v2-ruff.log` 检查通过。未重复测试，未修改生产。当前无未解决 finding，可按原 84＋2 计划冻结。

**Critic adjudication**: 已复读 `full-fallback-critic.md`。F-03（Low）判定 **accepted，说明修订已验证**：首读确有 E8 基线遗留，实际 E6/E11 配置正确；现 `validation/full-fallback-protocol-v1.json:7–9` 已分别明确 E6 frozen full 与历史 compact 失败。影响局限于实验归因说明，静态修订足以解决，无需改业务或追加调用。其余独立判断一致，剩余 Critical/High/Medium/Low 均为 0。
