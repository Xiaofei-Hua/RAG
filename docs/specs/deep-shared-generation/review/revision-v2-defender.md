# Revision v2 Review

## Independent Defender — 2026-10-29

**Scope**: v2 design、`validation/protocol-v2.json`、G1 未执行记录、现有提示源码与临时 G 覆盖路径。未运行模型、测试或生产 helper，未读取未揭留出，未改生产或 HEAD。

**Verdict: 0 behavioral findings。** 在真实首调前撤回 compact G1，改用既有 full evidence-led 规则＋none，属于有新广题失败证据支持的配置修订。保留原定 **12 生成＋6 原短预热**，无需另执行已撤回 G1。仍是组合诊断，不能将结果归因给单句或 reasoning 参数。

- 两份原 `actual_payload`、original_case/manual/provenance 及完整 original_context 均等于 G1 和前轮 N12；没有替换问题或删证据。protocol-v1 保留，`protocol-v1-unexecuted.md` 明确零 G1 生成、零 G1 预热；没有把 N12/调温历史样本算进新分母。
- 独立用 AST 读取当前 profile 的 citation、reread、full evidence-led 与 comparison 规则字面量，按现有 `_get_prompt` 静态拼接。两份 G2 完整 messages 与协议逐字相等；差异是原有 full 规则替代 compact，没有新增句子、派生值或答案。压力题保留比较 guidance，多源题不加；原完整上下文各出现一次，问题未改变。
- overrides 仍只有 messages 与 reasoning_effort=none；其它原请求字段不变。实际臂代码 G 复用原覆盖逻辑，由 `deep-shared-generation-v2` 区分 G2。schedule、runtime、namespace、endpoint、单次 HTTP、60 秒、六次原 16-token warmup 全部与 G1 相同；12 个计划槽各臂每题三次。
- 测试新增 protocol_name 参数覆盖 v1/v2 两份协议，每份两题 A/G 的真实 MockTransport 请求仍比较完整对象，并检查原输入、完整上下文和原问题。此处是既有 G 分支的冻结数据修订，无新增生产策略或测量逻辑；旧红绿记录不改写。
- G2 全六槽正常完成、完整原 manual 及所有新增文字有据、无配对退步仍为前置；完整性先于收益。两臂全六首正文可用才算线性 P50/P95，否则 None；原共同 60 秒下的同题完成率口径保持。full 规则可能使输出变长，不能由 none 的历史速度替本轮预授性能资格。

**Final evidence**: 已复读 v2 quality_and_decision.scope，现明确 full evidence-led（compact=false、E6-equivalent fallback）＋none。原设计中 G 是臂代码，G2 是该轮配置，不混记为执行过 G1。`deep-shared-probe-local/v2-green.log` 为 **55 passed / 1 既有 jieba warning / 3.40s**，包含 G1/G2 两份协议共八项实际请求回归及旧 N/S/observer；`v2-ruff.log` 检查通过。当前无未解决 finding，可按原 12＋6 计划冻结。不重复矩阵或增加模型预检。通过也仅授下一正式共享机制设计，不授检索/grade/judge、受检发布、复杂问题、默认或第 3/4 步资格。

**Critic adjudication**: 已复读 `revision-v2-critic.md`。F-01（Low）判定 **accepted，说明修订已验证**：首读 scope 的 E8 标签确会混淆 full/compact，但完整实际消息已是 full；现 `validation/protocol-v2.json:236` 已与该消息及 design v2 一致。该问题通过静态说明修订解决，不增加测试或模型门槛。新的 55 项证据如上已实读，未沿用旧 51 项冒称新增四项已过；剩余 Critical/High/Medium/Low 均为 0。
